"""D5-A synthetic normalized decisions and actual repository -> packing path.
No fake workflow/Run, DB apply, API or output. Independent expected quantities.
"""
import unittest
from dataclasses import replace
from unittest.mock import patch

from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbResult, DbState
from logistics_core.product_master import SyntheticProductMaster, ProductMasterRepository, ManagementEdit
from logistics_core.order_resolution import (
    Observation, PriorDelivery, PlanningLimits, resolve_observation, plan_cohort,
    representative_tracking_number,
)


def obs(item='001', **kw):
    values = dict(account='NV01', order_key='01', item_key=item,
                  response_ref='RESPONSE_1', object_ref=f'items/{item}', version=1,
                  status='PAID', confirmation='NO', claim='NONE', initial_quantity=10,
                  remaining_quantity=10, code='SYN-ONE', destination_ref='DEST_1')
    return Observation(**(values | kw))


def newer(o, **kw):
    return replace(o, **(dict(version=o.version+1, response_ref='RESPONSE_2') | kw))


class ResolutionTests(unittest.TestCase):
    def test_new_repeated_and_confirmation_only(self):
        o = obs()
        self.assertEqual((resolve_observation(o).action, resolve_observation(o).quantity), ('REGISTER',10))
        p = PriorDelivery(o,'OPEN')
        for repeated in (o,newer(o)):
            d = resolve_observation(repeated,p)
            self.assertEqual((d.action,d.quantity),('KEEP',10))
        d = resolve_observation(newer(o,confirmation='YES'),p)
        self.assertEqual((d.action,d.quantity),('UPDATE',10))

    def test_identity_occurrence_and_ordering(self):
        o=obs(); p=PriorDelivery(o,'OPEN')
        for changed, reason in ((newer(o,order_key='02'),'IDENTITY_OR_PARENT_CONFLICT'),
                                (newer(o,account='NV02'),'IDENTITY_OR_PARENT_CONFLICT'),
                                (replace(o,code='OTHER'),'OCCURRENCE_CONFLICT'),
                                (replace(o,response_ref='R2',code='OTHER'),'OBSERVATION_ORDER_UNCONFIRMED')):
            with self.subTest(reason=reason):
                d=resolve_observation(changed,p)
                self.assertEqual((d.action,d.reason,d.quantity),('HOLD',reason,None))
        self.assertEqual(resolve_observation(o,PriorDelivery(newer(o),'OPEN')).reason,'OBSERVATION_ORDER_UNCONFIRMED')

    def test_partial_quantity_and_no_double_subtraction(self):
        o=obs(); partial=newer(o,claim='PARTIAL_COMPLETED',remaining_quantity=7)
        d=resolve_observation(partial,PriorDelivery(o,'OPEN'))
        self.assertEqual((d.action,d.quantity),('UPDATE',7))
        d=resolve_observation(newer(partial,response_ref='R3'),PriorDelivery(partial,'OPEN'))
        self.assertEqual((d.action,d.quantity),('KEEP',7))
        self.assertEqual(resolve_observation(newer(partial,remaining_quantity=8),PriorDelivery(partial,'OPEN')).action,'HOLD')
        for qty in (None,0,10,11):
            self.assertEqual(resolve_observation(replace(partial,remaining_quantity=qty)).action,'HOLD')

    def test_claim_stage(self):
        o=obs()
        for confirmation,claim,qty,expected,important in (
            ('NO','PENDING',10,'HOLD',False),('NO','FULL_COMPLETED',0,'EXCLUDE',False),
            ('NO','PARTIAL_COMPLETED',7,'REGISTER',False),('YES','PENDING',10,'HOLD',True),
            ('YES','FULL_COMPLETED',0,'HOLD',True),('YES','PARTIAL_COMPLETED',7,'HOLD',True),
            ('UNKNOWN','PENDING',10,'HOLD',True)):
            d=resolve_observation(replace(o,confirmation=confirmation,claim=claim,remaining_quantity=qty))
            self.assertEqual((d.action,d.important),(expected,important))
        shipped=newer(o,status='SHIPPED',confirmation='YES',claim='PENDING')
        d=resolve_observation(shipped,PriorDelivery(o,'OPEN'))
        self.assertEqual((d.action,d.important,d.quantity),('RECONCILE',False,None))
        d=resolve_observation(shipped,PriorDelivery(o,'COMPLETED'))
        self.assertEqual((d.action,d.important,d.quantity),('HISTORY',False,None))

    def test_protected_progress_and_reappearance(self):
        o=obs(); updated=newer(o,remaining_quantity=7,claim='PARTIAL_COMPLETED')
        for progress in ('FROZEN','ISSUED','SENT','UNKNOWN','COMPLETED'):
            d=resolve_observation(updated,PriorDelivery(o,progress))
            self.assertIsNone(d.quantity)
            self.assertEqual(d.action,'HISTORY' if progress=='COMPLETED' else 'HOLD')
        cancelled=replace(o,status='CANCELLED',remaining_quantity=0)
        self.assertEqual(resolve_observation(newer(cancelled,status='PAID',remaining_quantity=10),PriorDelivery(cancelled,'OPEN')).action,'HOLD')
        pending=replace(o,claim='PENDING')
        self.assertEqual(resolve_observation(newer(pending,claim='NONE'),PriorDelivery(pending,'OPEN')).action,'HOLD')

    def test_missing_and_invalid_values(self):
        for kw in (dict(code=None),dict(code=' '),dict(destination_ref=None),dict(initial_quantity=None),
                   dict(remaining_quantity=None),dict(status='UNKNOWN'),dict(claim='UNKNOWN'),dict(remaining_quantity=9)):
            self.assertEqual(resolve_observation(obs(**kw)).action,'HOLD')
        for kw in (dict(remaining_quantity=True),dict(version=0),dict(code=1),dict(status='PAYED'),dict(account='NV1')):
            with self.assertRaises(ValueError): resolve_observation(obs(**kw))

    def test_unpaid_and_confirmed_cancelled(self):
        self.assertEqual(resolve_observation(obs(status='UNPAID')).action,'EXCLUDE')
        self.assertEqual(resolve_observation(obs(status='CANCELLED',remaining_quantity=0)).action,'EXCLUDE')
        self.assertEqual(resolve_observation(obs(status='CANCELLED',remaining_quantity=0,confirmation='YES')).action,'HOLD')

    def test_tracking_pure_legacy_contract(self):
        self.assertEqual(representative_tracking_number(('9999999999','000000000010','000000000099')), '9999999999')
        self.assertEqual(representative_tracking_number(('000000000009',)), '000000000009')
        for numbers in ((),('0000000001','000000000001'),('1234567890','1234567890'),('１２３４５６７８９０',),('123',),(None,),(1234567890,),(' 1234567890',)):
            with self.subTest(numbers=numbers), self.assertRaises(ValueError): representative_tracking_number(numbers)


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.master=SyntheticProductMaster(); self.addCleanup(self.master.cleanup)
        self.good(self.master.initialize()); self.n=0
        self.item=self.good(self.master.register_item(item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4,**self.args())).entity_id
        for code,qty in (('SYN-ONE',1),('SYN-TWO',2)):
            self.good(self.master.register_product(product_name='SYN SALE',code=code,components=((self.item,qty),),**self.args()))
        self.contract=self.good(self.master.register_contract(carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)),**self.args())).entity_id
        self.repo=self.master.repository()
        self.limits=PlanningLimits(20,100,100)

    def args(self):
        self.n+=1; return dict(change_id=f'D5-{self.n}',actor_ref='TEST',reason='SYNTHETIC')

    def good(self,r):
        self.assertTrue(r.ok,r);return r.value

    def plan(self,orders,priors=(),**kw):
        return plan_cohort(self.repo,'NV01',orders,priors,**(dict(contract_id=self.contract,limits=self.limits)|kw))

    def test_same_order_independent_shipping_single_actual_read(self):
        a=obs('A',code='SYN-TWO',initial_quantity=1,remaining_quantity=1)
        b=obs('B',initial_quantity=2,remaining_quantity=2)
        with patch.object(ProductMasterRepository,'read_codes',autospec=True,side_effect=ProductMasterRepository.read_codes) as read:
            c=self.plan((a,b))
        self.assertEqual(read.call_count,1)
        self.assertEqual(read.call_args.args[1],('SYN-TWO','SYN-ONE'))
        self.assertEqual([[(r.pack_qty,r.count) for r in x.packing.runs] for x in c.candidates],[[(2,1)],[(2,1)]])
        self.assertEqual(c.checklist,((self.item,2,'SYN ITEM 2팩',2),))
        self.assertEqual(c.box_count,2)
        self.assertTrue(all(x.packing.revision_id==c.snapshot.revision_id for x in c.candidates))

    def test_repeated_observation_not_extra_demand(self):
        a=obs(); c=self.plan((a,a))
        self.assertEqual(len(c.candidates),1)
        self.assertEqual([(r.pack_qty,r.count) for r in c.candidates[0].packing.runs],[(4,2),(2,1)])
        repeat=self.plan((newer(a),),(PriorDelivery(a,'OPEN'),))
        self.assertEqual(repeat.box_count,3)
        self.assertEqual(repeat.candidates[0].decision.action,'KEEP')
        self.assertEqual(repeat.checklist,c.checklist)

    def test_partial_cancelled_and_completed_and_missing(self):
        a,b,c,d,e=[obs(x) for x in 'ABCDE']
        current=(newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=7),newer(b,status='CANCELLED',remaining_quantity=0),newer(c),newer(d,remaining_quantity=None))
        result=self.plan(current,tuple(PriorDelivery(x,'COMPLETED' if x==c else 'OPEN') for x in (a,b,c,d,e)))
        self.assertEqual([x.decision.action for x in result.candidates],['UPDATE','EXCLUDE','HISTORY','HOLD'])
        self.assertEqual([(r.pack_qty,r.count) for r in result.candidates[0].packing.runs],[(4,1),(3,1)])
        self.assertTrue(all(x.packing is None for x in result.candidates[1:]))
        self.assertEqual(result.box_count,2)

    def test_error_delivery_isolated_and_exact_code(self):
        result=self.plan((obs('A',code='syn-one'),obs('B',code='SYN-ONE')))
        self.assertEqual(result.candidates[0].packing.reason,'UNREGISTERED_CODE')
        self.assertEqual(result.candidates[1].packing.status,'PLANNED')
        self.assertEqual(result.box_count,3)

    def test_limits_before_any_materialization(self):
        a=obs('A',initial_quantity=24,remaining_quantity=24)
        b=replace(a,item_key='B',object_ref='items/B')
        result=self.plan((a,b),limits=PlanningLimits(2,6,10))
        self.assertEqual((result.status,result.box_count,result.checklist),('HELD_COHORT_LIMIT',12,()))
        self.assertEqual([len(x.packing.runs) for x in result.candidates],[1,1])
        huge=obs('BIG',initial_quantity=2**63-1,remaining_quantity=2**63-1)
        result=self.plan((huge,a),limits=PlanningLimits(2,6,10))
        self.assertEqual(result.candidates[0].packing.reason,'SYNTHETIC_BOX_LIMIT')
        self.assertEqual(result.box_count,6)
        with patch.object(ProductMasterRepository,'read_codes',autospec=True) as read:
            for limits in (PlanningLimits(257,1,1),PlanningLimits(1,0,1),PlanningLimits(1,1,True),PlanningLimits(1,1,1)):
                with self.assertRaises(ValueError): self.plan((a,b),limits=limits)
            self.assertEqual(read.call_count,0)

    def test_conflicts_before_read(self):
        a=obs('A'); b=obs('B')
        with patch.object(ProductMasterRepository,'read_codes',autospec=True) as read:
            for orders,priors in (((a,replace(b,object_ref=a.object_ref)),()),((a,newer(a)),()),((replace(a,account='NV02'),),()),((replace(a,order_key='02'),),(PriorDelivery(a,'OPEN'),)),((a,),(PriorDelivery(a,'OPEN'),PriorDelivery(a,'OPEN')))):
                with self.subTest(orders=orders), self.assertRaises(ValueError): self.plan(orders,priors)
            self.assertEqual(read.call_count,0)

    def test_master_read_failure_never_uses_candidate(self):
        snapshot=self.plan((obs(),)).snapshot
        with patch.object(ProductMasterRepository,'read_codes',return_value=DbResult(DbState.UNKNOWN,value=snapshot)):
            with self.assertRaises(BoundaryError): self.plan((obs(),))
        with self.assertRaises(BoundaryError): self.plan((obs(),),contract_id=999)

    def test_new_master_revision_not_cached(self):
        a=obs(); before=self.plan((a,))
        view=self.good(self.repo.read_management((('physical_items',(self.item,)),)))
        change=ManagementEdit('physical_items',(self.item,),view.rows[0].row_version,(('manufacturer_box_qty',2),))
        self.assertEqual(self.good(self.master.edit(origin=view.origin,edits=(change,),**self.args())).outcome,'CHANGED')
        after=self.plan((a,))
        self.assertGreater(after.snapshot.revision_id,before.snapshot.revision_id)
        self.assertEqual((before.box_count,after.box_count),(3,5))
        self.assertEqual(before.candidates[0].packing.revision_id,before.snapshot.revision_id)

    def test_same_external_key_different_accounts(self):
        a=obs(); b=replace(a,account='NV02')
        first=self.plan((a,))
        second=plan_cohort(self.repo,'NV02',(b,),(),contract_id=self.contract,limits=self.limits)
        self.assertNotEqual(first.candidates[0].decision.observation.key,second.candidates[0].decision.observation.key)
        self.assertEqual((first.box_count,second.box_count),(3,3))

    def test_no_eligible_still_checks_master_contract(self):
        result=self.plan((obs(status='CANCELLED',remaining_quantity=0),))
        self.assertEqual((result.box_count,result.checklist),(0,()))
        self.assertIsNotNone(result.snapshot)
        with self.assertRaises(BoundaryError): self.plan((obs(status='CANCELLED',remaining_quantity=0),),contract_id=999)


if __name__=='__main__': unittest.main()
