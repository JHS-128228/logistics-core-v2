"""R2 CP discovery: existing reader, scope, raw-backed managed Q only."""
import json
import unittest
from dataclasses import replace
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import (_cp_next_details, _verify_dynamic_plan,
    _CP_DYNAMIC_POLICY, _CONVERSION)
from logistics_core._day_start_capture import _CapturePartitionV2
from logistics_core.channel_reads import CoupangReads, Response
from test_b35d3_managed_channel_reads import scope, DAY, NOW, clock
from test_b35_channel_reads import cp, sheet, Fake
import test_data04_b3_schema6_managed_integration as fixture


def ordinary(ship='1001',order='9001',cancel=0,qty=13):
    data=sheet(ship,order,seqs=('001',))
    data.update(receiver={'name':'SYN CUSTOMER','addr1':'SYN ADDRESS'},deliveryCompanyName='한진택배')
    data['orderItems'][0].update(shippingCount=qty,holdCountForCancel=0,cancelCount=cancel,externalVendorSkuCode='SYN-ONE')
    return data


def part(n,stream='CP_LIST_ACCEPT',ids=()):
    return _CapturePartitionV2(f'R{n:05d}',scope(stream=stream,ids=ids) if ids else scope(stream=stream),_CONVERSION)


def reader(*responses):
    return CoupangReads('CP01','SYNTHETIC',Fake(*responses))


class PlanTests(unittest.TestCase):
    def test_sufficient_duplicate_list_no_extra(self):
        base=(part(1),)
        result=reader(cp([ordinary(),ordinary()])).orders(DAY,DAY,'ACCEPT')
        self.assertEqual(_cp_next_details('CP01',base,(('R00001',result),)),())
    def test_partial_page_does_not_requery_valid_complete_sheet(self):
        base=(part(1),)
        result=reader(cp([ordinary()],'T1'),Response(503,b'{}',NOW)).orders(DAY,DAY,'ACCEPT')
        self.assertFalse(result.collection_complete)
        self.assertEqual(_cp_next_details('CP01',base,(('R00001',result),)),())

    def test_conflicting_list_exact_detail_suffix(self):
        base=(part(1),)
        result=reader(cp([ordinary(),ordinary(cancel=6)])).orders(DAY,DAY,'ACCEPT')
        results=(('R00001',result),)
        suffix=_cp_next_details('CP01',base,results)
        self.assertEqual(suffix,(part(2,'CP_SHIPMENT_DETAIL',('1001',)),))
        detail=reader(cp(ordinary(cancel=6))).shipment('1001')
        full=results+(('R00002',detail),)
        _verify_dynamic_plan('CP01',base,base+suffix,full,_CP_DYNAMIC_POLICY)
        for bad in (base,base+(part(2,'CP_SHIPMENT_DETAIL',('9999',)),),base+suffix+(part(3,'CP_SHIPMENT_DETAIL',('1002',)),)):
            with self.assertRaisesRegex(ValueError,'CHANNEL_DYNAMIC_PLAN_MISMATCH'):
                _verify_dynamic_plan('CP01',base,bad,full,_CP_DYNAMIC_POLICY)
    def test_receipt_without_ship_resolves_order_then_ship_not_receipt(self):
        base=(part(1,'CP_CLAIM_CANCEL'),)
        claim={'receiptId':'7777','orderId':'9001','returnItems':[]}
        a=reader(cp([claim])).claims(DAY,DAY,'CANCEL')
        results=(('R00001',a),)
        order=part(2,'CP_ORDER_DETAIL',('9001',))
        self.assertEqual(_cp_next_details('CP01',base,results),(order,))
        b=reader(cp([ordinary(),ordinary('1002')])).order('9001')
        results+=(('R00002',b),)
        ships=(part(3,'CP_SHIPMENT_DETAIL',('1001',)),part(4,'CP_SHIPMENT_DETAIL',('1002',)))
        self.assertEqual(_cp_next_details('CP01',base+(order,),results),ships)
        results+=(('R00003',reader(cp(ordinary())).shipment('1001')),('R00004',reader(cp(ordinary('1002'))).shipment('1002')))
        _verify_dynamic_plan('CP01',base,base+(order,)+ships,results,_CP_DYNAMIC_POLICY)
    def test_wrong_order_detail_cannot_discover_unrelated_ship(self):
        base=(part(1,'CP_ORDER_DETAIL',('9001',)),)
        result=reader(cp([ordinary('9999','9002')])).order('9001')
        self.assertEqual(_cp_next_details('CP01',base,(('R00001',result),)),())
    def test_predeclared_failed_detail_not_retried_in_same_q(self):
        base=(part(1),part(2,'CP_SHIPMENT_DETAIL',('1001',)))
        a=reader(cp([ordinary(),ordinary(cancel=6)])).orders(DAY,DAY,'ACCEPT')
        b=reader(Response(503,b'{}',NOW)).shipment('1001')
        self.assertEqual(_cp_next_details('CP01',base,(('R00001',a),('R00002',b))),())
    def test_claim_known_shipment_not_receipt(self):
        base=(part(1,'CP_CLAIM_CANCEL'),)
        a=reader(cp([{'receiptId':'7777','orderId':'9001','returnItems':[{'shipmentBoxId':'1001'}]}])).claims(DAY,DAY,'CANCEL')
        self.assertEqual(_cp_next_details('CP01',base,(('R00001',a),)),(part(2,'CP_SHIPMENT_DETAIL',('1001',)),))


class ManagedTests(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def acquire(self,r,scopes,callback,offset=0):
        now=NOW+timedelta(seconds=offset)
        ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        def transport(req):
            status,body=callback(req)
            return Response(status,json.dumps(body).encode(),now+timedelta(seconds=1))
        return self.good(r._acquire_channel_reads('CP01',DAY,scopes,transport,query_cutoff=NOW,clock=lambda:next(ticks),vendor_id='SYNTHETIC',apply=True))
    def view(self,r):return self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
    def domain(self,r):return self.good(r.order_view('CP01'))
    def test_list_only_then_conflict_recheck_updates_once_and_reopens(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            q=self.acquire(r,(scope(),),lambda req:(calls.append(req.stream) or 200,cp([ordinary()])))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(calls,['CP_LIST_ACCEPT'])
            self.assertEqual(json.loads(self.domain(r)['shipments'][0][6])['plan']['box_count'],4)
            def response(req):
                calls.append(req.stream)
                return 200,cp([ordinary(),ordinary(cancel=6)] if req.stream=='CP_LIST_ACCEPT' else ordinary(cancel=6))
            q=self.acquire(r,(scope(),),response,offset=10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(calls,['CP_LIST_ACCEPT','CP_LIST_ACCEPT','CP_SHIPMENT_DETAIL'])
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
    def test_single_complete_list_normal_change_no_detail(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,(scope(),),lambda req:(calls.append(req.stream) or 200,cp([ordinary()])))
            q=self.acquire(r,(scope(),),lambda req:(calls.append(req.stream) or 200,cp([ordinary(cancel=6)])),offset=10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(calls,['CP_LIST_ACCEPT','CP_LIST_ACCEPT'])
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_claim_targeted_failure_preserves_other_order(self):
        calls=[]
        def response(req):
            calls.append(req.stream)
            if req.stream=='CP_LIST_ACCEPT':return 200,cp([ordinary(),ordinary('1002','9002',qty=4)])
            if req.stream=='CP_CLAIM_CANCEL':return 200,cp([{'receiptId':'7777','orderId':'9001','returnItems':[{'shipmentBoxId':'1001'}]}])
            return 503,{'error':'SYN'}
        with pr._open_workflow(self.ref) as r:
            q=self.acquire(r,(scope(),scope(stream='CP_CLAIM_CANCEL')),response)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            self.assertEqual(calls,['CP_LIST_ACCEPT','CP_CLAIM_CANCEL','CP_SHIPMENT_DETAIL'])
            d=self.domain(r)
            self.assertEqual([s[3] for s in d['shipments'] if s[4]=='OPEN'],['1002'])
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',)),self.view(r)['query_read_context'].required_scopes)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
