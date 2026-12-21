"""DATA-02C fixed-path, value-free business structure probe; no export files.
Candidate for limited independent review. Never run a collector or load secrets.
"""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path

import prepare_data02 as d
import data02_followup as f
import data02_structure_probe as p

# Public-document and existing-code candidate paths, not full response schemas.
# All labels are constants. The raw JSON never supplies an output key or value.
def paths(prefix, fields):
    return tuple(f'{prefix}.{key}' if prefix else key for key in fields.split())

C_ORDER='shipmentBoxId orderId status orderedAt paidAt deliveryCompanyCode invoiceNumber shippingPrice deliveryMethod splitShipping preSplitShipped'
C_ITEM='vendorItemId sellerProductId sellerProductItemId productId externalVendorSkuCode sellerProductName sellerProductItemName vendorItemName shippingCount holdCountForCancel cancelCount orderQuantity'
C_PRODUCT='sellerProductId sellerProductName deliveryMethod deliveryCompanyCode deliveryChargeType unionDeliveryType remoteAreaDeliverable'
C_OPTION='vendorItemId sellerProductItemId itemId itemName externalVendorSku externalVendorSkuCode'
C_CLAIM='receiptId receiptType receiptStatus cancelId cancelType exchangeId exchangeStatus orderId shipmentBoxId releaseStopStatus returnDeliveryId refundDeliveryDuty'
N_ORDER='productOrderId productOrderStatus placeOrderStatus productId originalProductId groupProductId sellerProductCode optionCode optionManageCode productName productOption quantity claimType claimStatus deliveryFeeType deliveryFeePayType deliveryFeeAmount packageNumber shippingDueDate'
N_DELIVERY='deliveryCompany deliveryMethod trackingNumber deliveryStatus sendDate'
N_CLAIM='claimStatus claimRequestDate claimCompletedDate claimType claimQuantity'
N_PRODUCT='originProductNo channelProductNo groupProductNo name leafCategoryId sellerManagementCode sellerProductCode'
N_OPTION='id optionCombinationId optionName1 optionName2 optionName3 optionValue optionName sellerManagerCode sellerManagementCode optionManageCode'
N_POLICY='deliveryType deliveryAttributeType deliveryCompany deliveryBundleGroupUsable deliveryBundleGroupId deliveryFee deliveryFee.deliveryFeeType claimDeliveryInfo'

P={}
for r in ('c_daily','c_minute','c_shipment','c_order'):
    base='data' if r=='c_shipment' else 'data.[]'
    P[r]=(base,base+'.orderItems',base+'.orderItems.[]')+paths(base,C_ORDER)+paths(base+'.orderItems.[]',C_ITEM)
P['c_history']=('data','data.shipmentBoxId','data.details','data.details.[]')+paths('data.details.[]','deliveryStatus deliveryStatusDesc updatedAt')
for r in ('c_returns','c_return','c_withdraw','c_withdraw_ids','c_exchange'):
    P[r]=('data','data.[]')+paths('data.[]',C_CLAIM+' returnItems returnItems.[] returnItems.[].vendorItemId returnItems.[].quantity orderItems orderItems.[].vendorItemId orderItems.[].cancelCount exchangeItemDtoV1s exchangeItemDtoV1s.[].vendorItemId')
for r in ('c_products','c_product','c_partial','c_summary'):
    base='data.[]' if r in ('c_products','c_summary') else 'data'
    P[r]=(base,base+'.items',base+'.items.[]')+paths(base,C_PRODUCT+' '+C_OPTION)+paths(base+'.items.[]',C_OPTION)
for r,base in (('n_conditional','data.contents.[].content'),('n_details','data.[]')):
    P[r]=(base,base+'.order',base+'.productOrder',base+'.delivery',base+'.currentClaim')+paths(base+'.order','orderId orderDate paymentDate')+paths(base+'.productOrder',N_ORDER)+paths(base+'.delivery',N_DELIVERY)
    P[r]+=paths(base+'.productOrder','standardPurchaseOptions standardPurchaseOptions.[] standardPurchaseOptions.[].optionId standardPurchaseOptions.[].valueName')
    for claim in ('cancel','return','exchange'):
        P[r]+=paths(base+'.currentClaim.'+claim,N_CLAIM)
P['n_conditional']+=('data.contents','data.contents.[].productOrderId')
P['n_changed']=('data.lastChangeStatuses','data.lastChangeStatuses.[]')+paths('data.lastChangeStatuses.[]','orderId productOrderId productOrderStatus lastChangedType lastChangedDate claimType claimStatus')
P['n_order_ids']=('data','data.[]')
P['n_products']=('contents','contents.[]','contents.[].channelProducts','contents.[].channelProducts.[]')+paths('contents.[]',N_PRODUCT)+paths('contents.[].channelProducts.[]',N_PRODUCT+' deliveryAttributeType')
for r in ('n_origin','n_channel'):
    base='originProduct'
    P[r]=(base,'smartstoreChannelProduct','windowChannelProduct')+paths(base,N_PRODUCT)+paths('smartstoreChannelProduct','channelProductNo channelProductName')+paths('windowChannelProduct','channelProductNo')
    P[r]+=paths(base+'.deliveryInfo',N_POLICY)+paths(base+'.detailAttribute.sellerCodeInfo','sellerManagementCode sellerBarcode sellerCustomCode1 sellerCustomCode2')
    for name in ('optionCombinations','optionSimple','optionStandards'):
        prefix=base+'.detailAttribute.optionInfo.'+name
        P[r]+=(prefix,prefix+'.[]')+paths(prefix+'.[]',N_OPTION)
P['n_group']=('groupProduct','specificProducts','specificProducts.[]','groupProduct.specificProducts','groupProduct.specificProducts.[]')+paths('groupProduct',N_PRODUCT)+paths('groupProduct.deliveryInfo',N_POLICY)
for prefix in ('specificProducts.[]','groupProduct.specificProducts.[]'):
    P['n_group']+=paths(prefix,N_PRODUCT+' productName standardPurchaseOptions standardPurchaseOptions.[] standardPurchaseOptions.[].optionId standardPurchaseOptions.[].valueName')+paths(prefix+'.sellerCodeInfo','sellerManagementCode')
P['n_bundle']=('deliveryBundleGroup',)+paths('deliveryBundleGroup','deliveryBundleGroupId deliveryBundleGroupName')
P['n_guides']=('useOptionYn','optionGuides','optionGuides.[]','optionGuides.[].guideId','optionGuides.[].standardPurchaseOptions','optionGuides.[].standardPurchaseOptions.[].optionId','optionGuides.[].standardPurchaseOptions.[].optionName')
P['n_standard']=('useStandardOption','standardOptionCategoryGroups','standardOptionCategoryGroups.[]','standardOptionCategoryGroups.[].optionSetRequired','standardOptionCategoryGroups.[].attributeId','standardOptionCategoryGroups.[].standardOptionAttributes','standardOptionCategoryGroups.[].standardOptionAttributes.[].attributeValueId')
P['n_carriers']=('$','[]','returnDeliveryCompanies','returnDeliveryCompanies.[]')+paths('returnDeliveryCompanies.[]','id name returnDeliveryCompany')+paths('[]','id name returnDeliveryCompany')
P={r:tuple(dict.fromkeys(v)) for r,v in P.items()}

# Explicit local comparisons only. IDs compared as exact decimal text (str/int);
# seller codes as exact nonempty strings. No case folding, numeric SKU coercion,
# identity mapping, per-record topology, actual counts or hashes are output.
CO=tuple((r,'data.orderItems.[]' if r=='c_shipment' else 'data.[].orderItems.[]') for r in ('c_daily','c_minute','c_shipment','c_order'))
NO=(('n_conditional','data.contents.[].content.productOrder'),('n_details','data.[].productOrder'))
CP=tuple((r,'data.items.[]') for r in ('c_product','c_partial'))
NP=(('n_products','contents.[].channelProducts.[]'),)
JOINS={
 'c_order_option_to_product_option': (False,tuple((r,s+'.vendorItemId') for r,s in CO),tuple((r,s+'.vendorItemId') for r,s in CP)),
 'c_order_sku_to_product_sku': (True,tuple((r,s+'.externalVendorSkuCode') for r,s in CO),tuple((r,s+'.externalVendorSku') for r,s in CP)),
 'n_order_channel_to_product_list': (False,tuple((r,s+'.productId') for r,s in NO),tuple((r,s+'.channelProductNo') for r,s in NP)),
 'n_order_origin_to_product_list': (False,tuple((r,s+'.originalProductId') for r,s in NO),(('n_products','contents.[].originProductNo'),)),
 'n_order_group_to_product_list': (False,tuple((r,s+'.groupProductId') for r,s in NO),(('n_products','contents.[].groupProductNo'),)),
 'n_order_seller_code_to_list_management_code_candidate': (True,tuple((r,s+'.sellerProductCode') for r,s in NO),tuple((r,s+'.sellerManagementCode') for r,s in NP)),
}

FOLDERS=(('coupang',f.APPROVED_PILOT),('naver',f.APPROVED_PILOT),('coupang',f.APPROVED_FOLLOWUP),('naver',f.APPROVED_FOLLOWUP),('naver',p.RECOVERY_RUN))

def summarize(rows):
    types={r:{path:set() for path in P[r]} for r in P}
    seen=Counter(); empty_standard=False; nonempty_standard=False
    pairs={name:(set(),set()) for name in JOINS}
    for route,obj in rows:
        if route not in P: raise d.Stop('UNEXPECTED_ROUTE')
        seen[route]+=1
        if route=='n_standard' and type(obj) is dict:
            empty_standard |= not obj; nonempty_standard |= bool(obj)
        for path in P[route]:
            types[route][path].update(p.TYPES[type(v)] for v in p.nodes(obj,path))
        for name,(sku,src,dst) in JOINS.items():
            for spec,values in zip((src,dst),pairs[name]):
                for r,path in spec:
                    if route!=r: continue
                    for v in p.nodes(obj,path):
                        if sku:
                            if type(v) is str and v: values.add(v)
                        elif type(v) in (int,str) and d.ID_RE.fullmatch(str(v)) and int(v)>0:
                            values.add(str(v))
    matches={}
    for name,(a,b) in pairs.items():
        matches[name]=('NO_SOURCE' if not a else 'NO_TARGET' if not b else 'NO_MATCH' if not a&b else 'ALL_OBSERVED_SOURCE_MATCH' if a<=b else 'SOME_MATCH')
    return {'routes':{r:{'observed':bool(seen[r]),'types':{path:sorted(v) for path,v in fields.items() if v}} for r,fields in types.items()},
            'candidate_matches':matches,'n_standard_root_empty_observed':empty_standard,'n_standard_root_nonempty_observed':nonempty_standard}


def approved_snapshot(ch,run,collection):
    """Check the approved-run contract against the SAME validated index/rows."""
    eligible,_,_=collection
    index=collection.index
    events=index['events']; counts={}
    for event in events:
        counts.setdefault(event['route'],Counter())[event['result']]+=1
    if run==p.RECOVERY_RUN:
        p.check_recovery(index,len(eligible))
        return
    if index['format_version']!=2 or any(not e['attempted'] for e in events):
        raise d.Stop('APPROVED_INDEX_MISMATCH')
    keys=[f.request_key(e['route'],e.get('target'),e['params'],e.get('body')) for e in events]
    if len(keys)!=len(set(keys)): raise d.Stop('APPROVED_INDEX_MISMATCH')
    saved=sum('file' in e for e in events)
    if run==f.APPROVED_PILOT:
        errors=Counter(f.error_code(e.get('error')) for e in events if e['result']=='FAILED')
        if (index['call_limit']!=d.PILOT_CALLS or index['calls']!=10 or
            index['auth_calls']!=(0 if ch=='coupang' else 1) or
            saved!=9 or len(eligible)!=9 or len(events)!=(10 if ch=='coupang' else 9) or
            counts!=f.APPROVED_COUNTS[ch] or errors!=f.APPROVED_ERRORS[ch] or
            index['state']!='STOPPED' or index['stop_reason']!='BUDGET_EXHAUSTED' or
            index['bounded_limit_observed'] is not True or
            (ch=='coupang' and len({e['vendor'] for e in events})!=1)):
            raise d.Stop('PILOT_APPROVED_COUNTS_MISMATCH')
    elif run==f.APPROVED_FOLLOWUP:
        expected=(55,0,55,52,'SWEEP_FINISHED',None) if ch=='coupang' else (6,1,2,2,'STOPPED','CONSECUTIVE_FAILURES')
        actual=(index['calls'],index['auth_calls'],saved,len(eligible),index['state'],index['stop_reason'])
        if (index['call_limit']!=f.LIMIT or actual!=expected or counts!=f.RECOVERY_PRIOR_COUNTS[ch] or
            (ch=='naver' and any(e.get('error')!='HTTP_403' or 'file' in e for e in events if e['result']=='FAILED'))):
            raise d.Stop('FOLLOWUP_COUNTS_MISMATCH')
    else:
        raise d.Stop('UNEXPECTED_RUN')


def verified_rows(company):
    # Preliminary marker and approved-run checks retained. The actual analysis
    # independently uses only each loader's verified index and eligible objects.
    baseline=p.inspect(company)
    files=set(); mismatches=Counter()
    for ch,run in FOLDERS:
        folder=company/'data'/ch/'raw'/'data02'/run
        with d.windows_parent_guard(folder):
            d.verify_live_directory(folder,private=True)
            collection=d.load_collection(folder,ch)
            approved_snapshot(ch,run,collection)
            # Detect a changed index after validation; never parse a second
            # index or use it to choose the files. Reuse eligible parsed objects.
            if hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()!=collection.index_sha256:
                raise d.Stop('INDEX_CHANGED')
            eligible=iter(collection[0])
            for event in collection.index['events']:
                if 'file' not in event: continue
                route=event['route']; state=event['result']
                if route not in P or d.ROUTES[route][0]!=ch: raise d.Stop('UNEXPECTED_ROUTE')
                identity=(ch,run,event['file'])
                if identity in files: raise d.Stop('DUPLICATE_RESPONSE')
                files.add(identity)
                if state=='UNEXPECTED_ENVELOPE':
                    # The legacy loader excludes this state from eligible rows.
                    # Read only the already-validated file, requiring identical
                    # bytes (SHA-256) and identical response classification.
                    raw=d.read_safe(folder/event['file'])
                    if hashlib.sha256(raw).hexdigest()!=event['sha256']: raise d.Stop('RAW_CHANGED')
                    obj=d.strict_json(raw)
                    if d.response_state(route,obj)!=state: raise d.Stop('RESPONSE_STATE_MISMATCH')
                    mismatches[route]+=1
                elif state in ('RECEIVED','EMPTY'):
                    row=next(eligible,None)
                    if row is None or row[:2]!=(ch,route): raise d.Stop('VERIFIED_ROW_MISMATCH')
                    obj=row[2]
                else:
                    raise d.Stop('UNEXPECTED_STATE')
                yield route,obj
            if next(eligible,None) is not None: raise d.Stop('VERIFIED_ROW_MISMATCH')
            # A later change cannot affect the in-memory snapshot but is a
            # reason to withhold the analysis rather than report stale success.
            if hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()!=collection.index_sha256:
                raise d.Stop('INDEX_CHANGED')
    if len(files)!=126 or mismatches!={'c_history':3,'n_standard':5} or baseline['saved_response_files_verified']!=126:
        raise d.Stop('COUNTS_MISMATCH')


def inspect(company):
    return {'status':'DATA02_BUSINESS_PROBE_OK','saved_response_files_verified':126,'normal_or_empty':118,'unexpected_envelopes':8,**summarize(verified_rows(company)),'live_calls':0,'export_created':False,'report_written':False}


def verify_code(project):
    p.verify_code(project)
    path=project/'scripts'/'data02_structure_probe.py'
    if Path(p.__file__).resolve()!=path.resolve() or hashlib.sha256(path.read_bytes()).hexdigest()!='daafd00e72ed4765f8795ca45f0b1b87c2d2734dd35b2a2ea559f412d6e2f5b1':
        raise d.Stop('PROBE_HASH_MISMATCH')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',action='store_true')
    parser.add_argument('--confirm-private-storage',action='store_true')
    args=parser.parse_args(argv)
    if args.plan:
        print(json.dumps({'status':'DATA02_BUSINESS_PLAN_ONLY','routes':len(P),'candidate_paths':sum(map(len,P.values())),'candidate_joins':len(JOINS),'live_calls':0,'export_created':False,'report_written':False})); return 0
    stage='PRIVATE_STORAGE_CONFIRMATION'
    try:
        if not args.confirm_private_storage: raise d.Stop('CONFIRMATION_REQUIRED')
        project=Path(__file__).absolute().parent.parent
        stage='SOURCE_VERIFICATION'; verify_code(project)
        stage='LOCAL_BUSINESS_PROBE'; result=inspect(project.parent/'CompanyData')
        # No raw data or exceptions on stdout. Output contains aggregate schema
        # observations only; external transfer remains subject to review.
        print(json.dumps(result,ensure_ascii=True,separators=(',',':')))
    except (Exception,KeyboardInterrupt):
        print(json.dumps({'status':'BLOCKED','stage':stage,'live_calls':0,'export_created':False,'report_written':False})); return 2
    return 0

if __name__=='__main__': raise SystemExit(main())
