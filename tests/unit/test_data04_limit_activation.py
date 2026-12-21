"""New durable profile, using only isolated synthetic pairs."""
from dataclasses import replace
from datetime import datetime, timezone
import hashlib
import json
import shutil
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox, batch_payload, box_payload
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, query, good, DAY
from test_order_resolution import obs
from cycle_helpers import close


class LimitActivationTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(None,None,None),input_limit_version=2)
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.manager=pr._PersistentMasterManager(self.ref)
        self.n=0

    def write(self,name,**kwargs):
        self.n+=1
        return good(self.manager.execute(name,change_id=f'LIMIT-{self.n}',actor_ref='TEST',reason='SYNTHETIC',**kwargs))

    def seed(self,*,large=False,cap=4):
        i=self.write('register_item',item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=cap).entity_id
        self.write('register_product',product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        bands=tuple((f'B{i:03}',i) for i in range(1,258)) if large else (('C',257),)
        self.write('register_contract',carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code=bands[-1][0],bands=bands)

    def test_actual_master_257_bands_order_close_reopen_backup(self):
        self.seed(large=True)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1')
            query(r,e,'CMD_QUERY1',(obs('A'),),0)
            final=close(r,WorkKind.F,'CMD_FINAL','A',0)
            self.assertEqual(final['after']['session'][0][3],'CLOSED')
            view=good(r.order_view('NV01'))
            self.assertEqual(len(view['mock_box_tracking']),3)
        ref=pr._load_open_config(pr._open_config(self.ref))
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.order_view('NV01')),view)
            self.assertTrue(r.history('CMD_FINAL_FINISH').ok)
        h=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,h.path)
        m=backup._verify_capture(h)
        self.assertEqual(m['source_descriptor']['input_limit_version'],2)
        c=backup._inactive_candidate(h); self.addCleanup(shutil.rmtree,c.path)
        self.assertEqual(backup._verify_capture(c)['databases'],m['databases'])

    def test_live_order_config_boundary_payloads(self):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            config=r._runtime._store._order_config
            self.assertEqual(config.input_limit_version,2)
            observations=tuple(obs(f'A{i}') for i in range(257))
            batch=QueryBatch(0,1,tuple(o.item_key for o in observations),observations)
            self.assertEqual(len(batch_payload(config,batch,'NV01')['batch']['observations']),257)
            boxes=tuple(MockBox('NV01','WORK',1,'TARGET_X',i,f'{i:010d}') for i in range(1,4098))
            self.assertEqual(len(box_payload(config,boxes,'NV01','WORK')),4097)
            with self.assertRaises(ValueError): box_payload(config,boxes+(replace(boxes[0],ordinal=2**63),),'NV01','WORK')

    def test_actual_4097_box_plan_freeze_and_reopen(self):
        self.seed(cap=1)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1')
            query(r,e,'CMD_QUERY1',(obs('A',initial_quantity=4097,remaining_quantity=4097),),0)
            view=good(r.order_view('NV01')); row=view['shipments'][0]
            self.assertEqual(row[3],'OPEN')
            self.assertEqual(json.loads(row[5])['plan']['box_count'],4097)
            start=good(r.execute('start_close','CMD_START','NV01',DAY,WorkKind.P,(row[1],),e,'EVIDENCE_FREEZE'))
            self.assertEqual(start['after']['run'][0][3],'IN_PROGRESS')
            frozen=good(r.order_view('NV01'))
            self.assertEqual(frozen['shipments'][0][3],'FROZEN')
            self.assertEqual(frozen['mock_box_tracking'],[])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),frozen)

    def test_aggregate_overflow_confirmed_nonapply_and_next_query(self):
        self.seed(cap=1)
        from logistics_core.database import DbState
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1')
            items=tuple(obs(a,initial_quantity=2**63-1,remaining_quantity=2**63-1) for a in ('A','B'))
            result=r.execute('finish_query','CMD_OVERFLOW',e,'EVIDENCE_QUERY',2,batch=QueryBatch(0,1,('A','B'),items))
            self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed)
            self.assertEqual(good(r.order_view('NV01'))['shipments'],[])
            query(r,e,'CMD_VALID',(obs('C'),),0)
            self.assertEqual(len(good(r.order_view('NV01'))['shipments']),1)

    def test_actual_large_raw_and_individual_backup(self):
        from logistics_core.raw_store import ContentDisposition, ResponsePurpose
        self.seed()
        body=b'{"synthetic":"'+b'x'*(2*1024*1024)+b'"}'
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1')
            r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',datetime(2026,12,8,tzinfo=timezone.utc),body,
                                       ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            query(r,e,'CMD_QUERY1',(obs('A'),),0)
            close(r,WorkKind.F,'CMD_FINAL','A',0)
        m=backup._capture_individual(self.ref,'MASTER'); self.addCleanup(shutil.rmtree,m.path)
        o=backup._capture_individual(self.ref,'OPERATIONS'); self.addCleanup(shutil.rmtree,o.path)
        manifest=backup._verify_individual_capture(o,master_evidence=m)
        self.assertEqual(manifest['source_descriptor']['input_limit_version'],2)
        self.assertEqual(len(manifest['artifacts']),1)
        art=manifest['artifacts'][0]
        self.assertEqual(art['byte_count'],len(body))
        self.assertEqual(hashlib.sha256((o.path/'artifacts'/art['ref']).read_bytes()).hexdigest(),hashlib.sha256(body).hexdigest())

    def test_large_master_management_and_receipt_replay(self):
        from logistics_core.product_master import ManagementEdit
        self.seed()
        targets=tuple(('physical_items',(i,)) for i in range(1,258))
        before=good(self.manager.read_management(targets))
        self.assertEqual(len(before.rows),257)
        self.assertIsNotNone(before.rows[0].fields)
        self.assertTrue(all(r.fields is None for r in before.rows[1:]))
        edits=tuple(ManagementEdit('physical_items',(i,),1,(('item_name','NEW'),)) for i in range(1,258))
        kwargs=dict(origin=before.origin,edits=edits,change_id='LARGE-EDIT',actor_ref='TEST',reason='SYNTHETIC')
        rejected=good(self.manager.execute('edit',**kwargs))
        self.assertEqual(rejected.outcome,'REJECTED')
        self.assertEqual(rejected.message,'TARGET_NOT_FOUND')
        self.assertEqual(good(self.manager.read_management(targets)),before)
        manager=pr._PersistentMasterManager(pr._load_open_config(pr._open_config(self.ref)))
        self.assertEqual(good(manager.execute('edit',**kwargs)),rejected)
        self.assertEqual(good(manager.read_management(targets)),before)
