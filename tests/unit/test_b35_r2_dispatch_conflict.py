"""S153-B35-CS-F01: synthetic default-path protection, resolution and replay.
All work uses the existing managed Pair, synthetic product master, and mock API.
No current-policy patch; only historical seed policy selected explicitly.
"""
import copy
import json
import unittest
from datetime import timedelta
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.channel_reads import Response
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical, _digest
from logistics_core._channel_capture_v3 import decode_capture_v3, _nv_dispatch_conflict
from test_b35_claim_stage_r2_protection import ManagedProtection as Fixture
from test_b35_claim_stage_r2_evidence import row
from test_b35d5_naver_ordinary import normal, changed
from test_b35d3_managed_channel_reads import DAY,NOW,scope
from test_b35d6_dynamic_details import window
from test_b35_ordinary_external import nv_shipped


def ordinary(item='3101',qty=9,**kwargs):
    x=normal(item,placeOrderStatus='OK',**kwargs)
    x['productOrder'].update(quantity=qty,initialQuantity=qty,remainQuantity=qty)
    return x


def partial():
    x=row(qty=9);x['productOrder'].update(quantity=23,initialQuantity=23,remainQuantity=14)
    return x


def conflicting(x):
    x=copy.deepcopy(x)
    x['delivery']={'deliveryMethod':'DELIVERY','deliveryCompany':'HANJIN','isWrongTrackingNumber':False,
        'trackingNumber':'000000000989','sendDate':(NOW-timedelta(hours=3)).isoformat(),
        'pickupDate':(NOW-timedelta(hours=2)).isoformat(),'deliveryStatus':'DELIVERING'}
    return x


class DispatchFields(unittest.TestCase):
    def test_only_substantive_fields_trigger_current_paid_conflict(self):
        for fields,expected in ((None,False),({},False),({'trackingNumber':'000000000001'},False),
          ({'deliveryStatus':'COLLECT_WAIT','trackingNumber':'000000000001'},False),
          ({'sendDate':None,'pickupDate':'','deliveryStatus':'COLLECT_REQUEST'},False),
          ({'sendDate':NOW.isoformat()},True),({'pickupDate':NOW.isoformat()},True),
          ({'deliveryStatus':'COLLECT_CARGO'},True),({'deliveryStatus':'DELIVERY_COMPLETION'},True),
          ({'deliveryStatus':'DELIVERING'},True),({'deliveryStatus':'DELIVERY_FAIL'},True)):
            with self.subTest(fields=fields):
                x=ordinary();x['delivery']=fields
                self.assertEqual(_nv_dispatch_conflict(x['productOrder'],x),expected)
        x=conflicting(ordinary());x['productOrder']['productOrderStatus']='DELIVERING'
        self.assertFalse(_nv_dispatch_conflict(x['productOrder'],x))


class ManagedDispatch(unittest.TestCase):
    setUp=Fixture.setUp
    good=Fixture.good
    domain=Fixture.domain
    shipment=Fixture.shipment
    start=Fixture.start
    def query(self,r,rows,details=(),offset=0,*,conditional=False):
        now=NOW+timedelta(seconds=offset);calls=[];batches=iter(details)
        ids=tuple(x['productOrder']['productOrderId'] for x in rows)
        scopes=(window(now),scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now)) if conditional else (scope('NV01','NV_DETAILS',ids=ids),)
        times=iter((now,now+timedelta(seconds=20),now+timedelta(seconds=21)))
        def transport(req):
            calls.append((req.stream,req.ids))
            if req.stream=='NV_CHANGED':
                ms=[]
                for x in rows:
                    o=x['productOrder'];m=changed(o['productOrderId'])['data']['lastChangeStatuses'][0]
                    m['productOrderStatus']=o['productOrderStatus']
                    if o.get('claimStatus')=='CANCEL_DONE':m.update(lastChangedType='CLAIM_COMPLETED',claimType='CANCEL',claimStatus='CANCEL_DONE',claimId=o['claimId'])
                    ms.append(m)
                body={'data':{'count':len(ms),'lastChangeStatuses':ms}}
            elif req.stream=='NV_CONDITIONAL':
                body={'data':{'contents':[{'content':x} for x in rows],'pagination':{'page':1,'hasNext':False}}}
            else:
                batch=rows if not conditional and len(calls)==1 else next(batches)
                body={'data':[x for x in batch if x['productOrder']['productOrderId'] in req.ids]}
            return Response(200,json.dumps(body).encode(),now+timedelta(seconds=len(calls)))
        q=self.good(r._acquire_channel_reads('NV01',DAY,scopes,transport,query_cutoff=now,clock=lambda:next(times),apply=True))
        return q,calls
    def states(self,r):return {s[3]:s[4] for s in self.domain(r)['shipments']}
    def context(self,r,item='3101'):
        return next(c for c in json.loads(self.domain(r)['order_coverage'][-1][7])['claim_stage_context'] if c['evidence']['item_key']==item)
    def close(self,r,q,item,tag,kind,n):
        target=self.shipment(r,item)[1]
        start=self.good(self.start(r,q,item,tag,kind));d=self.domain(r)
        o=flow._observation(next(i[4] for i in d['order_items'] if i[1]==item))
        self.assertEqual(json.loads(self.shipment(r,item)[6])['plan']['box_count'],n)
        result=self.good(r.execute('finish_close_cycle','CMD_DISPATCH_END_'+tag,start['after']['attempts'][0][0],'EVIDENCE_SYN',
            mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{(100 if item=="3101" else 200)+i:012d}') for i in range(1,n+1)),
            resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=q['after']['attempts'][-1][0]))
        return result
    def test_unresolved_partial_protects_both_closes_independent_p_then_current_f(self):
        good=partial();bad=conflicting(good);neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[bad,neighbor],[[bad]])
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102')),('NV_DETAILS',('3101',))])
            self.assertEqual(q['after']['work'][0][6],'PARTIAL');self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            c=self.context(r);self.assertEqual(c['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS');self.assertTrue(c['dispatch_conflict'])
            self.assertIsNone(next(i[4] for i in self.domain(r)['order_items'] if i[1]=='3101'))
            self.assertFalse(self.start(r,q,'3101','CONFLICT_P',WorkKind.P).ok)
            self.assertFalse(self.start(r,q,'3101','CONFLICT_F',WorkKind.F).ok)
            end=self.close(r,q,'3102','NEIGHBOR_P',WorkKind.P,2);self.assertEqual(end['after']['session'][0][3],'OPEN')
            before=self.domain(r);self.assertEqual(len(before['mock_box_tracking']),2)
            q,calls=self.query(r,[good,neighbor],offset=30)
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))]);self.assertEqual(self.states(r),{'3101':'OPEN','3102':'MOCK_COMPLETED'})
            self.assertFalse(self.context(r)['dispatch_conflict'])
            end=self.close(r,q,'3101','RECOVERED_F',WorkKind.F,4);self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),6);self.assertTrue(all(c in d['order_coverage'] for c in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_ordinary_current_detail_resolves_conflict_one_lookup(self):
        x=ordinary();bad=conflicting(x);neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[bad,neighbor],[[x]],conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'});self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertFalse(self.context(r)['dispatch_conflict']);d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_partial_current_detail_resolves_conflict_with_tracking_only(self):
        x=partial();bad=conflicting(x);x['delivery']={'trackingNumber':'000000000989'};neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[bad,neighbor],[[x]],conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'});self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.context(r)['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS');self.assertFalse(self.context(r)['dispatch_conflict'])
            end=self.close(r,q,'3101','PARTIAL_P',WorkKind.P,4);self.assertEqual(end['after']['session'][0][3],'OPEN')
            end=self.close(r,q,'3102','NEIGHBOR_F',WorkKind.F,2);self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),6)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_tracking_only_missing_optional_no_extra_lookup(self):
        x=ordinary();x['delivery']={'trackingNumber':'000000000989'};neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[x,neighbor],conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            self.assertFalse(self.context(r)['dispatch_conflict']);d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_conditional_unresolved_two_targeted_details_and_neighbor_f(self):
        x=conflicting(ordinary());neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[x,neighbor],[[x],[x]],conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',)),('NV_DETAILS',('3101',))])
            self.assertEqual(q['after']['work'][0][6],'PARTIAL');self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            self.assertFalse(self.start(r,q,'3101','UNRESOLVED_P').ok)
            end=self.close(r,q,'3102','NEIGHBOR_F',WorkKind.F,2);self.assertEqual(end['after']['session'][0][3],'OPEN')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),2)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_current_shipping_detail_uses_existing_external_reconciliation(self):
        x=ordinary();neighbor=ordinary('3102',qty=5);shipped=nv_shipped('3101');shipped['productOrder'].update(quantity=9,initialQuantity=9,remainQuantity=9)
        with pr._open_workflow(self.ref) as r:
            self.query(r,[x,neighbor]);before=self.domain(r)
            q,calls=self.query(r,[conflicting(x),neighbor],[[shipped]],30,conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',()),('NV_DETAILS',('3101',))])
            self.assertEqual(self.shipment(r,'3101')[4:6],('RECONCILE','EXTERNAL_SHIPMENT_RECONCILED'))
            self.assertFalse(self.start(r,q,'3101','EXTERNAL_DUP').ok);self.assertFalse(self.domain(r)['mock_box_tracking'])
            end=self.close(r,q,'3102','EXTERNAL_NEIGHBOR',WorkKind.F,2);self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),2);self.assertTrue(all(c in d['order_coverage'] for c in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_frozen_dispatch_conflict_preserves_owner(self):
        x=ordinary();neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,_=self.query(r,[x,neighbor]);start=self.good(self.start(r,q,'3101','OWNER'))
            self.good(r.execute('pause','CMD_DISPATCH_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            before=self.domain(r);owner=self.shipment(r,'3101');bad=conflicting(x)
            q,_=self.query(r,[bad,neighbor],[[bad]],30);held=self.shipment(r,'3101')
            self.assertEqual(held[4],'FROZEN_HELD');self.assertEqual(held[6:],owner[6:])
            self.assertEqual(next(i[4] for i in self.domain(r)['order_items'] if i[1]=='3101'),next(i[4] for i in before['order_items'] if i[1]=='3101'))
            self.assertFalse(self.start(r,q,'3101','FROZEN_DUP').ok)
            end=self.close(r,q,'3102','FROZEN_NEIGHBOR',WorkKind.P,2);self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_legacy_raw_history_root_unchanged_and_rehashed_dispatch_flag_rejected(self):
        x=ordinary();neighbor=ordinary('3102',qty=5);bad=conflicting(x)
        with pr._open_workflow(self.ref) as r:
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',ac._NV_CLAIM_HISTORY_POLICY):
                self.query(r,[x,neighbor]);before=self.domain(r)
            original=r.execute;rejected=[]
            def intercept(action,key,*args,**kw):
                if action=='finish_query_cycle':
                    root=copy.deepcopy(kw['capture_v3']);self.assertEqual(root['raw']['normalization_policy'],ac._NV_DISPATCH_POLICY)
                    for e in root['raw_facts']['claim_stages'].values(): e['dispatch_conflict']=False
                    text=_canonical(root);sha=_digest(text);cap=decode_capture_v3(text,sha)
                    result=original(action,'CMD_DISPATCH_FORGED',*args,**dict(kw,capture_v3=root,capture_sha256=sha,
                        batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),kw['batch']['start_position'])))
                    self.assertFalse(result.ok);rejected.append(1)
                return original(action,key,*args,**kw)
            with patch.object(r,'execute',side_effect=intercept):q,_=self.query(r,[bad,neighbor],[[bad]],30)
            self.assertEqual(rejected,[1]);self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            d=self.domain(r);self.assertTrue(all(c in d['order_coverage'] for c in before['order_coverage']))
            self.assertNotIn('dispatch_conflict',json.loads(before['order_coverage'][-1][7])['claim_stage_context'][0])
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

if __name__=='__main__': unittest.main()
