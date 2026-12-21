"""Actual V2 MASTER management using existing CORE commands and role guard."""
from contextlib import closing
import hashlib
import shutil
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import product_master as pm
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DisposableDatabase
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, query, good
from cycle_helpers import close
from test_order_resolution import obs


@unittest.skipUnless(sys.platform=='linux','Linux native synthetic candidate')
class LedgerMasterManagerTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.m=pr._PersistentMasterManager(self.ref)
        self.lock=self.ref.path/pp._MASTER_LOCK
        self.fence_path=self.ref.path/pf._NAMES['MASTER']
        self.n=0

    def args(self):
        self.n+=1
        return dict(change_id=f'MANAGER-{self.n}',actor_ref='TEST',reason='SYNTHETIC')

    def item(self):
        return good(self.m.execute('register_item',item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4,**self.args())).entity_id

    def snapshot(self):
        return {str(p.relative_to(self.ref.path)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.ref.path.rglob('*') if p.is_file()}

    def fence(self):
        return pb._read_file(self.fence_path)

    def assert_clean(self):
        self.assertEqual(self.lock.read_bytes(),b'\x00')
        self.assertEqual(self.fence()['state'],'CLEAN')
        self.assertIsNone(self.fence()['pending_intent'])

    def test_registration_edit_noop_rejected_duplicate(self):
        g=good(self.m.execute('register_packing_group',group_name='G',**self.args())).entity_id
        mat=good(self.m.execute('register_material',material_name='BOX',material_type='BOX',**self.args())).entity_id
        i=good(self.m.execute('register_item',item_name='ITEM',base_unit='팩',packing_group_id=g,max_pack_qty=4,**self.args())).entity_id
        good(self.m.execute('register_product',product_name='SALE',components=((i,1),),code='X',**self.args()))
        c=good(self.m.execute('register_contract',carrier_code='SYN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('C',1200),('E',1600)),**self.args())).entity_id
        good(self.m.execute('register_pack_spec',item_id=i,pack_qty=2,is_packable=True,recommended_material_id=mat,**self.args()))
        good(self.m.execute('register_freight_rule',item_id=i,contract_id=c,pack_qty=2,calculation_mode='MANUAL',manual_band_code='C',**self.args()))
        snap=good(self.m.read_management((('physical_items',(i,)),('product_codes',('X',)))))
        self.assertEqual(snap.revision_id,7)
        edit=pm.ManagementEdit('physical_items',(i,),1,(('item_name','NEW'),))
        plan=dict(origin=snap.origin,edits=(edit,),**self.args())
        changed=good(self.m.execute('edit',**plan)); self.assertEqual(changed.outcome,'CHANGED')
        self.assertEqual(good(self.m.execute('edit',**plan)),changed)
        self.assertEqual(good(self.m.execute('edit',origin=snap.origin,edits=(edit,),**self.args())).outcome,'REJECTED')
        noop=pm.ManagementEdit('physical_items',(i,),2,(('item_name','NEW'),))
        self.assertEqual(good(self.m.execute('edit',origin=snap.origin,edits=(noop,),**self.args())).outcome,'NOOP')
        self.assertEqual(good(self.m.read_management((('physical_items',(i,)),))).revision_id,8)
        self.assert_clean()

    def test_read_management_no_mutation_and_fresh_process(self):
        self.item(); before=self.snapshot()
        expected=good(self.m.read_management((('physical_items',(1,)),)))
        self.assertEqual(expected.revision_id,1); self.assertEqual(self.snapshot(),before)
        script='''import sys
from logistics_core import _persistent_runtime as p
r=p._load_open_config(sys.stdin.buffer.read())
a=p._PersistentMasterManager(r).read_management((("physical_items",(1,)),))
assert a.ok and a.value.revision_id==1 and dict(a.value.rows[0].fields)['item_name']=='SYN ITEM',a
print('READ_OK')
'''
        result=subprocess.run([sys.executable,'-c',script],input=pr._open_config(self.ref),capture_output=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stderr.decode()); self.assertEqual(result.stdout.strip(),b'READ_OK')
        self.assertEqual(self.snapshot(),before)

    def test_marker_rejected_before_sql_for_both_entries(self):
        for marker in (b'\x01',b'\x02',b'',b'\x00\x00'):
            self.lock.write_bytes(marker); before=self.snapshot()
            with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
                with self.assertRaises(BoundaryError): self.item()
                with self.assertRaises(BoundaryError): self.m.read_management((('physical_items',(1,)),))
            self.assertEqual(self.snapshot(),before)

    def test_master_close_failure_blocks_read_and_write(self):
        original=pb._fsync_dir
        def fail(path,identity):
            if path==self.ref.path and self.fence()['reason']=='NORMAL_CLOSE':
                raise OSError('MASTER CLEAN flush')
            return original(path,identity)
        with patch.object(pb,'_fsync_dir',side_effect=fail),self.assertRaisesRegex(OSError,'MASTER CLEAN flush'):
            self.item()
        self.assertEqual(self.fence()['state'],'CLEAN'); self.assertEqual(self.lock.read_bytes(),b'\x01')
        before=self.snapshot()
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError): self.item()
            with self.assertRaises(BoundaryError): self.m.read_management((('physical_items',(1,)),))
        self.assertEqual(self.snapshot(),before)

    def test_master_tamper_blocks_both_entries(self):
        i=self.item()
        with closing(sqlite3.connect(self.ref.path/pp._MASTER)) as con:
            con.execute('UPDATE physical_items SET item_name=?,row_version=row_version+1 WHERE item_id=?',('TAMPER',i)); con.commit()
        before=self.snapshot()
        with self.assertRaises(BoundaryError): self.m.read_management((('physical_items',(i,)),))
        with self.assertRaises(BoundaryError): self.item()
        self.assertEqual(self.snapshot(),before)

    def test_actual_order_flow_and_no_reverse_role_lock(self):
        i=self.item()
        good(self.m.execute('register_product',product_name='SYN SALE',code='SYN-ONE',components=((i,1),),**self.args()))
        good(self.m.execute('register_contract',carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)),**self.args()))
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1'); query(r,e,'CMD_QUERY1',(obs('A'),),0)
            close(r,WorkKind.P,'CMD_PART','A',0); prior=good(r.order_view('NV01'))
            # Existing ops lease is already held; independent MASTER command
            # must not request another ops lease. Old shipment stays identical.
            self.item(); self.assertEqual(good(r.order_view('NV01')),prior)
            _,e=begin(r,WorkKind.Q,'CMD_Q2'); query(r,e,'CMD_QUERY2',(obs('B'),),1)
            close(r,WorkKind.F,'CMD_FINAL','B',10)
            final=good(r.order_view('NV01'))
            self.assertEqual(len(final['shipments']),2)
            self.assertEqual(len(final['mock_box_tracking']),6)
        self.assert_clean()
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),final)
