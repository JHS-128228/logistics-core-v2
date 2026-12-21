"""R4E-F01: prior MASTER digest using existing validated replay."""
import hashlib
import multiprocessing as mp
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb
from logistics_core import _persistent_fence as pf, _persistent_diagnosis as diagnosis
from logistics_core import product_master as pm
from logistics_core._db_boundary import BoundaryError, _identity
from logistics_core.order_resolution import PlanningLimits
from test_data04_persistent_runtime import good


def commit_then_wait(ref, pipe, name, kwargs):
    def stop(self, result):
        pipe.send(result.ok)
        pipe.recv()
    with patch.object(pr._MasterWriteGuard, 'after', stop):
        pr._PersistentMasterManager(ref).execute(name, **kwargs)


@unittest.skipUnless(sys.platform == 'linux', 'Linux synthetic native lease')
class MasterPriorDiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.create(pr._create_pair_v2)

    def create(self, factory):
        self.ref = factory(('NV01',), contract_id=1, limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree, self.ref.path)
        self.manager = pr._PersistentMasterManager(self.ref)
        self.path = self.ref.path / pf._NAMES['MASTER']

    def args(self, key):
        return dict(change_id=key, actor_ref='TEST', reason='SYNTHETIC')

    def item_args(self, key):
        return dict(item_name='SYN', base_unit='팩', manufacturer_box_qty=4, **self.args(key))

    def item(self):
        good(self.manager.execute('register_item', **self.item_args('ITEM')))
        return good(self.manager.read_management((('physical_items',(1,)),)))

    def hashes(self):
        return {str(p.relative_to(self.ref.path)): (_identity(p.lstat()),hashlib.sha256(p.read_bytes()).hexdigest())
                for p in self.ref.path.rglob('*') if p.is_file()}

    def kill(self, name, kwargs):
        self.prior = pb._read_file(self.path)['last_terminal']['content_sha256']
        ctx = mp.get_context('spawn'); a,b = ctx.Pipe()
        p = ctx.Process(target=commit_then_wait, args=(self.ref,b,name,kwargs)); p.start(); b.close()
        try:
            self.assertTrue(a.poll(30)); self.assertIs(a.recv(),True)
        finally:
            if p.is_alive(): p.kill()
            p.join(10); a.close()
        self.assertFalse(p.is_alive())
        self.assertEqual(pb._read_file(self.path)['pending_intent']['prior']['content_sha256'], self.prior)

    def observe(self, expected, receipt_outcome=None):
        before = self.hashes()
        result = diagnosis._diagnose_pending(self.ref,'MASTER')
        self.assertEqual(result.outcome,expected)
        self.assertFalse(result.authority)
        if receipt_outcome is not None:
            self.assertEqual(result.evidence['outcome'],receipt_outcome)
        if expected=='UNKNOWN': self.assertIsNone(result.evidence)
        self.assertEqual(before,self.hashes())
        with self.assertRaises(BoundaryError): self.manager.read_management((('physical_items',(1,)),))
        self.assertEqual(before,self.hashes())

    def mutate_prior(self, digest=None):
        record = pb._read_file(self.path,limit=pf._LIMIT)
        digest = digest or ('f'*64 if self.prior!='f'*64 else '0'*64)
        record['last_terminal']['content_sha256'] = digest
        record['pending_intent']['prior']['content_sha256'] = digest
        self.path.write_bytes(pb._canonical(record,limit=pf._LIMIT))

    def edit_args(self,snap,key,name,version=1):
        return dict(origin=snap.origin,edits=(pm.ManagementEdit('physical_items',(1,),version,(('item_name',name),)),),**self.args(key))

    def test_initial_changed_prior_tamper(self):
        self.kill('register_item',self.item_args('CRASH'))
        self.observe('APPLIED_HISTORY','CHANGED')
        self.mutate_prior(); self.observe('UNKNOWN')

    def test_nonempty_changed_with_composition_and_old_noop(self):
        snap=self.item()
        good(self.manager.execute('register_product',product_name='SALE',components=((1,2),),code='SYN-X',**self.args('PROD')))
        good(self.manager.execute('edit',**self.edit_args(snap,'OLD-NOOP','SYN')))
        self.kill('edit',self.edit_args(snap,'CRASH','NEW'))
        self.observe('APPLIED_HISTORY','CHANGED')
        self.mutate_prior(); self.observe('UNKNOWN')

    def test_noop_excludes_only_new_receipt(self):
        snap=self.item()
        good(self.manager.execute('edit',**self.edit_args(snap,'OLD-NOOP','SYN')))
        self.kill('edit',self.edit_args(snap,'NEW-NOOP','SYN'))
        self.observe('APPLIED_HISTORY','NOOP')
        self.mutate_prior(); self.observe('UNKNOWN')

    def test_rejected_excludes_only_new_receipt(self):
        snap=self.item()
        good(self.manager.execute('edit',**self.edit_args(snap,'CHANGE','NEW')))
        self.kill('edit',self.edit_args(snap,'STALE','OTHER'))
        self.observe('APPLIED_HISTORY','REJECTED')
        self.mutate_prior(); self.observe('UNKNOWN')

    def test_duplicate_is_not_new_execution(self):
        snap=self.item(); args=self.edit_args(snap,'NOOP','SYN')
        good(self.manager.execute('edit',**args))
        self.kill('edit',args)
        self.observe('UNKNOWN')

    def test_old_valid_digest_is_not_immediate_prior(self):
        old=pb._read_file(self.path)['last_terminal']['content_sha256']
        self.item()
        self.kill('register_item',dict(self.item_args('CRASH'),item_name='OTHER'))
        self.observe('APPLIED_HISTORY','CHANGED')
        self.mutate_prior(old); self.observe('UNKNOWN')

    def test_v1_shared_master_prior(self):
        self.create(pr._create_pair)
        self.kill('register_item',self.item_args('CRASH'))
        self.observe('APPLIED_HISTORY','CHANGED')
        self.mutate_prior(); self.observe('UNKNOWN')
