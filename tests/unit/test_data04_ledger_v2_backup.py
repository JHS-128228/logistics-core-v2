from cycle_helpers import close as cycle_close
"""V2 quiescent pair capture and inactive candidate, no restore."""
from dataclasses import replace
from datetime import date,datetime,timezone,timedelta
import hashlib
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_backup as b, _persistent_runtime as pr, _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core.database import DbState
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.event_log import Stage, Outcome
import test_data04_persistent_runtime as helpers
from test_order_resolution import obs

@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class V2BackupTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref);self.n=0
    def args(self):
        self.n+=1;return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')
    def hashes(self):
        return {p.relative_to(self.ref.path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.rglob('*') if p.is_file()}
    def capture(self):
        h=b._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path);return h
    def test_empty_pair_and_inactive(self):
        before=self.hashes();h=self.capture();m=b._verify_capture(h)
        self.assertEqual(h.version,2);self.assertEqual(m['version'],2)
        self.assertEqual([r['digest_format'] for r in m['databases']],['MASTER_SCHEMA3_V1','OPS_DELTA_V2'])
        self.assertEqual(pb._read_file(h.path/b._COMPLETE)['version'],2)
        c=b._inactive_candidate(h);self.addCleanup(shutil.rmtree,c.path)
        self.assertEqual(b._verify_capture(c)['databases'],m['databases'])
        self.assertEqual(before,self.hashes())
        for handle in (h,c):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(handle):pass
        with self.assertRaises(BoundaryError):b._verify_capture(replace(h,version=1))
    def test_nonempty_real_order_and_artifacts(self):
        helpers.PersistentRuntimeTests.seed(self)
        with pr._open_workflow(self.ref) as r:
            _,e=helpers.begin(r,WorkKind.Q,'CMD_BOOT')
            r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',datetime(2026,12,4,tzinfo=timezone.utc),b'{"synthetic":true}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            helpers.query(r,e,'CMD_Q',(obs('A'),),0)
            cycle_close(r,WorkKind.F,'CMD_FINAL','A',0)
        before=self.hashes();h=self.capture();m=b._verify_capture(h)
        self.assertEqual(len(m['artifacts']),2)
        c=b._inactive_candidate(h);self.addCleanup(shutil.rmtree,c.path);cm=b._verify_capture(c)
        for orig,copy in zip(m['artifacts'],cm['artifacts']):
            self.assertNotEqual(orig['destination_id'],copy['destination_id'])
            self.assertEqual(orig['source_id'],copy['source_id'])
            path='artifacts/'+orig['ref'];self.assertEqual((self.ref.path/path).read_bytes(),(c.path/path).read_bytes())
        self.assertEqual(before,self.hashes())
        (c.path/'artifacts'/cm['artifacts'][0]['ref']).write_bytes(b'corrupt')
        with self.assertRaises(BoundaryError):b._verify_capture(c)
    def test_close_marker_rejected_before_sql(self):
        lock=self.ref.path/b.pp._OPS_LOCK;lock.write_bytes(b'\x01')
        with patch.object(b,'_observe',side_effect=AssertionError('SQL before marker')):
            with self.assertRaises(BoundaryError):b._capture_pair(self.ref)
    def test_active_owner_refused(self):
        with pr._open_workflow(self.ref):
            with self.assertRaises(AccountBusy):b._capture_pair(self.ref)
    def test_unfinished_work_refused(self):
        with pr._open_workflow(self.ref) as r:helpers.begin(r,WorkKind.Q,'CMD_BOOT')
        before=self.hashes()
        with self.assertRaises(BoundaryError):b._capture_pair(self.ref)
        self.assertEqual(before,self.hashes())
    def test_wrong_artifact_digest_refused(self):
        p=self.ref.path/pf._NAMES['OPERATIONS'];record=pb._read_file(p)
        record['last_terminal']['artifact_sha256']='0'*64
        p.write_bytes(pb._canonical(record));before=self.hashes()
        with self.assertRaises(BoundaryError):b._capture_pair(self.ref)
        self.assertEqual(before,self.hashes())
    def test_interrupted_copy_preserves_partial(self):
        before=self.hashes();created=[];original=b._CaptureInventory.__init__
        def remember(inv):
            original(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b,'_copy',side_effect=BoundaryError('SYNTHETIC_STOP')):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_STOP'):b._capture_pair(self.ref)
        self.assertEqual(len(created),1);self.assertFalse((created[0]/b._COMPLETE).exists());self.assertEqual(before,self.hashes())

    def test_nonapply_terminal_anchor_and_tamper(self):
        # A pre-dispatch rejection does not create a durable terminal.
        # Finish an empty Q, then use a valid command with a regressing work date.
        helpers.PersistentRuntimeTests.seed(self)
        with pr._open_workflow(self.ref) as w:
            _,execution=helpers.begin(w,WorkKind.Q,'CMD_BOOT')
            helpers.query(w,execution,'CMD_QUERY',(),0)
            result=w.execute('begin','CMD_REJECT','NV01',helpers.DAY-timedelta(days=1),WorkKind.Q)
            self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed)
            self.assertEqual(result.error,'WORK_DATE_REGRESSION')
        h=self.capture();terminal=b._verify_capture(h)['source_fences'][1]['record']['last_terminal']
        self.assertEqual(terminal['terminal'],'NOT_APPLIED')
        self.assertEqual(terminal['terminal_reference']['key'],'CMD_REJECT')
        p=self.ref.path/pf._NAMES['OPERATIONS'];record=pb._read_file(p)
        record['last_terminal']['terminal_reference']['action']='RESUME'
        p.write_bytes(pb._canonical(record));before=self.hashes()
        with self.assertRaises(BoundaryError):b._capture_pair(self.ref)
        self.assertEqual(before,self.hashes())

    def test_source_fence_changes_during_copy(self):
        path=self.ref.path/pf._NAMES['OPERATIONS'];created=[];original=b._CaptureInventory.__init__;copy=b._copy
        def remember(inv):
            original(inv);created.append(inv.path);self.addCleanup(shutil.rmtree,inv.path)
        def mutate(*args,**kwargs):
            result=copy(*args,**kwargs)
            record=pb._read_file(path);record['record_seq']+=1;path.write_bytes(pb._canonical(record))
            return result
        with patch.object(b._CaptureInventory,'__init__',remember),patch.object(b,'_copy',side_effect=mutate):
            with self.assertRaises(BoundaryError):b._capture_pair(self.ref)
        self.assertEqual(len(created),1);self.assertFalse((created[0]/b._COMPLETE).exists())
