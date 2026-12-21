"""Real V2 role, journal and pending SQL checks before Artifact IO.

Test-only dispatcher connects original callbacks to private stage executor.
It stops before file publication; no V2 public Artifact authority.
"""
import hashlib
import shutil
import sqlite3
import sys
import time
import unittest
from contextlib import contextmanager, closing
from datetime import datetime,timezone
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_fence as lf, _ledger_v2 as fmt
from logistics_core._ledger_outcome import _run_artifact_prefile,_read_artifact_prefile
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin

WHEN=datetime(2026,12,4,tzinfo=timezone.utc)
BODY=b'{"synthetic":true}'

class StopBeforeFile(Exception): pass

@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class ArtifactPrefileTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']

    def disk(self): return pb._read_file(self.path)

    def raw_rows(self):
        with closing(sqlite3.connect((self.ref.path/pp._OPS).as_uri()+'?mode=ro',uri=True)) as con:
            return con.execute('SELECT * FROM request_attempts').fetchall()

    @contextmanager
    def pending(self,action='ARTIFACT_RAW',stages=None):
        with self.assertRaises(StopBeforeFile):
            with pr._open_workflow(self.ref) as r:
                _,execution=begin(r,WorkKind.Q,'CMD_BEGIN')
                owner=r._guard; art=r._runtime._artifacts; deadline=time.monotonic()+59
                args=(dict(execution=execution,request_key='REQ_TEST',attempt_key='TRY_ONE',received_at=WHEN.isoformat(),
                          body_sha256=hashlib.sha256(BODY).hexdigest(),byte_count=len(BODY),disposition='ORIGINAL',purpose=ResponsePurpose.ORDER_RESPONSE.value)
                      if action=='ARTIFACT_RAW' else dict(execution=execution,event_key='EVT_TEST',method='execution',args=[Stage.QUERY.value,Outcome.SUCCEEDED.value],kwargs={'count':1}))
                key=execution+(':'+args['request_key']+':'+args['attempt_key'] if action=='ARTIFACT_RAW' else ':'+args['event_key'])
                old=owner.fence.record['last_terminal']; prior=owner.rows
                owner._publish(lf._candidate_intent(owner.fence.record,owner.fence.binding,key=key,action=action,scope='NV01',canonical_intent=fmt._bytes(dict(action=action,args=args)).decode()),deadline)
                queue=list(stages if stages is not None else ('RAW_RESERVE','RAW_PENDING') if action=='ARTIFACT_RAW' else ('LOG_PENDING',))
                def run(callback,*,write=False):
                    if write:return _run_artifact_prefile(owner,queue.pop(0),callback,deadline=deadline)
                    return _read_artifact_prefile(owner,callback,deadline=deadline)
                with patch.object(art,'_run',side_effect=run),patch.object(art,'_publish_file',side_effect=StopBeforeFile):
                    yield owner,art,execution,deadline
                self.assertIs(owner.rows,prior); self.assertEqual(owner.fence.record['last_terminal'],old)
                raise StopBeforeFile()

    def reserve(self,art,e): return art.reserve_attempt(e,'REQ_TEST','TRY_ONE')

    def test_real_raw_reserve_and_pending_original_callbacks(self):
        with self.pending() as (owner,art,e,d):
            a=self.reserve(art,e)['attempt_code']
            self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_RESERVE')
            self.assertEqual(self.raw_rows()[0][6],'RESERVED')
            with self.assertRaises(StopBeforeFile):art.save_raw(a,WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            p=self.disk()['pending_intent']; self.assertEqual(p['stage'],'RAW_PENDING')
            self.assertEqual(p['expected']['artifact_sha256'],p['prior']['artifact_sha256'])
            self.assertEqual(self.raw_rows()[0][6:10],('PENDING',hashlib.sha256(BODY).hexdigest(),len(BODY),'ORIGINAL'))
            self.assertFalse(list((owner.inv.path/pp._ARTIFACTS/pp._DATA).iterdir()))
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_original_log_pending_callback(self):
        with self.pending('ARTIFACT_LOG') as (owner,art,e,d):
            with self.assertRaises(StopBeforeFile):art.log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            p=self.disk()['pending_intent'];self.assertEqual(p['stage'],'LOG_PENDING')
            self.assertEqual(p['expected']['artifact_sha256'],p['prior']['artifact_sha256'])
            self.assertEqual(len(owner.fence._artifact_prefile_proof[6]['log_event_refs']),1)
            self.assertFalse(list((owner.inv.path/pp._ARTIFACTS/pp._DATA).iterdir()))

    def test_extra_file_prevents_reservation(self):
        with self.pending() as (owner,art,e,d):
            extra=owner.inv.path/pp._ARTIFACTS/pp._DATA/'extra';extra.write_bytes(b'synthetic')
            with self.assertRaises(BoundaryError):self.reserve(art,e)
            self.assertTrue(owner.failed);self.assertEqual(self.raw_rows(),[])
            self.assertEqual(self.disk()['pending_intent']['stage'],'INTENT')

    def test_wrong_raw_intent_rejected_and_rolls_back(self):
        with self.pending() as (owner,art,e,d):
            a=self.reserve(art,e)['attempt_code']
            with self.assertRaises(BoundaryError):art.save_raw(a,WHEN,b'wrong',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            self.assertEqual(self.raw_rows()[0][6],'RESERVED');self.assertTrue(owner.failed)
            self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_RESERVE')

    def test_original_commit_response_lost_cannot_advance(self):
        with self.pending() as (owner,art,e,d):
            original=_Sql.execute; hits=[]
            def execute(sql,statement,*args,**kwargs):
                ctx=owner.fence._context
                if statement=='COMMIT' and ctx is not None and sql is ctx.witness._sql and not hits:
                    hits.append(True);original(sql,statement,*args,**kwargs);raise sqlite3.OperationalError('synthetic ACK loss')
                return original(sql,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute),self.assertRaises(BoundaryError):self.reserve(art,e)
            self.assertEqual(hits,[True]);self.assertTrue(owner.failed)
            self.assertIsNone(owner.fence._artifact_prefile_proof)
            self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_RESERVE')
            self.assertEqual(self.raw_rows()[0][6],'RESERVED')

    def test_intervening_unverified_read_invalidates_proof(self):
        with self.pending() as (owner,art,e,d):
            a=self.reserve(art,e)['attempt_code']
            self.assertTrue(owner.db._run(lambda sql:sql.execute('SELECT 1'),read_only=True).ok)
            with self.assertRaises(BoundaryError):art.save_raw(a,WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            self.assertTrue(owner.failed);self.assertEqual(self.raw_rows()[0][6],'RESERVED')

    def test_stage_order_blocked(self):
        with self.pending(stages=['RAW_PENDING']) as (owner,art,e,d):
            with self.assertRaises(BoundaryError):self.reserve(art,e)
            self.assertTrue(owner.failed);self.assertEqual(self.raw_rows(),[])

    def test_extra_file_after_sql_blocks_publication_and_rolls_back(self):
        from logistics_core._ledger_publication import _LivePublication
        original=_LivePublication.publish_artifact_prefile
        with self.pending() as (owner,art,e,d):
            extra=owner.inv.path/pp._ARTIFACTS/pp._DATA/'extra'
            def inject(context,*a,**kw):
                extra.write_bytes(b'synthetic')
                return original(context,*a,**kw)
            with patch.object(_LivePublication,'publish_artifact_prefile',inject),self.assertRaises(BoundaryError):
                self.reserve(art,e)
            self.assertTrue(extra.exists());self.assertTrue(owner.failed);self.assertEqual(self.raw_rows(),[])
            self.assertEqual(self.disk()['pending_intent']['stage'],'INTENT')

    def test_prefile_publication_flush_failure_rolls_back(self):
        original=pb._fsync_dir
        with self.pending() as (owner,art,e,d):
            def fail(path,identity):
                if path==self.ref.path and self.disk()['pending_intent']['stage']=='RAW_RESERVE':
                    raise OSError('synthetic prefile flush failure')
                return original(path,identity)
            with patch.object(pb,'_fsync_dir',fail),self.assertRaises(BoundaryError):self.reserve(art,e)
            self.assertTrue(owner.failed);self.assertEqual(self.raw_rows(),[])
            self.assertEqual(self.disk()['pending_intent']['stage'],'RAW_RESERVE')
            self.assertFalse((owner.inv.path/(pp._OPS+'-journal')).exists())
