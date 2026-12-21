"""Schema7 confirmed NV cancellation through existing raw-backed Q, no live API."""
import json
import unittest
from copy import deepcopy
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import _NV_CANCEL_POLICY, _NV_ORDINARY_POLICY
from logistics_core._channel_capture_v3 import _raw_facts
from logistics_core.channel_reads import NaverReads, Response
from logistics_core.identifiers import WorkKind
from test_b35_channel_reads import Fake
from test_b35d3_managed_channel_reads import scope, NOW, DAY
from test_b35d5_naver_ordinary import normal, changed
from test_b35d6_dynamic_details import window
from test_b35f01_a2_managed_provenance import ManagedProvenance as fixture


def cancelled(item='101', remain=7, *, receipt='7777', qty=6, modern=True, **kw):
    row=normal(item,productOrderStatus='PAYED' if remain else 'CANCELED',
        claimType='CANCEL',claimStatus='CANCEL_DONE',claimId=receipt,remainQuantity=remain,**kw)
    detail=dict(claimId=receipt,claimStatus='CANCEL_DONE',requestQuantity=qty)
    if modern:
        row['currentClaim']={'cancel':detail}
        row['completedClaims']=[dict(detail,claimType='CANCEL')]
    else: row['cancel']=detail
    return row


def fact(row,policy=_NV_CANCEL_POLICY):
    k=row['productOrder']['productOrderId']
    result=NaverReads('NV01',Fake({'data':[row]})).details((k,))
    _,cs,routes=_raw_facts('NV01',(('D',result),),policy)
    return cs[0].observation,routes[k]


class CancelFacts(unittest.TestCase):
    def test_partial_and_full_both_envelopes(self):
        for modern in (True,False):
            for remain,qty,expected in ((7,6,'PARTIAL_COMPLETED'),(0,13,'FULL_COMPLETED')):
                with self.subTest(modern=modern,remain=remain):
                    o,route=fact(cancelled(remain=remain,qty=qty,modern=modern))
                    self.assertEqual((o.initial_quantity,o.remaining_quantity,o.claim,route),(13,remain,expected,'HANJIN'))
                    self.assertEqual(o.status,'PAID' if remain else 'CANCELLED')
    def test_prior_policy_unchanged(self):
        self.assertEqual(fact(cancelled(),_NV_ORDINARY_POLICY)[0].claim,'UNKNOWN')
        self.assertEqual(fact(normal(),_NV_CANCEL_POLICY),fact(normal(),_NV_ORDINARY_POLICY))
    def test_cumulative_history_never_deducted_twice(self):
        row=cancelled(receipt='7778',qty=2)
        row['completedClaims'].append(dict(claimId='7777',claimType='CANCEL',claimStatus='CANCEL_DONE',requestQuantity=4))
        row['completedClaims'].append(deepcopy(row['completedClaims'][0]))
        self.assertEqual(fact(row)[0].remaining_quantity,7)
        row['completedClaims'].append(dict(claimId='7779',claimType='CANCEL',claimStatus='CANCEL_DONE',requestQuantity=1))
        self.assertEqual(fact(row)[0].claim,'UNKNOWN')
    def test_bad_evidence_not_a_cancellation(self):
        mutations=[lambda x:x['productOrder'].update(claimStatus='CANCELING'),
                   lambda x:x['productOrder'].update(placeOrderStatus='OK'),
                   lambda x:x['productOrder'].update(remainQuantity=True),
                   lambda x:x['productOrder'].update(logisticsDirectContracted=0),
                   lambda x:x['productOrder'].update(productOrderStatus='CANCELED'),
                   lambda x:x['currentClaim']['cancel'].update(claimId='7779'),
                   lambda x:x['currentClaim']['cancel'].update(requestQuantity=7),
                   lambda x:x['currentClaim'].update(exchange={'claimId':'7779'}),
                   lambda x:x['completedClaims'][0].update(claimType='RETURN'),
                   lambda x:x.update(cancel=dict(claimId='7777',claimStatus='CANCEL_REQUEST',requestQuantity=6)),
                   lambda x:x['productOrder'].update(initialQuantity=10**30)]
        for i,mutate in enumerate(mutations):
            with self.subTest(i=i):
                row=cancelled();mutate(row);self.assertEqual(fact(row)[0].claim,'UNKNOWN')


class ManagedCancel(unittest.TestCase):
    setUp=fixture.setUp
    good=fixture.good
    def domain(self,r): return self.good(r.order_view('NV01'))
    def acquire(self,r,rows,offset=0,*,discovery=False,conditional=False):
        now=NOW+timedelta(seconds=offset)
        ids=tuple(x['productOrder']['productOrderId'] for x in rows)
        scopes=(window(now),) if discovery else (scope('NV01','NV_DETAILS',ids=ids),)
        if conditional: scopes+= (scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now),)
        calls=[];times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        def transport(req):
            calls.append((req.stream,req.ids))
            if req.stream=='NV_CHANGED':
                ms=[]
                for x in rows:
                    o=x['productOrder']; m=changed(o['productOrderId'])['data']['lastChangeStatuses'][0]
                    if o.get('claimStatus')=='CANCEL_DONE':
                        m.update(lastChangedType='CLAIM_COMPLETED',productOrderStatus=o['productOrderStatus'],claimType='CANCEL',claimStatus='CANCEL_DONE',claimId=o['claimId'])
                    ms.append(m)
                data={'data':{'count':len(ms),'lastChangeStatuses':ms}}
            elif req.stream=='NV_CONDITIONAL': data={'data':{'contents':[{'content':x} for x in rows],'pagination':{'page':1,'hasNext':False}}}
            else: data={'data':[x for x in rows if x['productOrder']['productOrderId'] in req.ids]}
            return Response(200,json.dumps(data).encode(),now+timedelta(seconds=1))
        return self.good(r._acquire_channel_reads('NV01',DAY,scopes,transport,query_cutoff=now,clock=lambda:next(times),apply=True)),calls
    def test_partial_current_reuse_repeat_and_final_close(self):
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,[normal()])
            q,calls=self.acquire(r,[cancelled()],10,discovery=True,conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())])
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
            q,_=self.acquire(r,[cancelled()],20,discovery=True)
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            e=q['after']['attempts'][-1][0];t=d['shipments'][0][1]
            start=self.good(r.execute('start_close','CMD_NV_CAN_F','NV01',DAY,WorkKind.F,(t,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_NV_CAN_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,t,i,f'{i:012d}') for i in (1,2)),
                resolutions={t:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');last=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),last)
    def test_full_cancel_removes_unshipped_demand_without_address(self):
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,[normal()]);row=cancelled(remain=0,qty=13)
            for k in ('shippingAddress','sellerProductCode','expectedDeliveryMethod','expectedDeliveryCompany'): row['productOrder'].pop(k,None)
            q,_=self.acquire(r,[row],10,discovery=True)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);self.assertEqual(d['shipments'][0][4],'EXCLUDED');self.assertIsNone(d['shipments'][0][6])
            o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,0))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_pending_does_not_block_independent_and_current_completed_releases(self):
        row=cancelled();row['productOrder']['claimStatus']='CANCEL_REQUEST';row['productOrder']['remainQuantity']=13
        row['currentClaim']['cancel']['claimStatus']='CANCEL_REQUEST';row.pop('completedClaims')
        with pr._open_workflow(self.ref) as r:
            q,_=self.acquire(r,[row,normal('102')]);self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            self.assertEqual([s[3] for s in self.domain(r)['shipments'] if s[4]=='OPEN'],['102'])
            q,_=self.acquire(r,[cancelled(),normal('102')],10)
            d=self.domain(r);self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({s[3]:json.loads(s[6])['plan']['box_count'] for s in d['shipments'] if s[4]=='OPEN'},{'101':2,'102':4})
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
