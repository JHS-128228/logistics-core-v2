"""Confirmed-order cancellation is observed, not authorized for dispatch."""
import json
import unittest
from dataclasses import replace
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import _NV_POST_CONFIRM_POLICY, _NV_CANCEL_POLICY
from logistics_core._channel_capture_v3 import _nv_post_confirm_advance
from logistics_core.order_resolution import resolve_observation
from logistics_core.identifiers import WorkKind
import test_b35_nv_confirmed_cancel as prior_tests
from test_b35d5_naver_ordinary import normal


def confirmed_cancel(item='101', remain=7, **kw):
    return prior_tests.cancelled(item, remain, qty=13-remain, placeOrderStatus='OK', **kw)


def fact(row, policy=_NV_POST_CONFIRM_POLICY):
    return prior_tests.fact(row, policy)[0]


class PostConfirmFacts(unittest.TestCase):
    def test_completed_after_confirmation_is_fact_not_dispatch_permission(self):
        for remaining in (7, 0):
            with self.subTest(remaining=remaining):
                row=confirmed_cancel(remain=remaining)
                o=fact(row)
                self.assertEqual((o.confirmation,o.remaining_quantity,o.claim),('YES',remaining,'PARTIAL_COMPLETED' if remaining else 'FULL_COMPLETED'))
                self.assertEqual((resolve_observation(o).action,resolve_observation(o).reason),('HOLD','CONFIRMED_ORDER_CLAIM'))
                self.assertEqual(fact(row,_NV_CANCEL_POLICY).claim,'UNKNOWN')
    def test_existing_preconfirmation_and_ordinary_semantics_unchanged(self):
        for row in (normal(),normal(placeOrderStatus='OK'),prior_tests.cancelled()):
            self.assertEqual(fact(row),fact(row,_NV_CANCEL_POLICY))
    def test_malformed_or_pending_not_completed(self):
        for field,value in [('claimStatus','CANCELING'),('remainQuantity',True),('placeOrderStatus','CANCEL'),('claimId','999')]:
            with self.subTest(field=field):
                row=confirmed_cancel();row['productOrder'][field]=value
                self.assertEqual(fact(row).claim,'UNKNOWN')
    def test_no_regression_or_reassignment(self):
        old=fact(normal(placeOrderStatus='OK'));new=fact(confirmed_cancel())
        self.assertTrue(_nv_post_confirm_advance(old,new))
        for bad in (replace(new,order_key='999'),replace(new,destination_ref='OTHER'),replace(new,initial_quantity=14),replace(new,remaining_quantity=14)):
            self.assertFalse(_nv_post_confirm_advance(old,bad))
        self.assertFalse(_nv_post_confirm_advance(new,replace(new,remaining_quantity=8)))


class ManagedPostConfirm(unittest.TestCase):
    setUp=prior_tests.ManagedCancel.setUp
    good=prior_tests.ManagedCancel.good
    domain=prior_tests.ManagedCancel.domain
    acquire=prior_tests.ManagedCancel.acquire
    def test_current_confirmed_cancel_preserves_previous_confirmed_quantity_and_independent_delivery(self):
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,[normal(placeOrderStatus='OK'),normal('102')])
            q,calls=self.acquire(r,[confirmed_cancel(),normal('102')],10,discovery=True,conditional=True)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())])
            d=self.domain(r)
            items={x[1]:x for x in d['order_items']}
            o=flow._observation(items['101'][3]);old=flow._observation(items['101'][4])
            self.assertEqual((o.version,o.confirmation,o.remaining_quantity,o.claim),(2,'YES',7,'PARTIAL_COMPLETED'))
            self.assertEqual(old.remaining_quantity,13)
            ships={s[3]:s for s in d['shipments']}
            self.assertEqual(ships['101'][4],'HELD')
            self.assertEqual(ships['102'][4],'OPEN')
            self.assertEqual(json.loads(ships['102'][6])['plan']['box_count'],4)
            # A true independent normal delivery can proceed along common P.
            e=q['after']['attempts'][-1][0];target=ships['102'][1]
            normal_o=flow._observation(items['102'][3])
            start=self.good(r.execute('start_close','CMD_NV_POST_P','NV01',prior_tests.DAY,WorkKind.P,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_NV_POST_PE',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in range(1,5)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(normal_o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'OPEN')
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'101':'HELD','102':'MOCK_COMPLETED'})
        with pr._open_workflow(self.ref) as r: self.assertEqual(self.domain(r),d)
    def test_full_confirmed_cancel_is_held_not_excluded(self):
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,[normal(placeOrderStatus='OK')]);row=confirmed_cancel(remain=0)
            for k in ('shippingAddress','sellerProductCode','expectedDeliveryMethod','expectedDeliveryCompany'):
                row['productOrder'].pop(k,None)
            self.acquire(r,[row],10,discovery=True)
            d=self.domain(r);o=flow._observation(d['order_items'][0][3])
            self.assertEqual((o.version,o.status,o.remaining_quantity),(2,'CANCELLED',0))
            self.assertEqual(d['shipments'][0][4],'HELD')
            self.assertEqual(flow._observation(d['order_items'][0][4]).remaining_quantity,13)
        with pr._open_workflow(self.ref) as r: self.assertEqual(self.domain(r),d)
