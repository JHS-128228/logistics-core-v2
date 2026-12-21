"""Actual FILE -> STORED transactions via the original callbacks; private harness."""
import hashlib
import shutil
import sys
import time
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_fence as lf, _ledger_v2 as fmt
from logistics_core._ledger_outcome import _run_artifact_prefile,_read_artifact_prefile,_run_artifact_file,_run_artifact_stored,_read_artifact_file
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin
from test_data04_ledger_v2_artifact_prefile import WHEN,BODY

class StopAfterStored(Exception): pass

@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class ArtifactStoredTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']

    @contextmanager
    def pending(self,*,log=False,mutate=None,intervene=None):
        with self.assertRaises(StopAfterStored):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN')
                o=r._guard; a=r._runtime._artifacts; d=time.monotonic()+59
                action='ARTIFACT_LOG' if log else 'ARTIFACT_RAW'
                args=(dict(execution=e,event_key='EVT_TEST',method='execution',args=[Stage.QUERY.value,Outcome.SUCCEEDED.value],kwargs={'count':1}) if log else
                      dict(execution=e,request_key='REQ_TEST',attempt_key='TRY_ONE',received_at=WHEN.isoformat(),body_sha256=hashlib.sha256(BODY).hexdigest(),byte_count=len(BODY),disposition='ORIGINAL',purpose=ResponsePurpose.ORDER_RESPONSE.value))
                key=e+(':EVT_TEST' if log else ':REQ_TEST:TRY_ONE')
                old=o.fence.record['last_terminal']; prior=o.rows
                o._publish(lf._candidate_intent(o.fence.record,o.fence.binding,key=key,action=action,scope='NV01',canonical_intent=fmt._bytes(dict(action=action,args=args)).decode()),d)
                queue=['LOG_PENDING','LOG_STORED'] if log else ['RAW_RESERVE','RAW_PENDING','RAW_STORED']
                def run(cb,*,write=False):
                    if not write:
                        if o.fence.record['pending_intent']['stage'] in ('RAW_FILE','LOG_FILE'):
                            return _read_artifact_file(o,cb,deadline=d)
                        return _read_artifact_prefile(o,cb,deadline=d)
                    s=queue.pop(0)
                    if not s.endswith('STORED'):return _run_artifact_prefile(o,s,cb,deadline=d)
                    if intervene:intervene(o,a)
                    def actual(sql):
                        value=cb(sql)
                        if mutate:mutate(sql,o)
                        return value
                    return _run_artifact_stored(o,s,actual,deadline=d)
                def publish(plan,ref,body,*,append,writer):
                    return _run_artifact_file(o,plan,ref,body,append=append,writer=writer,deadline=d)
                with patch.object(a,'_run',side_effect=run),patch.object(a,'_publish_file',side_effect=publish):
                    yield o,a,e,d
                self.assertEqual(o.fence.record['last_terminal'],old); self.assertIs(o.rows,prior)
                raise StopAfterStored()

    def raw(self,a,e):
        code=a.reserve_attempt(e,'REQ_TEST','TRY_ONE')['attempt_code']
        return a.save_raw(code,WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)

    def test_raw_stored_anchor(self):
        with self.pending() as (o,a,e,d):
            self.raw(a,e)
            proof=o.fence._artifact_stored_proof; p=pb._read_file(self.path)['pending_intent']; self.assertEqual(p['stage'],'RAW_STORED')
            rows=proof[-2]; self.assertEqual(next(iter(rows['request_attempts'].values()))[6],'STORED')
            self.assertEqual(lf._parse_effect(rows['workflow_runtime_scope'][(1,)][2])['terminal_reference'],p['expected']['terminal_reference'])
            self.assertIsNone(o.fence._artifact_file_proof)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_log_stored_anchor(self):
        with self.pending(log=True) as (o,a,e,d):
            a.log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
            rows=o.fence._artifact_stored_proof[-2]; p=pb._read_file(self.path)['pending_intent']; self.assertEqual(p['stage'],'LOG_STORED')
            self.assertEqual(rows['log_event_refs'][(e,'EVT_TEST')][4],'STORED')
            self.assertEqual(lf._parse_effect(rows['workflow_runtime_scope'][(1,)][2])['terminal_reference'],p['expected']['terminal_reference'])

    def test_intervening_sql_invalidates_file_proof(self):
        def intervene(o,a):o.db._run(lambda sql:sql.execute('SELECT 1'),read_only=True)
        with self.pending(intervene=intervene) as (o,a,e,d):
            with self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RAW_FILE')

    def test_extra_mutation_rollback(self):
        def mutate(sql,o):sql.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV02',))
        with self.pending(mutate=mutate) as (o,a,e,d):
            with self.assertRaises(BoundaryError):self.raw(a,e)
            self.assertTrue(o.failed);self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RAW_FILE')


@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class ManagedArtifactTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']

    def raw(self,r,e,attempt='TRY_ONE',body=BODY):
        return r.record_synthetic_response(e,'REQ_TEST',attempt,WHEN,body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)

    def log(self,r,e,key='EVT_TEST',count=1):
        return r.record_synthetic_log(e,key,'execution',Stage.QUERY,Outcome.SUCCEEDED,count=count)

    def test_public_nonempty_append_duplicate_reopen(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BEGIN')
            first=self.raw(r,e); f=r._guard.fence
            self.assertEqual(f.record['last_terminal']['terminal_reference']['action'],'ARTIFACT_RAW')
            a=self.log(r,e); b=self.log(r,e,'EVT_NEXT',2)
            self.assertEqual([a['event_seq'],b['event_seq']],[1,2])
            old=pb._read_file(self.path); rows=r._guard.rows; files=r._guard.artifacts
            # Existing duplicate is observation-only; no new INTENT, file, or anchor.
            self.assertEqual(self.raw(r,e),first); self.assertEqual(self.log(r,e),a)
            self.assertEqual(pb._read_file(self.path),old);self.assertIs(r._guard.rows,rows);self.assertIs(r._guard.artifacts,files)
            self.assertEqual(len(files.files),2)
        self.assertEqual(pb._read_file(self.path)['state'],'CLEAN')
        with pr._open_workflow(pr._load_open_config(pr._open_config(self.ref))) as r:
            self.assertEqual(self.raw(r,e),first);self.assertEqual(self.log(r,e,'EVT_NEXT',2),b)
            self.assertEqual(self.log(r,e,'EVT_THIRD',3)['event_seq'],3)
            self.assertEqual(len(r._guard.artifacts.files),2)
        self.assertEqual(pb._read_file(self.path)['state'],'CLEAN')

    def test_public_conflict_no_intent_or_file_write(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BEGIN'); self.raw(r,e); self.log(r,e)
            before=pb._read_file(self.path)
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_CONTENT_CONFLICT'):self.raw(r,e,body=b'other')
            with self.assertRaisesRegex(BoundaryError,'LOG_EVENT_CONTENT_CONFLICT'):self.log(r,e,count=2)
            self.assertEqual(pb._read_file(self.path),before)
            self.assertFalse(r._guard.failed)

    def test_terminal_publication_failure_blocks_result_and_reopen(self):
        from logistics_core._ledger_terminal import _ClosedPublication
        original=_ClosedPublication.publish
        def fail(pub):
            t=pub.new['last_terminal']['terminal_reference']
            if pub.new['reason']=='COMMAND_TERMINAL' and t and t['action']=='ARTIFACT_RAW':
                raise BoundaryError('synthetic terminal failure')
            return original(pub)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN')
                with patch.object(_ClosedPublication,'publish',fail):self.raw(r,e)
        self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RAW_STORED')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_stored_commit_ack_loss_no_success(self):
        import sqlite3
        from logistics_core.database import _Sql
        original=_Sql.execute; hits=[]
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN'); f=r._guard.fence
                def inject(sql,statement,*args,**kwargs):
                    ctx=f._context
                    if (statement=='COMMIT' and ctx is not None and ctx.old['pending_intent']['stage']=='RAW_FILE' and
                            sql is ctx.witness._sql and not hits):
                        value=original(sql,statement,*args,**kwargs);hits.append(True)
                        raise sqlite3.OperationalError('synthetic STORED ACK loss')
                    return original(sql,statement,*args,**kwargs)
                with patch.object(_Sql,'execute',inject): self.raw(r,e)
        self.assertEqual(hits,[True]);self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RAW_STORED')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_stored_line_hash_and_anchor_rollback(self):
        import sqlite3
        from contextlib import closing
        from logistics_core._ledger_mutation import _ExpectedSql,_ARTIFACT_STAGES
        from logistics_core import _persistent_pair as pp
        original=_ExpectedSql.execute;hits=[]
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN'); old=r._guard.rows['workflow_runtime_scope'][(1,)][2]
                def inject(adapter,statement,parameters=()):
                    if statement==_ARTIFACT_STAGES['LOG_STORED']:
                        hits.append(True);parameters=('a'*64,*parameters[1:])
                    return original(adapter,statement,parameters)
                with patch.object(_ExpectedSql,'execute',inject):self.log(r,e)
        self.assertEqual(hits,[True]);self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'LOG_FILE')
        with closing(sqlite3.connect((self.ref.path/pp._OPS).as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('SELECT state,line_sha256 FROM log_event_refs').fetchall(),[('PENDING',None)])
            self.assertEqual(con.execute('SELECT last_effect_json FROM workflow_runtime_scope').fetchone()[0],old)

    def test_terminal_postpublication_bytes_tamper_blocks_success(self):
        from logistics_core._ledger_terminal import _ClosedPublication
        original=_ClosedPublication.publish;hits=[]
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN');root=r._runtime._artifacts.root.path
                def inject(pub):
                    value=original(pub); t=pub.new['last_terminal']['terminal_reference']
                    if pub.new['reason']=='COMMAND_TERMINAL' and t and t['action']=='ARTIFACT_RAW':
                        paths=list((root/'data').rglob('*.json')); self.assertEqual(len(paths),1)
                        paths[0].write_bytes(b'other');hits.append(True)
                    return value
                with patch.object(_ClosedPublication,'publish',inject):self.raw(r,e)
        self.assertEqual(hits,[True]);self.assertEqual(pb._read_file(self.path)['state'],'DIRTY')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass

    def test_fresh_process_artifact_reopen_and_followup_work(self):
        import subprocess,json
        with pr._open_workflow(self.ref) as r:
            w,e=begin(r,WorkKind.Q,'CMD_BEGIN');first=self.raw(r,e);a=self.log(r,e)
        script='''import sys,json
from logistics_core import _persistent_runtime as pr
from logistics_core.event_log import Stage,Outcome
from test_data04_ledger_v2_artifact_prefile import WHEN,BODY
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
ref=pr._load_open_config(sys.stdin.buffer.read())
with pr._open_workflow(ref) as r:
    e=sys.argv[1]; w=sys.argv[2]
    a=r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
    b=r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
    p=r.execute('pause','CMD_PAUSE',e,'EVIDENCE_TEST',failed=True)
    q=r.execute('resume','CMD_RESUME',w)
    assert p.ok and q.ok, (p,q)
print(json.dumps([a,b]))
'''
        child=subprocess.run([sys.executable,'-c',script,e,w],input=pr._open_config(self.ref),capture_output=True,timeout=90)
        self.assertEqual(child.returncode,0,child.stderr.decode());self.assertEqual(json.loads(child.stdout),[first,a])
        with pr._open_workflow(self.ref) as r:
            self.assertTrue(r.history('CMD_RESUME').ok)

    def test_artifact_terminal_reference_tamper_rejected(self):
        # Two STORED log refs exist. Pointing the terminal at the older one
        # while retaining the current DB anchor must not permit new authority.
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BEGIN');self.log(r,e);self.log(r,e,'EVT_NEXT',2)
        record=pb._read_file(self.path); record['last_terminal']['terminal_reference']['key']=e+':EVT_TEST'
        self.path.write_bytes(pb._canonical(record,limit=pf._LIMIT))
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass
