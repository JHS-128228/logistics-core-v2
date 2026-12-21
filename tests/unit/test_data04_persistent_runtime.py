"""Private synthetic Linux pair: real restart, locking and failure boundaries."""
from datetime import date
import hashlib
import multiprocessing as mp
import os
import shutil
import sqlite3
import sys
import unittest
from unittest.mock import patch
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core import _persistent_runtime as pr, _persistent_fence as pf, _persistent_boundary as pb
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox, OrderConfig
from logistics_core.identifiers import WorkKind
from logistics_core.workflow_runtime import WorkflowRuntime
from test_order_resolution import obs
DAY=date(2026,12,3)

def good(r):
    if not r.ok: raise AssertionError(r)
    return r.value

def begin(r,kind,key):
    b=good(r.execute('begin',key,'NV01',DAY,kind))
    return b['work'],b['after']['attempts'][-1][0]

def query(r,e,key,items,start):
    return good(r.execute('finish_query',key,e,'EVIDENCE_QUERY',len(items),batch=QueryBatch(start,start+1,tuple(o.item_key for o in items),items)))

def close(r,kind,key,item,tracking_start):
    w,e=begin(r,kind,key+'_BEGIN')
    target=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]==item)
    good(r.execute('freeze',key+'_FREEZE',e,(target,),'EVIDENCE_FREEZE'))
    return good(r.execute('finish_close',key+'_FINISH',e,'EVIDENCE_MOCK',mock_boxes=tuple(MockBox('NV01',w,1,target,i,f'{tracking_start+i:010d}') for i in range(1,4))))

def child(ref,pipe,action):
    try:
        if action=='finish':
            with pr._open_workflow(ref) as r:
                before=good(r.order_view('NV01'))
                _,e=begin(r,WorkKind.Q,'CMD_Q2'); query(r,e,'CMD_QUERY2',(obs('B'),),1)
                f=close(r,WorkKind.F,'CMD_FINAL','B',10); after=good(r.order_view('NV01'))
            pipe.send(('DONE',before,after,f['after']['session']))
        elif action=='hold':
            with pr._open_workflow(ref):
                pipe.send('HELD'); pipe.recv()
        elif action=='crash_master':
            def stop(self,result):
                pipe.send(('COMMITTED',result.ok)); pipe.recv()
            with patch.object(pr._MasterWriteGuard,'after',stop):
                pr._PersistentMasterManager(ref).execute('register_item',item_name='CRASH',base_unit='팩',manufacturer_box_qty=4,change_id='CRASH',actor_ref='TEST',reason='SYNTHETIC')
        elif action=='crash_ops':
            def stop(self,result):
                pipe.send(('COMMITTED',result.ok)); pipe.recv()
            with patch.object(pr._OpsGuard,'after',stop):
                with pr._open_workflow(ref) as r: begin(r,WorkKind.Q,'CMD_CRASH')
        elif action=='journal':
            with sqlite3.connect(ref.path/'LogisticsOperations.db') as c:
                c.execute('BEGIN IMMEDIATE'); c.execute('UPDATE db_identity SET generation=generation+1')
                pipe.send('JOURNAL'); pipe.recv()
    except BaseException as e:
        pipe.send(('ERROR',type(e).__name__,str(e)))
    finally: pipe.close()

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class PersistentRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.ctx=mp.get_context('spawn'); self.n=0
    def args(self):
        self.n+=1; return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')
    def seed(self):
        i=good(self.master.execute('register_item',item_name='SYN ITEM',base_unit='팩',manufacturer_box_qty=4,**self.args())).entity_id
        good(self.master.execute('register_product',product_name='SYN SALE',code='SYN-ONE',components=((i,1),),**self.args()))
        good(self.master.execute('register_contract',carrier_code='SYNTHETIC_HANJIN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('S',600),('C',1200),('E',1600)),**self.args()))
    def launch(self,action):
        a,b=self.ctx.Pipe(); p=self.ctx.Process(target=child,args=(self.ref,b,action)); p.start(); b.close()
        self.addCleanup(a.close); self.addCleanup(self.stop,p)
        self.assertTrue(a.poll(60),'child did not respond'); return p,a,a.recv()
    @staticmethod
    def stop(p):
        if p.is_alive(): p.kill()
        p.join(10); p.close()
    def fence(self,role): return pb._read_file(self.ref.path/pf._NAMES[role],limit=pf._LIMIT)
    def test_actual_partial_close_restart_final_close(self):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1'); query(r,e,'CMD_QUERY1',(obs('A'),),0)
            close(r,WorkKind.P,'CMD_PART','A',0); prior=good(r.order_view('NV01'))
        self.assertEqual(self.fence('OPERATIONS')['state'],'CLEAN')
        good(self.master.execute('register_item',item_name='OTHER',base_unit='팩',manufacturer_box_qty=2,**self.args()))
        p,a,result=self.launch('finish'); p.join(60)
        self.assertEqual(result[0],'DONE',result); self.assertEqual(result[1],prior)
        self.assertEqual([s[3] for s in result[2]['shipments']],['MOCK_COMPLETED']*2)
        self.assertEqual(result[3][0][3],'CLOSED')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),result[2]); self.assertTrue(r.history('CMD_FINAL_FINISH').ok)
    def test_lock_competition_and_dirty_restart(self):
        p,a,result=self.launch('hold'); self.assertEqual(result,'HELD')
        with self.assertRaises(AccountBusy):
            with pr._open_workflow(self.ref): pass
        p.kill(); p.join(10)
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            with pr._open_workflow(self.ref): pass
    def test_master_commit_then_process_death(self):
        p,a,result=self.launch('crash_master'); self.assertEqual(result,('COMMITTED',True)); p.kill(); p.join(10)
        self.assertEqual(self.fence('MASTER')['state'],'DIRTY'); self.assertIsNotNone(self.fence('MASTER')['pending_intent'])
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'): pr._PersistentReadRepository(self.ref)
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            self.master.execute('register_item',item_name='NEW',base_unit='팩',manufacturer_box_qty=4,**self.args())
    def test_ops_commit_then_process_death(self):
        p,a,result=self.launch('crash_ops'); self.assertEqual(result,('COMMITTED',True)); p.kill(); p.join(10)
        self.assertEqual(self.fence('OPERATIONS')['state'],'DIRTY'); self.assertEqual(self.fence('OPERATIONS')['pending_intent']['key'],'CMD_CRASH')
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            with pr._open_workflow(self.ref): pass
    def test_real_journal_preserved(self):
        p,a,result=self.launch('journal'); self.assertEqual(result,'JOURNAL'); p.kill(); p.join(10)
        journal=self.ref.path/'LogisticsOperations.db-journal'; self.assertTrue(journal.is_file())
        def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
        before=(digest(journal),digest(self.ref.path/'LogisticsOperations.db'))
        with self.assertRaisesRegex(BoundaryError,'RECOVERY_REQUIRED'):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(before,(digest(journal),digest(self.ref.path/'LogisticsOperations.db')))
    def test_role_and_legacy_mode_separate(self):
        repo=pr._PersistentReadRepository(self.ref)
        self.assertFalse(hasattr(repo,'execute')); self.assertFalse(hasattr(repo,'read_management'))
        with self.assertRaises(ValueError):
            with WorkflowRuntime.create(('NV01',),order_config=OrderConfig(repo,1,PlanningLimits(20,100,100))): pass
    def test_file_replacement_denied(self):
        path=self.ref.path/'ProductMaster.db'; other=path.with_suffix('.other')
        shutil.copyfile(path,other); other.chmod(0o600); os.replace(other,path)
        with self.assertRaisesRegex(BoundaryError,'FILE_CHANGED'): pr._PersistentReadRepository(self.ref)
    def test_oversized_input_does_not_dispatch(self):
        with pr._open_workflow(self.ref) as r:
            before=self.fence('OPERATIONS')
            with self.assertRaises(ValueError): r.execute('begin','X'*4097,'NV01',DAY,WorkKind.Q)
            self.assertEqual(self.fence('OPERATIONS'),before); begin(r,WorkKind.Q,'CMD_VALID')
    def test_same_bytes_fence_replacement_denied_during_owner(self):
        with self.assertRaisesRegex(BoundaryError,'FENCE_CHANGED'):
            with pr._open_workflow(self.ref) as r:
                path=self.ref.path/pf._NAMES['OPERATIONS']; other=path.with_suffix('.other')
                shutil.copyfile(path,other); other.chmod(0o600); os.replace(other,path); r.history('CMD_MISSING')
