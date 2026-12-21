"""Actual writer + file-only stage, without enabling STORED/public authority."""
import hashlib
import shutil
import sys
import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_fence as lf, _ledger_v2 as fmt
from logistics_core._ledger_outcome import _run_artifact_prefile,_read_artifact_prefile,_run_artifact_file
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin
from test_data04_ledger_v2_artifact_prefile import WHEN,BODY

class StopAfterFile(Exception): pass

@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class ArtifactFileTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']

    def disk(self):return pb._read_file(self.path)

    @contextmanager
    def pending(self,*,log=False,mutate=None):
        with self.assertRaises(StopAfterFile):
            with pr._open_workflow(self.ref) as r:
                _,execution=begin(r,WorkKind.Q,'CMD_BEGIN')
                owner=r._guard; art=r._runtime._artifacts; deadline=time.monotonic()+59
                action='ARTIFACT_LOG' if log else 'ARTIFACT_RAW'
                args=(dict(execution=execution,event_key='EVT_TEST',method='execution',args=[Stage.QUERY.value,Outcome.SUCCEEDED.value],kwargs={'count':1}) if log else
                      dict(execution=execution,request_key='REQ_TEST',attempt_key='TRY_ONE',received_at=WHEN.isoformat(),
                          body_sha256=hashlib.sha256(BODY).hexdigest(),byte_count=len(BODY),disposition='ORIGINAL',purpose=ResponsePurpose.ORDER_RESPONSE.value))
                key=execution+(':'+args['event_key'] if log else ':REQ_TEST:TRY_ONE')
                owner._publish(lf._candidate_intent(owner.fence.record,owner.fence.binding,key=key,action=action,scope='NV01',canonical_intent=fmt._bytes(dict(action=action,args=args)).decode()),deadline)
                queue=['LOG_PENDING'] if log else ['RAW_RESERVE','RAW_PENDING']
                def run(callback,*,write=False):
                    if write:return _run_artifact_prefile(owner,queue.pop(0),callback,deadline=deadline)
                    return _read_artifact_prefile(owner,callback,deadline=deadline)
                def publish(plan,ref,body,*,append,writer):
                    def actual():
                        ident=writer()
                        if mutate: return mutate(art,ref,ident)
                        return ident
                    identity=_run_artifact_file(owner,plan,ref,body,append=append,writer=actual,deadline=deadline)
                    self.assertEqual(identity,art._lookup(ref)[1])
                    raise StopAfterFile()
                old=owner.fence.record['last_terminal']; prior=owner.rows
                with patch.object(art,'_run',side_effect=run),patch.object(art,'_publish_file',side_effect=publish):
                    yield owner,art,execution,deadline
                self.assertEqual(owner.fence.record['last_terminal'],old);self.assertIs(owner.rows,prior)
                raise StopAfterFile()

    def raw(self,art,e):
        a=art.reserve_attempt(e,'REQ_TEST','TRY_ONE')['attempt_code']
        art.save_raw(a,WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)

    def test_raw_actual_file_stage(self):
        with self.pending() as (o,a,e,d):
            with self.assertRaises(StopAfterFile):self.raw(a,e)
            p=self.disk()['pending_intent'];self.assertEqual(p['stage'],'RAW_FILE')
            self.assertEqual(o.fence._artifact_file_proof[-1].digest,p['expected']['artifact_sha256'])
            self.assertEqual(next(iter(o.fence._artifact_file_proof[-2]['request_attempts'].values()))[6],'PENDING')
            self.assertIsNone(o.fence._artifact_prefile_proof)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_log_actual_file_stage(self):
        with self.pending(log=True) as (o,a,e,d):
            with self.assertRaises(StopAfterFile):a.log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            p=self.disk()['pending_intent'];self.assertEqual(p['stage'],'LOG_FILE')
            self.assertEqual(o.fence._artifact_file_proof[-1].digest,p['expected']['artifact_sha256'])
            self.assertEqual(len(o.fence._artifact_file_proof[-1].files),1)

    def test_raw_bytes_changed_after_writer(self):
        def alter(a,ref,ident):
            (a.root.path/ref).write_bytes(b'other')
            return ident
        with self.pending(mutate=alter) as (o,a,e,d):
            with self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_PENDING')
            self.assertIsNone(o.fence._artifact_file_proof)

    def test_log_time_changed_after_writer(self):
        import json
        from logistics_core.event_log import EventLog
        def alter(a,ref,ident):
            path=a.root.path/ref; row=json.loads(path.read_bytes());row['occurred_at']='2025-01-01T00:00:00+00:00'
            path.write_bytes(EventLog._line_bytes(row));return ident
        with self.pending(log=True,mutate=alter) as (o,a,e,d):
            with self.assertRaises(BoundaryError):a.log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'LOG_PENDING')

    def test_identical_raw_replacement_rejected(self):
        def alter(a,ref,ident):
            path=a.root.path/ref;tmp=path.with_name('replacement');tmp.write_bytes(path.read_bytes());tmp.replace(path)
            return ident
        with self.pending(mutate=alter) as (o,a,e,d):
            with self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_PENDING')

    def test_other_entry_rejected(self):
        def alter(a,ref,ident):
            (a.root.path/'data'/'extra').write_bytes(b'x');return ident
        with self.pending(mutate=alter) as (o,a,e,d):
            with self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_PENDING')

    def test_log_typed_intent_mismatch_before_writer(self):
        with self.pending(log=True) as (o,a,e,d):
            with self.assertRaises(BoundaryError):a.log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=2)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'LOG_PENDING')
            self.assertFalse(list((o.inv.path/pp._ARTIFACTS/pp._DATA).iterdir()))

    def test_directory_flush_failure(self):
        original=pb._fsync_dir
        with self.pending() as (o,a,e,d):
            def fail(path,identity):
                if a.root.path in path.parents:raise OSError('synthetic directory flush failure')
                return original(path,identity)
            with patch.object(pb,'_fsync_dir',fail),self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_PENDING')

    def test_file_stage_fence_publication_mutation_rejected(self):
        from logistics_core._ledger_managed import _LedgerWorkOwner
        original=_LedgerWorkOwner._publish
        with self.pending() as (o,a,e,d):
            def inject(owner,new,deadline):
                result=original(owner,new,deadline)
                if new['pending_intent'] and new['pending_intent']['stage']=='RAW_FILE':
                    paths=list((a.root.path/'data').rglob('*.json'))
                    self.assertEqual(len(paths),1);paths[0].write_bytes(b'other')
                return result
            with patch.object(_LedgerWorkOwner,'_publish',inject),self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_FILE')
            self.assertIsNone(o.fence._artifact_file_proof)
