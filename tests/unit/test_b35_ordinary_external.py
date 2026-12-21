"""Raw-backed ordinary external shipment, no change to CORE ownership rules."""
import json
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import _CP_EXTERNAL_POLICY, _NV_EXTERNAL_POLICY, _NV_POST_CONFIRM_POLICY
from logistics_core._channel_capture_v3 import _raw_facts, _nv_external_advance
from logistics_core.channel_reads import NaverReads, Response
from logistics_core.identifiers import WorkKind
from test_b35_channel_reads import cp, Fake
from test_b35d3_managed_channel_reads import scope, NOW, DAY
from test_b35d5_naver_ordinary import normal, changed
from test_b35d6_dynamic_details import window
from test_b35d7_cp_dynamic_details import ordinary, reader
import test_b35d7_cp_dynamic_details as cp_fixture
import test_b35_nv_confirmed_cancel as nv_fixture
import test_b35f01_a2_managed_provenance as common_fixture


def nv_shipped(item='101', state='DELIVERING'):
    row=normal(item,placeOrderStatus='OK',productOrderStatus=state)
    row['delivery']={'deliveryMethod':'DELIVERY','deliveryCompany':'HANJIN','isWrongTrackingNumber':False,
                     'trackingNumber':'000000000001','sendDate':(NOW+timedelta(seconds=5)).isoformat()}
    return row


def cp_shipped(ship='1001', order='9001',state='DEPARTURE'):
    row=ordinary(ship,order);row.update(status=state,invoiceNumber='000000000001')
    return row


def nv_fact(row,policy):
    ident=row['productOrder']['productOrderId']
    result=NaverReads('NV01',Fake({'data':[row]})).details((ident,))
    _,facts,routes=_raw_facts('NV01',(('D',result),),policy)
    return facts[0].observation,routes[ident]


def cp_fact(row,policy):
    result=reader(cp(row)).shipment(row['shipmentBoxId'])
    _,facts,routes=_raw_facts('CP01',(('D',result),),policy,cancel_gaps={})
    return facts[0].observation,routes[str(row['shipmentBoxId'])]


class ExternalFacts(unittest.TestCase):
    def test_cp_ship_status_and_old_policy(self):
        for state in ('DEPARTURE','DELIVERING','FINAL_DELIVERY'):
            with self.subTest(state=state):
                row=cp_shipped(state=state);o,route=cp_fact(row,_CP_EXTERNAL_POLICY)
                self.assertEqual((o.status,o.confirmation,o.claim,o.remaining_quantity,route),('SHIPPED','YES','NONE',13,'HANJIN'))
                self.assertEqual(cp_fact(row,None)[0].confirmation,'UNKNOWN')
    def test_cp_unknown_and_claim_not_confirmed(self):
        for state in ('NONE_TRACKING','ACCEPT'):
            o,_=cp_fact(cp_shipped(state=state),_CP_EXTERNAL_POLICY);self.assertNotEqual(o.confirmation,'YES')
        for k,v in [('holdCountForCancel',1),('cancelCount',2),('shippingCount',True)]:
            row=cp_shipped();row['orderItems'][0][k]=v
            self.assertNotEqual(cp_fact(row,_CP_EXTERNAL_POLICY)[0].confirmation,'YES')
    def test_nv_actual_route_and_old_policy(self):
        for state in ('DELIVERING','DELIVERED','PURCHASE_DECIDED'):
            with self.subTest(state=state):
                row=nv_shipped(state=state);o,route=nv_fact(row,_NV_EXTERNAL_POLICY)
                self.assertEqual((o.status,o.confirmation,o.claim,o.remaining_quantity,route),('SHIPPED','YES','NONE',13,'HANJIN'))
                self.assertEqual(nv_fact(row,_NV_POST_CONFIRM_POLICY)[0].claim,'UNKNOWN')
    def test_nv_missing_or_inconsistent_ship_info_not_sufficient(self):
        old=nv_fact(normal(placeOrderStatus='OK'),_NV_EXTERNAL_POLICY)[0]
        self.assertTrue(_nv_external_advance(old,nv_fact(nv_shipped(),_NV_EXTERNAL_POLICY)[0]))
        for change in (lambda r:r.pop('delivery'),lambda r:r['delivery'].update(isWrongTrackingNumber=True),
                       lambda r:r['delivery'].update(deliveryCompany='CJGLS'),lambda r:r['productOrder'].update(remainQuantity=7),
                       lambda r:r['productOrder'].update(placeOrderStatus='NOT_YET'),lambda r:r['productOrder'].update(claimStatus='RETURN_REQUEST'),
                       lambda r:r.update(beforeClaim={'cancel':{'claimId':'7777'}})):
            row=nv_shipped();change(row);o,route=nv_fact(row,_NV_EXTERNAL_POLICY)
            self.assertFalse(_nv_external_advance(old,o));self.assertEqual(route,'UNKNOWN')


class ManagedNVExternal(unittest.TestCase):
    setUp=nv_fixture.ManagedCancel.setUp
    good=nv_fixture.ManagedCancel.good
    domain=nv_fixture.ManagedCancel.domain
    acquire=nv_fixture.ManagedCancel.acquire
    def test_current_conditional_reconciles_without_new_detail_or_mock_tracking(self):
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,[normal(placeOrderStatus='OK'),normal('102')]);old=self.domain(r)
            now=NOW+timedelta(seconds=10);ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
            calls=[]
            def transport(req):
                calls.append(req.stream)
                if req.stream=='NV_CHANGED':
                    markers=[changed('101',productOrderStatus='DELIVERING',lastChangedType='DISPATCHED')['data']['lastChangeStatuses'][0],changed('102')['data']['lastChangeStatuses'][0]]
                    body={'data':{'count':2,'lastChangeStatuses':markers}}
                elif req.stream=='NV_CONDITIONAL':body={'data':{'contents':[{'content':x} for x in (nv_shipped(),normal('102'))],'pagination':{'page':1,'hasNext':False}}}
                else:self.fail('Unexpected redundant detail')
                return Response(200,json.dumps(body).encode(),now+timedelta(seconds=1))
            q=self.good(r._acquire_channel_reads('NV01',DAY,(window(now),scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now)),transport,query_cutoff=now,clock=lambda:next(ticks),apply=True))
            self.assertEqual(calls,['NV_CHANGED','NV_CONDITIONAL']);self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);ships={s[3]:s for s in d['shipments']}
            self.assertEqual(tuple(ships['101'][4:]),('RECONCILE','EXTERNAL_SHIPMENT_RECONCILED',None,None,None,None))
            self.assertEqual(ships['102'][4],'OPEN');self.assertEqual(d['shipment_items'],old['shipment_items']);self.assertFalse(d['mock_box_tracking'])
            self.assertTrue(any(flow._observation(row[4]).status=='SHIPPED' for row in d['order_observations']))
            # No phantom tracking or extra shipment: existing common F handles only the independent normal shipment.
            e=q['after']['attempts'][-1][0];t=ships['102'][1];o=flow._observation(next(x[3] for x in d['order_items'] if x[1]=='102'))
            start=self.good(r.execute('start_close','CMD_NV_EXT_F','NV01',DAY,WorkKind.F,(t,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_NV_EXT_FE',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,t,i,f'{i:012d}') for i in range(1,5)),resolutions={t:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),4)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)


class ManagedCPExternal(unittest.TestCase):
    setUp=common_fixture.ManagedProvenance.setUp
    good=cp_fixture.ManagedTests.good
    acquire=cp_fixture.ManagedTests.acquire
    domain=cp_fixture.ManagedTests.domain
    def test_direct_and_combined_claim_query_reconciles_existing_delivery(self):
        detail=scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',))
        with pr._open_workflow(self.ref) as r:
            row=ordinary();row['status']='INSTRUCT'
            self.acquire(r,(detail,),lambda req:(200,cp(row)))
            old=self.domain(r);self.assertEqual(old['shipments'][0][4],'OPEN')
            calls=[]
            def response(req):
                calls.append(req.stream)
                return (200,cp([])) if req.stream=='CP_CLAIM_CANCEL' else (200,cp(cp_shipped()))
            q=self.acquire(r,(scope(stream='CP_CLAIM_CANCEL'),detail),response,offset=10)
            self.assertEqual(calls,['CP_CLAIM_CANCEL','CP_SHIPMENT_DETAIL']);self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);self.assertEqual(tuple(d['shipments'][0][4:]),('RECONCILE','EXTERNAL_SHIPMENT_RECONCILED',None,None,None,None))
            self.assertEqual(d['shipment_items'],old['shipment_items']);self.assertFalse(d['mock_box_tracking'])
            self.assertTrue(any(flow._observation(row[4]).status=='SHIPPED' for row in d['order_observations']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
