"""Managed NV raw contract: ordinary confirmed facts only, no live requests."""
import json
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.channel_reads import Response
from logistics_core.identifiers import WorkKind
from logistics_core._channel_capture_v3 import _raw_facts, _NV_ORDINARY_POLICY
from logistics_core.channel_reads import NaverReads
from test_b35d3_managed_channel_reads import scope,NOW,DAY
from test_b35c_channel_observations import nv_row
from test_b35_channel_reads import Fake
import test_data04_b3_schema6_managed_integration as fixture


def normal(item='101',**kw):
    p=dict(sellerProductCode='SYN-ONE',shippingAddress={'name':'SYN CUSTOMER','baseAddress':'SYN ADDRESS'},
           expectedDeliveryMethod='DELIVERY',expectedDeliveryCompany='HANJIN')
    p.update(kw)
    return nv_row(item=item,**p)


def changed(item='101',**kw):
    row=dict(orderId='901',productOrderId=item,productOrderStatus='PAYED',lastChangedType='PAYED',lastChangedDate=NOW.isoformat(timespec='milliseconds'))
    row.update(kw)
    return {'data':{'count':1,'lastChangeStatuses':[row]}}

class ManagedNaverOrdinary(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def query(self,r,rows,*,offset=0,marker=None,legacy=False):
        now=NOW+timedelta(seconds=offset)
        ids=tuple(x['productOrder']['productOrderId'] for x in rows)
        scopes=(scope('NV01','NV_DETAILS',ids=ids),)
        if marker is not None: scopes=(scope('NV01','NV_CHANGED',lower=NOW-timedelta(hours=1),upper=NOW),)+scopes
        times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        def read(req):
            result=marker if req.stream=='NV_CHANGED' else {'data':rows}
            return Response(200,json.dumps(result).encode(),now+timedelta(seconds=1))
        return self.good(r._acquire_channel_reads('NV01',DAY,scopes,read,query_cutoff=NOW,clock=lambda:next(times),apply=True,nv_ordinary=not legacy))
    def domain(self,r): return self.good(r.order_view('NV01'))
    def test_normal_changed_detail_and_confirmation_update_then_close(self):
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,[normal()],marker=changed())
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.confirmation,o.remaining_quantity),(1,'NO',13))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],4)
            q=self.query(r,[normal(placeOrderStatus='OK')],offset=10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.confirmation,o.remaining_quantity),(2,'YES',13))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],4)
            e=q['after']['attempts'][-1][0];target=d['shipments'][0][1]
            start=self.good(r.execute('start_close','CMD_NV_F','NV01',DAY,WorkKind.F,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_NV_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in range(1,5)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');last=self.domain(r)
        with pr._open_workflow(self.ref) as r: self.assertEqual(self.domain(r),last)
    def test_old_policy_replay_and_new_ordinary(self):
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,[normal('101')],legacy=True)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
        with pr._open_workflow(self.ref) as r:
            d=self.domain(r);self.assertFalse(any(s[4]=='OPEN' for s in d['shipments']))
    def test_claim_scope_does_not_block_independent_ordinary(self):
        bad=normal('102',claimType='CANCEL',remainQuantity=7)
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,[normal('101'),bad]);self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            d=self.domain(r); self.assertEqual(len([s for s in d['shipments'] if s[4]=='OPEN']),1)
            self.assertTrue(any(flow._observation(x[3]).item_key=='101' and flow._observation(x[3]).remaining_quantity==13 for x in d['order_items'] if x[3]))
    def test_changed_conflicting_status_is_not_success(self):
        with pr._open_workflow(self.ref) as r:
            q=self.query(r,[normal()],marker=changed(productOrderStatus='CANCELED',lastChangedType='CANCEL_DONE'))
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            self.assertFalse(any(s[4]=='OPEN' for s in self.domain(r)['shipments']))

    def test_day_start_v3_partial_cross_day_handoff_and_no_duplicate_read(self):
        details=scope('NV01','NV_DETAILS',ids=('101',))
        with pr._open_workflow(self.ref) as r:
            times=iter((NOW,NOW+timedelta(seconds=3),NOW+timedelta(seconds=4)))
            failed=r._day_start_channel_reads('NV01',DAY,(details,),lambda req:Response(503,b'{}',NOW+timedelta(seconds=1)),
                query_cutoff=NOW,clock=lambda:next(times))
            self.assertEqual(failed.status,'OPEN_PARTIAL',failed)
            self.assertEqual(len(failed.applied_commands),2)
            self.assertEqual(self.domain(r)['order_coverage'][-1][5],'PARTIAL')
        later=NOW+timedelta(days=1);day=DAY+timedelta(days=1)
        change_scope=scope('NV01','NV_CHANGED',lower=later-timedelta(hours=1),upper=later)
        calls=[]
        def read(req):
            calls.append((req.stream,req.ids))
            payload={'data':{'count':0,'lastChangeStatuses':[]}} if req.stream=='NV_CHANGED' else {'data':[normal()]}
            return Response(200,json.dumps(payload).encode(),later+timedelta(seconds=1))
        with pr._open_workflow(self.ref) as r:
            times=iter((later,later+timedelta(seconds=3),later+timedelta(seconds=4)))
            success=r._day_start_channel_reads('NV01',day,(change_scope,),read,query_cutoff=later,clock=lambda:next(times))
            self.assertEqual(success.status,'OPENED',success)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_DETAILS',('101',))])
            v=self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))
            self.assertEqual([(s[2],s[3]) for s in v['sessions']],[(DAY.isoformat(),'CLOSED'),(day.isoformat(),'OPEN')])
            self.assertFalse(any(w[2]==DAY.isoformat() for w in v['pending_works']))
            self.assertEqual(len(success.applied_commands),4)
            def forbidden(*args): raise AssertionError('duplicate API call')
            again=r._day_start_channel_reads('NV01',day,(change_scope,),forbidden,query_cutoff=later+timedelta(seconds=10),clock=forbidden)
            self.assertEqual(again.status,'ALREADY_OPEN',again)
            self.assertEqual(again.applied_commands,())
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))['query_read_context'].required_scopes,())


class NaverPolicyFacts(unittest.TestCase):
    def fact(self,row,policy=_NV_ORDINARY_POLICY):
        result=NaverReads('NV01',Fake({'data':[row]})).details(('101',))
        inv,candidates,routes=_raw_facts('NV01',(('d',result),),policy)
        return candidates[0].observation,routes['101']
    def test_no_carrier_guess_and_no_claim_guess(self):
        for row in (normal(expectedDeliveryCompany='CJGLS'),normal(expectedDeliveryMethod='DIRECT_DELIVERY')):
            self.assertEqual(self.fact(row)[1],'UNKNOWN')
        for row in (normal(remainQuantity=7),normal(claimStatus='CANCELING'),normal(logisticsDirectContracted=True)):
            self.assertEqual(self.fact(row)[0].claim,'UNKNOWN')
        for key in ('currentClaim','completedClaims','cancel','return','exchange'):
            row=normal();row[key]={'claimId':'SYN-CLAIM'}
            self.assertEqual(self.fact(row)[0].claim,'UNKNOWN')
    def test_legacy_facts_unchanged(self):
        old,route=self.fact(normal(),None);new,newroute=self.fact(normal())
        self.assertEqual((old.claim,old.remaining_quantity,route),('UNKNOWN',None,'UNKNOWN'))
        self.assertEqual((new.claim,new.remaining_quantity,newroute),('NONE',13,'HANJIN'))
