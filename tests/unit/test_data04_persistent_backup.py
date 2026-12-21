"""Strict quiescent pair snapshots; inactive copies are never authority."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_backup as b, _persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
import test_data04_persistent_runtime as helpers
from test_order_resolution import obs

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class PersistentBackupTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
    def args(self):
        self.n+=1
        return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')
    def seed(self): helpers.PersistentRuntimeTests.seed(self)
    def capture(self):
        h=b._capture_pair(self.ref); self.addCleanup(shutil.rmtree,h.path); return h
    def source_hashes(self):
        return {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.iterdir() if p.is_file()}
    def test_completed_pair_capture_and_inactive_copy(self):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            _,e=helpers.begin(r,WorkKind.Q,'CMD_Q1'); helpers.query(r,e,'CMD_QUERY1',(obs('A'),),0)
            helpers.close(r,WorkKind.F,'CMD_FINAL','A',0)
        before=self.source_hashes(); backup=self.capture(); manifest=b._verify_capture(backup)
        self.assertEqual(before,self.source_hashes()); self.assertEqual(manifest['kind'],'BACKUP')
        self.assertEqual([f['record']['state'] for f in manifest['source_fences']],['CLEAN','CLEAN'])
        self.assertEqual(manifest['artifacts'],[])
        candidate=b._inactive_candidate(backup); self.addCleanup(shutil.rmtree,candidate.path)
        cm=b._verify_capture(candidate)
        self.assertEqual(cm['kind'],'INACTIVE'); self.assertEqual(cm['parent_sha256'],backup.manifest_sha256)
        self.assertEqual(cm['databases'],manifest['databases'])
        self.assertNotEqual(cm['destination_db_ids'],manifest['destination_db_ids'])
        for name in b._NAMES: self.assertEqual((candidate.path/name).read_bytes(),(backup.path/name).read_bytes())
        for h in (backup,candidate):
            with self.assertRaises(BoundaryError): pr._PersistentReadRepository(h)
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(h): pass
        self.assertEqual(before,self.source_hashes())
    def test_old_backup_remains_inactive_after_source_changes(self):
        self.seed(); backup=self.capture(); old=b._verify_capture(backup)
        helpers.good(self.master.execute('register_item',item_name='LATER',base_unit='팩',manufacturer_box_qty=2,**self.args()))
        self.assertEqual(b._verify_capture(backup),old)
        candidate=b._inactive_candidate(backup); self.addCleanup(shutil.rmtree,candidate.path)
        with self.assertRaises(BoundaryError): pr._PersistentMasterManager(candidate).execute('register_item',item_name='NEW',base_unit='팩',manufacturer_box_qty=2,**self.args())
    def test_clean_owner_but_unfinished_work_refuses_backup(self):
        with pr._open_workflow(self.ref) as r: helpers.begin(r,WorkKind.Q,'CMD_Q1')
        before=self.source_hashes()
        with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_WORKFLOW'): b._capture_pair(self.ref)
        self.assertEqual(before,self.source_hashes())
    def test_active_owner_refuses_backup(self):
        with pr._open_workflow(self.ref):
            with self.assertRaises(AccountBusy): b._capture_pair(self.ref)
    def test_unreferenced_artifact_refuses_backup(self):
        p=self.ref.path/'artifacts'/'data'/'extra'; p.write_bytes(b'synthetic')
        with self.assertRaisesRegex(BoundaryError,'NONEMPTY_ARTIFACT'): b._capture_pair(self.ref)
        self.assertEqual(p.read_bytes(),b'synthetic')
    def test_missing_completion_marker_refuses_verification(self):
        h=self.capture(); (h.path/b._COMPLETE).unlink()
        with self.assertRaises(BoundaryError): b._verify_capture(h)
        with self.assertRaises(BoundaryError): b._inactive_candidate(h)
    def test_manifest_tamper_refuses_verification(self):
        h=self.capture(); p=h.path/b._MANIFEST; p.write_bytes(p.read_bytes()+b' ')
        with self.assertRaises(BoundaryError): b._verify_capture(h)
    def test_same_bytes_file_replacement_refused(self):
        h=self.capture(); p=h.path/b._NAMES[0]; tmp=h.path/'swap'
        shutil.copyfile(p,tmp); tmp.chmod(0o600); os.replace(tmp,p)
        with self.assertRaisesRegex(BoundaryError,'FILE_CHANGED'): b._verify_capture(h)
    def test_in_place_db_bytes_corrupted(self):
        h=self.capture(); p=h.path/b._NAMES[0]
        with p.open('r+b') as f: f.write(b'INVALID SQLITE')
        with self.assertRaises(BoundaryError): b._verify_capture(h)
    def test_other_path_is_rejected_before_stat(self):
        h=self.capture()
        with patch.object(b.pb,'_check',side_effect=AssertionError('foreign path touched')):
            with self.assertRaises(BoundaryError): b._verify_capture(replace(h,path=Path('/tmp/CompanyData/database')))
    def test_interrupted_capture_not_published(self):
        before=self.source_hashes(); created=[]; original=b._CaptureInventory.__init__
        def remember(inv):
            original(inv); created.append(inv.path); self.addCleanup(shutil.rmtree,inv.path)
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b,'_copy',side_effect=BoundaryError('SYNTHETIC_COPY_STOP')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_COPY_STOP'): b._capture_pair(self.ref)
        self.assertEqual(len(created),1); self.assertFalse((created[0]/b._COMPLETE).exists())
        self.assertEqual(before,self.source_hashes())
