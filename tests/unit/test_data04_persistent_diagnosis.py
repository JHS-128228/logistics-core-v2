"""Process death, historical diagnosis and permanent authority refusal."""
import hashlib
import multiprocessing as mp
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_diagnosis as d, _persistent_runtime as pr
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
import test_data04_persistent_runtime as helpers


def before_master_commit(ref,pipe):
    def stop(self,plan,text):
        original(self,plan,text)
        pipe.send('PENDING'); pipe.recv()
    original=pr._MasterWriteGuard.before
    with patch.object(pr._MasterWriteGuard,'before',stop):
        pr._PersistentMasterManager(ref).execute('register_item',change_id='TEST-PENDING',actor_ref='TEST',reason='SYNTHETIC',item_name='SYN',base_unit='팩',manufacturer_box_qty=4)


@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class PersistentDiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path); self.ctx=mp.get_context('spawn')
    def kill(self,action):
        a,b=self.ctx.Pipe()
        if action=='before_master_commit': p=self.ctx.Process(target=before_master_commit,args=(self.ref,b))
        else: p=self.ctx.Process(target=helpers.child,args=(self.ref,b,action))
        p.start(); b.close(); self.addCleanup(a.close); self.addCleanup(helpers.PersistentRuntimeTests.stop,p)
        self.assertTrue(a.poll(30)); result=a.recv()
        self.assertIn(result,('PENDING',('COMMITTED',True),'JOURNAL','HELD'))
        p.kill(); p.join(10)
    def hashes(self):
        return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.iterdir() if p.is_file()}
    def test_master_committed_history_no_authority(self):
        self.kill('crash_master'); before=self.hashes()
        result=d._diagnose_pending(self.ref,'MASTER')
        self.assertEqual((result.state,result.outcome,result.authority),('DIRTY','APPLIED_HISTORY',False))
        self.assertEqual(result.evidence['outcome'],'CHANGED'); self.assertEqual(before,self.hashes())
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'): pr._PersistentReadRepository(self.ref)
    def test_ops_committed_history_no_authority(self):
        self.kill('crash_ops'); before=self.hashes()
        result=d._diagnose_pending(self.ref,'OPERATIONS')
        self.assertEqual((result.key,result.outcome,result.authority),('CMD_CRASH','APPLIED_HISTORY',False))
        self.assertEqual(before,self.hashes())
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            with pr._open_workflow(self.ref): pass
    def test_missing_receipt_is_unknown_not_nonapplied(self):
        self.kill('before_master_commit'); before=self.hashes()
        result=d._diagnose_pending(self.ref,'MASTER')
        self.assertEqual((result.key,result.outcome,result.evidence),('TEST-PENDING','UNKNOWN',None))
        self.assertEqual(before,self.hashes())
    def test_owner_death_without_pending_is_unknown(self):
        self.kill('hold'); before=self.hashes()
        result=d._diagnose_pending(self.ref,'OPERATIONS')
        self.assertEqual((result.key,result.outcome),(None,'UNKNOWN')); self.assertEqual(before,self.hashes())
    def test_real_journal_no_sql_open(self):
        self.kill('journal'); before=self.hashes()
        with patch('logistics_core.database._connect') as connect:
            with self.assertRaisesRegex(BoundaryError,'RECOVERY_REQUIRED'): d._diagnose_pending(self.ref,'OPERATIONS')
            connect.assert_not_called()
        self.assertEqual(before,self.hashes())
    def test_intent_mismatch_refused(self):
        self.kill('crash_master'); path=self.ref.path/pf._NAMES['MASTER']
        record=pb._read_file(path,limit=pf._LIMIT); pending=record['pending_intent']
        pending['intent']['reason']='OTHER'; pending['intent_sha256']=hashlib.sha256(d._canonical(pending['intent']).encode()).hexdigest()
        path.write_bytes(pb._canonical(record,limit=pf._LIMIT)); before=self.hashes()
        with self.assertRaisesRegex(BoundaryError,'DIAGNOSTIC_INTENT_MISMATCH'): d._diagnose_pending(self.ref,'MASTER')
        self.assertEqual(before,self.hashes())
