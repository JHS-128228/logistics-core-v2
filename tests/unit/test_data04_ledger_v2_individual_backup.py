from cycle_helpers import close as cycle_close
"""Approved individual archive envelope and historical MASTER evidence."""
from dataclasses import replace
from datetime import datetime,timezone
import hashlib
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_backup as b, _persistent_runtime as pr, _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.event_log import Stage, Outcome
import test_data04_persistent_runtime as helpers
from test_order_resolution import obs

@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class IndividualBackupTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref);self.n=0
    def args(self):
        self.n+=1;return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')
    def hashes(self,path=None):
        path=path or self.ref.path
        return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file()}
    def capture(self,role):
        h=b._capture_individual(self.ref,role);self.addCleanup(shutil.rmtree,h.path);return h
    def verify(self,h,m=None):return b._verify_individual_capture(h,master_evidence=m)
    def pair(self):
        h=b._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path);return h
    def test_empty_both_roles_and_pair_proof(self):
        before=self.hashes();m=self.capture('MASTER');o=self.capture('OPERATIONS');pair=self.pair()
        mm=self.verify(m);om=self.verify(o,m)
        self.assertEqual(om,self.verify(o,pair))
        self.assertEqual(set(self.hashes(m.path)),{b.pp._MASTER,b._MANIFEST,b._COMPLETE})
        self.assertEqual(set(self.hashes(o.path)),{b.pp._OPS,b._MANIFEST,b._COMPLETE})
        for manifest,name in ((mm,b.pp._MASTER),(om,b.pp._OPS)):
            self.assertEqual([r['name'] for r in manifest['databases']],[name])
            self.assertEqual([r['name'] for r in manifest['source_databases']],list(b._NAMES))
            self.assertEqual(set(manifest['destination_db_ids']),{name})
            self.assertEqual(len(manifest),12)
        self.assertEqual(self.hashes(),before)
        for h in (m,o):
            with self.assertRaises(BoundaryError):b._verify_capture(h)
            with self.assertRaises(BoundaryError):b._inactive_candidate(h)
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(h):pass
        with self.assertRaises(BoundaryError):self.verify(m,o)
        for proof in (None,o,m.path):
            with self.assertRaises(BoundaryError):self.verify(o,proof)
    def test_real_nonempty_and_historical_exact_master(self):
        helpers.PersistentRuntimeTests.seed(self)
        with pr._open_workflow(self.ref) as r:
            _,e=helpers.begin(r,WorkKind.Q,'CMD_BOOT')
            r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',datetime(2026,12,4,tzinfo=timezone.utc),b'{"synthetic":true}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            helpers.query(r,e,'CMD_Q',(obs('A'),),0)
            cycle_close(r,WorkKind.F,'CMD_FINAL','A',0)
        before=self.hashes();m=self.capture('MASTER');o=self.capture('OPERATIONS');om=self.verify(o,m)
        self.assertEqual(len(om['artifacts']),2)
        for row in om['artifacts']:
            path='artifacts/'+row['ref'];self.assertEqual((self.ref.path/path).read_bytes(),(o.path/path).read_bytes())
        self.assertEqual(self.hashes(),before)
        saved=(self.hashes(m.path),self.hashes(o.path))
        helpers.good(self.master.execute('register_item',item_name='LATER',base_unit='팩',manufacturer_box_qty=4,**self.args()))
        newer=self.capture('MASTER')
        with self.assertRaisesRegex(BoundaryError,'MASTER_EVIDENCE_MISMATCH'):self.verify(o,newer)
        self.assertEqual(self.verify(o,m),om)
        self.assertEqual(saved,(self.hashes(m.path),self.hashes(o.path)))
        (o.path/'artifacts'/om['artifacts'][0]['ref']).write_bytes(b'corrupt')
        with self.assertRaises(BoundaryError):self.verify(o,m)
    def test_both_markers_and_active_source_refused(self):
        for lock in (b.pp._MASTER_LOCK,b.pp._OPS_LOCK):
            p=self.ref.path/lock;p.write_bytes(b'\x01');before=self.hashes()
            with patch.object(b,'_observe',side_effect=AssertionError('SQL before marker')):
                for role in ('MASTER','OPERATIONS'):
                    with self.assertRaises(BoundaryError):b._capture_individual(self.ref,role)
            self.assertEqual(self.hashes(),before);p.write_bytes(b'\x00')
        with pr._open_workflow(self.ref):
            for role in ('MASTER','OPERATIONS'):
                with self.assertRaises(AccountBusy):b._capture_individual(self.ref,role)
    def test_unfinished_work_refuses_master(self):
        with pr._open_workflow(self.ref) as r:helpers.begin(r,WorkKind.Q,'CMD_BOOT')
        before=self.hashes()
        for role in ('MASTER','OPERATIONS'):
            with self.assertRaises(BoundaryError):b._capture_individual(self.ref,role)
        self.assertEqual(self.hashes(),before)
    def test_wrong_pair_and_inactive_evidence(self):
        o=self.capture('OPERATIONS');pair=self.pair()
        candidate=b._inactive_candidate(pair);self.addCleanup(shutil.rmtree,candidate.path)
        other=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100));self.addCleanup(shutil.rmtree,other.path)
        m=b._capture_individual(other,'MASTER');self.addCleanup(shutil.rmtree,m.path)
        for proof in (m,candidate):
            with self.assertRaises(BoundaryError):self.verify(o,proof)
    def test_envelope_and_extra_file(self):
        m=self.capture('MASTER');manifest=self.verify(m)
        for bad in (replace(m,kind='OPERATIONS_BACKUP'),replace(m,version=1),replace(m,file_ids=m.file_ids+m.file_ids)):
            with self.assertRaises(BoundaryError):self.verify(bad)
        # Rebind test-only receipt to malformed metadata, exercising parser not just outer hash.
        manifest['source_databases'][1]['generation']=True
        raw=pb._canonical(manifest);digest=hashlib.sha256(raw).hexdigest()
        (m.path/b._MANIFEST).write_bytes(raw)
        (m.path/b._COMPLETE).write_bytes(pb._canonical(dict(version=2,kind=m.kind,manifest_sha256=digest)))
        with self.assertRaisesRegex(BoundaryError,'SOURCE_MISMATCH'):self.verify(replace(m,manifest_sha256=digest))
        (m.path/b.pp._OPS).write_bytes(b'')
        with self.assertRaises(BoundaryError):self.verify(m)
    def test_publication_failure_preserved_no_handle(self):
        before=self.hashes();created=[];original=b._CaptureInventory.__init__
        def remember(inv):
            original(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b,'_verify_individual',side_effect=BoundaryError('SYNTHETIC_FINAL_FAILURE')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_FINAL_FAILURE'):b._capture_individual(self.ref,'MASTER')
        self.assertEqual(len(created),1);self.assertTrue((created[0]/b._COMPLETE).exists());self.assertEqual(self.hashes(),before)
    def test_copy_failure_preserved_no_complete(self):
        before=self.hashes();created=[];original=b._CaptureInventory.__init__
        def remember(inv):
            original(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b,'_copy',side_effect=BoundaryError('SYNTHETIC_COPY_FAILURE')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_COPY_FAILURE'):b._capture_individual(self.ref,'OPERATIONS')
        self.assertEqual(len(created),1);self.assertFalse((created[0]/b._COMPLETE).exists());self.assertEqual(self.hashes(),before)
    def test_cross_watermark_not_accepted_from_precheck_alone(self):
        m=self.capture('MASTER');o=self.capture('OPERATIONS')
        real=b._cross
        def wrong(*args,**kwargs):
            evidence=real(*args,**kwargs)
            return replace(evidence,revision=evidence.revision+1)
        with patch.object(b,'_cross',side_effect=wrong):
            with self.assertRaisesRegex(BoundaryError,'CROSS_MISMATCH'):self.verify(o,m)
    def test_proof_manifest_changes_during_cross(self):
        m=self.capture('MASTER');o=self.capture('OPERATIONS');real=b._cross
        def change(*args,**kwargs):
            evidence=real(*args,**kwargs)
            path=m.path/b._MANIFEST;manifest=pb._read_file(path)
            manifest['capture_id']='0'*32;path.write_bytes(pb._canonical(manifest))
            return evidence
        with patch.object(b,'_cross',side_effect=change):
            with self.assertRaises(BoundaryError):self.verify(o,m)
    def test_source_change_after_final_verifier(self):
        path=self.ref.path/b.pf._NAMES['OPERATIONS'];created=[];real=b._finish
        def change(*args,**kwargs):
            h=real(*args,**kwargs);created.append(h.path);self.addCleanup(shutil.rmtree,h.path)
            record=pb._read_file(path);record['record_seq']+=1;path.write_bytes(pb._canonical(record))
            return h
        with patch.object(b,'_finish',side_effect=change):
            with self.assertRaises(BoundaryError):b._capture_individual(self.ref,'MASTER')
        self.assertEqual(len(created),1);self.assertTrue((created[0]/b._COMPLETE).exists())
    def test_lease_release_response_failure_no_handle(self):
        from contextlib import contextmanager
        before=self.hashes();created=[];real=b._CaptureInventory.__init__;hold=pr._hold_inventory
        def remember(inv):
            real(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        @contextmanager
        def release_error(inv):
            with hold(inv) as owner:yield owner
            if inv.role=='OPERATIONS':raise BoundaryError('SYNTHETIC_RELEASE_RESPONSE_FAILURE')
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(pr,'_hold_inventory',release_error):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_RELEASE_RESPONSE_FAILURE'):b._capture_individual(self.ref,'OPERATIONS')
        self.assertEqual(len(created),1);self.assertTrue((created[0]/b._COMPLETE).exists());self.assertEqual(self.hashes(),before)
