"""IMP-02 synthetic end-to-end registration -> consistent lookup -> compressed plan.
No production limits, carrier calls, output files or actual master access.
"""
import json
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core.product_master import SyntheticProductMaster
from logistics_core.product_packing import plan_delivery

BANDS=(('S',600),('A',800),('B',1000),('C',1200),('D',1400),('E',1600))


class PackingTests(unittest.TestCase):
    def setUp(self):
        self.master=SyntheticProductMaster()
        self.addCleanup(self.master.cleanup)
        self.good(self.master.initialize())
        self.n=0
        self.contract=self.contract_id()

    def good(self,r):
        self.assertTrue(r.ok,r)
        return r.value

    def args(self):
        self.n+=1
        return dict(change_id=f'PACK-{self.n}',actor_ref='TEST',reason='SYNTHETIC')

    def contract_id(self,**kw):
        return self.good(self.master.register_contract(**(dict(carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=BANDS)|self.args()|kw))).entity_id

    def item(self,**kw):
        return self.good(self.master.register_item(**(dict(item_name='ITEM',base_unit='팩')|self.args()|kw))).entity_id

    def code(self,code,components,**kw):
        return self.good(self.master.register_product(**(dict(product_name='SALE',code=code,components=components)|self.args()|kw))).entity_id

    def spec(self,item_id,pack_qty,**kw):
        return self.master.register_pack_spec(**(dict(item_id=item_id,pack_qty=pack_qty,is_packable=True)|self.args()|kw))

    def rule(self,item_id,pack_qty,**kw):
        return self.master.register_freight_rule(**(dict(contract_id=self.contract,item_id=item_id,pack_qty=pack_qty,calculation_mode='MANUAL',manual_band_code='B')|self.args()|kw))

    def snapshot(self,*codes,cid=None):
        return self.good(self.master.repository().read_codes(tuple(codes),contract_id=self.contract if cid is None else cid))

    def plan(self,lines,limit=100):
        return plan_delivery(self.snapshot(*(c for c,n in lines)),lines,max_boxes=limit)

    def sql(self,q,args=()):
        return self.master._db._run(lambda s:s.execute(q,args)[0])

    def test_manufacturer_priority_composite_group_is_not_mixed(self):
        g=self.good(self.master.register_packing_group(group_name='GROUP',**self.args())).entity_id
        a=self.item(packing_group_id=g,manufacturer_box_qty=4,max_pack_qty=6)
        b=self.item(item_name='OTHER',packing_group_id=g,max_pack_qty=5)
        self.code('A',((a,2),)); self.code('B',((a,1),(b,2)))
        p=self.plan((('A',3),('B',4)))
        self.assertEqual(p.status,'PLANNED')
        self.assertEqual([(r.item_id,r.pack_qty,r.count,r.manufacturer_box) for r in p.runs],[(a,4,2,True),(a,2,1,False),(b,5,1,False),(b,3,1,False)])
        self.assertEqual(p.box_count,5)

    def test_all_fallbacks_and_non_packable_metadata(self):
        a=self.item(); self.code('A',((a,1),)); self.good(self.spec(a,6))
        self.good(self.spec(a,8,is_packable=False,invoice_name='LABEL ONLY'))
        self.good(self.rule(a,10))
        p=self.plan((('A',10),))
        self.assertEqual([(r.pack_qty,r.count,r.capacity_source) for r in p.runs],[(6,1,'PACKABLE_SPEC'),(4,1,'PACKABLE_SPEC')])
        b=self.item(); self.code('B',((b,1),)); self.good(self.spec(b,4,is_packable=False))
        self.assertEqual([(r.pack_qty,r.capacity_source) for r in self.plan((('B',10),)).runs],[(10,'ALL_QUANTITY')])

    def test_output_names_actual_qty_ceiling_reference(self):
        a=self.item(invoice_name='INV',checklist_name='CHECK'); self.code('A',((a,1),))
        self.good(self.spec(a,3,invoice_name='SPECIAL',is_packable=False))
        self.good(self.rule(a,4))
        r=self.plan((('A',3),)).runs[0]
        self.assertEqual((r.invoice_name,r.checklist_name,r.freight.band_code,r.freight.reference_qty,r.freight.source),('SPECIAL','CHECK 3팩','B',4,'CEILING_MANUAL'))
        r=self.plan((('A',2),)).runs[0]
        self.assertEqual((r.invoice_name,r.checklist_name),('INV 2팩','CHECK 2팩'))
        b=self.item(item_name='BASE');self.code('B',((b,1),))
        self.assertEqual(self.plan((('B',1),)).runs[0].invoice_name,'BASE 1팩')

    def test_auto_exact_boundaries(self):
        a=self.item();self.code('A',((a,1),))
        for qty,(size,expected) in enumerate(((700,'S'),(701,'A'),(900,'A'),(901,'B'),(1100,'B'),(1101,'C'),(1300,'C'),(1301,'D'),(1500,'D'),(1501,'E'),(1700,'E')),1):
            self.good(self.spec(a,qty,dimensions_mm=(size-200,100,100)))
            self.good(self.rule(a,qty,calculation_mode='AUTO',manual_band_code=None))
        for qty,expected in enumerate(('S','A','A','B','B','C','C','D','D','E','E'),1):
            with self.subTest(qty=qty): self.assertEqual(self.plan((('A',qty),)).runs[0].freight.band_code,expected)

    def test_actual_oversize_blocks_manual_and_default(self):
        a=self.item(max_pack_qty=4);self.code('A',((a,1),))
        self.good(self.spec(a,1,dimensions_mm=(1501,100,100)))
        self.good(self.rule(a,1,manual_band_code='S'))
        self.good(self.spec(a,2,dimensions_mm=(1701,None,None)))
        self.good(self.spec(a,3,dimensions_mm=(1600,100,None)))
        for n in (1,2,3):
            p=self.plan((('A',n),)); self.assertEqual((p.status,p.reason,p.runs),('HELD','SIZE_LIMIT_EXCEEDED',()))

    def test_partial_dimensions_minimum_size_boundaries(self):
        # Independent expected cases, all positions; fully unknown uses a
        # smaller synthetic contract to exercise all three boundary values.
        from itertools import permutations
        from dataclasses import replace
        from logistics_core.product_packing import PackSpec, _limit_exceeded
        contract=self.snapshot().packing.contract
        cases=(
            ((1499,100,100),1699), ((1500,100,100),1700), ((1501,100,100),1701),
            ((1598,100,None),1699), ((1599,100,None),1700), ((1600,100,None),1701),
            ((1697,None,None),1699), ((1698,None,None),1700), ((1699,None,None),1701),
        )
        for dims,lower in cases:
            for perm in set(permutations(dims)):
                with self.subTest(dims=perm):
                    spec=PackSpec(1,True,perm,None,None,None,None,None)
                    self.assertEqual(_limit_exceeded(spec,contract),'SIZE_LIMIT_EXCEEDED' if lower==1701 else None)
        unknown=PackSpec(1,True,(None,None,None),None,None,None,None,None)
        for limit,expected in ((4,None),(3,None),(2,'SIZE_LIMIT_EXCEEDED')):
            with self.subTest(limit=limit):
                self.assertEqual(_limit_exceeded(unknown,replace(contract,max_size_mm=limit)),expected)
        self.assertIsNone(_limit_exceeded(None,contract))

    def test_partial_size_precedes_freight_and_holds_only_affected_delivery(self):
        for mode in ('MANUAL','AUTO','CEILING','DEFAULT'):
            with self.subTest(mode=mode):
                a=self.item(max_pack_qty=10); self.code(mode,((a,1),))
                self.good(self.spec(a,1,dimensions_mm=(None,1699,None)))
                self.good(self.spec(a,2,dimensions_mm=(1698,None,None)))
                self.good(self.spec(a,3,dimensions_mm=(None,None,1697)))
                if mode=='MANUAL':
                    for qty in (1,2,3): self.good(self.rule(a,qty,manual_band_code='S'))
                elif mode=='AUTO':
                    for qty in (1,2,3): self.good(self.rule(a,qty,calculation_mode='AUTO',manual_band_code=None))
                elif mode=='CEILING':
                    self.good(self.spec(a,4,dimensions_mm=(1700,1,1)))
                    self.good(self.rule(a,4,manual_band_code='S'))
                snap=self.snapshot(mode)
                held=plan_delivery(snap,((mode,1),),max_boxes=10)
                self.assertEqual((held.status,held.reason,held.box_count,held.runs),('HELD','SIZE_LIMIT_EXCEEDED',0,()))
                for qty,dimensions in ((2,(1698,None,None)),(3,(None,None,1697))):
                    planned=plan_delivery(snap,((mode,qty),),max_boxes=10)
                    self.assertEqual((planned.status,planned.box_count,planned.runs[0].dimensions_mm),('PLANNED',1,dimensions))
                    expected={'MANUAL':'EXACT_MANUAL','AUTO':'DEFAULT','CEILING':'CEILING_MANUAL','DEFAULT':'DEFAULT'}[mode]
                    self.assertEqual(planned.runs[0].freight.source,expected)

    def test_weight_limit_explicit_only(self):
        cid=self.contract_id(max_weight_g=1000)
        a=self.item();self.code('A',((a,1),));self.good(self.spec(a,1,weight_g=1000));self.good(self.spec(a,2,weight_g=1001))
        self.assertEqual(plan_delivery(self.snapshot('A',cid=cid),(('A',1),),max_boxes=10).status,'PLANNED')
        self.assertEqual(plan_delivery(self.snapshot('A',cid=cid),(('A',2),),max_boxes=10).reason,'WEIGHT_LIMIT_EXCEEDED')
        self.assertEqual(self.plan((('A',2),)).status,'PLANNED')

    def test_auto_missing_not_ceiling_and_missing_rule_default(self):
        a=self.item();self.code('A',((a,1),));self.good(self.rule(a,1,calculation_mode='AUTO',manual_band_code='S'));self.good(self.rule(a,2,manual_band_code='E'))
        r=self.plan((('A',1),)).runs[0].freight
        self.assertEqual((r.band_code,r.source,r.reference_qty,r.reason),('C','DEFAULT',1,'AUTO_UNAVAILABLE'))
        r=self.plan((('A',3),)).runs[0].freight
        self.assertEqual((r.band_code,r.reason),('C','NO_RULE'))

    def test_ceiling_reference_dimensions_not_actual(self):
        a=self.item();self.code('A',((a,1),));self.good(self.spec(a,4,dimensions_mm=(1501,100,100)))
        self.good(self.rule(a,4,calculation_mode='AUTO',manual_band_code=None))
        p=self.plan((('A',3),));self.assertEqual(p.status,'PLANNED')
        self.assertEqual((p.runs[0].freight.band_code,p.runs[0].freight.reference_qty,p.runs[0].dimensions_mm),('C',4,None))
        self.assertEqual(self.plan((('A',4),)).status,'HELD')

    def test_manual_auto_mismatch_and_ceiling_auto(self):
        a=self.item();self.code('A',((a,1),));self.good(self.spec(a,4,dimensions_mm=(500,100,100)))
        self.good(self.rule(a,4,manual_band_code='B'))
        r=self.plan((('A',4),)).runs[0].freight
        self.assertEqual((r.band_code,r.automatic_band,r.reason),('B','S','MANUAL_AUTO_MISMATCH'))
        b=self.item();self.code('B',((b,1),));self.good(self.spec(b,4,dimensions_mm=(500,100,100)));self.good(self.rule(b,4,calculation_mode='AUTO',manual_band_code='B'))
        r=self.plan((('B',3),)).runs[0].freight
        self.assertEqual((r.band_code,r.reference_qty,r.source,r.reason),('S',4,'CEILING_AUTO','MANUAL_AUTO_MISMATCH'))

    def test_recommendation_not_dimensions_and_inactive_optional(self):
        active=self.good(self.master.register_material(material_name='LARGE',material_type='BOX',dimensions_mm=(2000,2000,2000),**self.args())).entity_id
        inactive=self.good(self.master.register_material(material_name='OLD',material_type='BAG',is_active=False,**self.args())).entity_id
        a=self.item(dimensions_mm=(2000,2000,2000));self.code('A',((a,1),));self.good(self.spec(a,1,recommended_material_id=active));self.good(self.spec(a,2,recommended_material_id=inactive))
        p=self.plan((('A',1),));self.assertEqual((p.status,p.runs[0].recommended_material_id,p.runs[0].recommended_material_name),('PLANNED',active,'LARGE'))
        self.assertIsNone(self.plan((('A',2),)).runs[0].recommended_material_id)

    def test_compressed_limits_and_overflow(self):
        a=self.item(manufacturer_box_qty=4);self.code('A',((a,1),))
        p=self.plan((('A',10003),),2501)
        self.assertEqual((p.box_count,[(r.pack_qty,r.count) for r in p.runs]),(2501,[(4,2500),(3,1)]))
        self.assertEqual(self.plan((('A',10003),),2500).reason,'SYNTHETIC_BOX_LIMIT')
        b=self.item(max_pack_qty=1);self.code('B',((b,2),));self.code('ONE',((b,1),))
        self.assertEqual(self.plan((('B',2**63-1),)).reason,'QUANTITY_OVERFLOW')
        self.assertEqual(self.plan((('ONE',2**63-1),('ONE',1))).reason,'QUANTITY_OVERFLOW')
        self.assertEqual(self.plan((('ONE',2**63-1),)).reason,'SYNTHETIC_BOX_LIMIT')
        p=self.plan((('ONE',2**63-1),),2**63-1);self.assertEqual((p.box_count,len(p.runs)),(2**63-1,1))

    def test_invalid_code_whole_delivery_and_other_delivery_independent(self):
        a=self.item();b=self.item(is_active=False);self.code('A',((a,1),));self.code('B',((b,1),))
        for bad in ('a','B',' A'):
            p=self.plan((('A',1),(bad,1)));self.assertEqual((p.status,p.runs),('HELD',()))
        self.assertEqual(self.plan((('A',1),)).status,'PLANNED')
        self.assertEqual(plan_delivery(self.snapshot('A'),(('A',True),),max_boxes=10).reason,'INVALID_ORDER_LINE')

    def test_contract_validation_atomic_and_seal(self):
        for bands in ((('C',1200),),(('E',1600),),(('C',1600),('S',1600))):
            with self.subTest(bands=bands),self.assertRaises(ValueError): self.contract_id(bands=bands)
        self.assertFalse(self.sql('INSERT INTO freight_bands VALUES(?,?,?)',(self.contract,'NEW',500)).ok)
        self.assertFalse(self.sql('UPDATE freight_contracts SET is_sealed=0 WHERE contract_id=?',(self.contract,)).ok)
        self.assertFalse(self.sql('INSERT OR REPLACE INTO freight_bands VALUES(?,?,?)',(self.contract,'C',1400)).ok)
        self.assertEqual(len(self.snapshot().packing.contract.bands),6)
        original=dbm._Sql.execute
        def fail(sql,statement,parameters=(),**kw):
            if statement.startswith('INSERT INTO freight_bands') and 'D' in parameters: raise RuntimeError('TEST')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fail):
            r=self.master.register_contract(carrier_code='TEST',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=BANDS,**self.args())
        self.assertFalse(r.ok)
        self.assertEqual(self.good(self.sql('SELECT count(*) FROM freight_contracts')),[(1,)])
        self.assertEqual(self.good(self.sql('SELECT count(*) FROM freight_bands')),[(6,)])

    def test_new_registration_rejects_duplicate_invalid_fk_and_rolls_back(self):
        a=self.item();self.code('A',((a,1),));self.good(self.spec(a,1))
        before=self.snapshot('A').revision_id
        self.assertFalse(self.spec(a,1).ok)
        self.assertFalse(self.spec(a,2,recommended_material_id=999).ok)
        self.assertFalse(self.rule(a,1,manual_band_code='Z').ok)
        with self.assertRaises(ValueError):self.spec(a,2,dimensions_mm=(True,None,None))
        self.assertEqual(self.snapshot('A').revision_id,before)
        self.assertFalse(self.sql('INSERT OR REPLACE INTO packing_specs(item_id,pack_qty,is_packable) VALUES(?,?,?)',(a,1,0)).ok)
        self.assertEqual(len(self.snapshot('A').packing.items[0].specs),1)

    def test_read_same_transaction_and_snapshot_revision(self):
        a=self.item();self.code('A',((a,1),))
        before=self.snapshot('A')
        self.good(self.spec(a,1,invoice_name='NEW'))
        original=dbm._connect; seen=[]
        def traced(path,read_only):
            seen.append(read_only);return original(path,read_only)
        with patch.object(dbm,'_connect',traced): after=self.snapshot('A')
        self.assertEqual(seen,[True]);self.assertEqual(after.revision_id,before.revision_id+1)
        self.assertEqual(plan_delivery(before,(('A',1),),max_boxes=10).runs[0].invoice_name,'ITEM 1팩')
        self.assertEqual(plan_delivery(after,(('A',1),),max_boxes=10).runs[0].invoice_name,'NEW')
        self.assertFalse(self.master.repository().read_codes(('A',),contract_id=999).ok)
        with self.assertRaises(ValueError):plan_delivery(self.good(self.master.repository().read_codes(('A',))),(('A',1),),max_boxes=10)

    def test_contract_item_isolation_and_invalid_upper(self):
        a=self.item(); b=self.item(); self.code('A',((a,1),)); self.code('B',((b,1),))
        other=self.contract_id()
        self.good(self.rule(b,2,manual_band_code='E'))
        self.good(self.rule(a,2,contract_id=other,manual_band_code='S'))
        self.assertEqual(self.plan((('A',1),)).runs[0].freight.reason,'NO_RULE')
        self.good(self.rule(a,2,calculation_mode='AUTO',manual_band_code=None))
        self.good(self.rule(a,3,manual_band_code='E'))
        r=self.plan((('A',1),)).runs[0].freight
        self.assertEqual((r.band_code,r.reference_qty,r.reason),('C',2,'AUTO_UNAVAILABLE'))

    def test_composite_total_box_limit_no_partial_plan(self):
        a=self.item(max_pack_qty=1);b=self.item(max_pack_qty=1);self.code('A',((a,3),(b,3)))
        p=self.plan((('A',1),),5)
        self.assertEqual((p.status,p.reason,p.box_count,p.runs),('HELD','SYNTHETIC_BOX_LIMIT',0,()))
        self.assertEqual(self.plan((('A',1),),6).box_count,6)

    def test_new_registration_history_atomic(self):
        a=self.item();self.code('A',((a,1),));before=self.snapshot('A').revision_id
        original=dbm._Sql.execute
        def fail(sql,statement,parameters=(),**kw):
            if statement.startswith('INSERT INTO master_revisions'):raise RuntimeError('TEST')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fail):self.assertFalse(self.spec(a,1).ok)
        self.assertEqual(self.snapshot('A').revision_id,before)
        self.assertEqual(self.snapshot('A').packing.items[0].specs,())
        self.good(self.spec(a,1))
        history=json.loads(self.good(self.sql('SELECT changes_json FROM master_revisions ORDER BY revision_id DESC LIMIT 1'))[0][0])
        self.assertEqual(history[0]['table'],'packing_specs')
        self.assertEqual(history[0]['after']['pack_qty'],1)


if __name__=='__main__':unittest.main()
