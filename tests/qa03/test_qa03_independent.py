"""Independent QA03 probes; synthetic roots only; run with source PYTHONPATH."""
import unittest, sqlite3, subprocess, sys, json, os, tempfile, hashlib
from contextlib import closing
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.identifiers import WorkKind
from logistics_core.database import DbState
from logistics_core._db_boundary import BoundaryError
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.event_log import Operation, Outcome
D=date(2026,10,5); N=date(2026,10,6); W='NV01-20261005-Q01'; E=W+'-E01'

def start(r, key='CMD_FIRST', acct='NV01', day=D, kind=WorkKind.Q):
    return r.execute('begin',key,acct,day,kind)
def finish(r,key='CMD_DONE',execution=E):
    return r.execute('finish_query',key,execution,'EVIDENCE_SYNTHETIC',0)
def sql_read(r,q):
    with closing(sqlite3.connect(r.path.as_uri()+'?mode=ro',uri=True)) as c: return c.execute(q).fetchall()
def raw(r,a,body=b'{"synthetic":true}'):
    return r.save_raw(a,datetime.now(timezone.utc),body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)

class Independent(unittest.TestCase):
    def test_K01_first_query_failure_no_session_then_same_work(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok)
            self.assertTrue(r.execute('pause','CMD_FAIL',E,'EVIDENCE_FAILED',failed=True).ok)
            self.assertEqual(sql_read(r,'SELECT * FROM work_sessions'),[])
            self.assertTrue(r.execute('resume','CMD_RESUME',W).ok)
            self.assertTrue(finish(r,execution=W+'-E02').ok)
            self.assertEqual(sql_read(r,'SELECT state FROM work_sessions'),[('OPEN',)])
            self.assertEqual(sql_read(r,'SELECT seq,state FROM execution_attempts ORDER BY seq'),[(1,'FAILED'),(2,'SUCCEEDED')]);r.cleanup()
    def test_K02_empty_close_and_no_implicit_sync(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);self.assertTrue(finish(r).ok)
            self.assertTrue(start(r,'CMD_PART',kind=WorkKind.P).ok)
            self.assertTrue(r.execute('finish_close','CMD_PART_DONE','NV01-20261005-P01-E01','EVIDENCE_EMPTY',empty=True).ok)
            self.assertEqual(sql_read(r,'SELECT state FROM work_sessions'),[('OPEN',)])
            self.assertTrue(start(r,'CMD_FINAL',kind=WorkKind.F).ok)
            self.assertTrue(r.execute('finish_close','CMD_FINAL_DONE','NV01-20261005-F01-E01','EVIDENCE_EMPTY',empty=True).ok)
            self.assertEqual(sql_read(r,'SELECT state FROM work_sessions'),[('CLOSED',)])
            self.assertEqual(sql_read(r,'SELECT * FROM close_runs'),[]);r.cleanup()
    def test_K03_account_independence_after_unresolved_raw(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);r.reserve_attempt(E,'REQ_LIST','TRY_ONE')
            self.assertEqual(finish(r).error,'UNRESOLVED_RAW_REFERENCE')
            self.assertTrue(start(r,'CMD_CP','CP01').ok)
            self.assertTrue(finish(r,'CMD_CP_DONE','CP01-20261005-Q01-E01').ok)
            self.assertEqual(sql_read(r,'SELECT account FROM work_sessions'),[('CP01',)])
    def test_K04_raw_log_ack_gap_idempotence(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);a=r.reserve_attempt(E,'REQ_LIST','TRY_ONE')['attempt_code']; receipt=r.receipt
            value=raw(r,a);self.assertEqual(value['sha256'],hashlib.sha256(b'{"synthetic":true}').hexdigest())
            row=r.log(E,'EVT_API','api',E+'-REQ001',1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=value['ref'])
        with WorkflowRuntime.open(receipt) as r:
            self.assertEqual(raw(r,a),value);self.assertEqual(r.recover_log(E,'EVT_API'),row)
            self.assertEqual(sql_read(r,'SELECT count(*) FROM request_attempts'),[(1,)])
            self.assertEqual(sql_read(r,'SELECT count(*) FROM log_event_refs'),[(1,)])
            self.assertTrue(finish(r).ok);r.cleanup()
    def test_K05_actual_process_exit_after_commit(self):
        with WorkflowRuntime.create() as r: receipt=r.receipt
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'receipt.json';p.write_text(json.dumps(receipt))
            code='''import sys,json,os\nfrom datetime import date\nfrom logistics_core.workflow_runtime import WorkflowRuntime\nfrom logistics_core.identifiers import WorkKind\nwith WorkflowRuntime.open(json.load(open(sys.argv[1]))) as r:\n assert r.execute('begin','CMD_FIRST','NV01',date(2026,10,5),WorkKind.Q).ok\n os._exit(47)'''
            child=subprocess.run([sys.executable,'-c',code,str(p)],timeout=20)
            self.assertEqual(child.returncode,47)
        with WorkflowRuntime.open(receipt) as r:
            old=r.history('CMD_FIRST');self.assertTrue(old.ok);self.assertEqual(old.value['operation_id'],W+'-D001')
            replay=start(r);self.assertTrue(replay.existing);self.assertTrue(replay.observation_only)
            self.assertEqual(sql_read(r,'SELECT count(*) FROM operation_registry'),[(1,)])
            self.assertTrue(finish(r).ok);r.cleanup()
    def test_K06_rollback_audit_failure_atomic(self):
        from logistics_core.database import _Sql
        original=_Sql.execute
        def fault(self,statement,*a,**kw):
            if statement.startswith('INSERT INTO audit_trail'):raise sqlite3.OperationalError('synthetic audit failure')
            return original(self,statement,*a,**kw)
        with WorkflowRuntime.create() as r:
            with patch.object(_Sql,'execute',fault): result=start(r)
            self.assertTrue(result.nonapply_confirmed)
            self.assertEqual(sql_read(r,'SELECT count(*) FROM work_executions'),[(0,)])
            self.assertEqual(sql_read(r,'SELECT count(*) FROM operation_registry'),[(0,)])
            self.assertEqual(sql_read(r,'SELECT state FROM workflow_dispatches'),[('NOT_APPLIED',)])
            self.assertTrue(start(r,'CMD_NEW').ok);self.assertTrue(finish(r).ok);r.cleanup()
    def test_K07_cleanup_must_preserve_known_inconsistent_ledger(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);self.assertTrue(finish(r).ok)
            # Simulate loss of one audit row in disposable DB only.
            with closing(sqlite3.connect(r.path)) as c:
                c.execute('DELETE FROM audit_trail WHERE audit_id=(SELECT MIN(audit_id) FROM audit_trail)');c.commit()
            observed=r.history('CMD_FIRST');self.assertFalse(observed.ok)
            self.assertEqual(observed.error,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            path=r.path
            try:r.cleanup()
            except BoundaryError:pass
            self.assertTrue(path.exists(),'Known inconsistent DB deleted by cleanup')
    def test_K08_backup_refuses_corrupt_ledger(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);self.assertTrue(finish(r).ok)
            with closing(sqlite3.connect(r.path)) as c:
                c.execute('DELETE FROM audit_trail');c.commit()
            with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):r.backup()
            self.assertTrue(r.path.exists())
    def test_K09_late_received_raw_after_pause_must_be_preserved(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);a=r.reserve_attempt(E,'REQ_LIST','TRY_ONE')['attempt_code']
            self.assertTrue(r.execute('pause','CMD_PAUSE',E,'EVIDENCE_PAUSED').ok)
            # No external API: already received synthetic response is available.
            # Saving immutable evidence for the prior registered request should not start a new request.
            try: value=raw(r,a)
            except BoundaryError as ex:self.fail('Late received original cannot be saved: '+str(ex))
            self.assertEqual(value['sha256'],hashlib.sha256(b'{"synthetic":true}').hexdigest())
            self.assertTrue(r.execute('resume','CMD_RESUME',W).ok)
    def test_K10_unregistered_request_log_must_not_claim_success(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok)
            # An ordinary query request (not authentication) without a reservation.
            try:r.log(E,'EVT_UNREGISTERED','api',E+'-REQ999',1,Operation.QUERY,Outcome.SUCCEEDED)
            except BoundaryError:return
            self.fail('Unregistered ordinary request accepted as successful API log')
    def test_K11_rollover_atomic_previous_session(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(start(r).ok);self.assertTrue(finish(r).ok)
            self.assertTrue(r.execute('begin_rollover','CMD_NEXT','NV01',N).ok)
            view=r.rollover_view('NV01');self.assertTrue(view.ok)
            x='NV01-20261006-Q01-E01'
            self.assertTrue(r.execute('finish_rollover','CMD_NEXT_DONE',x,view.value['digest'],'EVIDENCE_PRIOR','EVIDENCE_TODAY',0,{}).ok)
            self.assertEqual(sql_read(r,'SELECT day,state FROM work_sessions ORDER BY day'),[('2026-10-05','CLOSED'),('2026-10-06','OPEN')])
            snap=r.backup();candidate=snap.restore();self.assertEqual(snap.info.content_sha256,candidate.info.content_sha256);candidate.cleanup();snap.cleanup();r.cleanup()
    def test_K12_missing_reserved_command_remains_unknown(self):
        from logistics_core.workflow_store import WorkflowStore
        with WorkflowRuntime.create() as r:
            receipt=r.receipt
            with patch.object(WorkflowStore,'_command',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):start(r)
        with WorkflowRuntime.open(receipt) as r:
            self.assertEqual(r.history('CMD_FIRST').state,DbState.UNKNOWN)
            self.assertEqual(start(r,'CMD_NEW').error,'UNRESOLVED_DISPATCH')
            self.assertEqual(sql_read(r,'SELECT count(*) FROM work_executions'),[(0,)])
            with self.assertRaises(BoundaryError):r.cleanup()

if __name__=='__main__':unittest.main(verbosity=2)
