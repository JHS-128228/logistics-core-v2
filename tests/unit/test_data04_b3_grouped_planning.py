"""B3-3A: grouped read-only planning through the real master and packing functions."""
import unittest
from dataclasses import replace
from unittest.mock import patch
import test_order_resolution as fixtures
from test_order_resolution import obs, newer
from logistics_core.order_resolution import (
    DeliveryComposition, PriorDelivery, PlanningLimits, plan_cohort,
)
from logistics_core.product_master import ProductMasterRepository


class GroupedPlanningTests(unittest.TestCase):
    # Reuse only setup helpers; no inherited tests or duplicated fixtures.
    setUp = fixtures.CohortTests.setUp
    args = fixtures.CohortTests.args
    good = fixtures.CohortTests.good

    def line(self, key, qty=2, **kw):
        return obs(key, **(dict(account='CP01', initial_quantity=qty,
                                remaining_quantity=qty) | kw))

    def group(self, key, *items, **kw):
        return DeliveryComposition(**(dict(account='CP01', order_key='01',
            external_delivery_key=key, item_keys=items, complete=True,
            route='HANJIN') | kw))

    def plan(self, lines, groups, priors=(), account='CP01', limits=None):
        return plan_cohort(self.repo, account, lines, priors,
                           contract_id=self.contract, limits=limits or self.limits,
                           delivery_groups=groups)

    def test_same_delivery_aggregates_once_and_independent_delivery(self):
        a,b,c = [self.line(k) for k in 'ABC']
        with patch.object(ProductMasterRepository,'read_codes',autospec=True,
                          side_effect=ProductMasterRepository.read_codes) as read:
            result=self.plan((a,b,c,a),(self.group('D1','B','A'),self.group('D2','C')))
        self.assertEqual(read.call_count,1)
        self.assertEqual(result.box_count,2)
        self.assertEqual(result.checklist,((self.item,2,'SYN ITEM 2팩',1),
                                           (self.item,4,'SYN ITEM 4팩',1)))
        self.assertEqual(tuple(d.observation.item_key for d in result.candidates[0].decisions),('A','B'))

    def test_two_codes_same_physical_item_share_one_plan(self):
        a=self.line('A',2)
        b=self.line('B',1,code='SYN-TWO')
        from logistics_core import order_resolution
        with patch.object(order_resolution,'plan_delivery',wraps=order_resolution.plan_delivery) as pack:
            result=self.plan((a,b),(self.group('D1','A','B'),))
        self.assertEqual(pack.call_count,1)
        self.assertEqual(pack.call_args.args[1],(('SYN-ONE',2),('SYN-TWO',1)))
        self.assertEqual(result.checklist,((self.item,4,'SYN ITEM 4팩',1),))

    def test_different_physical_items_not_mixed_into_one_box(self):
        other=self.good(self.master.register_item(item_name='SYN OTHER',base_unit='팩',
                         manufacturer_box_qty=4,**self.args())).entity_id
        self.good(self.master.register_product(product_name='SYN OTHER SALE',code='SYN-OTHER',
                  components=((other,1),),**self.args()))
        result=self.plan((self.line('A'),self.line('B',code='SYN-OTHER')),
                         (self.group('D','A','B'),))
        self.assertEqual(result.box_count,2)
        self.assertEqual({(r.item_id,r.pack_qty,r.count) for r in result.candidates[0].packing.runs},
                         {(self.item,2,1),(other,2,1)})

    def test_uncertain_line_does_not_leak_partial_packing(self):
        for kw in (dict(claim='PENDING'),dict(remaining_quantity=None),
                   dict(status='SHIPPED'),dict(status='UNPAID')):
            with self.subTest(kw=kw):
                result=self.plan((self.line('A'),self.line('B',**kw),self.line('C')),
                    (self.group('D1','A','B'),self.group('D2','C')))
                self.assertIsNone(result.candidates[0].packing)
                self.assertEqual(result.candidates[0].status,'HELD')
                self.assertEqual(result.box_count,1)

    def test_unknown_route_is_local_hold(self):
        result=self.plan((self.line('A'),self.line('B')),
                         (self.group('D1','A',route='UNKNOWN'),self.group('D2','B')))
        self.assertEqual(result.candidates[0].reason,'DELIVERY_ROUTE_UNCONFIRMED')
        self.assertEqual(result.box_count,1)

    def test_missing_all_lines_does_not_make_empty_success(self):
        result=self.plan((),(self.group('D','A'),))
        self.assertEqual(result.candidates[0].status,'HELD')
        self.assertEqual(result.candidates[0].reason,'DELIVERY_COMPOSITION_UNCONFIRMED')
        self.assertEqual(result.box_count,0)

    def test_group_cohort_limit_uses_existing_non_actionable_checklist(self):
        result=self.plan((self.line('A',8),self.line('B',4)),
                         (self.group('D1','A'),self.group('D2','B')),
                         limits=PlanningLimits(2,100,2))
        self.assertEqual(result.status,'HELD_COHORT_LIMIT')
        self.assertEqual(result.box_count,3)
        self.assertEqual(result.checklist,())

    def test_partial_cancel_and_zero_preserved(self):
        a,b,c=[self.line(k,4) for k in 'ABC']
        current=(newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1),
                 newer(b,status='CANCELLED',remaining_quantity=0,code=None),c)
        result=self.plan(current,(self.group('D','A','B','C'),),
                         tuple(PriorDelivery(x,'OPEN') for x in (a,b,c)))
        candidate=result.candidates[0]
        self.assertEqual([d.action for d in candidate.decisions],['UPDATE','EXCLUDE','KEEP'])
        self.assertEqual([(r.pack_qty,r.count) for r in candidate.packing.runs],[(4,1),(1,1)])

    def test_unmapped_line_holds_only_delivery(self):
        result=self.plan((self.line('A'),self.line('B',code='MISSING'),self.line('C')),
                         (self.group('D1','A','B'),self.group('D2','C')))
        self.assertEqual(result.candidates[0].reason,'UNREGISTERED_CODE')
        self.assertEqual(result.candidates[0].status,'HELD')
        self.assertEqual(result.candidates[1].status,'PLANNED')
        self.assertEqual(result.box_count,1)

    def test_missing_line_and_incomplete_group_isolated(self):
        result=self.plan((self.line('A'),self.line('C'),self.line('D')),
                         (self.group('D1','A','B'),self.group('D2','C',complete=False),self.group('D3','D')))
        self.assertEqual([x.status for x in result.candidates],['HELD','HELD','PLANNED'])
        self.assertEqual(result.box_count,1)
        self.assertEqual(result.candidates[0].reason,'DELIVERY_COMPOSITION_UNCONFIRMED')

    def test_conflicting_destinations_and_parent(self):
        result=self.plan((self.line('A'),self.line('B',destination_ref='OTHER'),self.line('C',order_key='02'),self.line('D')),
                         (self.group('D1','A','B'),self.group('D2','C'),self.group('D3','D')))
        self.assertEqual([x.status for x in result.candidates],['HELD','HELD','PLANNED'])
        self.assertEqual(result.box_count,1)

    def test_overlap_protects_both_groups(self):
        result=self.plan(tuple(self.line(k) for k in 'ABCD'),
                         (self.group('D1','A','B'),self.group('D2','B','C'),self.group('D3','D')))
        self.assertEqual([x.status for x in result.candidates],['HELD','HELD','PLANNED'])
        self.assertEqual(result.box_count,1)

    def test_prior_issued_or_completed_prevents_repacking(self):
        a,b,c=[self.line(k) for k in 'ABC']
        for progress in ('FROZEN','ISSUED','SENT','UNKNOWN','COMPLETED'):
            with self.subTest(progress=progress):
                result=self.plan((a,b,c),(self.group('D1','A','B'),self.group('D2','C')),
                                 (PriorDelivery(a,progress),))
                self.assertEqual(result.candidates[0].status,'HELD')
                self.assertEqual(result.box_count,1)

    def test_naver_independent_even_same_order(self):
        a,b=obs('A',initial_quantity=2,remaining_quantity=2),obs('B',initial_quantity=2,remaining_quantity=2)
        groups=(self.group('A','A',account='NV01'),self.group('B','B',account='NV01'))
        self.assertEqual(self.plan((a,b),groups,account='NV01').box_count,2)
        bad=self.plan((a,b),(self.group('D','A','B',account='NV01'),),account='NV01')
        self.assertEqual(bad.candidates[0].status,'HELD')
        self.assertEqual(bad.box_count,0)

    def test_direct_not_carrier_planned(self):
        result=self.plan((self.line('A'),self.line('B')),
                         (self.group('D1','A',route='DIRECT'),self.group('D2','B')))
        self.assertEqual(result.candidates[0].status,'DIRECT')
        self.assertIsNone(result.candidates[0].packing)
        self.assertEqual(result.box_count,1)

    def test_all_cancelled_retains_decisions_no_packing(self):
        a=self.line('A',status='CANCELLED',remaining_quantity=0)
        result=self.plan((a,),(self.group('D1','A'),))
        self.assertEqual(result.candidates[0].status,'EXCLUDED')
        self.assertEqual(result.box_count,0)
        self.assertEqual(result.candidates[0].decisions[0].quantity,None)

    def test_malformed_cohort_not_silently_discarded(self):
        a=self.line('A')
        for groups in ((self.group('D','B'),), (self.group('D','A'),self.group('D','A')),
                       (self.group('D','A',account='CP02'),)):
            with self.subTest(groups=groups),self.assertRaises(ValueError): self.plan((a,),groups)

    def test_group_limit_counts_deliveries_not_lines(self):
        result=self.plan((self.line('A'),self.line('B')),(self.group('D','A','B'),),
                         limits=PlanningLimits(1,100,100))
        self.assertEqual(result.box_count,1)


if __name__=='__main__': unittest.main()
