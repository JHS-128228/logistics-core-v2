"""L1 preparation: pure planning and actual SQLite variable-limit handling.

No new persistent profile, operational paths or shipment authority.
"""
from dataclasses import replace
import sqlite3
import unittest
from logistics_core import product_master as pm
from logistics_core._db_boundary import BoundaryError
from logistics_core.product_packing import plan_delivery
from logistics_core.order_resolution import PlanningLimits, plan_cohort
from test_order_resolution import obs


class LimitPlanningPreparationTests(unittest.TestCase):
    def setUp(self):
        self.master = pm.SyntheticProductMaster()
        self.addCleanup(self.master.cleanup)
        self.serial = 0
        self.good(self.master.initialize())
        self.contract = self.good(self.master.register_contract(
            carrier_code='SYN', size_deduction_mm=100, max_size_mm=1700,
            max_weight_g=1000, default_band_code='C', bands=(('C',1200),('E',1600)),
            **self.args())).entity_id

    def args(self):
        self.serial += 1
        return dict(change_id=f'LIMIT-PREP-{self.serial}', actor_ref='TEST', reason='SYNTHETIC')

    def good(self, result):
        self.assertTrue(result.ok, result)
        return result.value

    def item(self, code, **kwargs):
        iid = self.good(self.master.register_item(item_name=code, base_unit='PACK',
            max_pack_qty=1, **self.args())).entity_id
        self.good(self.master.register_product(product_name=code, code=code,
            components=((iid,1),), **self.args()))
        self.good(self.master.register_pack_spec(item_id=iid, pack_qty=1,
            is_packable=True, **kwargs, **self.args()))
        self.good(self.master.register_freight_rule(item_id=iid, contract_id=self.contract,
            pack_qty=1, calculation_mode='MANUAL', manual_band_code='C', **self.args()))
        return iid

    def snapshot(self, *codes):
        return self.good(self.master.repository().read_codes(tuple(codes), contract_id=self.contract))

    def test_unbounded_compressed_packing_and_line_count(self):
        self.item('A')
        snap = self.snapshot('A')
        p = plan_delivery(snap, (('A',4097),), max_boxes=None)
        self.assertEqual((p.status, p.box_count, len(p.runs), p.runs[0].count), ('PLANNED',4097,1,4097))
        p = plan_delivery(snap, (('A',1),)*257, max_boxes=None)
        self.assertEqual((p.status,p.box_count), ('PLANNED',257))
        self.assertEqual(plan_delivery(snap, (('A',4097),), max_boxes=4096).reason, 'SYNTHETIC_BOX_LIMIT')
        with self.assertRaises(ValueError):
            plan_delivery(snap, (('A',1),)*257, max_boxes=4096)

    def test_unbounded_packing_physical_and_integer_guards(self):
        self.item('A'); self.item('B'); self.item('HEAVY', weight_g=1001)
        snap = self.snapshot('A','B','HEAVY')
        self.assertEqual(plan_delivery(snap,(('HEAVY',1),),max_boxes=None).reason,'WEIGHT_LIMIT_EXCEEDED')
        self.assertEqual(plan_delivery(snap,(('A',2**63-1),('A',1)),max_boxes=None).reason,'QUANTITY_OVERFLOW')
        self.assertEqual(plan_delivery(snap,(('A',2**63-1),('B',1)),max_boxes=None).reason,'QUANTITY_OVERFLOW')
        self.assertEqual(plan_delivery(snap,(('A',2**63-1),),max_boxes=None).box_count,2**63-1)

    def test_same_snapshot_sql_variable_chunks(self):
        codes = tuple(f'CODE-{i}' for i in range(13))
        for code in codes:
            self.item(code)
        request = (*reversed(codes),codes[0],'MISSING',None,' ')
        expected = self.snapshot(*request)
        def read(sql):
            old = sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,5)
            try:
                self.assertEqual(sql._conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER),5)
                return pm._read_codes_snapshot(sql,self.master._identity,request,self.contract)
            finally:
                sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,old)
        actual = self.good(self.master._db._run(read,read_only=True))
        self.assertEqual(actual, expected)
        self.assertEqual([r.code for r in actual.results],list(request))
        self.assertEqual(len(actual.packing.items),13)
        self.assertTrue(all(len(i.specs)==len(i.freight_rules)==1 for i in actual.packing.items))

    def test_no_usable_sql_variables_fails_without_partial_snapshot(self):
        self.item('A')
        def read(sql):
            old = sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,2)
            try:
                return pm._read_codes_snapshot(sql,self.master._identity,('A',),self.contract)
            finally:
                sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,old)
        result = self.master._db._run(read,read_only=True)
        self.assertFalse(result.ok)
        self.assertIsNone(result.value)
        self.assertIn('MASTER_SQL_VARIABLE_LIMIT',result.error)
        self.assertEqual(self.snapshot('A').results[0].status,'FOUND')

    def test_unbounded_readonly_cohort_over_old_counts(self):
        self.item('A')
        orders = tuple(obs(str(i),code='A',initial_quantity=20,remaining_quantity=20) for i in range(257))
        p = plan_cohort(self.master.repository(),'NV01',orders,(),contract_id=self.contract,
                        limits=PlanningLimits(None,None,None))
        self.assertEqual((p.status,len(p.candidates),p.box_count),('CANDIDATES',257,5140))
        self.assertEqual(p.checklist[0][-1],5140)
        with self.assertRaises(ValueError):
            plan_cohort(self.master.repository(),'NV01',orders,(),contract_id=self.contract,
                        limits=PlanningLimits(None,4096,None))

    def test_unbounded_readonly_cohort_aggregate_overflow(self):
        self.item('A')
        orders = (obs('A',code='A',initial_quantity=2**63-1,remaining_quantity=2**63-1),
                  obs('B',code='A',initial_quantity=1,remaining_quantity=1))
        with self.assertRaisesRegex(BoundaryError,'COHORT_QUANTITY_OVERFLOW'):
            plan_cohort(self.master.repository(),'NV01',orders,(),contract_id=self.contract,
                        limits=PlanningLimits(None,None,None))
        p = plan_cohort(self.master.repository(),'NV01',orders[1:],(),contract_id=self.contract,
                        limits=PlanningLimits(None,None,None))
        self.assertEqual(p.box_count,1)

    def test_5000_readonly_candidates_not_persistent_profile(self):
        from logistics_core._persistent_pair import _validate_config
        from logistics_core.order_workflow import OrderConfig
        self.item('A')
        limits = PlanningLimits(None,None,None)
        orders = tuple(obs(str(i),code='A',initial_quantity=2,remaining_quantity=2) for i in range(5000))
        p = plan_cohort(self.master.repository(),'NV01',orders,(),contract_id=self.contract,limits=limits)
        self.assertEqual((p.status,len(p.candidates),p.box_count),('CANDIDATES',5000,10000))
        self.assertEqual(p.checklist[0][-1],10000)
        # The new durable profile is deliberately NOT activated by a caller's None.
        with self.assertRaisesRegex(ValueError,'INVALID_PERSISTENT_LIMITS'):
            _validate_config(('NV01',),self.contract,limits)
        with self.assertRaises(ValueError):
            OrderConfig(self.master.repository(),self.contract,limits)

    def test_technical_chunked_query_multiple_rules_preserves_order(self):
        codes=('Z','A','Y','B','X','C')
        for code in codes:
            iid=self.item(code)
            for qty in (4,2,3):
                self.good(self.master.register_pack_spec(item_id=iid,pack_qty=qty,is_packable=True,**self.args()))
                self.good(self.master.register_freight_rule(item_id=iid,contract_id=self.contract,
                    pack_qty=qty,calculation_mode='MANUAL',manual_band_code='E',**self.args()))
        expected=self.snapshot(*codes)
        def read(sql):
            old=sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,3)
            try:
                return pm._read_codes_snapshot(sql,self.master._identity,codes,self.contract)
            finally:
                sql._conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,old)
        actual=self.good(self.master._db._run(read,read_only=True))
        self.assertEqual(actual,expected)
        self.assertEqual([i.item_id for i in actual.packing.items],list(range(1,7)))
        for i in actual.packing.items:
            self.assertEqual([s.quantity for s in i.specs],[1,2,3,4])
            self.assertEqual([r.quantity for r in i.freight_rules],[1,2,3,4])
