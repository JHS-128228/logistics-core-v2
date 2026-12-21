"""QA-03 remediation boundary tests; exclusively disposable synthetic scopes."""
from contextlib import closing
from datetime import date, datetime, timezone
import sqlite3
import unittest
from unittest.mock import patch

from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError
from logistics_core.errors import Safety, ErrorFacts, ErrorKind, classify
from logistics_core.event_log import Operation, Outcome, LogError
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.retry import AttemptRecord, OperationContext, RetryPolicy
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.workflow_store import WorkflowStore

DAY=date(2026,11,30)
W='NV01-20261130-Q01'
E=W+'-E01'
REQ=E+'-REQ001'
A=REQ+'-A01'
BODY=b'{"synthetic":true}'


def begin(r):
    return r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)


def finish(r,execution=E):
    return r.execute('finish_query','CMD_DONE',execution,'EVIDENCE_DONE',0)


def reserve(r):
    return r.reserve_attempt(E,'REQ_QUERY','TRY_ONE')['attempt_code']


def raw(r,attempt=A,body=BODY,purpose=ResponsePurpose.ORDER_RESPONSE):
    return r.save_raw(attempt,datetime.now(timezone.utc),body,ContentDisposition.ORIGINAL,purpose=purpose)


def change(path,statement,parameters=()):
    # Deliberate fault injection into a disposable fixture only.
    with closing(sqlite3.connect(path)) as c:
        c.execute(statement,parameters);c.commit()


def read(path,statement):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as c:
        return c.execute(statement).fetchall()


def api(r,key='EVT_API',req=REQ,number=1,outcome=Outcome.SUCCEEDED,**kw):
    return r.log(E,key,'api',req,number,Operation.QUERY,outcome,**kw)


def record(req=REQ,number=1,safety=Safety.READ,parent=None,success=True):
    c=OperationContext(W,E,req,safety,parent)
    policy={Safety.READ:RetryPolicy.READ_RETRY,Safety.AUTH:RetryPolicy.AUTH_RETRY,
            Safety.LOCAL_REPLAY_SAFE:RetryPolicy.FILE_RETRY}[safety]
    return AttemptRecord(c,policy,number,success,
                         None if success else classify(ErrorFacts(ErrorKind.TIMEOUT),safety))


class QA03Remediation(unittest.TestCase):
    def test_f01_unobserved_audit_loss_preserves_db_and_raw(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r);ref=raw(r)['ref'];self.assertTrue(finish(r).ok)
            file=r._artifacts.root.path/ref
            change(r.path,'DELETE FROM audit_trail')
            with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):r.cleanup()
            self.assertTrue(r.path.exists());self.assertEqual(file.read_bytes(),BODY)
            self.assertTrue(r._store.cleanup_blocked)
            with self.assertRaisesRegex(BoundaryError,'WORKFLOW_STORE_BLOCKED'):api(r)
            self.assertEqual(read(r.path,'SELECT * FROM log_event_refs'),[])

    def test_f01_projection_tamper_without_prior_history(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);self.assertTrue(finish(r).ok)
            change(r.path,"UPDATE work_sessions SET initial_evidence='EVIDENCE_TAMPER'")
            with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):r.cleanup()
            self.assertTrue(r.path.exists())

    def test_f01_direct_store_registry_loss_preserved(self):
        s=WorkflowStore();self.assertTrue(s.initialize().ok)
        self.assertTrue(s.begin('CMD_BEGIN','NV01',DAY,WorkKind.Q).ok)
        self.assertTrue(s.finish_query('CMD_DONE',E,'EVIDENCE_DONE',0).ok)
        change(s.path,'DELETE FROM operation_registry')
        with self.assertRaises(BoundaryError):s.cleanup()
        self.assertTrue(s.path.exists());self.assertTrue(s.cleanup_blocked)

    def test_f01_restart_rejects_inconsistent_ledger(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);self.assertTrue(finish(r).ok);receipt=r.receipt;path=r.path
            change(path,'DELETE FROM audit_trail')
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            with WorkflowRuntime.open(receipt):self.fail('unexpected attach')
        self.assertTrue(path.exists())

    def test_f01_close_uncertainty_preserves_files(self):
        original=dbm._connect
        class UnconfirmedClose:
            def __init__(self,conn):self.conn=conn
            def __getattr__(self,name):return getattr(self.conn,name)
            def close(self):
                self.conn.close();raise OSError('synthetic close ACK uncertainty')
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r);ref=raw(r)['ref'];self.assertTrue(finish(r).ok)
            path=r.path;file=r._artifacts.root.path/ref
            with patch.object(dbm,'_connect',side_effect=lambda p,ro:UnconfirmedClose(original(p,ro))):
                with self.assertRaises(BoundaryError):r.cleanup()
            self.assertTrue(path.exists());self.assertEqual(file.read_bytes(),BODY)
            self.assertTrue(r._store._db.cleanup_blocked)

    def test_f01_unfinished_is_not_integrity_hold(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok)
            with self.assertRaisesRegex(BoundaryError,'WORKFLOW_CLEANUP_BLOCKED'):r.cleanup()
            self.assertFalse(r._store.cleanup_blocked)
            self.assertTrue(finish(r).ok);path=r.path;r.cleanup();self.assertFalse(path.exists())

    def test_f02_failed_after_restart_save_and_resume(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r)
            self.assertTrue(r.execute('pause','CMD_PAUSE',E,'EVIDENCE_FAILED',failed=True).ok)
            receipt=r.receipt
        with WorkflowRuntime.open(receipt) as r:
            self.assertEqual(r.execute('resume','CMD_TOO_EARLY',W).error,'UNRESOLVED_RAW_REFERENCE')
            self.assertEqual(raw(r),raw(r))
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_CONTENT_CONFLICT'):raw(r,body=b'other')
            with self.assertRaisesRegex(BoundaryError,'ARTIFACT_EXECUTION_NOT_ACTIVE'):r.reserve_attempt(E,'REQ_NEW','TRY_ONE')
            self.assertTrue(r.execute('resume','CMD_RESUME',W).ok)
            self.assertTrue(finish(r,W+'-E02').ok);r.cleanup()

    def test_f02_paused_ack_gap_recover_without_republish(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r)
            self.assertTrue(r.execute('pause','CMD_PAUSE',E,'EVIDENCE_PAUSE').ok);receipt=r.receipt
            with patch.object(r._artifacts,'_confirm_raw',side_effect=BoundaryError('SYNTHETIC_ACK_GAP')):
                with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_ACK_GAP'):raw(r)
        with WorkflowRuntime.open(receipt) as r:
            with patch('logistics_core.workflow_artifacts.save_response',side_effect=AssertionError('no republish')):
                self.assertEqual(r.recover_raw(A),raw(r))
            self.assertTrue(r.execute('resume','CMD_RESUME',W).ok)
            self.assertTrue(finish(r,W+'-E02').ok);r.cleanup()

    def test_f02_paused_unregistered_wrong_purpose_and_other_account(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r)
            self.assertTrue(r.execute('pause','CMD_PAUSE',E,'EVIDENCE_PAUSE').ok)
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_NOT_RESERVED'):raw(r,REQ+'-A02')
            with self.assertRaisesRegex(BoundaryError,'RAW_ATTEMPT_NOT_RESERVED'):raw(r,A.replace('NV01','CP01'))
            for purpose in (None,ResponsePurpose.AUTH_RESPONSE,ResponsePurpose.UNKNOWN):
                with self.assertRaises(ValueError):raw(r,purpose=purpose)
            self.assertTrue(r.execute('begin','CMD_CP','CP01',DAY,WorkKind.Q).ok)
            self.assertTrue(r.execute('finish_query','CMD_CP_DONE',E.replace('NV01','CP01'),'EVIDENCE_CP',0).ok)
            raw(r);self.assertTrue(r.execute('resume','CMD_RESUME',W).ok)
            self.assertTrue(finish(r,W+'-E02').ok);r.cleanup()

    def test_f03_unregistered_and_wrong_attempt_no_log_intent(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok)
            for req,num in ((REQ,1),(E+'-REQ999',1)):
                with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):api(r,req=req,number=num)
            reserve(r)
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):api(r,number=2)
            with self.assertRaises(LogError):api(r,req=REQ.replace('NV01','CP01'))
            self.assertEqual(read(r.path,'SELECT * FROM log_event_refs'),[])
            raw(r);self.assertEqual(api(r)['event_seq'],1);self.assertTrue(finish(r).ok);r.cleanup()

    def test_f03_retry_record_and_auth_roles(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok)
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):
                r.log(E,'EVT_RETRY','record_attempt',record())
            self.assertEqual(r.log(E,'EVT_AUTH','api',REQ,1,Operation.AUTH,Outcome.SUCCEEDED)['role'],'AUTH')
            self.assertEqual(r.log(E,'EVT_REFRESH','record_attempt',record(safety=Safety.AUTH,parent=REQ))['role'],'AUTH_REFRESH')
            self.assertEqual(r.log(E,'EVT_LOCAL','record_attempt',record(req=A,safety=Safety.LOCAL_REPLAY_SAFE))['role'],'LOCAL')
            reserve(r)
            self.assertEqual(r.log(E,'EVT_RETRY','record_attempt',record(success=False))['role'],'REQUEST')
            raw(r);self.assertTrue(finish(r).ok);r.cleanup()

    def test_f03_failure_cancel_and_no_response_stay_unresolved(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r)
            self.assertEqual(api(r,outcome=Outcome.FAILED)['outcome'],'FAILED')
            self.assertEqual(api(r,'EVT_CANCEL',outcome=Outcome.CANCELLED)['outcome'],'CANCELLED')
            self.assertEqual(read(r.path,'SELECT state FROM request_attempts'),[('RESERVED',)])
            self.assertEqual(finish(r).error,'UNRESOLVED_RAW_REFERENCE')
            raw(r);self.assertTrue(finish(r).ok);r.cleanup()

    def test_f03_historical_missing_reservation_blocks_recovery_and_cleanup(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r);raw(r);row=api(r);self.assertTrue(finish(r).ok)
            self.assertEqual(r.recover_log(E,'EVT_API'),row)
            change(r.path,'DELETE FROM request_attempts')
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):r.recover_log(E,'EVT_API')
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):r.backup()
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):r.cleanup()
            self.assertTrue(r.path.exists())

    def test_f03_valid_raw_log_backup_and_dedup(self):
        with WorkflowRuntime.create() as r:
            self.assertTrue(begin(r).ok);reserve(r);value=raw(r)
            row=api(r,raw_ref=value['ref']);self.assertEqual(api(r,raw_ref=value['ref']),row)
            with self.assertRaises(LogError):api(r,'EVT_WRONG_REF',number=2,raw_ref=value['ref'])
            self.assertTrue(finish(r).ok)
            b=r.backup();c=b.restore();self.assertEqual(b.info.content_sha256,c.info.content_sha256)
            c.cleanup();b.cleanup();r.cleanup()


if __name__=='__main__':unittest.main(verbosity=2)
