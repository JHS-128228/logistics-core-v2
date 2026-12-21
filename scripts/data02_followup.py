"""DATA-02 follow-up candidate. No live use until separately reviewed and enabled.
Uses only the audited route transport and private raw storage. No export/report path.
"""
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import argparse
import json
import os
import re
import uuid

import prepare_data02 as d

FOLLOWUP_ENABLED = False  # Previous single execution consumed.
RECOVERY_ENABLED = True  # Separate approval required.
RECOVERY_LIMIT = 52
APPROVED_FOLLOWUP = 'c034891ea3ea4404a7b8679444b07b90'
LIMIT = 60
BUDGETS = {'coupang': {'orders': 9, 'claims': 16, 'products': 35},
           'naver': {'orders': 9, 'products': 40, 'policy': 11}}
GROUPS = {
    'coupang': {'orders': ('c_shipment','c_order','c_history'),
                'claims': ('c_returns','c_return','c_withdraw','c_withdraw_ids','c_exchange'),
                'products': ('c_products','c_product','c_partial','c_summary')},
    'naver': {'orders': ('n_order_ids','n_details'),
              'products': ('n_products','n_origin','n_channel','n_group'),
              'policy': ('n_bundle','n_guides','n_standard','n_carriers')},
}
# Fixed non-sensitive counts from the operator's approved pilot inspection.
APPROVED_PILOT = 'f16bfb45fd784a9a9cb1f57f31698c03'
APPROVED_COUNTS = {
    'coupang': {'c_daily': {'RECEIVED':3,'EMPTY':2,'FAILED':1},
                'c_minute': {'RECEIVED':1,'EMPTY':3}},
    'naver': {'n_conditional': {'RECEIVED':5}, 'n_changed': {'RECEIVED':4}},
}
APPROVED_ERRORS = {'coupang': {'HTTP_504':1}, 'naver': {}}
PILOT_ROUTES = {'coupang': {'c_daily','c_minute'}, 'naver': {'n_conditional','n_changed'}}
SAFE_ERRORS = frozenset({'NETWORK_ERROR','RESPONSE_SIZE_LIMIT','BUDGET_EXHAUSTED','CONSECUTIVE_FAILURES','INVALID_TOKEN','SIGNATURE_INPUT_INVALID','BCRYPT_REQUIRED','LOCAL_STORAGE_FAILURE','COLLECT_ERROR','HTTP_ERROR','INTERRUPTED_OR_LOCAL_FAILURE','REPEATED_CURSOR'}) | d.PREFLIGHT_ERRORS


def error_code(value):
    if type(value) is str and (value in SAFE_ERRORS or re.fullmatch(r'HTTP_[1-5][0-9]{2}', value)):
        return value
    return 'OTHER_ERROR'


def request_key(route, target=None, params=None, body=None):
    # Normalize equivalent numeric IDs and empty GET query arguments. No values exported.
    if route in ('n_details','c_withdraw_ids') and isinstance(body,dict):
        field = 'productOrderIds' if route == 'n_details' else 'cancelIds'
        if type(body.get(field)) is list:
            body = {**body, field: sorted(body[field], key=str)}
    return json.dumps([route, None if target is None else str(target),
                       {k:str(v) for k,v in (params or {}).items()}, body],sort_keys=True)


def load_pilot(folder, channel, vendor=None, *, approved=False):
    index = d.strict_json(d.read_safe(folder/'index.json'))
    if (type(index) is not dict or index.get('format_version') != 2 or
        index.get('call_limit') != d.PILOT_CALLS or index.get('calls') != 10 or
        type(index.get('events')) is not list):
        raise d.Stop('INVALID_PILOT_INDEX')
    rows, counts, _ = d.load_collection(folder,channel)
    events=index['events']
    if (any(e['route'] not in PILOT_ROUTES[channel] for e in events) or
        sum('file' in e for e in events)!=9):
        raise d.Stop('PILOT_SCOPE_MISMATCH')
    # File count is not a count of eligible responses; diagnostic envelopes
    # remain local but cannot satisfy this reuse contract.
    if (len(rows)!=9 or len(events)!=(10 if channel=='coupang' else 9)
        or index['auth_calls']!=(0 if channel=='coupang' else 1)
        or any(not e['attempted'] for e in events)):
        raise d.Stop('PILOT_ELIGIBILITY_MISMATCH')
    if channel=='coupang':
        vendors={e['vendor'] for e in events}
        if len(vendors)!=1 or (vendor is not None and vendors!={vendor}):
            raise d.Stop('PILOT_VENDOR_MISMATCH')
    old_keys={request_key(e['route'],e.get('target'),e['params'],e.get('body')) for e in events}
    if len(old_keys)!=len(events): raise d.Stop('PILOT_DUPLICATE_RECORDS')
    errors=Counter(error_code(e.get('error')) for e in events if e['result']=='FAILED')
    if sum(errors.values())!=(1 if channel=='coupang' else 0):
        raise d.Stop('PILOT_ELIGIBILITY_MISMATCH')
    if approved:
        actual={r:dict(Counter(e['result'] for e in events if e['route']==r))
                for r in PILOT_ROUTES[channel]}
        if (actual!=APPROVED_COUNTS[channel] or dict(errors)!=APPROVED_ERRORS[channel]
            or index['state']!='STOPPED' or index['stop_reason']!='BUDGET_EXHAUSTED'
            or index['bounded_limit_observed'] is not True):
            raise d.Stop('PILOT_APPROVED_COUNTS_MISMATCH')
    return rows,old_keys,dict(errors)


def objects(x):
    return [v for v in x if type(v) is dict] if type(x) is list else []


def child(o,k):
    v=o.get(k) if type(o) is dict else None
    return v if type(v) is dict else {}


def ids(rows,key, *, sku=False):
    pattern=d.SKU_RE if sku else d.ID_RE
    return list(dict.fromkeys(str(v) for o in rows if type(o) is dict
        for v in [o.get(key)] if type(v) in (str,int) and pattern.fullmatch(str(v))
        and (sku or int(v)>0)))


class Followup(d.Collection):
    call_limit = LIMIT

    def __init__(self,client,folder,rows,old_keys):
        if client.call_limit!=self.call_limit: raise d.Stop('FOLLOWUP_LIMIT_MISMATCH')
        super().__init__(client,folder)
        self.rows=list(rows); self.old_keys=set(old_keys); self.keys=set(old_keys)
        self.groups={r:g for g,rs in GROUPS[client.channel].items() for r in rs}
        self.spent=Counter(); self.skipped=Counter(); self.reasons={}; self.outcomes=Counter(); self.claim_ambiguous=0

    def get(self,route,target=None,params=None,body=None):
        if route not in self.groups: raise d.Stop('FOLLOWUP_ROUTE_FORBIDDEN')
        group=self.groups[route]
        key=request_key(route,target,params,body)
        if self.halted:
            self.reasons[route]='CHANNEL_STOPPED'; return None
        if key in self.keys:
            self.skipped[route]+=1; return None
        if self.spent[group]>=BUDGETS[self.client.channel][group]:
            self.limited=True; self.reasons[route]='LIMIT_REACHED'; return None
        # Inherited Collection.get validates complete requests, journals intent/result,
        # stores raw replies and applies channel-wide failure/size/call stops.
        self.keys.add(key); before=self.client.calls; n=len(self.events)
        try:
            obj=super().get(route,target=target,params=params,body=body)
            if obj is not None:
                # Use the validated request journal, not the response's claim type
                # alone. Keep context in memory; do not rewrite any raw body.
                meta={'cancelType':self.events[-1]['params'].get('cancelType')} if route=='c_returns' else {}
                self.rows.append((self.client.channel,route,obj,meta))
            return obj
        finally:
            self.spent[group]+=self.client.calls-before
            if len(self.events)>n: self.outcomes[route]+=1
            elif self.halted: self.reasons[route]='CHANNEL_STOPPED'

    def data(self,*routes):
        return [o for _,r,o,_ in self.rows if r in routes]

    def crows(self,*routes):
        return [r for o in self.data(*routes) for r in objects(o.get('data')) + ([o['data']] if type(o.get('data')) is dict else [])]

    def norders(self):
        # Official n_conditional content wrapper; n_details has direct order /
        # productOrder children. n_changed exposes only order identifiers.
        out=[]
        product_fields=('productOrderId','originalProductId','productId','groupProductId')
        for o in self.data('n_conditional'):
            for row in objects(child(o,'data').get('contents')):
                content=child(row,'content')
                out.append({'productOrderId':row.get('productOrderId'),
                            'orderId':child(content,'order').get('orderId')})
                out.append({k:child(content,'productOrder').get(k) for k in product_fields})
        for o in self.data('n_details'):
            for row in objects(o.get('data')):
                out.append({'orderId':child(row,'order').get('orderId')})
                out.append({k:child(row,'productOrder').get(k) for k in product_fields})
        for o in self.data('n_changed'):
            for row in objects(child(o,'data').get('lastChangeStatuses')):
                out.append({k:row.get(k) for k in ('orderId','productOrderId')})
        return out

    def nproducts(self):
        rows=[]
        for o in self.data('n_products'):
            for p in objects(o.get('contents')):
                rows.extend([p,*objects(p.get('channelProducts'))])
        for o in self.data('n_origin','n_channel','n_group'):
            for p in (child(o,'originProduct'),child(o,'groupProduct')):
                rows.extend([p,child(p,'deliveryInfo')])
        return rows

    def targets(self,route,values,limit=1):
        if not values:
            if not self.outcomes[route]: self.reasons[route]='MISSING_PREREQUISITE'
            return
        for v in values:
            if self.halted: break
            if self.outcomes[route]>=limit: break
            if self.spent[self.groups[route]]>=BUDGETS[self.client.channel][self.groups[route]]:
                self.reasons[route]='LIMIT_REACHED'; self.limited=True; break
            if request_key(route,v) not in self.keys: self.get(route,target=v)

    def _collect(self,now):
        if self.client.channel=='coupang':
            self.coupang(now)
            # The rest of the sweep may still run after pagination stops.
            # Record the partial termination in the inherited durable index;
            # a real channel-wide stop takes precedence.
            if not self.halted and self.reasons.get('c_products')=='REPEATED_CURSOR':
                self.halted='REPEATED_CURSOR'
        else:
            before=self.client.calls
            try: self.client.authenticate()
            finally:
                self.auth_calls=self.client.calls-before; self.spent['orders']+=self.auth_calls
            self.naver()

    def coupang(self,now):
        a=(now-timedelta(days=6)).date().isoformat(); b=now.date().isoformat()
        orders=self.crows('c_daily','c_minute')
        for route,key in (('c_shipment','shipmentBoxId'),('c_order','orderId'),('c_history','shipmentBoxId')):
            self.targets(route,ids(orders,key))
        # First pass: all independent claim types, then dependent detail calls.
        self.get('c_returns',params={'createdAtFrom':a,'createdAtTo':b,'cancelType':'CANCEL','maxPerPage':50})
        self.get('c_withdraw',params={'dateFrom':a,'dateTo':b,'pageIndex':1,'sizePerPage':100})
        self.get('c_exchange',params={'createdAtFrom':a+'T00:00:00','createdAtTo':now.strftime('%Y-%m-%dT%H:%M:%S'),'maxPerPage':30})
        self.get('c_returns',params={'createdAtFrom':a,'createdAtTo':b,'cancelType':'RETURN','status':'RU','maxPerPage':50})
        self.claim_details()
        # Product list first, then each detail route before extra pages.
        params={'vendorId':self.client.vendor,'maxPerPage':100}
        obj=self.get('c_products',params=params)
        self.cproduct_details(1)
        for _ in range(1,d.MAX_PRODUCT_PAGES):
            cursor=obj.get('nextToken') if type(obj) is dict else None
            if type(cursor) not in (str,int) or not str(cursor) or self.halted: break
            page_params={**params,'nextToken':cursor}
            if request_key('c_products',params=page_params) in self.keys:
                self.limited=True; self.reasons['c_products']='REPEATED_CURSOR'
                self.skipped['c_products']+=1
                break
            obj=self.get('c_products',params=page_params)
            self.cproduct_details(1)
        else: self.limited=True
        # Expand representative products fairly, keeping each route's first chance.
        for cap in range(2, d.MAX_PRODUCT_SAMPLE+1):
            before=self.client.calls
            self.cproduct_details(cap)
            if self.client.calls==before or self.halted: break
        # Remaining order and claim cases, after all route types had first chance.
        for cap in (2,3):
            for route,key in (('c_shipment','shipmentBoxId'),('c_order','orderId'),('c_history','shipmentBoxId')):
                self.targets(route,ids(orders,key),cap)
        for status in ('UC','CC','PR'):
            self.get('c_returns',params={'createdAtFrom':a,'createdAtTo':b,'cancelType':'RETURN','status':status,'maxPerPage':50})
        self.claim_details(3)

    def claim_details(self,cap=1):
        types={}; ambiguous=set()
        for _,route,obj,meta in self.rows:
            if route!='c_returns': continue
            requested=meta.get('cancelType')
            for row in objects(obj.get('data')):
                for rid in ids([row],'receiptId'):
                    reported=row.get('receiptType',requested)
                    if (requested not in ('CANCEL','RETURN') or reported!=requested
                        or (rid in types and types[rid]!=requested)):
                        ambiguous.add(rid)
                    else: types[rid]=requested
        receipts=[rid for rid in types if rid not in ambiguous]
        self.targets('c_return',[rid for rid in receipts if types[rid]=='RETURN'],cap)
        cancel_ids=ids(self.crows('c_withdraw'),'cancelId')
        # Both confirmed types may be queried for withdrawal history.
        combined=[rid for rid in dict.fromkeys(receipts+cancel_ids) if rid not in ambiguous][:50]
        if combined:
            if not self.outcomes['c_withdraw_ids']:
                self.get('c_withdraw_ids',body={'cancelIds':[int(v) for v in combined]})
        else: self.reasons['c_withdraw_ids']='MISSING_PREREQUISITE'
        if ambiguous:
            self.limited=True
            # Fixed counts only, never receipt IDs. Recomputed on each pass.
            self.claim_ambiguous=len(ambiguous)

    def cproduct_details(self,cap):
        orders=self.crows('c_shipment','c_order','c_daily','c_minute')
        order_items=[item for row in orders for item in objects(row.get('orderItems'))]
        products=self.crows('c_products','c_product','c_partial')
        for route in ('c_product','c_partial'):
            self.targets(route,ids(products+order_items,'sellerProductId'),cap)
        details=self.crows('c_product','c_partial')
        detail_items=[item for row in details for item in objects(row.get('items'))]
        self.targets('c_summary',ids(detail_items+order_items,'externalVendorSkuCode',sku=True),cap)

    def naver(self):
        self.targets('n_order_ids',ids(self.norders(),'orderId'))
        po=ids(self.norders(),'productOrderId')
        for o in self.data('n_order_ids'):
            po.extend(v for v in o['data'] if int(v)>0)
        po=list(dict.fromkeys(po))[:20]
        if po: self.get('n_details',body={'productOrderIds':po})
        else: self.reasons['n_details']='MISSING_PREREQUISITE'
        self.naver_products_and_policy()
        self.targets('n_order_ids',ids(self.norders(),'orderId'),3)

    def naver_products_and_policy(self):
        obj=self.get('n_products',body={'page':1,'size':100})
        self.get('n_carriers')
        self.nproduct_details(1)
        self.npolicy(1)
        for page in range(2,d.MAX_PRODUCT_PAGES+1):
            if not obj or not obj.get('contents') or obj.get('last') is True or self.halted: break
            if type(obj.get('totalPages')) is int and page>obj['totalPages']: break
            obj=self.get('n_products',body={'page':page,'size':100})
            self.nproduct_details(1); self.npolicy(1)
        else: self.limited=True
        for cap in range(2,d.MAX_PRODUCT_SAMPLE+1):
            before=self.client.calls
            self.nproduct_details(cap); self.npolicy(cap)
            if self.client.calls==before or self.halted: break

    def nproduct_details(self,cap):
        rows=self.nproducts(); orders=self.norders()
        for route,k,ok in (('n_origin','originProductNo','originalProductId'),('n_channel','channelProductNo','productId'),('n_group','groupProductNo','groupProductId')):
            self.targets(route,list(dict.fromkeys(ids(rows,k)+ids(orders,ok))),cap)

    def npolicy(self,cap):
        rows=self.nproducts()
        self.targets('n_bundle',ids(rows,'deliveryBundleGroupId'),cap)
        cats=list(dict.fromkeys(ids(rows,'categoryId')+ids(rows,'leafCategoryId')))
        for route in ('n_guides','n_standard'):
            if not cats: self.reasons[route]='MISSING_PREREQUISITE'
            for cat in cats:
                if self.outcomes[route]>=cap or self.halted: break
                if self.spent['policy']>=BUDGETS['naver']['policy']:
                    self.reasons[route]='LIMIT_REACHED'; self.limited=True; break
                if request_key(route,params={'categoryId':cat}) not in self.keys: self.get(route,params={'categoryId':cat})

    def summary(self):
        results={}
        for route in self.groups:
            ev=[e for e in self.events if e['route']==route]
            counts=Counter(e['result'] for e in ev)
            if ev:
                for e in ev:
                    if e.get('error') in ('HTTP_401','HTTP_403'): counts['AUTH_OR_PERMISSION_ERROR']+=1
                    if e.get('error')=='HTTP_429': counts['RATE_LIMIT_ERROR']+=1
            reason=self.reasons.get(route)
            if not ev: counts['CHANNEL_STOPPED' if self.halted and self.halted!='REPEATED_CURSOR' else reason or 'NOT_QUERIED']+=1
            elif reason in ('LIMIT_REACHED','REPEATED_CURSOR'): counts[reason]+=1
            if route in ('c_return','c_withdraw_ids') and self.claim_ambiguous:
                counts['CLAIM_TYPE_UNVERIFIED']=self.claim_ambiguous
            if self.skipped[route]: counts['DUPLICATE_SKIPPED']=self.skipped[route]
            results[route]=dict(counts)
        return {'calls':self.client.calls,'auth_calls':self.auth_calls,'spent':dict(self.spent),
                'saved_response_files':sum('file' in e for e in self.events),
                'stop_reason':error_code(self.halted) if self.halted else None,'routes':results}


def read_pilots(company,run,creds=None):
    if not d.RUN_RE.fullmatch(run): raise d.Stop('INVALID_RUN')
    out={}
    for ch in d.HOSTS:
        folder=company/'data'/ch/'raw'/'data02'/run
        with d.windows_parent_guard(folder):
            d.verify_live_directory(folder,private=True)
            vendor=creds[ch]['COUPANG_VENDOR_ID'] if creds and ch=='coupang' else None
            out[ch]=load_pilot(folder,ch,vendor,approved=(run==APPROVED_PILOT))
    return out


def run_live(project,company,pilot):
    if not FOLLOWUP_ENABLED: raise d.Stop('FOLLOWUP_NOT_AUTHORIZED')
    d.preflight(project,company)
    creds={ch:d.credentials(company,ch) for ch in d.HOSTS}
    prior=read_pilots(company,pilot,creds)
    run=uuid.uuid4().hex; folders={}
    # Exclusive marker outside both immutable pilot directories. A crash consumes
    # this pilot's follow-up attempt; no automated retry. Only trusted storage.
    root=company/'data'/'coupang'/'raw'/'data02'
    with d.windows_parent_guard(root):
        d.verify_live_directory(root,private=True)
        d.write_new(root/f'followup-{pilot}.json',d.json_bytes({'run':run,'state':'CLAIMED'}))
    for ch in d.HOSTS:
        root=company/'data'/ch/'raw'/'data02'
        with d.windows_parent_guard(root):
            d.verify_live_directory(root,private=True)
            dest=root/run; dest.mkdir(mode=0o700); d.verify_live_directory(dest,private=True); folders[ch]=dest
    print(json.dumps({'status':'FOLLOWUP_STARTED','run':run}),flush=True)
    results={}
    for ch in d.HOSTS:
        with d.windows_parent_guard(folders[ch]):
            d.verify_live_directory(folders[ch],private=True)
            rows,keys,errors=prior[ch]
            coll=Followup(d.Client(ch,creds[ch],call_limit=LIMIT),folders[ch],rows,keys)
            try: coll.collect(datetime.now(d.KST))
            except d.Stop as exc:
                coll.halted=error_code(str(exc))
                if str(exc) not in ('HTTP_401','HTTP_403','HTTP_429','INVALID_TOKEN','SIGNATURE_INPUT_INVALID','NETWORK_ERROR','BCRYPT_REQUIRED'): raise
            # Verify newly written index and journals before reporting completion.
            d.load_collection(folders[ch],ch)
            results[ch]=coll.summary(); results[ch]['pilot_failure_codes']=errors
    return {'status':'FOLLOWUP_ENDED_REVIEW_REQUIRED','run':run,'channels':results,'export_created':False}



class NaverRecovery(Followup):
    """Reuse the product/policy sweep, with no order or Coupang route."""
    call_limit = RECOVERY_LIMIT

    def __init__(self,client,folder,rows,old_keys):
        if client.channel!='naver': raise d.Stop('RECOVERY_CHANNEL_FORBIDDEN')
        super().__init__(client,folder,rows,old_keys)
        self.groups={r:g for r,g in self.groups.items() if g in ('products','policy')}

    def get(self,route,target=None,params=None,body=None):
        n=len(self.events)
        obj=super().get(route,target,params,body)
        # A repeated permission failure after the operator's permission change
        # is reason to stop this channel, not probe the other endpoints.
        if len(self.events)>n and self.events[-1].get('error') in ('HTTP_401','HTTP_403'):
            self.halted=self.events[-1]['error']
        return obj

    def _collect(self,now):
        before=self.client.calls
        try: self.client.authenticate()
        finally:
            self.auth_calls=self.client.calls-before
            self.spent['auth']+=self.auth_calls
        self.naver_products_and_policy()


# The operator's confirmed completed run, not a generic resume facility.
RECOVERY_PRIOR_COUNTS={
    'coupang': {'c_shipment':{'RECEIVED':3},'c_order':{'RECEIVED':3},
        'c_history':{'UNEXPECTED_ENVELOPE':3},'c_returns':{'RECEIVED':4,'EMPTY':1},
        'c_return':{'RECEIVED':3},'c_withdraw':{'EMPTY':1},'c_withdraw_ids':{'EMPTY':1},
        'c_exchange':{'RECEIVED':1},'c_products':{'RECEIVED':1},'c_product':{'RECEIVED':12},
        'c_partial':{'RECEIVED':11},'c_summary':{'RECEIVED':11}},
    'naver': {'n_order_ids':{'RECEIVED':1},'n_details':{'RECEIVED':1},
        'n_products':{'FAILED':1},'n_origin':{'FAILED':1},'n_carriers':{'FAILED':1}},
}


def recovery_prior(company):
    """Verify both immutable runs; only return Naver records for new lookups."""
    prior=read_pilots(company,APPROVED_PILOT)
    root=company/'data'/'coupang'/'raw'/'data02'
    with d.windows_parent_guard(root):
        d.verify_live_directory(root,private=True)
        marker=d.strict_json(d.read_safe(root/f'followup-{APPROVED_PILOT}.json'))
        if marker!={'run':APPROVED_FOLLOWUP,'state':'CLAIMED'}:
            raise d.Stop('RECOVERY_PRIOR_MISMATCH')
    rows,keys,_=prior['naver']
    rows=list(rows); keys=set(keys)
    for ch in d.HOSTS:
        folder=company/'data'/ch/'raw'/'data02'/APPROVED_FOLLOWUP
        with d.windows_parent_guard(folder):
            d.verify_live_directory(folder,private=True)
            data,_,_=d.load_collection(folder,ch)
            index=d.strict_json(d.read_safe(folder/'index.json'))
            events=index['events']; actual={}
            for e in events: actual.setdefault(e['route'],Counter())[e['result']]+=1
            expected=(55,0,55,52,'SWEEP_FINISHED',None) if ch=='coupang' else (6,1,2,2,'STOPPED','CONSECUTIVE_FAILURES')
            observed=(index['calls'],index['auth_calls'],sum('file' in e for e in events),len(data),index['state'],index['stop_reason'])
            if (index['format_version']!=2 or index['call_limit']!=LIMIT or observed!=expected
                or actual!=RECOVERY_PRIOR_COUNTS[ch] or any(not e['attempted'] for e in events)):
                raise d.Stop('RECOVERY_PRIOR_MISMATCH')
            prior_keys=[request_key(e['route'],e.get('target'),e['params'],e.get('body')) for e in events]
            if len(set(prior_keys))!=len(events): raise d.Stop('RECOVERY_PRIOR_MISMATCH')
            if ch=='naver':
                if any(e.get('error')!='HTTP_403' or 'file' in e for e in events if e['result']=='FAILED'):
                    raise d.Stop('RECOVERY_PRIOR_MISMATCH')
                rows.extend(data)
                # Only the three observed failed permission requests are eligible
                # for a new attempt. Successful requests remain excluded.
                keys.update(k for k,e in zip(prior_keys,events) if e['result']!='FAILED')
    return rows,keys


def run_recovery(project,company,previous):
    if not RECOVERY_ENABLED: raise d.Stop('RECOVERY_NOT_AUTHORIZED')
    if previous!=APPROVED_FOLLOWUP: raise d.Stop('RECOVERY_PRIOR_MISMATCH')
    d.preflight(project,company)
    rows,keys=recovery_prior(company)
    creds=d.credentials(company,'naver')
    root=company/'data'/'naver'/'raw'/'data02'; run=uuid.uuid4().hex
    with d.windows_parent_guard(root):
        d.verify_live_directory(root,private=True)
        d.write_new(root/f'naver-recovery-{previous}.json',d.json_bytes({'run':run,'state':'CLAIMED'}))
        dest=root/run; dest.mkdir(mode=0o700); d.verify_live_directory(dest,private=True)
    print(json.dumps({'status':'NAVER_RECOVERY_STARTED','run':run}),flush=True)
    with d.windows_parent_guard(dest):
        d.verify_live_directory(dest,private=True)
        coll=NaverRecovery(d.Client('naver',creds,call_limit=RECOVERY_LIMIT),dest,rows,keys)
        try: coll.collect(datetime.now(d.KST))
        except d.Stop as exc:
            if str(exc) not in ('HTTP_401','HTTP_403','HTTP_429','INVALID_TOKEN','SIGNATURE_INPUT_INVALID','NETWORK_ERROR','BCRYPT_REQUIRED'): raise
            coll.halted=error_code(str(exc))
        d.load_collection(dest,'naver')
        return {'status':'NAVER_RECOVERY_ENDED_REVIEW_REQUIRED','run':run,'channels':{'naver':coll.summary()},'coupang_calls':0,'export_created':False}


def main(argv=None):
    p=argparse.ArgumentParser(); modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--plan',action='store_true'); modes.add_argument('--collect-followup',metavar='PILOT_RUN'); modes.add_argument('--inspect-pilot',metavar='PILOT_RUN')
    modes.add_argument('--naver-recovery',metavar='FOLLOWUP_RUN'); modes.add_argument('--inspect-recovery',metavar='FOLLOWUP_RUN'); modes.add_argument('--recovery-plan',action='store_true')
    for flag in ('--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account'):
        p.add_argument(flag,action='store_true')
    args=p.parse_args(argv)
    if args.recovery_plan:
        print(json.dumps({'status':'NAVER_RECOVERY_PLAN_ONLY','enabled':RECOVERY_ENABLED,'routes':{g:rs for g,rs in GROUPS['naver'].items() if g!='orders'},'limits':{'auth':1,'products':40,'policy':11},'calls_per_channel':RECOVERY_LIMIT,'coupang_calls':0,'live_calls':0,'export_enabled':False})); return 0
    if args.naver_recovery or args.inspect_recovery:
        if args.naver_recovery and not (RECOVERY_ENABLED and args.qa04_reviewed and args.allow_live_read and args.confirm_private_storage and args.confirm_same_account):
            print(json.dumps({'status':'BLOCKED','reason':'RECOVERY_NOT_AUTHORIZED','live_calls':0})); return 2
        try:
            if (args.naver_recovery or args.inspect_recovery)!=APPROVED_FOLLOWUP: raise d.Stop('RECOVERY_PRIOR_MISMATCH')
            if not args.confirm_private_storage: raise d.Stop('PRIVATE_STORAGE_CONFIRMATION_REQUIRED')
            project=Path(os.path.abspath(__file__)).parent.parent; company=project.parent/'CompanyData'
            if args.inspect_recovery:
                d.verify_live_directory(company)
                rows,_=recovery_prior(company)
                print(json.dumps({'status':'NAVER_RECOVERY_PRIOR_VERIFIED','saved_response_files_verified':75,'naver_usable_responses':len(rows),'live_calls':0,'export_created':False})); return 0
            print(json.dumps(run_recovery(project,company,args.naver_recovery))); return 0
        except d.Stop as exc:
            safe={'RECOVERY_PRIOR_MISMATCH','PRIVATE_STORAGE_CONFIRMATION_REQUIRED','RECOVERY_NOT_AUTHORIZED',
                  'INVALID_INDEX','RAW_CHANGED','UNEXPECTED_RAW_FILES','RESPONSE_STATE_MISMATCH',
                  'INVALID_ENVELOPE','INVALID_PILOT_INDEX','PILOT_APPROVED_COUNTS_MISMATCH',
                  'PILOT_ELIGIBILITY_MISMATCH','PILOT_SCOPE_MISMATCH','PILOT_DUPLICATE_RECORDS',
                  'WINDOWS_PATH_HANDLE_UNVERIFIED','WINDOWS_ACL_UNVERIFIED','WINDOWS_PRIVATE_ACL_UNVERIFIED',
                  'LIVE_WINDOWS_ONLY','DEPENDENCY_UNVERIFIED','UNSAFE_PATH'}
            print(json.dumps({'status':'BLOCKED','reason':str(exc) if str(exc) in safe else 'RECOVERY_LOCAL_OPERATION_FAILED','export_created':False})); return 2
        except (Exception,KeyboardInterrupt):
            print(json.dumps({'status':'BLOCKED','reason':'RECOVERY_LOCAL_OPERATION_FAILED','export_created':False})); return 2
    if args.plan:
        print(json.dumps({'status':'FOLLOWUP_PLAN_ONLY','enabled':FOLLOWUP_ENABLED,'limits':BUDGETS,'calls_per_channel':LIMIT,'routes':GROUPS,'live_calls':0,'export_enabled':False})); return 0
    if args.collect_followup and not (FOLLOWUP_ENABLED and args.qa04_reviewed and args.allow_live_read and args.confirm_private_storage and args.confirm_same_account):
        print(json.dumps({'status':'BLOCKED','reason':'FOLLOWUP_NOT_AUTHORIZED','live_calls':0})); return 2
    try:
        # Only the reviewed run may be inspected or executed via the operator CLI.
        # Low-level functions remain usable with independent synthetic fixtures.
        if (args.inspect_pilot or args.collect_followup)!=APPROVED_PILOT:
            if args.inspect_pilot and not args.confirm_private_storage: raise d.Stop('PRIVATE_STORAGE_CONFIRMATION_REQUIRED')
            raise d.Stop('PILOT_NOT_APPROVED')
        project=Path(os.path.abspath(__file__)).parent.parent; company=project.parent/'CompanyData'
        if args.inspect_pilot:
            if not args.confirm_private_storage: raise d.Stop('PRIVATE_STORAGE_CONFIRMATION_REQUIRED')
            d.verify_live_directory(company)
            prior=read_pilots(company,args.inspect_pilot)
            print(json.dumps({'status':'PILOT_REUSE_VERIFIED','channels':{ch:{'usable_responses':len(v[0]),'recorded_requests':len(v[1]),'failure_codes':v[2]} for ch,v in prior.items()},'live_calls':0,'export_created':False})); return 0
        print(json.dumps(run_live(project,company,args.collect_followup))); return 0
    except d.Stop as exc:
        # Only a fixed diagnostic vocabulary; never emit a raw exception or path.
        safe={'INVALID_RUN','INVALID_PILOT_INDEX','PILOT_SCOPE_MISMATCH','PILOT_VENDOR_MISMATCH',
              'PILOT_DUPLICATE_RECORDS','PILOT_ELIGIBILITY_MISMATCH','PILOT_APPROVED_COUNTS_MISMATCH','PILOT_NOT_APPROVED','INVALID_INDEX','RAW_CHANGED','UNEXPECTED_RAW_FILES',
              'INVALID_ENVELOPE','RESPONSE_STATE_MISMATCH','MISSING_RESPONSE',
              'PRIVATE_STORAGE_CONFIRMATION_REQUIRED','FOLLOWUP_NOT_AUTHORIZED',
              'WINDOWS_PATH_HANDLE_UNVERIFIED','WINDOWS_ACL_UNVERIFIED','WINDOWS_PRIVATE_ACL_UNVERIFIED',
              'LIVE_WINDOWS_ONLY','DEPENDENCY_UNVERIFIED','UNSAFE_PATH'}
        print(json.dumps({'status':'BLOCKED','reason':str(exc) if str(exc) in safe else 'LOCAL_OPERATION_FAILED','export_created':False})); return 2
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'status':'BLOCKED','reason':'LOCAL_OPERATION_FAILED','export_created':False})); return 2

if __name__=='__main__': raise SystemExit(main())
