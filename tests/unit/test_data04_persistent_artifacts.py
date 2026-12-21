"""Actual persistent raw/log calls under a durable synthetic intent."""
from datetime import datetime,timezone
import hashlib
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin,good

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class PersistentArtifactsTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.when=datetime(2026,12,4,tzinfo=timezone.utc)
    def raw(self,r,e,body=b'{"synthetic":true}'):
        return r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',self.when,body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
    def log(self,r,e):
        return r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
    def fence(self):return pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'],limit=pf._LIMIT)
    def test_raw_log_reopen_idempotent(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BOOT')
            a=self.raw(r,e); b=self.log(r,e)
            self.assertEqual(self.fence()['pending_intent'],None)
        self.assertEqual(self.fence()['state'],'CLEAN')
        with pr._open_workflow(pr._load_open_config(pr._open_config(self.ref))) as r:
            self.assertEqual(self.raw(r,e),a);self.assertEqual(self.log(r,e),b)
            self.assertEqual(len(r._runtime._artifacts.cleanup_plan()[0]),2)
    def test_durable_intent_before_reservation(self):
        original=pr.WorkflowRuntime.reserve_attempt
        def check(runtime,*args):
            p=self.fence()['pending_intent'];self.assertEqual(p['action'],'ARTIFACT_RAW')
            self.assertEqual(p['intent']['args']['body_sha256'],hashlib.sha256(b'{"synthetic":true}').hexdigest())
            return original(runtime,*args)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BOOT')
            with patch.object(pr.WorkflowRuntime,'reserve_attempt',check):self.raw(r,e)
    def test_failed_publication_holds_without_retry(self):
        with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_FAILURE'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BOOT')
                with patch.object(pr.WorkflowRuntime,'save_raw',side_effect=BoundaryError('SYNTHETIC_FAILURE')):self.raw(r,e)
        self.assertEqual(self.fence()['pending_intent']['action'],'ARTIFACT_RAW')
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            with pr._open_workflow(self.ref):pass
    def test_bad_input_before_intent(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BOOT');before=self.fence()
            with self.assertRaises(ValueError):self.raw(r,e,b'x'*(2*1024*1024+1))
            self.assertEqual(self.fence(),before)
    def test_file_mutation_blocks_reopen(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BOOT');a=self.raw(r,e)
        (self.ref.path/'artifacts'/a['ref']).write_bytes(b'wrong')
        with self.assertRaisesRegex(BoundaryError,'RAW_EVIDENCE_MISMATCH'):
            with pr._open_workflow(self.ref):pass
