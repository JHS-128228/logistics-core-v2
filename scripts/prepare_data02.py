"""DATA-02 read-only sample collector. Candidate: live execution requires QA-04 first.
No imports from the operating programs, no database access, no raw data on stdout.
"""
from __future__ import annotations
import argparse
import base64
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import secrets
import ssl
import stat
import time
from urllib import request, error, parse
import uuid
import zipfile

KST = timezone(timedelta(hours=9))
CP = '/v2/providers/openapi/apis/api/'
PS = '/v2/providers/seller_api/apis/api/v1/marketplace/'
NP = '/external/v1/pay-order/seller/'
HOSTS = {'coupang': 'https://api-gateway.coupang.com', 'naver': 'https://api.commerce.naver.com'}
# Fixed route templates, method and positional ID grammar. No arbitrary URL input.
ROUTES = {
 'c_daily': ('coupang','GET',CP+'v5/vendors/{v}/ordersheets',None),
 'c_minute': ('coupang','GET',CP+'v5/vendors/{v}/ordersheets',None),
 'c_shipment': ('coupang','GET',CP+'v5/vendors/{v}/ordersheets/{id}','shipmentBoxId'),
 'c_order': ('coupang','GET',CP+'v5/vendors/{v}/{id}/ordersheets','orderId'),
 'c_history': ('coupang','GET',CP+'v5/vendors/{v}/ordersheets/{id}/history','shipmentBoxId'),
 'c_returns': ('coupang','GET',CP+'v6/vendors/{v}/returnRequests',None),
 'c_return': ('coupang','GET',CP+'v6/vendors/{v}/returnRequests/{id}','receiptId'),
 'c_withdraw': ('coupang','GET',CP+'v4/vendors/{v}/returnWithdrawRequests',None),
 'c_exchange': ('coupang','GET',CP+'v4/vendors/{v}/exchangeRequests',None),
 'c_products': ('coupang','GET',PS+'seller-products',None),
 'c_product': ('coupang','GET',PS+'seller-products/{id}','sellerProductId'),
 'c_partial': ('coupang','GET',PS+'seller-products/{id}/partial','sellerProductId'),
 'c_withdraw_ids': ('coupang','POST',CP+'v4/vendors/{v}/returnWithdrawList',None),
 'c_summary': ('coupang','GET',PS+'seller-products/external-vendor-sku-codes/{id}','externalVendorSkuCode'),
 'n_conditional': ('naver','GET',NP+'product-orders',None),
 'n_changed': ('naver','GET',NP+'product-orders/last-changed-statuses',None),
 'n_order_ids': ('naver','GET',NP+'orders/{id}/product-order-ids','orderId'),
 'n_details': ('naver','POST',NP+'product-orders/query',None),
 'n_products': ('naver','POST','/external/v1/products/search',None),
 'n_origin': ('naver','GET','/external/v2/products/origin-products/{id}','originProductNo'),
 'n_channel': ('naver','GET','/external/v2/products/channel-products/{id}','channelProductNo'),
 'n_group': ('naver','GET','/external/v2/standard-group-products/{id}','groupProductNo'),
 'n_bundle': ('naver','GET','/external/v1/product-delivery-info/bundle-groups/{id}','deliveryBundleGroupId'),
 'n_guides': ('naver','GET','/external/v2/standard-purchase-option-guides',None),
 'n_standard': ('naver','GET','/external/v1/options/standard-options',None),
 'n_carriers': ('naver','GET','/external/v2/product-delivery-info/return-delivery-companies',None),
}
STATUSES = ('ACCEPT','INSTRUCT','DEPARTURE','DELIVERING','FINAL_DELIVERY','NONE_TRACKING')
MAX_BYTES = 8 * 1024 * 1024
MAX_CALLS = 600  # general synthetic sweep, per channel, including auth
PILOT_CALLS = 10  # mandatory initial live per channel, including auth
MAX_TOTAL = 128 * 1024 * 1024  # per channel
MAX_SAMPLE = 15
MAX_PRODUCT_SAMPLE = 100
MAX_PRODUCT_PAGES = 20
MAX_ORDER_PAGES = 3
# These are not callable. A GET with a documented creation side effect is excluded.
NOT_ROUTED = {
 'c_inventory':'OUT_OF_SCOPE_PRICE_STOCK',
 'c_product_time_frame':'OUT_OF_SCOPE_DUPLICATE_PRODUCT_LIST',
 'c_outbound':'PENDING_ADDRESS_SCOPE',
 'c_return_centers':'PENDING_ADDRESS_SCOPE',
 'c_return_center':'PENDING_ADDRESS_SCOPE',
 'n_bundle_list':'SIDE_EFFECT_EXCLUDED',
 'n_hope_list':'PENDING_SERVICE_SCOPE',
 'n_hope_detail':'PENDING_SERVICE_SCOPE',
 'n_seller_logistics':'OUT_OF_SCOPE_SPECIAL_SERVICE',
}

LIVE_ENABLED = False  # Single pilot approval consumed; follow-up is a separately locked mode.
EXPORT_ENABLED = False  # Separate approval. Legacy full-response transformation is not authorized.
MAX_CONSECUTIVE_FAILURES = 3
RUN_RE = re.compile(r'[0-9a-f]{32}\Z')
ID_RE = re.compile(r'[0-9]{1,20}\Z')
SKU_RE = re.compile(r'[A-Za-z0-9_-]{1,80}\Z')

class Stop(Exception):
    """Only fixed diagnostic codes; never raw error text."""


def strict_json(raw):
    def pairs(items):
        d = {}
        for k,v in items:
            if k in d: raise Stop('DUPLICATE_JSON_KEY')
            d[k] = v
        return d
    def bad(_): raise Stop('NONFINITE_JSON')
    def finite(s):
        x = float(s)
        if not math.isfinite(x): raise Stop('NONFINITE_JSON')
        return x
    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad, parse_float=finite)
    except (ValueError, UnicodeError, RecursionError):
        raise Stop('INVALID_JSON') from None


def json_bytes(x):
    return json.dumps(x, ensure_ascii=False, indent=2, allow_nan=False).encode('utf-8')


def checked(path: Path, kind='dir'):
    """Reject symlinks/reparse points and hardlinked files; not a hostile-race proof."""
    if not path.is_absolute() or '..' in path.parts: raise Stop('UNSAFE_PATH')
    for p in [*reversed(path.parents), path]:
        s = p.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0) & 0x400:
            raise Stop('UNSAFE_PATH')
        if p != path and not stat.S_ISDIR(s.st_mode): raise Stop('UNSAFE_PATH')
    if kind=='dir' and not stat.S_ISDIR(s.st_mode): raise Stop('UNSAFE_PATH')
    if kind=='file' and (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1): raise Stop('UNSAFE_PATH')
    return path


def mkdir_chain(root, *parts):
    checked(root)
    for part in parts:
        if not re.fullmatch(r'[A-Za-z0-9_-]+',part): raise Stop('UNSAFE_PATH')
        root = root/part
        root.mkdir(exist_ok=True, mode=0o700)
        checked(root)
    return root


@contextmanager
def windows_parent_guard(parent):
    """Prevent ordinary rename/delete of the opened Windows directory chain.

    Native handle behavior and trusted ACLs still require Windows verification.
    """
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL('kernel32',use_last_error=True)
    k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE]
    k.CreateFileW.restype=w.HANDLE
    k.CloseHandle.argtypes=[w.HANDLE]
    k.GetFileInformationByHandleEx.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.GetFileInformationByHandleEx.restype=w.BOOL
    handles=[]
    try:
        for part in (*reversed(parent.parents),parent):
            # Metadata-only access (FILE_READ_ATTRIBUTES) need not participate
            # in sharing checks. FILE_LIST_DIRECTORY makes no-share-delete
            # effective for ordinary directory rename/delete requests.
            h=k.CreateFileW(str(part),0x80 | 0x01,3,None,3,0x02200000,None)
            if h in (None,c.c_void_p(-1).value): raise Stop('WINDOWS_PATH_HANDLE_UNVERIFIED')
            handles.append(h)
            info=(w.DWORD*2)()
            if not k.GetFileInformationByHandleEx(h,9,c.byref(info),c.sizeof(info)) or not info[0]&0x10 or info[0]&0x400:
                raise Stop('UNSAFE_PATH')
        checked(parent)
        yield
    finally:
        for h in reversed(handles): k.CloseHandle(h)


def write_new(path, data):
    checked(path.parent)
    # POSIX: resolve each component with no-follow, then create relative to the
    # pinned directory. Windows remains subject to a trusted-parent/ACL gate.
    if os.name == 'posix':
        flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
        fd=os.open(path.anchor,flags)
        try:
            for part in path.parent.parts[1:]:
                nxt=os.open(part,flags,dir_fd=fd); os.close(fd); fd=nxt
            out=os.open(path.name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            with os.fdopen(out,'wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.fsync(fd)
        finally: os.close(fd)
    elif os.name=='nt':
        with windows_parent_guard(path.parent):
            with path.open('xb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
    else: raise Stop('PLATFORM_UNSUPPORTED')


@contextmanager
def read_handle(path):
    # Snapshot the expected object before the path check. Open without following
    # links and verify the actual handle before reading any bytes.
    if os.name=='posix':
        expected=path.lstat()
        checked(path,'file')
        flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
        parent=os.open(path.anchor,flags)
        try:
            for part in path.parent.parts[1:]:
                nxt=os.open(part,flags,dir_fd=parent); os.close(parent); parent=nxt
            fd=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
            with os.fdopen(fd,'rb') as f:
                verify_read_identity(f,expected)
                yield f
        finally: os.close(parent)
    elif os.name=='nt':
        import ctypes as c
        from ctypes import wintypes as w
        import msvcrt
        k=c.WinDLL('kernel32',use_last_error=True)
        k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE]
        k.CreateFileW.restype=w.HANDLE
        k.CloseHandle.argtypes=[w.HANDLE]
        k.GetFileInformationByHandleEx.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
        k.GetFileInformationByHandleEx.restype=w.BOOL
        class FileInfo(c.Structure):
            _fields_=[('attributes',w.DWORD),('creation',w.FILETIME),('access',w.FILETIME),('write',w.FILETIME),('volume',w.DWORD),('size_high',w.DWORD),('size_low',w.DWORD),('links',w.DWORD),('index_high',w.DWORD),('index_low',w.DWORD)]
        k.GetFileInformationByHandle.argtypes=[w.HANDLE,c.POINTER(FileInfo)]
        k.GetFileInformationByHandle.restype=w.BOOL
        with windows_parent_guard(path.parent):
            # No share-write or share-delete, OPEN_EXISTING, OPEN_REPARSE_POINT.
            h=k.CreateFileW(str(path),0x80000000,1,None,3,0x00200000,None)
            if h in (None,c.c_void_p(-1).value): raise Stop('WINDOWS_READ_HANDLE_UNVERIFIED')
            try:
                info=FileInfo()
                if not k.GetFileInformationByHandle(h,c.byref(info)) or info.attributes&(0x10|0x400) or info.links!=1 or not (info.index_high or info.index_low): raise Stop('UNSAFE_PATH')
                checked(path,'file')  # parent and target held without share-delete
                fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY); h=None
                with os.fdopen(fd,'rb') as f:
                    yield f
            finally:
                if h is not None: k.CloseHandle(h)
    else: raise Stop('PLATFORM_UNSUPPORTED')


def verify_read_identity(f,expected):
    actual=os.fstat(f.fileno())
    if not stat.S_ISREG(actual.st_mode) or actual.st_nlink!=1 or not os.path.samestat(expected,actual) or not actual.st_ino: raise Stop('UNSAFE_PATH')


def read_safe(path, limit=MAX_BYTES):
    try:
        with read_handle(path) as f: raw=f.read(limit+1)
    except OSError: raise Stop('UNSAFE_OR_UNREADABLE_FILE') from None
    if len(raw)>limit: raise Stop('FILE_SIZE_LIMIT')
    return raw


def credentials(company, channel):
    names = ('COUPANG_ACCESS_KEY','COUPANG_SECRET_KEY','COUPANG_VENDOR_ID') if channel=='coupang' else ('NAVER_CLIENT_ID','NAVER_CLIENT_SECRET')
    out={}
    for line in read_safe(company/'env'/f'{channel}.env', 65536).decode('utf-8-sig').splitlines():
        line=line.strip()
        if not line or line.startswith('#'): continue
        if line.startswith('export '): line=line[7:]
        key, sep, val=line.partition('='); key=key.strip(); val=val.strip()
        if key not in names: continue
        if not sep or key in out: raise Stop('INVALID_ENV')
        if len(val)>=2 and val[0] in '\"\'' and val[-1]==val[0]: val=val[1:-1]
        if not val or not val.isascii() or any(c.isspace() or ord(c)<33 for c in val): raise Stop('INVALID_ENV')
        out[key]=val
    if set(out)!=set(names): raise Stop('CREDENTIALS_MISSING')
    if channel=='coupang' and not re.fullmatch(r'[A-Za-z0-9]{1,32}',out[names[2]]): raise Stop('INVALID_VENDOR')
    return out


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None


def transport(method, url, headers, body):
    # No proxy discovery, redirects, netrc or cookie handler. No raw exception text.
    opener=request.build_opener(request.ProxyHandler({}), NoRedirect(), request.HTTPSHandler(context=ssl.create_default_context()))
    try:
        with opener.open(request.Request(url,data=body,headers=headers,method=method),timeout=60) as resp:
            return resp.status, resp.read(MAX_BYTES+1)
    except error.HTTPError as e:
        try: return e.code, b''
        finally: e.close()
    except (OSError, ValueError): raise Stop('NETWORK_ERROR') from None


# Query limits used by this collector, not an exhaustive API client.
_REQUIRED={
    'c_daily':('createdAtFrom','createdAtTo','status','maxPerPage'),
    'c_minute':('createdAtFrom','createdAtTo','status','searchType'),
    'c_returns':('createdAtFrom','createdAtTo','cancelType','maxPerPage'),
    'c_withdraw':('dateFrom','dateTo','pageIndex','sizePerPage'),
    'c_exchange':('createdAtFrom','createdAtTo','maxPerPage'),
    'c_products':('vendorId','maxPerPage'),
    'n_conditional':('from','to','rangeType','page','pageSize'),
    'n_changed':('lastChangedFrom','lastChangedTo','limitCount'),
}
def validate_read_params(route,params,complete):
    if complete and not set(_REQUIRED.get(route,()))<=params.keys(): raise Stop('INVALID_READ_QUERY')
    for key,v in params.items():
        if key in ('maxPerPage','sizePerPage','pageSize','limitCount','pageIndex','page'):
            cap={'c_daily':50,'c_returns':50,'c_exchange':30}.get(route,100)
            if key in ('page','pageIndex'): cap=MAX_ORDER_PAGES if key=='page' else 100000
            if type(v) is not int or not 1<=v<=cap: raise Stop('INVALID_READ_QUERY')
        elif key=='status':
            if v not in (('RU','UC','CC','PR') if route=='c_returns' else STATUSES): raise Stop('INVALID_READ_QUERY')
        elif key=='cancelType':
            if v not in ('CANCEL','RETURN'): raise Stop('INVALID_READ_QUERY')
        elif key=='searchType':
            if route!='c_minute' or v!='timeFrame': raise Stop('INVALID_READ_QUERY')
        elif key=='rangeType':
            if v!='PAYED_DATETIME': raise Stop('INVALID_READ_QUERY')
        elif key in ('nextToken','moreSequence'):
            if type(v) not in (str,int) or not 1<=len(str(v))<=1024 or any(ord(c)<32 or ord(c)==127 for c in str(v)): raise Stop('INVALID_READ_QUERY')
        elif key=='orderId':
            if type(v) not in (int,str) or not ID_RE.fullmatch(str(v)): raise Stop('INVALID_READ_QUERY')
        elif key in ('createdAtFrom','createdAtTo','dateFrom','dateTo','from','to','lastChangedFrom','lastChangedTo'):
            if type(v) is not str: raise Stop('INVALID_READ_QUERY')
            try:
                if route=='c_daily':
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}\+09:00',v): raise ValueError()
                    datetime.fromisoformat(v[:10])
                elif route in ('c_returns','c_withdraw'):
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v): raise ValueError()
                    datetime.fromisoformat(v)
                else:
                    if 'T' not in v: raise ValueError()
                    d=datetime.fromisoformat(v.replace('Z','+00:00'))
                    if route!='c_exchange' and d.utcoffset() is None: raise ValueError()
                    if route=='c_exchange' and d.utcoffset() is not None: raise ValueError()
            except (ValueError,TypeError): raise Stop('INVALID_READ_QUERY') from None
    for start,end in (('createdAtFrom','createdAtTo'),('dateFrom','dateTo'),('from','to'),('lastChangedFrom','lastChangedTo')):
        if start in params and end in params:
            a,b=(params[k][:10] if route=='c_daily' else params[k] for k in (start,end))
            a,b=(datetime.fromisoformat(v.replace('Z','+00:00')) for v in (a,b))
            maxdays=1 if route.startswith('n_') or route=='c_minute' else 7
            try: valid=timedelta(0)<=b-a<=timedelta(days=maxdays)
            except TypeError: valid=False
            if not valid or (route=='c_minute' and a.date()!=b.date()): raise Stop('INVALID_READ_QUERY')


def route_request(route, vendor='', target=None, params=None, body=None, *, complete=False):
    if route not in ROUTES: raise Stop('UNKNOWN_ROUTE')
    ch, method, template, key=ROUTES[route]
    if '{v}' in template and not re.fullmatch(r'[A-Za-z0-9]{1,32}',vendor): raise Stop('INVALID_VENDOR')
    if key:
        pat=SKU_RE if key=='externalVendorSkuCode' else ID_RE
        if type(target) not in (str,int) or not pat.fullmatch(str(target)): raise Stop('INVALID_TARGET')
    elif target is not None: raise Stop('INVALID_TARGET')
    if route in ('n_group','n_bundle') and int(target)<=0: raise Stop('INVALID_TARGET')
    if method=='GET' and body is not None: raise Stop('GET_BODY_FORBIDDEN')
    if route=='n_details':
        if type(body) is not dict or set(body)!={'productOrderIds'} or type(body['productOrderIds']) is not list or not 1<=len(body['productOrderIds'])<=300 or any(type(x) is not str or not ID_RE.fullmatch(x) for x in body['productOrderIds']): raise Stop('INVALID_READ_BODY')
    if route=='c_withdraw_ids':
        if type(body) is not dict or set(body)!={'cancelIds'} or type(body['cancelIds']) is not list or not 1<=len(body['cancelIds'])<=50 or any(type(x) is not int or not 0<x<10**20 for x in body['cancelIds']) or len(set(body['cancelIds']))!=len(body['cancelIds']): raise Stop('INVALID_READ_BODY')
    if route=='n_products':
        if type(body) is not dict or set(body)!={'page','size'} or type(body['page']) is not int or type(body['size']) is not int or not 1<=body['page']<=MAX_PRODUCT_PAGES or not 1<=body['size']<=100: raise Stop('INVALID_READ_BODY')
    if method=='POST' and params: raise Stop('INVALID_READ_QUERY')
    allowed={
        'c_daily':{'createdAtFrom','createdAtTo','status','maxPerPage','nextToken'},
        'c_minute':{'createdAtFrom','createdAtTo','status','searchType'},
        'c_returns':{'createdAtFrom','createdAtTo','status','cancelType','maxPerPage','nextToken','searchType','orderId'},
        'c_withdraw':{'dateFrom','dateTo','pageIndex','sizePerPage'},
        'c_exchange':{'createdAtFrom','createdAtTo','maxPerPage','nextToken'},
        'c_products':{'vendorId','maxPerPage','nextToken'},
        'n_conditional':{'from','to','rangeType','page','pageSize'},
        'n_changed':{'lastChangedFrom','lastChangedTo','limitCount','moreSequence'},
        'n_guides':{'categoryId'}, 'n_standard':{'categoryId'},
    }.get(route,set())
    if params is not None and type(params) is not dict: raise Stop('INVALID_READ_QUERY')
    if not set(params or {})<=allowed: raise Stop('INVALID_READ_QUERY')
    validate_read_params(route,params or {},complete)
    if route in ('n_guides','n_standard') and (set(params or {})!={'categoryId'} or type(params['categoryId']) is not str or not ID_RE.fullmatch(params['categoryId'])): raise Stop('INVALID_READ_QUERY')
    if route=='c_products' and (params or {}).get('vendorId')!=vendor: raise Stop('VENDOR_MISMATCH')
    path=template.format(v=vendor,id=parse.quote(str(target),safe='') if key else '')
    query=parse.urlencode(params or {})
    return ch,method,path,query,json_bytes(body) if body is not None else None


class Client:
    def __init__(self, channel, creds, send=transport, pace=True, *, call_limit=MAX_CALLS):
        if type(call_limit) is not int or not 1<=call_limit<=MAX_CALLS: raise Stop('INVALID_CALL_LIMIT')
        self.call_limit=call_limit
        self.channel=channel; self.creds=creds; self.send=send; self.pace=pace
        self.calls=0; self.total=0; self.token=None
        self.vendor=creds.get('COUPANG_VENDOR_ID','')
    def _send(self, method, path, query, headers, body):
        if self.calls>=self.call_limit or self.total>=MAX_TOTAL: raise Stop('BUDGET_EXHAUSTED')
        self.calls+=1
        if self.pace: time.sleep(0.3)
        status,raw=self.send(method,HOSTS[self.channel]+path+('?' + query if query else ''),headers,body)
        if status!=200: raise Stop(f'HTTP_{status}' if type(status) is int and 100<=status<=599 else 'HTTP_ERROR')
        self.total+=len(raw)
        if len(raw)>MAX_BYTES or self.total>MAX_TOTAL: raise Stop('RESPONSE_SIZE_LIMIT')
        return raw
    def authenticate(self):
        if self.channel!='naver': return
        try:
            import bcrypt
        except ImportError: raise Stop('BCRYPT_REQUIRED') from None
        cid=self.creds['NAVER_CLIENT_ID']; ts=str(time.time_ns()//1_000_000)
        password=(cid+'_'+ts).encode()
        if len(password)>72: raise Stop('SIGNATURE_INPUT_INVALID')
        try: sig=base64.b64encode(bcrypt.hashpw(password,self.creds['NAVER_CLIENT_SECRET'].encode())).decode()
        except ValueError: raise Stop('SIGNATURE_INPUT_INVALID') from None
        form=parse.urlencode({'client_id':cid,'timestamp':ts,'client_secret_sign':sig,'grant_type':'client_credentials','type':'SELF'}).encode()
        raw=self._send('POST','/external/v1/oauth2/token','',{'Content-Type':'application/x-www-form-urlencoded'},form)
        obj=strict_json(raw)
        if type(obj) is not dict or type(obj.get('access_token')) is not str or not obj['access_token'] or not obj['access_token'].isascii() or any(ord(x)<33 or ord(x)>126 for x in obj['access_token']) or str(obj.get('token_type','')).lower()!='bearer' or type(obj.get('expires_in')) is not int or obj['expires_in']<=0: raise Stop('INVALID_TOKEN')
        self.token=obj['access_token']  # never persisted
    def call(self, route, target=None, params=None, body=None):
        ch,method,path,query,rawbody=route_request(route,self.vendor,target,params,body)
        if ch!=self.channel: raise Stop('CHANNEL_MISMATCH')
        headers={'Accept':'application/json','Content-Type':'application/json;charset=UTF-8'}
        if ch=='coupang':
            stamp=datetime.now(timezone.utc).strftime('%y%m%dT%H%M%SZ')
            sig=hmac.new(self.creds['COUPANG_SECRET_KEY'].encode(),(stamp+method+path+query).encode(),hashlib.sha256).hexdigest()
            headers['Authorization']=f"CEA algorithm=HmacSHA256, access-key={self.creds['COUPANG_ACCESS_KEY']}, signed-date={stamp}, signature={sig}"
            headers['X-Requested-By']=self.vendor
        else:
            if not self.token: raise Stop('TOKEN_REQUIRED')
            headers['Authorization']='Bearer '+self.token
        return self._send(method,path,query,headers,rawbody)


def values(obj,key):
    """Discovery only, not a business mapping. Bounded by response size."""
    if isinstance(obj,dict):
        for k,v in obj.items():
            if k==key and type(v) in (str,int) and v!='': yield v
            yield from values(v,key)
    elif isinstance(obj,list):
        for v in obj: yield from values(v,key)


def candidates(objects,key,limit=MAX_SAMPLE):
    out=[]
    for obj in objects:
        for value in values(obj,key):
            pat=SKU_RE if key=='externalVendorSkuCode' else ID_RE
            if pat.fullmatch(str(value)) and str(value) not in out:
                out.append(str(value))
                if len(out)>=limit: return out
    return out


# Route-level minimal response contracts, not full schemas. Unexpected JSON is
# retained privately, but never used for follow-up discovery or normal export.
C_LIST={'c_daily','c_minute','c_order','c_history','c_returns','c_return','c_withdraw','c_exchange','c_products','c_withdraw_ids','c_summary'}
C_OBJECT={'c_shipment','c_product','c_partial'}
def object_list(x):
    return type(x) is list and all(type(v) is dict for v in x)

def response_state(route,obj):
    bad='UNEXPECTED_ENVELOPE'
    if route=='n_carriers' and object_list(obj): return 'RECEIVED' if obj else 'EMPTY'
    if type(obj) is not dict: return bad
    if route.startswith('c_'):
        if type(obj.get('code')) not in (str,int) or obj.get('code') not in (200,'200','SUCCESS'): return 'BUSINESS_ERROR'
        data=obj.get('data')
        if route in C_LIST and not object_list(data): return bad
        if route in C_OBJECT and type(data) is not dict: return bad
        return 'EMPTY' if data in ([],{}) else 'RECEIVED'
    if 'errorCode' in obj or ('code' in obj and 'data' not in obj and 'contents' not in obj and 'originProduct' not in obj): return 'BUSINESS_ERROR'
    data=obj.get('data')
    if route=='n_order_ids':
        if type(data) is not list or any(type(x) is not str or not ID_RE.fullmatch(x) for x in data): return bad
    elif route=='n_details':
        if not object_list(data): return bad
    elif route in ('n_conditional','n_changed'):
        key='contents' if route=='n_conditional' else 'lastChangeStatuses'
        if type(data) is not dict or not object_list(data.get(key)): return bad
        data=data[key]
    elif route=='n_products':
        data=obj.get('contents')
        if not object_list(data): return bad
    elif route=='n_carriers':
        data=obj.get('returnDeliveryCompanies')
        if not object_list(data): return bad
    elif route=='n_guides':
        if type(obj.get('useOptionYn')) is not bool or not object_list(obj.get('optionGuides')): return bad
        return 'RECEIVED'
    elif route=='n_standard':
        return 'RECEIVED' if type(obj.get('optionSetRequired')) is bool else bad
    else:
        key={'n_group':'groupProduct','n_bundle':'deliveryBundleGroup','n_origin':'originProduct','n_channel':'originProduct'}.get(route)
        if key is None or type(obj.get(key)) is not dict: return bad
        return 'RECEIVED'
    return 'RECEIVED' if data else 'EMPTY'


PREFLIGHT_ERRORS=frozenset(('INVALID_VENDOR','INVALID_TARGET','GET_BODY_FORBIDDEN','INVALID_READ_BODY','INVALID_READ_QUERY','VENDOR_MISMATCH'))


class Collection:
    def __init__(self, client, folder):
        self.client=client; self.folder=folder; self.events=[]; self.seen=set(); self.limited=False
        self.halted=None; self.failures=0; self.auth_calls=0; self.in_sweep=False
    def get(self, route, target=None, params=None, body=None):
        if self.halted: return None
        if self.client.calls>=self.client.call_limit or self.client.total>=MAX_TOTAL:
            self.limited=True; self.halted='BUDGET_EXHAUSTED'; return None
        key=json.dumps([route,target,params,body],sort_keys=True)
        if key in self.seen: return None
        self.seen.add(key)
        seq=len(self.events)+1
        event={'route':route,'result':'FAILED','sequence':seq,'params':params or {},'body':body,'target':target,'attempted':False,'vendor':self.client.vendor if self.client.channel=='coupang' else ''}
        variant=(params or {}).get('status') or (params or {}).get('cancelType')
        if route in ('c_daily','c_minute','c_returns') and variant in (*STATUSES,'RU','UC','CC','PR','CANCEL','RETURN'):
            event['variant']=variant
        self.events.append(event)
        if self.in_sweep:
            # A durable intent is written before the call. A crash without a result
            # is unknown, not permission to repeat a call.
            write_new(self.folder/f'{seq:03d}_intent.json',json_bytes(event))
        before=self.client.calls; local_write=False
        try:
            if self.in_sweep:
                try: route_request(route,self.client.vendor,target,params,body,complete=True)
                except Stop as e:
                    if str(e) in PREFLIGHT_ERRORS:
                        event['preflight_rejected']=True
                        self.limited=True
                    raise
            raw=self.client.call(route,target,params,body)
            obj=strict_json(raw)
            filename=f'{seq:03d}_{route}.json'
            local_write=True
            write_new(self.folder/filename,raw)
            local_write=False
            event['file']=filename; event['sha256']=hashlib.sha256(raw).hexdigest()
            if route=='n_details': event['target_ids']=body['productOrderIds']
            if route=='c_withdraw_ids': event['cancel_ids']=body['cancelIds']
            if route in ('n_guides','n_standard'): event['category_id']=params['categoryId']
            event['result']=response_state(route,obj)
            if event['result'] in ('EMPTY','RECEIVED'):
                self.failures=0; return obj
            self.failures+=1
            return None
        except Stop as e:
            code=str(e) if re.fullmatch(r'[A-Z0-9_]+',str(e)) else 'COLLECT_ERROR'
            event['error']=code
            if local_write:
                self.halted='LOCAL_STORAGE_FAILURE'
                raise Stop('LOCAL_STORAGE_FAILURE') from None
            self.failures+=1
            if code in ('HTTP_429','HTTP_401','RESPONSE_SIZE_LIMIT','BUDGET_EXHAUSTED'):
                self.halted=code
            return None
        finally:
            event['attempted']=self.client.calls==before+1
            if self.failures>=MAX_CONSECUTIVE_FAILURES and not self.halted: self.halted='CONSECUTIVE_FAILURES'
            if self.in_sweep: write_new(self.folder/f'{seq:03d}_result.json',json_bytes(event))
    def collect(self, now):
        self.in_sweep=True; stop=None
        try:
            self._collect(now)
        except BaseException as e:
            stop=str(e) if isinstance(e,Stop) and re.fullmatch(r'[A-Z0-9_]+',str(e)) else 'INTERRUPTED_OR_LOCAL_FAILURE'
            raise
        finally:
            self.in_sweep=False
            if self.client.calls>=self.client.call_limit:
                self.limited=True
                if not self.halted: self.halted='BUDGET_EXHAUSTED'
            reason=stop or self.halted
            write_new(self.folder/'index.json',json_bytes({'format_version':2,'channel':self.client.channel,'calls':self.client.calls,'auth_calls':self.auth_calls,'call_limit':self.client.call_limit,'bounded_limit_observed':self.limited,'state':'STOPPED' if reason else 'SWEEP_FINISHED','stop_reason':reason,'events':self.events}))
    def _collect(self, now):
        a=(now-timedelta(days=6)).date().isoformat(); b=now.date().isoformat()
        def get(route, **kw): return self.get(route,**kw)
        def select(objects,key,limit=MAX_SAMPLE):
            vals=candidates(objects,key,limit+1)
            if len(vals)>limit: self.limited=True
            return vals[:limit]
        def cursor_pages(route, params, cap):
            results=[]; used=set()
            for _ in range(cap):
                obj=get(route,params=params); results.append(obj)
                cursor=obj.get('nextToken') if isinstance(obj,dict) else None
                if type(cursor) not in (str,int) or not str(cursor): break
                if str(cursor) in used: self.limited=True; break
                used.add(str(cursor)); params={**params,'nextToken':cursor}
            else:
                if cursor: self.limited=True
            return results
        if self.client.channel=='coupang':
            orders=[]; returns=[]; products=[]; details=[]
            minute_end=now.replace(second=0,microsecond=0)
            minute_start=max(minute_end-timedelta(hours=1),minute_end.replace(hour=0,minute=0))
            for status in STATUSES:
                orders.extend(cursor_pages('c_daily',{'createdAtFrom':a+'+09:00','createdAtTo':b+'+09:00','status':status,'maxPerPage':50},MAX_ORDER_PAGES))
                if minute_start<minute_end:
                    orders.append(get('c_minute',params={'createdAtFrom':minute_start.isoformat(timespec='minutes'),'createdAtTo':minute_end.isoformat(timespec='minutes'),'status':status,'searchType':'timeFrame'}))
            for sid in select(orders,'shipmentBoxId'):
                get('c_shipment',target=sid); get('c_history',target=sid)
            for oid in select(orders,'orderId'): get('c_order',target=oid)
            for state in ('CANCEL','RU','UC','CC','PR'):
                params={'createdAtFrom':a,'createdAtTo':b,'maxPerPage':50}
                if state=='CANCEL': params['cancelType']='CANCEL'
                else: params.update(cancelType='RETURN',status=state)
                returns.extend(cursor_pages('c_returns',params,MAX_ORDER_PAGES))
            for rid in select(returns,'receiptId'): get('c_return',target=rid)
            withdrawals=[]; page=1; used_pages=set()
            for _ in range(MAX_ORDER_PAGES):
                obj=get('c_withdraw',params={'dateFrom':a,'dateTo':b,'pageIndex':page,'sizePerPage':100}); withdrawals.append(obj)
                nxt=obj.get('nextPageIndex') if obj else None
                if type(nxt) not in (int,str) or not str(nxt).isdigit() or int(nxt)<=0: break
                page=int(nxt)
                if page in used_pages: self.limited=True; break
                used_pages.add(page)
            else: self.limited=True
            ids=list(dict.fromkeys(int(x) for x in select(returns,'receiptId',50)+select(withdrawals,'cancelId',50) if int(x)>0))
            for i in range(0,len(ids),50): get('c_withdraw_ids',body={'cancelIds':ids[i:i+50]})
            cursor_pages('c_exchange',{'createdAtFrom':a+'T00:00:00','createdAtTo':now.strftime('%Y-%m-%dT%H:%M:%S'),'maxPerPage':30},MAX_ORDER_PAGES)
            products=cursor_pages('c_products',{'vendorId':self.client.vendor,'maxPerPage':100},MAX_PRODUCT_PAGES)
            for sid in select(products+orders,'sellerProductId',MAX_PRODUCT_SAMPLE):
                details.append(get('c_product',target=sid)); details.append(get('c_partial',target=sid))
            for sku in select(details+orders,'externalVendorSkuCode',MAX_PRODUCT_SAMPLE): get('c_summary',target=sku)
        else:
            before=self.client.calls
            try: self.client.authenticate()
            finally: self.auth_calls=self.client.calls-before
            orders=[]
            for i in range(7):
                end=now-timedelta(days=i); start=end-timedelta(hours=24)
                sa=start.isoformat(timespec='milliseconds'); sb=end.isoformat(timespec='milliseconds')
                for page in range(1,MAX_ORDER_PAGES+1):
                    obj=get('n_conditional',params={'from':sa,'to':sb,'rangeType':'PAYED_DATETIME','page':page,'pageSize':100}); orders.append(obj)
                    data=obj.get('data') if obj else None
                    if type(data) is not dict or not isinstance(data.get('contents'),list) or not data['contents'] or data.get('last') is True: break
                    if type(data.get('totalPages')) is int and page>=data['totalPages']: break
                    if len(data['contents'])<100: break
                else: self.limited=True
                params={'lastChangedFrom':sa,'lastChangedTo':sb,'limitCount':100}; cursors=set()
                for _ in range(MAX_ORDER_PAGES):
                    obj=get('n_changed',params=params); orders.append(obj)
                    data=obj.get('data') if obj else None
                    more=data.get('more') if isinstance(data,dict) else None
                    if more is None: break
                    if type(more) is not dict: self.limited=True; break
                    start, seq=more.get('moreFrom'),more.get('moreSequence')
                    if type(start) is not str or type(seq) is not str or not seq or len(seq)>80 or datetime_value(start) is None: self.limited=True; break
                    try:
                        if not datetime.fromisoformat(sa)<=datetime.fromisoformat(start.replace('Z','+00:00'))<=datetime.fromisoformat(sb): self.limited=True; break
                    except (ValueError,TypeError): self.limited=True; break
                    if (start,seq) in cursors: self.limited=True; break
                    cursors.add((start,seq)); params={**params,'lastChangedFrom':start,'moreSequence':seq}
                else: self.limited=True
            order_ids_results=[get('n_order_ids',target=oid) for oid in select(orders,'orderId')]
            ids=select(orders+order_ids_results,'productOrderId',20)
            for obj in order_ids_results:
                if isinstance(obj,dict) and isinstance(obj.get('data'),list):
                    for v in obj['data']:
                        if type(v) is str and ID_RE.fullmatch(v) and v not in ids and len(ids)<20: ids.append(v)
            if ids: get('n_details',body={'productOrderIds':ids})
            products=[]
            for page in range(1,MAX_PRODUCT_PAGES+1):
                obj=get('n_products',body={'page':page,'size':100}); products.append(obj)
                if not obj or obj.get('last') is True or not obj.get('contents'): break
            else: self.limited=True
            # Independent read-only reference route, no state creation.
            get('n_carriers')
            details=[]
            for pid in select(products,'originProductNo',MAX_PRODUCT_SAMPLE): details.append(get('n_origin',target=pid))
            for pid in select(products,'channelProductNo',MAX_PRODUCT_SAMPLE): details.append(get('n_channel',target=pid))
            for pid in select(products+details,'groupProductNo',MAX_PRODUCT_SAMPLE):
                if int(pid)>0: details.append(get('n_group',target=pid))
            for bid in select(details,'deliveryBundleGroupId',MAX_PRODUCT_SAMPLE):
                if int(bid)>0: get('n_bundle',target=bid)
            cats=list(dict.fromkeys(select(products+details,'categoryId',MAX_SAMPLE)+select(details,'leafCategoryId',MAX_SAMPLE)))
            for cat in cats:
                if int(cat)>0:
                    get('n_guides',params={'categoryId':cat}); get('n_standard',params={'categoryId':cat})

# Initial candidate schema vocabulary (public schema + existing source + review candidates). Unknown keys are never reflected into ZIP.
# A known key is not permission to retain its value: default is generated placeholder.
# No automatic approval by spelling/prefix, no user-provided allowlist loaded at runtime.
FIELDS=set('''data code message nextToken pageIndex sizePerPage page pageSize size totalElements totalPages totalCount first last sort sorted fields direction name text contents content more moreFrom moreSequence count
shipmentBoxId shipmentBoxIds orderId orderIds orderItemId orderItems orderItemList orderPackageId orderPackageName sellerProductId sellerProductName productId productName vendorItemId vendorItemIds vendorItemName sellerProductItemId sellerItemId externalVendorSkuCode externalVendorSku vendorId vendorName vendorUserId
productOrderId productOrderIds productOrder productOrders productOrderInfo productOrderStatus productOrderStatusType order orderStatus orderStatusType productOrderDetail productOrderDetails lastChangeType lastChangedStatus lastChangedDate lastChangedStatuses originProductNo channelProductNo channelProductNos smartstoreChannelProductNo windowChannelProductNo groupProductNo optionId optionNo optionCode optionManageCode sellerProductCode sellerManagementCode sellerCustomCode1 sellerCustomCode2
status statusName statusType saleType receiptId receiptType receiptStatus cancelId cancelType returnDeliveryId returnDeliveryType releaseStopStatus exchangeId exchangeStatus orderDeliveryStatusCode deliveryStatus deliveryStatusCode referType faultType claimType claimStatus claimId claimReason claimReasonDetail cancelReason cancelReasonCategory1 cancelReasonCategory2 reason reasonCode reasonCodeText reasonEtcDetail createdByType modifiedByType refundDeliveryDuty
createdAt modifiedAt orderedAt paidAt paymentDate orderDate placeOrderDate placeOrderStatus payedDate payedAt lastChangedAt lastChangedFrom lastChangedTo saleStartedAt saleEndedAt saleStartDate saleEndDate regDate modifiedDate startDate endDate shippingDate shippingDueDate deliveryDate deliveredDate dispatchDate expectedDeliveryDate invoiceNumberUploadDate cancelRequestDate cancelCompletedDate claimRequestDate claimCompletedDate claimRequestTime claimCompletedTime
receiver orderer buyer buyerName ordererName receiverName name receiverNumber safeNumber receiverPhoneNumber receiverRealPhoneNumber phoneNumber tel tel1 tel2 mobilePhoneNumber email address addr1 addr2 address1 address2 zipCode zipcode postCode postcode baseAddress detailedAddress addressDetail roadAddress shippingAddress shippingMemo deliveryMemo deliveryMessage deliveryRequestMessage customerName customerPhoneNumber requesterName requesterPhoneNumber requesterRealPhoneNumber requesterAddress requesterAddressDetail requesterZipCode returnAddress returnAddressDetail returnZipCode returnPhoneNumber returnCenterCode returnCenterName companyContactNumber afterServiceTelephoneNumber afterServiceGuideContent contactNumber
paymentId paymentMethod paymentAmount totalPaymentAmount totalOrderAmount orderPrice unitPrice orderItemUnitPrice targetItemUnitPrice salePrice price originalPrice discountPrice discountedPrice instantDiscountPrice discountAmount totalDiscountAmount productPrice productDiscountAmount deliveryFee deliveryCharge deliveryChargeType deliveryChargeOnReturn returnCharge returnDeliveryFee returnDeliveryCharge exchangeDeliveryFee exchangeAmount exchangeCharge enclosePrice amount amountInStock stockQuantity quantity orderQuantity shippingCount cancelCount cancelCountSum confirmQuantity initialQuantity remainQuantity returnedQuantity returnQuantity exchangeQuantity maxPurchaseCount maxPurchaseQuantityPerId maxPurchaseQuantityPerOrder minPurchaseQuantity minimumQuantity purchaseQuantityInfo maximumBuyCount maximumBuyForPerson maximumBuyForPersonPeriod salesCount saleCount soldCount onSale isActive isSoldOut
invoiceNumber invoiceNo trackingNumber waybillNumber deliveryCompanyCode deliveryCompany deliveryMethod deliveryType deliveryAttributeType deliveryBundleGroupUsable deliveryBundleGroupId outboundLocationId outboundShippingPlaceCode deliveryChargeInfo deliveryInfo deliveryFeeType deliveryFeePayType deliveryFeeAmount deliveryFeeTypeCode deliveryFeeByArea deliveryFeeByQuantity deliveryFeeByPrice shippingInfo delivery shippingInfoDto collectInformationsDto returndeliveryItemDtos deliveryInvoiceGroupDtos deliveryInvoiceDtos exchangeItemDtoV1s exchangeItemId orderItemName targetItemId targetItemName targetPackageId targetPackageName deliveryInvoiceGroupId deliveryInvoiceId splitShipping preSplitShipped estimatedShippingDate bundleShipping bundledShipmentBoxId bundleShippingId shippingAddressInfo shippingAddressType shippingMethod
sellerProduct products items itemName itemId itemCode itemName itemAlias itemOptionName optionName optionValue optionValue1 optionValue2 optionValue3 optionName1 optionName2 optionName3 optionName4 optionValue4 optionInfo optionCombinations optionCombinationGroupNames optionCombinationSortType optionSimple optionSimpleSortType optionCustom optionDeliveryAttributes optionUsable usable optionStockQuantity stockQuantity optionPrice optionType options optionTypeName optionValueName sellerManagerCode sellerManagementCode sellerProductCode sellerProductCodeType sellerProductCodes externalVendorSkuCodes vendorItemOptions barcode barCode modelNo modelName modelId manufactureDefineNo manufacture manufacturer manufacturerName brand brandId brandName generalProductName productGroup displayProductName displayCategoryCode categoryId categoryName leafCategoryId wholeCategoryId wholeCategoryName originAreaInfo originAreaCode originAreaName originArea countryOfOrigin taxType taxFree adultOnly adultProduct ageLimit certificationType certificationCode certificationInfos certifications notices noticeCategoryName noticeCategoryDetailName noticeContent attributes attributeTypeName attributeValueName exposed exposedType searchable searchTags sellerTags tagName images image imageUrl imageType vendorPath cdnPath url representativeImage optionalImages detailContent detailContents contentType contentDetail contentsType contentDetailType contentDetails details productInfoProvidedNotice productInfoProvidedNoticeType productInfoProvidedNoticeDetail productInfoProvidedNoticeContents afterServiceInfo purchaseQuantityInfo minorPurchasable customProductYn optionCombinationYn catalogMatchingYn matchedCatalogId groupProduct groupProductName originProduct channelProducts smartstoreChannelProduct windowChannelProduct channelProductName channelProductDisplayStatusType channelServiceType channelNo bbsSeq best naverShoppingRegistration storeKeepExclusiveProduct representativeImage salePeriod saleStatus productStatusType productStatusTypes deliveryFeeInfo deliveryFeeByAreaInfo claimDeliveryInfo returnDeliveryInfo returnDeliveryFeeInfo productCondition productClassification productOption optionPrice additionalProductInfo additionalProducts additionalProductName additionalProductPrice additionalProductQuantity optionManageCode sellerOptionCode sellerOptionManagementCode sellerProductCode customCode manufacturerCode sellerBarcode modelNumber productAttribute productAttributes certificationInfo customerBenefit immediateDiscountPolicy discountPolicy discountMethod discountUnit discountValue sellerDiscountAmount mobileDiscountAmount naverPoint point reviewPoint regularCustomerPoint superDangolYn freeInterest gift productDetailInfo shippingPolicy deliveryPolicy returnPolicy extraFee areaCode islandDeliveryFee jejuDeliveryFee stock statusCode traceId timestamp errorCode errors invalidInputs field errorMessage requestId success failed successProductOrderIds failProductOrderIds failInfos productOrderList productOrderIdList lastChangedStatusList ordererId payMeans paymentNumber packageNumber orderQuantity claimQuantity totalProductAmount totalDeliveryFee claimDeliveryFee'''.split())
# Sensitive credentials must never appear in any exportable object, even placeholders.
FIELDS.update('lastChangeStatuses lastChangedStatusList claimStatusType claimTypeCode claimReasonType productOrderStatus orderProductNo optionCode sellerManagementCode sellerManagerTag sellerCustomCode productClass optionCombinationGroupName1 optionCombinationGroupName2 optionCombinationGroupName3 optionCombinationGroupNames optionCombinationId optionCombinationName optionCombinationPrice optionCombinationStockQuantity optionCombinationUsable optionCombinationManagementCode detailAttribute sellerCode additionalProductCode additionalProductUsable productOriginNo channelProductNo originProductNo sellerManagementCode groupProductNo smartstoreChannelProductNo optionCombinationSortType returnDeliveryCompany priorityDeliveryFee deliveryFeeByRegion deliveryFeeChargeType deliveryFeeAmount conditionalFree minOrderAmount deliveryFeePayType productOrderIdList payLocation productOrderStatusType productOption productOrderQuantity shippingDueDate expectedDeliveryDate productOrderIds optionManagementCode'.split())
# Public field names from the added route schemas; still subject to independent review.
FIELDS.update('cancelIds nextPageIndex groupProductNo deliveryBundleGroup deliveryBundleGroupId returnDeliveryCompanies returnDeliveryCompany returnDeliveryCompanyPriorityType useOptionYn optionGuides guideId standardPurchaseOptions modelOptionYn colorCodeYn optionUsableUnits unit tooltip placeHolder optionValues valueName useUnitPrice unitPriceValue unitPriceText optionSetRequired specificProducts lastChangedType'.split())
SECRET_FIELDS={'access_token','accessToken','refresh_token','refreshToken','clientSecret','client_secret','client_secret_sign','authorization','Authorization','apiKey','secretKey','accessKey','password','signature','token','cookie','Cookie'}
ID_FIELDS=set('''shipmentBoxId orderId orderItemId orderPackageId sellerProductId productId vendorItemId sellerProductItemId sellerItemId externalVendorSkuCode externalVendorSku vendorId productOrderId originProductNo channelProductNo smartstoreChannelProductNo windowChannelProductNo groupProductNo optionId optionNo optionCode optionManageCode sellerProductCode sellerManagementCode sellerCustomCode1 sellerCustomCode2 receiptId cancelId returnDeliveryId exchangeId claimId paymentId invoiceNumber invoiceNo trackingNumber waybillNumber exchangeItemId targetItemId targetPackageId bundledShipmentBoxId bundleShippingId ordererId paymentNumber packageNumber'''.split())
ID_FIELDS.update({'deliveryBundleGroupId','categoryId','leafCategoryId','guideId','originalProductId','groupProductId'})
FIELDS.update({'originalProductId','groupProductId','merchantChannelId','ordererTel','ordererNo','takingAddress','buildingManagementNo','longitude','latitude','shippingStartDate','shippingFeeType','addressType','city','country','state','isRoadNameAddress','lastChangedType'})
ARRAY_IDS={'cancelIds':'cancelId','shipmentBoxIds':'shipmentBoxId','orderIds':'orderId','vendorItemIds':'vendorItemId','productOrderIds':'productOrderId','channelProductNos':'channelProductNo','externalVendorSkuCodes':'externalVendorSkuCode','productOrderIdList':'productOrderId'}
# Alias only within a channel, and only relationships supported by the official spec.
ALIASES={'coupang':{'sellerItemId':'vendorItemId','externalVendorSku':'externalVendorSkuCode','cancelId':'receiptId'}, 'naver':{'smartstoreChannelProductNo':'channelProductNo','leafCategoryId':'categoryId'}}
# Naver window and smartstore channel numbers share the channel number domain, but
# don't infer that order productId is an origin or channel number before actual data.
ENUMS=set('''ACCEPT INSTRUCT DEPARTURE DELIVERING FINAL_DELIVERY NONE_TRACKING PAYED PAYMENT_WAITING PAYMENT_WAITING_CANCELED UNPAYED DELIVERED PURCHASE_DECIDED EXCHANGED CANCELED RETURNED CANCELED_BY_NOPAYMENT CANCEL RETURN EXCHANGE RELEASE_STOP_UNCHECKED RETURNS_UNCHECKED VENDOR_WAREHOUSE_CONFIRM REQUEST_COUPANG_CHECK RETURNS_COMPLETED RU UC CC PR RECEIPT PROGRESS SUCCESS REJECT CANCELLED ERROR WAIT SALE OUTOFSTOCK UNADMISSION REJECTION SUSPENSION CLOSE PROHIBITION DELETE APPROVED IN_REVIEW SAVED APPROVING PARTIAL_APPROVED DENIED SEQUENCIAL COLD_FRESH MAKE_ORDER AGENT_BUY VENDOR_DIRECT FREE NOT_FREE CHARGE_RECEIVED CONDITIONAL_FREE DELIVERY NORMAL NEW OLD ON OFF ASC DESC Y N COM CUS COU VENDOR CUSTOMER COUPANG HANJIN DIRECT DELIVERY_COMPLETED CANCEL_REQUEST CANCELING CANCEL_DONE RETURN_REQUEST RETURNING RETURN_DONE EXCHANGE_REQUEST EXCHANGING EXCHANGE_DONE PAYED_DATETIME NOT_YET OK'''.split()) | {'미처리','처리(이미출고)','처리(출고중지)','자동처리(이미출고)','비대상','심사중','임시저장','승인대기중','승인완료','부분승인완료','승인반려','상품삭제','전담택배','연동택배','수기관리'}
CHANGE_TYPES=set('PAY_WAITING PAYED EXCHANGE_OPTION DELIVERY_ADDRESS_CHANGED GIFT_RECEIVED CLAIM_REJECTED DISPATCHED CLAIM_REQUESTED COLLECT_DONE CLAIM_COMPLETED PURCHASE_DECIDED HOPE_DELIVERY_INFO_CHANGED CLAIM_REDELIVERING'.split())
ENUM_KEYS=set('''status statusName statusType saleType receiptType receiptStatus cancelType returnDeliveryType releaseStopStatus exchangeStatus orderDeliveryStatusCode deliveryStatus deliveryStatusCode orderStatus orderStatusType productOrderStatus productOrderStatusType productStatusType productStatusTypes claimType claimStatus deliveryMethod deliveryType deliveryAttributeType deliveryChargeType deliveryFeeType deliveryCompanyCode deliveryCompany referType faultType refundDeliveryDuty direction placeOrderStatus lastChangeType lastChangedStatus'''.split())
DATE_KEYS=set('''createdAt modifiedAt orderedAt paidAt paymentDate orderDate placeOrderDate payedDate payedAt lastChangedAt lastChangedDate saleStartedAt saleEndedAt saleStartDate saleEndDate regDate modifiedDate startDate endDate shippingDate shippingDueDate deliveryDate deliveredDate dispatchDate expectedDeliveryDate invoiceNumberUploadDate cancelRequestDate cancelCompletedDate claimRequestDate claimCompletedDate claimRequestTime claimCompletedTime moreFrom lastChangedFrom lastChangedTo estimatedShippingDate timestamp'''.split())


def walk_keys(obj, path=(), depth=0):
    if depth>80: raise Stop('JSON_DEPTH_LIMIT')
    if isinstance(obj,dict):
        for k,v in obj.items():
            # Unknown dynamic keys may contain PII. This path is private review only.
            if k not in FIELDS or k in SECRET_FIELDS: yield (path+(k,),type(v).__name__)
            yield from walk_keys(v,path+(k,),depth+1)
    elif isinstance(obj,list):
        for v in obj: yield from walk_keys(v,path+('[]',),depth+1)


def datetime_value(x):
    if type(x) is not str or not re.fullmatch(r'\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?(?:Z|[+-]\d{2}:\d{2})?)?',x): return None
    try: return datetime.fromisoformat(x.replace('Z','+00:00'))
    except ValueError: return None


class Synth:
    def __init__(self, objects):
        self.maps={}; self.used=set(); self.forbidden=set(); self.date_anchor={}
        self.unknown_enums=0
        def scan(x,ch,key=None):
            if isinstance(x,dict):
                for k,v in x.items(): scan(v,ch,k)
            elif isinstance(x,list):
                for v in x: scan(v,ch,ARRAY_IDS.get(key,key))
            else:
                if type(x) in (str,int,float): self.forbidden.add(str(x))
                if key in DATE_KEYS:
                    d=datetime_value(x)
                    if d is not None:
                        normalized=d.replace(tzinfo=KST) if d.tzinfo is None else d.astimezone(KST)
                        if ch not in self.date_anchor or normalized<self.date_anchor[ch]: self.date_anchor[ch]=normalized
        for ch,x in objects: scan(x,ch)
    def token(self, key, v, ch):
        domain=ALIASES.get(ch,{}).get(key,key)
        # canonical value across str/int only for confirmed ID fields; never coerce leading zeros.
        lookup=(ch,domain,str(v))
        if lookup not in self.maps:
            # Generate from an independent random namespace, not a hash of private values.
            while True:
                n=str(700000000000+secrets.randbelow(200000000000))
                if n not in self.used and n not in self.forbidden and ('TEST_'+n) not in self.forbidden: break
            self.used.add(n); self.maps[lookup]=n
        n=self.maps[lookup]
        if type(v) is int: return int(n)
        if type(v) is float: return float(n)
        if key in ID_FIELDS and str(v).isdigit(): return n
        return 'TEST_'+n
    def scalar(self,v,ch,key):
        if v is None or type(v) is bool or v=='': return v
        if key=='lastChangedType':
            if ch=='naver' and type(v) is str and v in CHANGE_TYPES: return v
            self.unknown_enums+=1
        if key in ENUM_KEYS:
            if isinstance(v,str) and v in ENUMS: return v
            self.unknown_enums+=1
        if key=='code' and v in (200,'200','SUCCESS','ERROR'): return v
        if key in DATE_KEYS and (d:=datetime_value(v)) is not None:
            norm=d.replace(tzinfo=KST) if d.tzinfo is None else d.astimezone(KST)
            new=datetime(2001,1,1,tzinfo=KST)+(norm-self.date_anchor[ch])
            if len(v)==10: result=new.date().isoformat()
            else:
                new=new.replace(tzinfo=None) if d.tzinfo is None else new.astimezone(d.tzinfo)
                result=new.isoformat(timespec='milliseconds' if '.' in v else 'seconds')
            if result in self.forbidden: raise Stop('DATE_COLLISION')
            return result
        if key in ID_FIELDS: return self.token(key,v,ch)
        if type(v) is str: return self.token(key,v,ch)
        if type(v) in (int,float):
            # Structural examples only: preserve numeric type, zero and sign. No claim of
            # accounting/quantity conservation or valid price/stock constraints.
            if v==0: return v
            lookup=(ch,'number:'+str(key),str(v))
            if lookup not in self.maps:
                n=1+secrets.randbelow(99)
                self.maps[lookup]=n if n!=abs(v) else n+1
            n=self.maps[lookup]*(1 if v>0 else -1)
            return int(n) if type(v) is int else float(n)+(0.25 if n>0 else -0.25)
        raise Stop('UNSUPPORTED_TYPE')
    def convert(self,x,ch,key=None):
        if isinstance(x,dict):
            if any(k not in FIELDS or k in SECRET_FIELDS for k in x): raise Stop('UNCLASSIFIED_FIELD')
            # The public Naver order schema defines these IDs specifically in
            # productOrder. Do not infer global productId semantics or SKU mapping.
            aliases={'productId':'channelProductNo','originalProductId':'originProductNo','groupProductId':'groupProductNo'} if ch=='naver' and key=='productOrder' else {}
            return {k:self.convert(v,ch,aliases.get(k,k)) for k,v in x.items()}
        if isinstance(x,list): return [self.convert(v,ch,ARRAY_IDS.get(key,key)) for v in x]
        return self.scalar(x,ch,key)


# Small allowlist for the first synthetic projections. Unverified paths stay local.
# These are candidate projections, not complete API response schemas.
_TEXT=(str,type(None)); _ID=(str,int); _NUM=(int,float); _BOOL=(bool,); _CODE=(str,int)
def _fields(names, types): return {k:types for k in names.split()}
_PERSON=_fields('name address safeNumber receiverNumber ordererNumber email addr1 addr2 zipCode receiverPhoneNumber',_TEXT)
_C_ITEM={**_fields('vendorItemId sellerProductId sellerItemId sellerProductItemId orderItemId productId',_ID),**_fields('externalVendorSkuCode externalVendorSku sellerProductName sellerProductItemName vendorItemName itemName',_TEXT),**_fields('quantity shippingCount cancelCount orderQuantity salesCount salePrice amountInStock stockQuantity',_NUM)}
_C_ORDER={**_C_ITEM,**_fields('shipmentBoxId orderId',_ID),**_fields('status orderedAt paidAt invoiceNumber deliveryCompanyCode',_TEXT),'receiver':_PERSON,'orderer':_PERSON,'orderItems':[_C_ITEM]}
_C_PRODUCT={**_C_ITEM,**_fields('sellerProductId vendorId',_ID),**_fields('name sellerProductName deliveryMethod deliveryCompanyCode deliveryChargeType unionDeliveryType remoteAreaDeliverable returnCenterCode outboundShippingPlaceCode',_TEXT),'items':[_C_ITEM]}
_C_CLAIM={**_fields('orderId shipmentBoxId receiptId cancelId exchangeId returnDeliveryId',_ID),**_fields('receiptType receiptStatus cancelType releaseStopStatus exchangeStatus refundDeliveryDuty createdAt',_TEXT),**_fields('quantity cancelCount',_NUM),'vendorItemIds':[_ID],'orderItems':[_C_ITEM]}
_N_ITEM={**_fields('productOrderId orderId productId originalProductId groupProductId optionId',_ID),**_fields('productOrderStatus claimType claimStatus sellerProductCode sellerManagementCode productName productOption placeOrderStatus',_TEXT),'quantity':_NUM}
_N_CLAIM={**_fields('claimId',_ID),**_fields('claimStatus claimType claimRequestDate claimCompletedDate',_TEXT)}
_N_DETAIL={**_N_ITEM,'productOrder':_N_ITEM,'order':{**_fields('orderId',_ID),**_fields('orderDate paymentDate',_TEXT)},'currentClaim':{'return':_N_CLAIM,'cancel':_N_CLAIM,'exchange':_N_CLAIM}}
_N_CHANGE={**_fields('orderId productOrderId',_ID),**_fields('productOrderStatus claimType claimStatus lastChangedType lastChangedDate paymentDate',_TEXT),'receiverAddressChanged':_BOOL}
_N_PRODUCT={**_fields('originProductNo channelProductNo groupProductNo categoryId leafCategoryId',_ID),**_fields('name sellerManagementCode sellerProductCode productStatusType',_TEXT),'deliveryBundleGroupId':_ID}
_PAGE={**_fields('page pageSize size totalPages totalElements totalCount count',_NUM),**_fields('first last',_BOOL)}
_C_ENV={'code':_CODE,'message':_TEXT,'nextToken':_ID+(type(None),),'nextPageIndex':_ID+(type(None),)}
_N_ENV={'traceId':_TEXT,'timestamp':_TEXT}
EXPORT_SCHEMAS={
    **{r:{**_C_ENV,'data':[_C_ORDER]} for r in ('c_daily','c_minute','c_order')},
    'c_shipment':{**_C_ENV,'data':_C_ORDER},
    'c_history':{**_C_ENV,'shipmentBoxId':_ID,'data':[{**_fields('shipmentBoxId',_ID),**_fields('deliveryStatus deliveryStatusDesc updatedAt',_TEXT),'details':[_fields('deliveryStatus deliveryStatusDesc updatedAt',_TEXT)]}]},
    **{r:{**_C_ENV,'data':[_C_CLAIM]} for r in ('c_returns','c_return','c_withdraw','c_withdraw_ids','c_exchange')},
    **{r:{**_C_ENV,'data':[_C_PRODUCT]} for r in ('c_products','c_summary')},
    **{r:{**_C_ENV,'data':_C_PRODUCT} for r in ('c_product','c_partial')},
    'n_order_ids':{**_N_ENV,'data':[(str,)]},
    'n_details':{**_N_ENV,'data':[_N_DETAIL]},
    'n_conditional':{**_N_ENV,'data':{**_PAGE,'contents':[_N_DETAIL]}},
    'n_changed':{**_N_ENV,'data':{'count':_NUM,'lastChangeStatuses':[_N_CHANGE],'more':_fields('moreFrom moreSequence',_TEXT)}},
    'n_products':{**_PAGE,'contents':[{**_N_PRODUCT,'channelProducts':[_N_PRODUCT]}]},
    'n_origin':{'originProduct':_N_PRODUCT,'smartstoreChannelProduct':_N_PRODUCT,'windowChannelProduct':_N_PRODUCT},
    'n_channel':{'originProduct':_N_PRODUCT,'smartstoreChannelProduct':_N_PRODUCT,'windowChannelProduct':_N_PRODUCT},
    'n_group':{'groupProduct':_N_PRODUCT},
    'n_bundle':{'deliveryBundleGroup':_N_PRODUCT},
    'n_guides':{'useOptionYn':_BOOL,'optionGuides':[_fields('guideId name',_TEXT)]},
    'n_standard':{'optionSetRequired':_BOOL},
    'n_carriers':{'returnDeliveryCompanies':[_fields('id name returnDeliveryCompany',_TEXT)]},
}
# Specific public claim / history fields now admitted by the path contract.
FIELDS.update('currentClaim return cancel exchange deliveryStatusDesc updatedAt receiverAddressChanged unionDeliveryType remoteAreaDeliverable sellerProductItemName ordererNumber id'.split())

def path_issues(obj,schema,path=(),depth=0):
    if depth>80: raise Stop('JSON_DEPTH_LIMIT')
    if isinstance(schema,tuple):
        if type(obj) not in schema: yield path,type(obj).__name__
    elif type(schema) is dict and type(obj) is dict:
        for k,v in obj.items():
            if k not in schema or k in SECRET_FIELDS: yield path+(k,),type(v).__name__
            else: yield from path_issues(v,schema[k],path+(k,),depth+1)
    elif type(schema) is list and type(obj) is list:
        for v in obj: yield from path_issues(v,schema[0],path+('[]',),depth+1)
    else: yield path,type(obj).__name__


def export_schema(route,obj):
    if route=='n_carriers' and type(obj) is list: return [_fields('id name returnDeliveryCompany',_TEXT)]
    return EXPORT_SCHEMAS[route]


class VerifiedCollection(tuple):
    """Legacy (eligible rows, counts, limited) result plus verified index identity.

    Local-only metadata. Do not serialize or print this object as a report.
    Eligible objects are the same parsed objects validated by the loader.
    """
    def __new__(cls, rows, counts, limited, index, index_sha256):
        result = super().__new__(cls, (rows, counts, limited))
        result.index = index
        result.index_sha256 = index_sha256
        return result


def load_collection(folder,ch):
    index_bytes=read_safe(folder/'index.json')
    index=strict_json(index_bytes)
    if type(index) is not dict or index.get('channel')!=ch or type(index.get('events')) is not list or len(index['events'])>MAX_CALLS+10: raise Stop('INVALID_INDEX')
    version=index.get('format_version',1)
    if version not in (1,2) or type(index.get('calls')) is not int: raise Stop('INVALID_INDEX')
    auth=index.get('auth_calls',0)
    if type(auth) is not int or auth not in ((0,1) if ch=='naver' else (0,)): raise Stop('INVALID_INDEX')
    if version==2:
        if index.get('state') not in ('STOPPED','SWEEP_FINISHED') or (index['state']=='STOPPED')!=bool(index.get('stop_reason')): raise Stop('INVALID_INDEX')
        if any(type(e) is not dict or type(e.get('attempted')) is not bool for e in index['events']): raise Stop('INVALID_INDEX')
        expected_calls=auth+sum(e['attempted'] for e in index['events'])
    else: expected_calls=len(index['events'])  # old synthetic fixture format only
    limit=index.get('call_limit',MAX_CALLS)
    if type(limit) is not int or not 1<=limit<=MAX_CALLS or index['calls']!=expected_calls or not 0<=expected_calls<=limit: raise Stop('INVALID_INDEX')
    out=[]; used=set(); counts={r:Counter() for r,s in ROUTES.items() if s[0]==ch}; total=0
    for i,event in enumerate(index['events'],1):
        if type(event) is not dict: raise Stop('INVALID_INDEX')
        route=event.get('route'); state=event.get('result')
        if route not in counts or state not in ('RECEIVED','EMPTY','FAILED','BUSINESS_ERROR','UNEXPECTED_ENVELOPE'): raise Stop('INVALID_INDEX')
        if version==2:
            if event.get('sequence')!=i or type(event.get('params')) is not dict: raise Stop('INVALID_INDEX')
            vendor=event.get('vendor','')
            rejected=event.get('preflight_rejected',False)
            if type(rejected) is not bool: raise Stop('INVALID_INDEX')
            if rejected:
                if event['attempted'] or state!='FAILED' or event.get('error') not in PREFLIGHT_ERRORS or any(k in event for k in ('file','sha256','target_ids','cancel_ids','category_id')) or index.get('bounded_limit_observed') is not True: raise Stop('INVALID_INDEX')
                try: route_request(route,vendor,event.get('target'),event['params'],event.get('body'),complete=True)
                except Stop as e:
                    if str(e)!=event['error']: raise Stop('INVALID_INDEX') from None
                else: raise Stop('INVALID_INDEX')
                counts[route]['PREFLIGHT_REJECTED']+=1
            else:
                route_request(route,vendor,event.get('target'),event['params'],event.get('body'),complete=True)
            for suffix in ('intent','result'):
                jf=f'{i:03d}_{suffix}.json'; saved=strict_json(read_safe(folder/jf)); used.add(jf)
                if suffix=='result' and saved!=event: raise Stop('INVALID_INDEX')
                if suffix=='intent':
                    expected={k:event[k] for k in ('route','sequence','params','body','target','vendor')}
                    expected.update(result='FAILED',attempted=False)
                    if 'variant' in event: expected['variant']=event['variant']
                    if saved!=expected: raise Stop('INVALID_INDEX')
            if not event['attempted'] and (state!='FAILED' or 'file' in event or 'sha256' in event): raise Stop('INVALID_INDEX')
        counts[route][state]+=1
        if state=='FAILED' and event.get('error') in ('HTTP_401','HTTP_403'): counts[route]['AUTH_OR_PERMISSION_ERROR']+=1
        if state=='FAILED' and event.get('error')=='HTTP_429': counts[route]['RATE_LIMIT_ERROR']+=1
        variant=event.get('variant')
        if variant is not None:
            if route not in ('c_daily','c_minute','c_returns') or variant not in (*STATUSES,'RU','UC','CC','PR','CANCEL','RETURN'): raise Stop('INVALID_INDEX')
            counts[route][variant+'_'+state]+=1
        if 'file' not in event:
            if state!='FAILED': raise Stop('MISSING_RESPONSE')
            continue
        f=f'{i:03d}_{route}.json'
        if event['file']!=f or f in used: raise Stop('INVALID_INDEX')
        used.add(f)
        raw=read_safe(folder/f); total+=len(raw)
        if total>MAX_TOTAL: raise Stop('RESPONSE_SIZE_LIMIT')
        if hashlib.sha256(raw).hexdigest()!=event.get('sha256'): raise Stop('RAW_CHANGED')
        obj=strict_json(raw)
        actual=response_state(route,obj)
        if version==2 and actual!=state: raise Stop('RESPONSE_STATE_MISMATCH')
        if state in ('RECEIVED','EMPTY') and actual not in ('RECEIVED','EMPTY'): raise Stop('INVALID_ENVELOPE')
        if state not in ('RECEIVED','EMPTY'): continue
        target_key=ROUTES[route][3]
        meta={}
        if target_key:
            value=event.get('target')
            if type(value) not in (str,int) or not (SKU_RE if target_key=='externalVendorSkuCode' else ID_RE).fullmatch(str(value)): raise Stop('INVALID_INDEX')
            meta[target_key]=value
        if route=='n_details':
            ids=event.get('target_ids')
            if type(ids) is not list or not 1<=len(ids)<=300 or any(type(v) is not str or not ID_RE.fullmatch(v) for v in ids): raise Stop('INVALID_INDEX')
            if version==2 and event['body']!={'productOrderIds':ids}: raise Stop('INVALID_INDEX')
            meta['productOrderIds']=ids
        if route=='c_withdraw_ids':
            ids=event.get('cancel_ids')
            if type(ids) is not list or not 1<=len(ids)<=50 or any(type(x) is not int or not 0<x<10**20 for x in ids) or len(set(ids))!=len(ids): raise Stop('INVALID_INDEX')
            if version==2 and event['body']!={'cancelIds':ids}: raise Stop('INVALID_INDEX')
            meta['cancelIds']=ids
        if route in ('n_guides','n_standard'):
            cat=event.get('category_id')
            if type(cat) is not str or not ID_RE.fullmatch(cat): raise Stop('INVALID_INDEX')
            if version==2 and event['params']!={'categoryId':cat}: raise Stop('INVALID_INDEX')
            meta['categoryId']=cat
        if state in ('RECEIVED','EMPTY'): out.append((ch,route,obj,meta))
    if {p.name for p in folder.iterdir()} != used|{'index.json'}: raise Stop('UNEXPECTED_RAW_FILES')
    if type(index.get('bounded_limit_observed',False)) is not bool: raise Stop('INVALID_INDEX')
    return VerifiedCollection(out,counts,index.get('bounded_limit_observed',False),
                              index,hashlib.sha256(index_bytes).hexdigest())


def export_run(company, project, run):
    if not RUN_RE.fullmatch(run): raise Stop('INVALID_RUN')
    collections=[]; coverage={}; bounded={}; all_objects=[]; issues=[]
    for ch in HOSTS:
        folder=checked(company/'data'/ch/'raw'/'data02'/run)
        rows,counts,limited=load_collection(folder,ch); collections.extend(rows); bounded[ch]=limited
        coverage[ch]={route:dict(counter) if counter else {'NOT_QUERIED':1} for route,counter in counts.items()}
        for ch,route,obj,meta in rows:
            for path,typ in path_issues(obj,export_schema(route,obj)):
                if len(issues)<10000: issues.append({'channel':ch,'route':route,'path':list(path),'type':typ})
            all_objects.extend([(ch,obj),(ch,meta)])
    if issues:
        # Raw field names in this LOCAL ONLY report may themselves be sensitive.
        review=mkdir_chain(company,'data','data02_private_review')/f'{run}_{uuid.uuid4().hex}.json'
        write_new(review,json_bytes({'warning':'LOCAL ONLY; unknown keys may contain PII; do not upload','fields':issues}))
        raise Stop('UNCLASSIFIED_FIELDS_LOCAL_REVIEW_REQUIRED')
    if not collections or not all(any(row[0]==ch and row[2] for row in collections) for ch in HOSTS): raise Stop('BOTH_CHANNELS_REQUIRED')
    synth=Synth(all_objects); entries={}
    for i,(ch,route,obj,meta) in enumerate(collections,1):
        response=synth.convert(obj,ch)
        # The order-ID lookup can return a list of scalar product-order identifiers.
        if route=='n_order_ids' and isinstance(obj.get('data'),list):
            response['data']=[synth.convert(v,ch,'productOrderId') if type(v) in (str,int) else synth.convert(v,ch) for v in obj['data']]
        result={'request_identity':synth.convert(meta,ch),'response':response}
        entries[f'{ch}/{route}/{i:03d}.json']=json_bytes(result)
    summary={'status':'SYNTHETIC_STRUCTURE_ONLY_REVIEW_REQUIRED','scope':'bounded logistics samples; not full inventory or order history','excluded_or_pending':NOT_ROUTED,'bounded_limit_observed':bounded,'coverage':coverage,'responses':len(collections),'unknown_enum_values_replaced':synth.unknown_enums,'limitations':['no original identities or arbitrary strings copied intentionally','public enum/boolean/null/empty and structural counts retained','same-domain ID relations only; no DB/Excel joins','numeric values not business-valid fixtures; dates shifted per channel','review before sharing; no anonymity guarantee']}
    entries['summary.json']=json_bytes(summary)
    # Zip is built only from in-memory generated bytes, never a recursive filesystem archive.
    outdir=mkdir_chain(project,'data','synthetic')
    target=outdir/f'DATA02_EXPORT_{uuid.uuid4().hex}.zip'
    # Stage a file with non-export suffix; publish only after CRC/content verification.
    stage=target.with_suffix('.tmp')
    checked(outdir)
    with stage.open('xb') as f:
        with zipfile.ZipFile(f,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for name,raw in entries.items(): z.writestr(name,raw)
        f.flush(); os.fsync(f.fileno())
    checked(stage,'file')
    with zipfile.ZipFile(stage) as z:
        if z.testzip() is not None or set(z.namelist())!=set(entries) or any(z.read(n)!=v for n,v in entries.items()): raise Stop('ZIP_VALIDATION_FAILED')
    # UUID destination and no-clobber publication via hardlink, source then removed.
    checked(outdir); os.link(stage,target); stage.unlink()
    return {'status':'DATA02_EXPORT_LOCAL_REVIEW_REQUIRED','export':target.name,'responses':len(collections),'complete_collection':False,'api_mutations':0,'db_writes':0}


def local_structure_review(company,run):
    """Recover shape metadata from existing raw bytes only. Never an upload artifact.

    Completed journals are checked when an index exists; orphaned raw bytes are
    identified as UNVERIFIED, never treated as completed requests or exported.
    """
    if not RUN_RE.fullmatch(run): raise Stop('INVALID_RUN')
    report={'warning':'LOCAL ONLY: field names may contain private data; do not upload','channels':{}}
    for ch in HOSTS:
        folder=company/'data'/ch/'raw'/'data02'/run
        if not folder.exists():
            report['channels'][ch]={'state':'MISSING_CHANNEL','files':[]}; continue
        checked(folder); verified=False; coverage={}; index_state=None
        try:
            _,counts,limited=load_collection(folder,ch); verified=True
            coverage={r:dict(v) if v else {'NOT_QUERIED':1} for r,v in counts.items()}
            index_state=strict_json(read_safe(folder/'index.json')).get('state','LEGACY_FIXTURE')
        except (Stop,OSError,ValueError,TypeError,RecursionError): pass
        records=[]; total=0; total_paths=0
        for file in sorted(folder.iterdir()):
            match=re.fullmatch(r'([0-9]{3})_([a-z_]+)\.json',file.name)
            if not match or match[2] not in ROUTES or ROUTES[match[2]][0]!=ch: continue
            if len(records)>=MAX_CALLS: raise Stop('FILE_COUNT_LIMIT')
            raw=read_safe(file); total+=len(raw)
            if total>MAX_TOTAL: raise Stop('RESPONSE_SIZE_LIMIT')
            try: obj=strict_json(raw)
            except Stop:
                records.append({'file':file.name,'route':match[2],'envelope':'INVALID_OR_INCOMPLETE_JSON','fields':[]}); continue
            paths=set()
            def visit(x,path=(),depth=0):
                if depth>80: raise Stop('JSON_DEPTH_LIMIT')
                paths.add((path,type(x).__name__))
                if len(paths)>20000: raise Stop('STRUCTURE_LIMIT')
                if type(x) is dict:
                    for k,v in x.items(): visit(v,path+(k,),depth+1)
                elif type(x) is list:
                    for v in x: visit(v,path+('[]',),depth+1)
            visit(obj); total_paths+=len(paths)
            if total_paths>100000: raise Stop('STRUCTURE_LIMIT')
            records.append({'file':file.name,'route':match[2],'envelope':response_state(match[2],obj),'fields':[{'path':list(path),'type':typ} for path,typ in sorted(paths)]})
        report['channels'][ch]={'state':'INDEX_VERIFIED' if verified else 'UNVERIFIED_PARTIAL_LOCAL_ONLY','index_state':index_state,'coverage':coverage,'files':records}
    out=mkdir_chain(company,'data','data02_private_review')/f'{run}_{uuid.uuid4().hex}.json'
    write_new(out,json_bytes(report))
    return {'status':'LOCAL_STRUCTURE_REVIEW_ONLY','review':out.name,'export_created':False,'live_calls':0}


def verify_private_acl(boundary,path):
    """Conservative confidentiality gate: any untrusted allow ACE (including
    inherit-only ACEs for future raw files) blocks. No ACL changes.
    Trusted local account/system/admin/service and privileged access remain assumptions.
    """
    import ctypes as c
    from logistics_core._db_windows_boundary import _trusted_ace_principal
    owner,acl,sd=c.c_void_p(),c.c_void_p(),c.c_void_p()
    try:
        result=boundary.a.GetNamedSecurityInfoW(str(path),1,5,c.byref(owner),None,c.byref(acl),None,c.byref(sd))
        if result or not owner.value or not acl.value or not boundary.a.IsValidAcl(acl): raise Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
        owner_sid=boundary._sid(owner)
        if owner_sid not in boundary.trusted: raise Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
        count=c.c_ushort.from_address(acl.value+4).value
        for i in range(count):
            ace=c.c_void_p()
            if not boundary.a.GetAce(acl,i,c.byref(ace)) or not ace.value: raise Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
            addr=ace.value; kind=c.c_ubyte.from_address(addr).value
            size=c.c_ushort.from_address(addr+2).value
            if kind not in (0,1) or size<16: raise Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
            if kind==0 and c.c_uint32.from_address(addr+4).value and not _trusted_ace_principal(boundary._sid(addr+8),owner_sid,boundary.trusted,boundary.trusted): raise Stop('WINDOWS_PRIVATE_ACL_UNVERIFIED')
    finally:
        if sd.value: boundary.k.LocalFree(sd)


def verify_live_directory(path,*,private=False):
    """Windows fixed NTFS, trusted parent write ACL, optional private ACL."""
    if os.name!='nt': raise Stop('LIVE_WINDOWS_ONLY')
    try:
        from logistics_core._db_windows_boundary import WindowsBoundary
        checked(path); boundary=WindowsBoundary(); boundary.filesystem(path)
        for part in (*reversed(path.parents),path):
            boundary.check(part,private=private and part==path,ancestor=part!=path)
        if private: verify_private_acl(boundary,path)
    except Stop: raise
    except Exception: raise Stop('WINDOWS_ACL_UNVERIFIED') from None


def verify_credential_file(path):
    from logistics_core._db_windows_boundary import WindowsBoundary
    checked(path,'file')
    boundary=WindowsBoundary(); boundary.filesystem(path)
    boundary.check(path,private=False,ancestor=False)
    verify_private_acl(boundary,path)


def preflight(project,company):
    """Metadata/dependency checks only; never open credential contents, create
    files, contact a service or expose paths/account identifiers on stdout."""
    checked(project); checked(company)
    if os.environ.get('LOGISTICS_COMPANYDATA_ROOT'): raise Stop('CUSTOM_COMPANY_ROOT_UNSUPPORTED')
    verify_live_directory(company)
    verify_live_directory(company/'env',private=True)
    for ch in HOSTS:
        verify_credential_file(company/'env'/f'{ch}.env')
        raw=company/'data'/ch/'raw'
        verify_live_directory(raw,private=True)
        root=raw/'data02'
        if os.path.lexists(root): verify_live_directory(root,private=True)
    try:
        import bcrypt
        from logistics_core._db_windows_boundary import WindowsBoundary
        # Synthetic signature probe, no real keys/credentials.
        salt=bcrypt.gensalt(rounds=4)
        if not bcrypt.checkpw(b'DATA02_SYNTHETIC',bcrypt.hashpw(b'DATA02_SYNTHETIC',salt)): raise Stop('BCRYPT_REQUIRED')
    except Stop: raise
    except Exception: raise Stop('DEPENDENCY_UNVERIFIED') from None
    return {'status':'PREFLIGHT_METADATA_OK','python':'.'.join(map(str,__import__('sys').version_info[:3])), 'bcrypt_probe':True,'core_import':True,'private_acl_check':True,'operator_nonshared_nonsync_confirmation_required':True,'live_calls':0,'export_created':False}


def run_live(project, company, *, private_storage_confirmed=False):
    # Production path always uses the pilot cap. General sweep remains available
    # only to synthetic tests until a separately reviewed expansion.
    if not private_storage_confirmed: raise Stop('PRIVATE_STORAGE_CONFIRMATION_REQUIRED')
    preflight(project,company)
    creds={ch:credentials(company,ch) for ch in HOSTS}
    run=uuid.uuid4().hex
    folders={}
    for ch in HOSTS:
        raw=checked(company/'data'/ch/'raw')
        with windows_parent_guard(raw):
            root=mkdir_chain(raw,'data02'); verify_live_directory(root,private=True)
            with windows_parent_guard(root):
                dest=root/run; dest.mkdir(mode=0o700); folders[ch]=checked(dest); verify_live_directory(dest,private=True)
    print(json.dumps({'status':'LOCAL_COLLECTION_STARTED','run':run}),flush=True)
    now=datetime.now(KST)
    for ch in HOSTS:
        try:
            with windows_parent_guard(folders[ch]):
                verify_live_directory(folders[ch],private=True)
                Collection(Client(ch,creds[ch],call_limit=PILOT_CALLS),folders[ch]).collect(now)
        except Stop as exc:
            if str(exc) not in ('HTTP_401','HTTP_403','HTTP_429','INVALID_TOKEN','SIGNATURE_INPUT_INVALID','NETWORK_ERROR','BCRYPT_REQUIRED'): raise
            continue
    return run


def main(argv=None):
    parser=argparse.ArgumentParser(description='DATA-02 sample acquisition candidate; QA-04 before live use')
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument('--collect',action='store_true')
    modes.add_argument('--replay',metavar='RUN_ID')
    modes.add_argument('--plan',action='store_true')
    modes.add_argument('--preflight',action='store_true',help='Windows metadata/dependencies only; no API or file contents')
    modes.add_argument('--local-review',metavar='RUN_ID')
    parser.add_argument('--allow-live-read',action='store_true')
    parser.add_argument('--confirm-private-storage',action='store_true',help='operator confirms no shared/cloud-synced storage; not automated proof')
    parser.add_argument('--qa04-reviewed',action='store_true',help='human confirmation only, not a cryptographic audit gate')
    args=parser.parse_args(argv)
    if args.plan:
        print(json.dumps({'status':'PLAN_ONLY','routes':list(ROUTES),'excluded_or_pending':NOT_ROUTED,'limits':{'calls_per_channel':MAX_CALLS,'initial_live_calls_per_channel':PILOT_CALLS,'product_pages':MAX_PRODUCT_PAGES,'product_details_per_type':MAX_PRODUCT_SAMPLE,'order_pages_per_state':MAX_ORDER_PAGES},'live_calls':0,'collection_enabled':LIVE_ENABLED,'export_enabled':EXPORT_ENABLED})); return 0
    project=Path(os.path.abspath(__file__)).parent.parent; company=project.parent/'CompanyData'
    if args.preflight:
        try:
            print(json.dumps(preflight(project,company))); return 0
        except Stop as e:
            print(json.dumps({'status':'PREFLIGHT_BLOCKED','reason':str(e) if re.fullmatch(r'[A-Z0-9_]+',str(e)) else 'SAFE_FAILURE','live_calls':0})); return 2
        except Exception:
            print(json.dumps({'status':'PREFLIGHT_BLOCKED','reason':'LOCAL_METADATA_UNVERIFIED','live_calls':0})); return 2
    if args.local_review:  # F08 remains open; collection approval does not authorize reports.
        print(json.dumps({'status':'BLOCKED','reason':'LOCAL_REVIEW_NOT_AUTHORIZED'})); return 2
    if not args.qa04_reviewed or ((args.collect or args.local_review) and not LIVE_ENABLED) or (args.collect and not args.allow_live_read) or (args.replay and not EXPORT_ENABLED):
        print(json.dumps({'status':'BLOCKED','reason':'QA04_AND_EXPLICIT_APPROVAL_REQUIRED'})); return 2
    project=Path(os.path.abspath(__file__)).parent.parent; company=project.parent/'CompanyData'
    try:
        checked(project); checked(company)
        if args.local_review:
            if not RUN_RE.fullmatch(args.local_review): raise Stop('INVALID_RUN')
            verify_live_directory(company)
            verify_live_directory(company/'data',private=True)
            for ch in HOSTS:
                root=company/'data'/ch/'raw'/'data02'
                if root.exists(): verify_live_directory(root,private=True)
                folder=root/args.local_review
                if folder.exists(): verify_live_directory(folder,private=True)
            print(json.dumps(local_structure_review(company,args.local_review))); return 0
        if args.collect:
            run=run_live(project,company,private_storage_confirmed=args.confirm_private_storage)
            print(json.dumps({'status':'LOCAL_COLLECTION_ENDED_REVIEW_REQUIRED','run':run,'export_created':False})); return 0
        # No real acquisition is authorized by the export gate.
        if not RUN_RE.fullmatch(args.replay): raise Stop('INVALID_RUN')
        for ch in HOSTS:
            folder=checked(company/'data'/ch/'raw'/'data02'/args.replay)
            if strict_json(read_safe(folder/'index.json')).get('format_version')!=2: raise Stop('LEGACY_INDEX_NOT_AUTHORIZED')
        result=export_run(company,project,args.replay); print(json.dumps(result)); return 0
    except Stop as e:
        print(json.dumps({'status':'BLOCKED','reason':str(e) if re.fullmatch(r'[A-Z0-9_]+',str(e)) else 'SAFE_FAILURE'})); return 2
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'status':'BLOCKED','reason':'LOCAL_OPERATION_FAILED'})); return 2

if __name__=='__main__': raise SystemExit(main())
