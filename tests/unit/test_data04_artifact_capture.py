"""Referenced bytes survive inactive capture without rewriting source ledger IDs."""
from datetime import datetime,timezone
import hashlib
import os
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_backup as b,_persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin,query,close,good
import test_data04_persistent_runtime as helpers
from test_order_resolution import obs

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class ArtifactCaptureTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100));self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref);self.n=0
        helpers.PersistentRuntimeTests.seed(self)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BOOT')
            self.raw=r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',datetime(2026,12,4,tzinfo=timezone.utc),b'{"synthetic":true}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            query(r,e,'CMD_Q',(obs('A'),),0);close(r,WorkKind.F,'CMD_FINAL','A',0)
    def args(self):
        self.n+=1;return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')
    def capture(self):
        h=b._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path);return h
    def hashes(self):
        return {p.relative_to(self.ref.path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.rglob('*') if p.is_file()}
    def test_raw_log_bytes_and_historical_identity(self):
        before=self.hashes();h=self.capture();m=b._verify_capture(h)
        self.assertEqual(len(m['artifacts']),2)
        c=b._inactive_candidate(h);self.addCleanup(shutil.rmtree,c.path);cm=b._verify_capture(c)
        self.assertEqual(len(cm['artifacts']),2)
        for r,t in zip(m['artifacts'],cm['artifacts']):
            self.assertNotEqual(r['source_id'],r['destination_id']);self.assertNotEqual(r['destination_id'],t['destination_id'])
            self.assertEqual({k:v for k,v in r.items() if k!='destination_id'},{k:v for k,v in t.items() if k!='destination_id'})
            path='artifacts/'+r['ref'];self.assertEqual((self.ref.path/path).read_bytes(),(h.path/path).read_bytes());self.assertEqual((c.path/path).read_bytes(),(h.path/path).read_bytes())
        self.assertEqual((c.path/b.pp._OPS).read_bytes(),(h.path/b.pp._OPS).read_bytes());self.assertEqual(self.hashes(),before)
    def test_source_artifact_corrupt_refuses_capture(self):
        p=self.ref.path/'artifacts'/self.raw['ref'];p.write_bytes(b'changed')
        with self.assertRaisesRegex(BoundaryError,'RAW_EVIDENCE_MISMATCH'):b._capture_pair(self.ref)
    def test_capture_artifact_corrupt_refuses_verify_and_candidate(self):
        h=self.capture();(h.path/'artifacts'/self.raw['ref']).write_bytes(b'changed')
        with self.assertRaises(BoundaryError):b._verify_capture(h)
        with self.assertRaises(BoundaryError):b._inactive_candidate(h)
    def test_extra_capture_artifact_refuses_verify(self):
        h=self.capture();(h.path/'artifacts'/'data'/'extra').write_bytes(b'x')
        with self.assertRaises(BoundaryError):b._verify_capture(h)
    def test_interrupted_artifact_copy_never_certified(self):
        created=[];original=b._CaptureInventory.__init__
        def remember(inv):
            original(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        before=self.hashes()
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b._CaptureInventory,'add_artifact',side_effect=BoundaryError('SYNTHETIC_ARTIFACT_COPY_STOP')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_ARTIFACT_COPY_STOP'):b._capture_pair(self.ref)
        self.assertEqual(len(created),1);self.assertFalse((created[0]/b._COMPLETE).exists());self.assertEqual(self.hashes(),before)
