"""B3-5A-R adopted reader; not yet a managed CORE adapter.

No credentials, network client, filesystem, DB, retries, or business decisions.
The injected transport must return one actual response per invocation.  Bodies
are retained in memory, not claimed as durable raw artifacts.  A result's
transport_complete does NOT mean Coverage SUCCESS or business eligibility.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from typing import Callable

CP_STATES = ('ACCEPT','INSTRUCT','DEPARTURE','DELIVERING','FINAL_DELIVERY','NONE_TRACKING')
CP_BASE = 'https://api-gateway.coupang.com/v2/providers/openapi/apis/api'
NV_BASE = 'https://api.commerce.naver.com/external/v1/pay-order/seller'
KST = timezone(timedelta(hours=9))

class ReadError(ValueError):
    pass

class TransportError(Exception):
    """Transport must translate expected communication failures into this type."""

@dataclass(frozen=True)
class Request:
    account: str = field(repr=False)
    stream: str
    method: str
    url: str = field(repr=False)
    params: tuple[tuple[str,str|int], ...] = field(default=(), repr=False)
    ids: tuple[str,...] = field(default=(), repr=False)  # NV DETAILS JSON productOrderIds

    def json_body(self):
        return {'productOrderIds': list(self.ids)} if self.stream == 'NV_DETAILS' else None

@dataclass(frozen=True)
class Response:
    status: int
    body: bytes = field(repr=False)
    received_at: datetime

@dataclass(frozen=True)
class Attempt:
    request: Request
    response: Response|None = field(repr=False)
    error: str|None = None

    @property
    def digest(self):
        return sha256(self.response.body).hexdigest() if self.response is not None else None

@dataclass(frozen=True)
class Source:
    attempt_index: int
    object_path: tuple[str|int,...]
    kind: str
    id: str = field(repr=False)

@dataclass(frozen=True)
class ReadResult:
    attempts: tuple[Attempt,...]
    sources: tuple[Source,...] = field(repr=False)
    issues: tuple[str,...]
    terminal: bool
    missing_ids: tuple[str,...] = field(default=(), repr=False)
    unexpected_ids: tuple[str,...] = field(default=(), repr=False)

    @property
    def transport_complete(self):
        return self.terminal and not any(a.error for a in self.attempts)

    @property
    def collection_complete(self):
        return self.transport_complete and not self.issues and not self.missing_ids and not self.unexpected_ids


def _id(v, *, naver=False):
    if type(v) is int and not naver and v > 0:
        v = str(v)
    if not isinstance(v, str) or not re.fullmatch(r'[0-9]{1,20}', v) or int(v) == 0:
        raise ReadError('INVALID_ID')
    return v


def _aware(t):
    if not isinstance(t,datetime) or t.tzinfo is None or t.utcoffset() is None:
        raise ReadError('TIMEZONE_REQUIRED')
    return t.astimezone(timezone.utc)


def _iso(t):
    # Do not silently round an end bound down, or pretend finer precision is supported.
    if t.microsecond % 1000:
        raise ReadError('MILLISECOND_PRECISION_REQUIRED')
    return _aware(t).astimezone(KST).isoformat(timespec='milliseconds')


def _time(v):
    if not isinstance(v,str):
        raise ReadError('INVALID_CURSOR_TIME')
    try:
        return _aware(datetime.fromisoformat(v))
    except (ValueError, OverflowError):
        raise ReadError('INVALID_CURSOR_TIME') from None


def _object(v):
    if not isinstance(v,dict):
        raise ReadError('INVALID_OBJECT')
    return v


def _array(v):
    if not isinstance(v,list):
        raise ReadError('INVALID_ARRAY')
    return v


def _reject_constant(_):
    raise ValueError('INVALID_JSON_CONSTANT')


def _unique_object(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError('DUPLICATE_JSON_KEY')
        result[key] = val
    return result

class _Collector:
    def __init__(self, transport):
        self.transport = transport
        self.attempts = []
        self.sources = []
        self.issues = []

    def fetch(self, req):
        try:
            r = self.transport(req)
        except TransportError:
            self.attempts.append(Attempt(req,None,'TRANSPORT_ERROR'))
            return None
        if not isinstance(r, Response) or type(r.body) is not bytes or type(r.status) is not int:
            # A malformed callback is not a valid HTTP response.
            self.attempts.append(Attempt(req,None,'INVALID_TRANSPORT_RESULT'))
            return None
        error = None
        value = None
        try:
            _aware(r.received_at)
            if r.status != 200:
                raise ReadError('HTTP_ERROR')
            try:
                value = _object(json.loads(r.body,parse_constant=_reject_constant,object_pairs_hook=_unique_object))
            except (ValueError,UnicodeError,RecursionError):
                raise ReadError('INVALID_JSON') from None
            if req.stream.startswith('CP_') and value.get('code') not in (200,'200'):
                raise ReadError('API_ERROR')
            if 'data' not in value:
                raise ReadError('MISSING_DATA')
        except ReadError as e:
            error = str(e)
        self.attempts.append(Attempt(req,r,error))
        return value if error is None else None

    def source(self,row,path,kind,key,*,naver=False):
        try:
            k = _id(_object(row).get(key),naver=naver)
        except ReadError:
            self.issues.append('INVALID_RETURNED_ID')
            return None
        self.sources.append(Source(len(self.attempts)-1,path,kind,k))
        return k

    def finish(self,terminal,missing=(),unexpected=()):
        return ReadResult(tuple(self.attempts),tuple(self.sources),tuple(self.issues),terminal,tuple(missing),tuple(unexpected))

    def rows(self,body,keypath):
        try:
            for k in keypath:
                body = _object(body).get(k)
            return _array(body)
        except ReadError:
            self.issues.append('INVALID_RESPONSE_SHAPE')
            return None

    def cp_sheet(self,row,path):
        order = self.source(row,path,'CP_ORDER','orderId')
        ship = self.source(row,path,'CP_SHIPMENT','shipmentBoxId')
        if isinstance(row,dict):
            # A sequenceNo is a candidate line reference, not a verified CORE key.
            lines = row.get('orderItems')
            if not isinstance(lines,list):
                self.issues.append('INVALID_ORDER_ITEMS')
            else:
                for j,line in enumerate(lines):
                    self.source(line,path+('orderItems',j),'CP_LINE_SEQUENCE','sequenceNo')
        return order,ship

    def nv_detail(self,row,path):
        if not isinstance(row,dict):
            self.issues.append('INVALID_DETAIL_OBJECT')
            return None
        self.source(row.get('order'),path+('order',),'NV_ORDER','orderId',naver=True)
        return self.source(row.get('productOrder'),path+('productOrder',),'NV_PRODUCT_ORDER','productOrderId',naver=True)


def _cp_vendor(v):
    if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9]{1,64}',v):
        raise ReadError('INVALID_VENDOR')
    return v


def _account(v):
    if not isinstance(v,str) or not v.strip():
        raise ReadError('INVALID_ACCOUNT')
    return v


def _bounded(n,maximum):
    if type(n) is not int or not 1 <= n <= maximum:
        raise ReadError('INVALID_LIMIT')
    return n

class CoupangReads:
    def __init__(self,account,vendor_id,transport,*,max_pages=1000,page_size=50):
        self.account = _account(account)
        self.vendor = _cp_vendor(vendor_id)
        self.transport = transport
        self.max_pages = _bounded(max_pages,10000)
        self.page_size = _bounded(page_size,50)

    def _req(self,stream,path,params=()):
        return Request(self.account,stream,'GET',CP_BASE+path,tuple(params))

    def _pages(self,first,last,*,state=None,claim_type=None,return_status=None):
        if type(first) is not date or type(last) is not date or not 0 <= (last-first).days <= 30:
            raise ReadError('INVALID_DATE_WINDOW')
        if (state is None) == (claim_type is None):
            raise ReadError('INVALID_STREAM')
        if state is not None:
            if state not in CP_STATES or return_status is not None:
                raise ReadError('INVALID_STATUS')
            stream = 'CP_LIST_'+state
            path = f'/v5/vendors/{self.vendor}/ordersheets'
            params = [('createdAtFrom',first.isoformat()+'+09:00'),('createdAtTo',last.isoformat()+'+09:00'),('status',state)]
        else:
            if claim_type not in ('CANCEL','RETURN'):
                raise ReadError('INVALID_CLAIM_TYPE')
            if claim_type == 'RETURN' and return_status not in ('RU','UC','CC','PR'):
                raise ReadError('RETURN_STATUS_REQUIRED')
            if claim_type == 'CANCEL' and return_status is not None:
                raise ReadError('CANCEL_STATUS_NOT_ALLOWED')
            stream = 'CP_CLAIM_'+claim_type+('_'+return_status if return_status else '')
            path = f'/v6/vendors/{self.vendor}/returnRequests'
            params = [('createdAtFrom',first.isoformat()),('createdAtTo',last.isoformat()),('cancelType',claim_type)]
            if return_status is not None:
                params.append(('status',return_status))
        params.append(('maxPerPage',self.page_size))
        c = _Collector(self.transport)
        token = None
        seen = set()
        for _ in range(self.max_pages):
            q = params+([('nextToken',token)] if token is not None else [])
            body = c.fetch(self._req(stream,path,q))
            if body is None:
                return c.finish(False)
            rows = c.rows(body,('data',))
            if rows is None:
                return c.finish(False)
            for i,row in enumerate(rows):
                if state is not None:
                    c.cp_sheet(row,('data',i))
                else:
                    c.source(row,('data',i),'CP_CLAIM_RECEIPT','receiptId')
                    c.source(row,('data',i),'CP_ORDER','orderId')
                    # Raw returnItems retain shipment / vendor identity and quantities.
                    if not isinstance(row,dict) or not isinstance(row.get('returnItems'),list):
                        c.issues.append('INVALID_RETURN_ITEMS')
                    else:
                        for j,line in enumerate(row['returnItems']):
                            c.source(line,('data',i,'returnItems',j),'CP_SHIPMENT','shipmentBoxId')
            token = body.get('nextToken')
            if token == '':
                return c.finish(True)
            if not isinstance(token,str) or token in seen:
                c.issues.append('INVALID_OR_REPEATED_TOKEN')
                return c.finish(False)
            seen.add(token)
        c.issues.append('PAGE_LIMIT')
        return c.finish(False)

    def orders(self,first,last,state):
        return self._pages(first,last,state=state)

    def six_states(self,first,last):
        return {state:self.orders(first,last,state) for state in CP_STATES}

    def claims(self,first,last,claim_type,*,return_status=None):
        return self._pages(first,last,claim_type=claim_type,return_status=return_status)

    def order(self,order_id):
        key = _id(order_id)
        c = _Collector(self.transport)
        body = c.fetch(self._req('CP_ORDER_DETAIL',f'/v5/vendors/{self.vendor}/{key}/ordersheets'))
        if body is None:
            return c.finish(False)
        rows = c.rows(body,('data',))
        if rows is None:
            return c.finish(False)
        shipments = set()
        for i,row in enumerate(rows):
            order,ship = c.cp_sheet(row,('data',i))
            if order != key:
                c.issues.append('ORDER_ID_MISMATCH')
            if ship in shipments:
                c.issues.append('DUPLICATE_SHIPMENT_IN_DETAIL')
            shipments.add(ship)
        if not rows:
            c.issues.append('EMPTY_ORDER_DETAIL')
        return c.finish(True)

    def shipment(self,shipment_id):
        key = _id(shipment_id)
        c = _Collector(self.transport)
        body = c.fetch(self._req('CP_SHIPMENT_DETAIL',f'/v5/vendors/{self.vendor}/ordersheets/{key}'))
        if body is None:
            return c.finish(False)
        if not isinstance(body['data'],dict):
            c.issues.append('INVALID_RESPONSE_SHAPE')
            return c.finish(False)
        _,ship = c.cp_sheet(body['data'],('data',))
        if ship != key:
            c.issues.append('SHIPMENT_ID_MISMATCH')
        return c.finish(True)

class NaverReads:
    def __init__(self,account,transport,*,max_pages=1000,page_size=300):
        self.account = _account(account)
        self.transport = transport
        self.max_pages = _bounded(max_pages,10000)
        self.page_size = _bounded(page_size,300)

    def _req(self,stream,path,params=(),ids=()):
        return Request(self.account,stream,'POST' if stream=='NV_DETAILS' else 'GET',NV_BASE+path,tuple(params),tuple(ids))

    @staticmethod
    def _window(start,end):
        if not timedelta(0) < _aware(end)-_aware(start) <= timedelta(hours=24):
            raise ReadError('INVALID_TIME_WINDOW')
        return _iso(start),_iso(end)

    def changed(self,start,end):
        lo,hi = self._window(start,end)
        c = _Collector(self.transport)
        seq = None
        seen = set()
        for _ in range(self.max_pages):
            params = [('lastChangedFrom',lo),('lastChangedTo',hi),('limitCount',self.page_size)]
            if seq is not None:
                params.append(('moreSequence',seq))
            body = c.fetch(self._req('NV_CHANGED','/product-orders/last-changed-statuses',params))
            if body is None:
                return c.finish(False)
            rows = c.rows(body,('data','lastChangeStatuses'))
            if rows is None:
                return c.finish(False)
            # The requested cursor is an inclusive lower bound, not a promise
            # that the next row still equals that cursor. Compare instants and
            # numeric IDs, not textual timestamps or lexicographic ID order.
            current, upper = _time(lo), _time(hi)
            lower_seq = int(seq) if seq is not None else None
            invalid_page = False
            for i,row in enumerate(rows):
                c.source(row,('data','lastChangeStatuses',i),'NV_ORDER','orderId',naver=True)
                item = c.source(row,('data','lastChangeStatuses',i),'NV_PRODUCT_ORDER','productOrderId',naver=True)
                try:
                    changed_at = _time(_object(row).get('lastChangedDate'))
                except ReadError:
                    c.issues.append('INVALID_CHANGED_TIME')
                    invalid_page = True
                    continue
                if item is None:
                    invalid_page = True
                if (changed_at < current or changed_at > upper or
                        (changed_at == current and lower_seq is not None and
                         item is not None and int(item) < lower_seq)):
                    c.issues.append('CHANGED_ROW_OUTSIDE_CURSOR_RANGE')
                    invalid_page = True
            data = body['data']
            if type(data.get('count')) is not int or data['count'] != len(rows):
                c.issues.append('COUNT_MISMATCH')
            # Preserve the entire response and every valid source pointer,
            # but never consume a continuation from an out-of-range page.
            if invalid_page:
                return c.finish(False)
            if 'more' not in data:
                return c.finish(True)
            try:
                more = _object(data['more'])
                t = _time(more.get('moreFrom'))
                new_seq = _id(more.get('moreSequence'),naver=True)
                current = _time(lo)
                cursor = (t,int(new_seq))
                if t < current or t > _aware(end) or (seq is not None and t == current and int(new_seq) <= int(seq)) or cursor in seen:
                    raise ReadError('NON_ADVANCING_CURSOR')
                lo = _iso(t)
                seq = new_seq
                seen.add(cursor)
            except ReadError as e:
                c.issues.append(str(e))
                return c.finish(False)
        c.issues.append('PAGE_LIMIT')
        return c.finish(False)

    def conditional(self,start,end):
        lo,hi = self._window(start,end)
        c = _Collector(self.transport)
        for page in range(1,self.max_pages+1):
            body = c.fetch(self._req('NV_CONDITIONAL','/product-orders',[
                ('from',lo),('to',hi),('rangeType','PAYED_DATETIME'),('page',page),('pageSize',self.page_size)]))
            if body is None:
                return c.finish(False)
            rows = c.rows(body,('data','contents'))
            if rows is None:
                return c.finish(False)
            for i,row in enumerate(rows):
                c.nv_detail(row.get('content') if isinstance(row,dict) else None,('data','contents',i,'content'))
            p = body['data'].get('pagination')
            # Page-number convention is intentionally not auto-detected.
            if not isinstance(p,dict) or type(p.get('hasNext')) is not bool or type(p.get('page')) is not int or p['page'] != page:
                c.issues.append('UNVERIFIED_PAGE_CONTRACT')
                return c.finish(False)
            if not p['hasNext']:
                return c.finish(True)
        c.issues.append('PAGE_LIMIT')
        return c.finish(False)

    def details(self,ids):
        wanted = tuple(dict.fromkeys(_id(i,naver=True) for i in ids))
        c = _Collector(self.transport)
        missing = []
        unexpected = []
        terminal = True
        for i in range(0,len(wanted),300):
            chunk = wanted[i:i+300]
            body = c.fetch(self._req('NV_DETAILS','/product-orders/query',ids=chunk))
            rows = c.rows(body,('data',)) if body is not None else None
            if rows is None:
                missing.extend(chunk)
                terminal = False
                continue  # other independent requested chunks can still be collected
            returned = []
            for j,row in enumerate(rows):
                k = c.nv_detail(row,('data',j))
                if k is not None:
                    returned.append(k)
            missing.extend(k for k in chunk if k not in returned)
            unexpected.extend(k for k in returned if k not in chunk)
            if len(set(returned)) != len(returned):
                c.issues.append('DUPLICATE_DETAIL_ID')
        return c.finish(terminal,missing,unexpected)
