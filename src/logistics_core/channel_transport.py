"""B3-5B: read-only transport bridge. No managed Q integration or live entry point.

The caller binds an account and explicitly supplies the existing channel credentials
and a session factory. Each order request yields exactly one response/attempt;
no hidden replay, persistence, or business-state changes. Legacy modules must be
available at their original package names; no legacy order collection is invoked.
"""
from datetime import datetime, timezone
import re
import time
from urllib.parse import urlencode

import requests

from .channel_reads import CP_BASE, NV_BASE, CP_STATES, Request, Response, TransportError


def _fail(code):
    raise TransportError(code) from None


def _params(req, required=(), optional=()):
    if not isinstance(req.params, tuple):
        _fail('REQUEST_PARAMS_INVALID')
    result = {}
    for pair in req.params:
        if not isinstance(pair, tuple) or len(pair) != 2:
            _fail('REQUEST_PARAMS_INVALID')
        k, v = pair
        if not isinstance(k, str) or k in result or k not in (*required, *optional):
            _fail('REQUEST_PARAMS_INVALID')
        if type(v) not in (str, int):
            _fail('REQUEST_PARAMS_INVALID')
        result[k] = v
    if not set(required) <= result.keys():
        _fail('REQUEST_PARAMS_INVALID')
    return result


def _id(value):
    return isinstance(value, str) and bool(re.fullmatch(r'[0-9]{1,20}', value)) and int(value)>0


def _bound(req, account):
    if type(req) is not Request or req.account != account or not isinstance(req.stream, str):
        _fail('ACCOUNT_OR_REQUEST_MISMATCH')
    if not isinstance(req.url, str) or not isinstance(req.ids, tuple):
        _fail('REQUEST_INVALID')


def _cp_validate(req, account, vendor):
    _bound(req, account)
    if req.method != 'GET' or req.ids:
        _fail('READ_METHOD_REQUIRED')
    base = f'{CP_BASE}/v5/vendors/{vendor}'
    claim = f'{CP_BASE}/v6/vendors/{vendor}/returnRequests'
    stream = req.stream
    if stream in ('CP_LIST_'+s for s in CP_STATES):
        p = _params(req, ('createdAtFrom','createdAtTo','status','maxPerPage'), ('nextToken',))
        if req.url != base+'/ordersheets' or p['status'] != stream[8:]:
            _fail('READ_SCOPE_MISMATCH')
    elif stream == 'CP_CLAIM_CANCEL':
        p = _params(req, ('createdAtFrom','createdAtTo','cancelType','maxPerPage'), ('nextToken',))
        if req.url != claim or p['cancelType'] != 'CANCEL':
            _fail('READ_SCOPE_MISMATCH')
    elif stream in ('CP_CLAIM_RETURN_'+s for s in ('RU','UC','CC','PR')):
        p = _params(req, ('createdAtFrom','createdAtTo','cancelType','status','maxPerPage'), ('nextToken',))
        if req.url != claim or p['cancelType'] != 'RETURN' or p['status'] != stream.rsplit('_',1)[1]:
            _fail('READ_SCOPE_MISMATCH')
    elif stream in ('CP_ORDER_DETAIL','CP_SHIPMENT_DETAIL'):
        _params(req)
        pattern = re.escape(base) + (r'/([0-9]{1,20})/ordersheets' if stream == 'CP_ORDER_DETAIL' else r'/ordersheets/([0-9]{1,20})')
        match = re.fullmatch(pattern, req.url)
        if not match or not _id(match[1]):
            _fail('READ_SCOPE_MISMATCH')
        return
    else:
        _fail('READ_STREAM_NOT_ALLOWED')
    if type(p['maxPerPage']) is not int or not 1 <= p['maxPerPage'] <= 50:
        _fail('PAGE_SIZE_INVALID')


def _nv_validate(req, account):
    _bound(req, account)
    if req.stream == 'NV_DETAILS':
        _params(req)
        if req.method != 'POST' or req.url != NV_BASE+'/product-orders/query' or not 1 <= len(req.ids) <= 300 or not all(map(_id,req.ids)) or len(set(req.ids)) != len(req.ids):
            _fail('DETAIL_REQUEST_INVALID')
        return
    if req.method != 'GET' or req.ids:
        _fail('READ_METHOD_REQUIRED')
    if req.stream == 'NV_CHANGED':
        p = _params(req, ('lastChangedFrom','lastChangedTo','limitCount'), ('moreSequence',))
        if req.url != NV_BASE+'/product-orders/last-changed-statuses':
            _fail('READ_SCOPE_MISMATCH')
        size = p['limitCount']
    elif req.stream == 'NV_CONDITIONAL':
        p = _params(req, ('from','to','rangeType','page','pageSize'))
        if req.url != NV_BASE+'/product-orders' or p['rangeType'] != 'PAYED_DATETIME' or type(p['page']) is not int or p['page'] < 1:
            _fail('READ_SCOPE_MISMATCH')
        size = p['pageSize']
    else:
        _fail('READ_STREAM_NOT_ALLOWED')
    if type(size) is not int or not 1 <= size <= 300:
        _fail('PAGE_SIZE_INVALID')


def _send(factory, req, *, url, headers, timeout, clock, params=None, body=None):
    try:
        with factory() as session:
            session.trust_env = False
            # Default requests adapters do not retry. A caller-supplied retrying
            # adapter would hide attempts from the existing capture boundary.
            if isinstance(session, requests.sessions.Session):
                if session.get_adapter(url).max_retries.total != 0:
                    _fail('HIDDEN_HTTP_RETRY_NOT_ALLOWED')
            response = session.request(req.method, url, params=params, json=body,
                                       headers=headers, timeout=timeout,
                                       allow_redirects=False, verify=True)
            # Read actual bytes before sampling receive time. Never log raw body.
            content = response.content
            received = clock()
            return Response(response.status_code, content, received)
    except requests.RequestException:
        _fail('HTTP_TRANSPORT_FAILED')


def _utcnow():
    return datetime.now(timezone.utc)


class CoupangReadTransport:
    def __init__(self, account, credentials, *, session_factory, settings=None, clock=_utcnow, budget=None):
        from logistics_v2.coupang_orders import CoupangOrdersClient, QuerySettings
        from logistics_v2.get_attempt_budget_g2 import GetAttemptBudget
        if not isinstance(account,str) or not account.strip() or not re.fullmatch(r'[A-Za-z0-9]{1,64}',credentials.vendor_id):
            _fail('ACCOUNT_BINDING_INVALID')
        self._account = account
        self._vendor = credentials.vendor_id
        self._factory = session_factory
        self._clock = clock
        self._settings = settings or QuerySettings()
        self._budget = budget if budget is not None else GetAttemptBudget(self._settings.max_total_calls)
        # Explicit injected transport prevents legacy auto-store creation. Only
        # _headers is used; no query_range/_json_get or legacy retry is invoked.
        self._signer = CoupangOrdersClient(credentials, settings=self._settings, transport=self)

    def __call__(self, req):
        _cp_validate(req,self._account,self._vendor)
        query = urlencode(req.params)
        path = req.url.removeprefix('https://api-gateway.coupang.com')
        headers = self._signer._headers(path,query)
        try:
            self._budget.claim('single' if req.stream in ('CP_ORDER_DETAIL','CP_SHIPMENT_DETAIL') else 'list')
        except ValueError:
            _fail('REQUEST_BUDGET_EXHAUSTED')
        return _send(self._factory,req,url=req.url+('?' + query if query else ''),headers=headers,
                     timeout=(self._settings.connect_timeout,self._settings.read_timeout),clock=self._clock)


class NaverReadTransport:
    def __init__(self, account, credentials, *, session_factory, token_issuer,
                 clock=_utcnow, monotonic=time.monotonic):
        if not isinstance(account,str) or not account.strip():
            _fail('ACCOUNT_BINDING_INVALID')
        self._account=account
        self._credentials=credentials
        self._factory=session_factory
        self._issuer=token_issuer
        self._clock=clock
        self._monotonic=monotonic
        self._token=None
        self._expires=0

    def _access(self):
        from naver_api.auth import AuthError
        now=self._monotonic()
        if self._token is None or now >= self._expires:
            self._token=None
            try:
                token=self._issuer(self._credentials)
            except AuthError:
                _fail('AUTHENTICATION_FAILED')
            # Existing issuer validates the response; avoid exposing token values.
            if (not isinstance(token.access_token,str) or not token.access_token or
                any(not 33 <= ord(c) <= 126 for c in token.access_token) or
                type(token.expires_in) is not int or token.expires_in <= 0):
                _fail('TOKEN_INVALID')
            # Conservative expiration from request start, with a small margin.
            self._expires=now + token.expires_in - min(30,token.expires_in/10)
            if self._monotonic() >= self._expires:
                _fail('TOKEN_EXPIRED_BEFORE_USE')
            self._token=token.access_token
        return self._token

    def __call__(self,req):
        _nv_validate(req,self._account)
        token=self._access()
        response=_send(self._factory,req,url=req.url,params=req.params or None,
                       body=req.json_body(),headers={'Authorization':'Bearer '+token,'Accept':'application/json'},
                       timeout=(10,60),clock=self._clock)
        if response.status == 401:
            # Preserve the actual failed response; refresh only on a later call.
            self._token=None
        return response
