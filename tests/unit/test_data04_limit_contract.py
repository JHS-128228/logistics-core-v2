"""Explicit profile/command/history boundary tests, no new persistent authority."""
from dataclasses import asdict, replace
from types import SimpleNamespace
import unittest
from logistics_core import _persistent_pair as pp, _persistent_runtime as pr
from logistics_core._persistent_history import _history_config, _collect
from logistics_core._ledger_replay import _plan_for_work
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.operation_store import _canonical
from test_order_resolution import obs


class LimitContractTests(unittest.TestCase):
    def test_explicit_profile_not_inferred_from_none(self):
        for version, limits in ((1, PlanningLimits(256,4096,4096)), (2,PlanningLimits(None,None,None))):
            self.assertEqual(pp._validate_config(('NV01',),1,limits,input_limit_version=version),('NV01',))
        for version,limits in ((1,PlanningLimits(None,None,None)),(2,PlanningLimits(256,4096,4096)),
            (2,PlanningLimits(None,4096,None)),(1,PlanningLimits(True,1,1)),(True,PlanningLimits(1,1,1)),
            (3,PlanningLimits(None,None,None)),(1,PlanningLimits(257,4096,4096))):
            with self.subTest(version=version,limits=limits), self.assertRaises(ValueError):
                pp._validate_config(('NV01',),1,limits,input_limit_version=version)

    def test_workload_payload_count_and_exact_ascii_bytes(self):
        value={'mapping':{str(i):'한' for i in range(5000)},'array':['한😀']*5000,
               'large':['x'*4096]*1050}
        self.assertEqual(pr._validate_payload(value,limit=None),len(_canonical(value).encode('ascii')))
        self.assertGreater(pr._validate_payload(value,limit=None),4*1024*1024)
        with self.assertRaises(ValueError): pr._validate_payload(value)

    def test_workload_structural_guards_retained(self):
        nested=None
        for _ in range(26): nested=[nested]
        for value in (nested, 'x'*4097, 2**63, -2**63-1, {1:'x'}, 1.5,
                      replace(obs(),order_key='\x01'*4096,object_ref='\x01'*4096)):
            with self.subTest(type=type(value)), self.assertRaises(ValueError):
                pr._validate_payload(value,limit=None)
        for limit in (True,0,-1,'none'):
            with self.assertRaises(ValueError): pr._validate_payload({},limit=limit)

    def descriptor(self,version,limits):
        return dict(input_limit_version=version,descriptor_version=2,accounts=['NV01'],contract_id=1,
                    limits=asdict(limits),master={'identity':'a'*32})

    def test_history_contract_exact_version(self):
        d=self.descriptor(2,PlanningLimits(None,None,None))
        cfg=_history_config(d)
        self.assertEqual(cfg.input_limit_version,2)
        self.assertEqual(cfg.intent['limits'],d['limits'])
        for version,limits in ((1,PlanningLimits(None,None,None)),(2,PlanningLimits(1,1,1)),(3,PlanningLimits(None,None,None))):
            with self.assertRaises(BoundaryError): _history_config(self.descriptor(version,limits))
        d['descriptor_version']=1
        with self.assertRaises(BoundaryError): _history_config(d)

    def test_replay_explicit_profile_and_no_implicit_upgrade(self):
        work='NV01-20261208-P01'
        d=self.descriptor(2,PlanningLimits(None,None,None))
        args=dict(account='NV01',day='2026-12-08',kind='P',targets=['TARGET_'+f'{i:048X}' for i in range(5000)],
                  coverage_execution='NV01-20261208-Q01-E01',evidence='EVIDENCE_TEST',config=_history_config(d).intent)
        plan=dict(action='START_CLOSE',args=args)
        text=_canonical(plan)
        self.assertEqual(_plan_for_work(text,work,input_limit_version=2),plan)
        with self.assertRaises((BoundaryError,ValueError)): _plan_for_work(text,work)
        args['targets']=args['targets'][:1]
        with self.assertRaises((BoundaryError,ValueError)): _plan_for_work(_canonical(plan),work)
        args['config']['limits']=asdict(PlanningLimits(256,4096,4096))
        with self.assertRaises((BoundaryError,ValueError)): _plan_for_work(_canonical(plan),work,input_limit_version=2)

    def test_unbounded_history_rejects_synthetic_limit_marker(self):
        cfg=_history_config(self.descriptor(2,PlanningLimits(None,None,None)))
        plan={'action':'BEGIN','args':{}}
        domain={'shipments':[['NV01','TARGET_X','I','HELD','COHORT_LIMIT',None,None,None,None]],'order_coverage':[]}
        result={'before':{'order_domain':domain},'after':{'order_domain':domain}}
        row=[None]*12; row[6]=_canonical(plan); row[11]=_canonical(result)
        with self.assertRaisesRegex(BoundaryError,'HISTORICAL_COHORT_MISMATCH'):
            _collect(None,cfg,logical_records=[(row,None)])

    def test_master_projection_count_free_read(self):
        # Derived in-memory historical rows, no durable authority or writes to a real MASTER.
        import sqlite3
        from logistics_core import product_master as pm
        from logistics_core.database import _Sql
        conn=sqlite3.connect(':memory:'); self.addCleanup(conn.close)
        for ddl in pm._schema_statements():
            if ddl.startswith('CREATE TABLE '): conn.execute(ddl)
        n=257
        conn.executemany('INSERT INTO physical_items(item_id,item_name,base_unit,display_order,is_active,max_pack_qty) VALUES(?,?,?,?,?,?)',
                         [(i,f'ITEM-{i}','PACK',i,1,1) for i in range(1,n+1)])
        conn.executemany('INSERT INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(?,?,1,1)',[(i,f'PRODUCT-{i}') for i in range(1,n+1)])
        conn.executemany('INSERT INTO sales_product_components VALUES(?,?,1)',[(i,i) for i in range(1,n+1)])
        conn.executemany('INSERT INTO product_codes(code,sales_product_id,is_active) VALUES(?,?,1)',[(f'C{i}',i) for i in range(1,n+1)])
        conn.execute("INSERT INTO freight_contracts VALUES(1,'SYN',0,257,1000,'B1',1)")
        conn.executemany('INSERT INTO freight_bands VALUES(1,?,?)',[(f'B{i}',i) for i in range(1,n+1)])
        conn.executemany('INSERT INTO packing_specs(item_id,pack_qty,is_packable) VALUES(?,1,1)',[(i,) for i in range(1,n+1)])
        conn.executemany("INSERT INTO freight_rules(contract_id,item_id,pack_qty,calculation_mode,manual_band_code) VALUES(1,?,1,'MANUAL','B1')",[(i,) for i in range(1,n+1)])
        conn.executemany('INSERT INTO packing_specs(item_id,pack_qty,is_packable) VALUES(1,?,1)',[(i,) for i in range(2,n+1)])
        conn.executemany("INSERT INTO freight_rules(contract_id,item_id,pack_qty,calculation_mode,manual_band_code) VALUES(1,1,?,'MANUAL','B1')",[(i,) for i in range(2,n+1)])
        conn.execute('PRAGMA query_only=ON')
        conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER,32)
        sql=_Sql(conn,[])
        codes=tuple(f'C{i}' for i in range(n,0,-1))+('C1','MISSING')
        with self.assertRaises((BoundaryError,ValueError)):
            pm._read_codes_snapshot(sql,'a'*32,codes,1,revision=7)
        snap=pm._read_codes_snapshot(sql,'a'*32,codes,1,revision=7,bounded=False)
        self.assertEqual(tuple(r.code for r in snap.results),codes)
        self.assertEqual(len(snap.packing.items),n)
        self.assertEqual(len(snap.packing.contract.bands),n)
        self.assertEqual([s.quantity for s in snap.packing.items[0].specs],list(range(1,n+1)))
        self.assertEqual([s.quantity for s in snap.packing.items[0].freight_rules],list(range(1,n+1)))
        self.assertEqual(snap.results[-1].status,'UNREGISTERED_CODE')

    def test_prepared_profile_is_not_durable_authority(self):
        from unittest.mock import patch
        from logistics_core._persistent_backup import _capture_bindings
        with patch.object(pp.pb,'_create_bootstrap',side_effect=AssertionError('unexpected creation')):
            with self.assertRaisesRegex(ValueError,'INVALID_PERSISTENT_LIMITS'):
                pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(None,None,None))
        with self.assertRaisesRegex(BoundaryError,'CAPTURE_DESCRIPTOR_MISMATCH'):
            _capture_bindings(self.descriptor(2,PlanningLimits(None,None,None)),'a'*64)

    def test_normalized_observation_limit_in_replay(self):
        from logistics_core.order_workflow import QueryBatch
        o=replace(obs(),order_key='\x01'*4096,object_ref='\x01'*4096)
        cfg=_history_config(self.descriptor(2,PlanningLimits(None,None,None)))
        plan={'action':'FINISH_QUERY_CYCLE','args':dict(execution='NV01-20261208-Q01-E01',
            evidence='EVIDENCE_TEST',observed_count=1,batch=asdict(QueryBatch(0,1,(o.item_key,),(o,))),config=cfg.intent)}
        # A generic JSON dictionary alone has no Observation type annotation.
        self.assertGreater(pr._validate_payload(plan,limit=None),32*1024)
        with self.assertRaisesRegex(ValueError,'OBSERVATION_LIMIT'):
            _plan_for_work(_canonical(plan),'NV01-20261208-Q01',input_limit_version=2)
