"""Independent QA03 R1, synthetic only. Run as ordinary user, PYTHONPATH=src."""
import unittest, sqlite3, hashlib
from contextlib import closing
from datetime import date,datetime,timezone
from unittest.mock import patch
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.event_log import Operation,Outcome
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.workflow_store import WorkflowStore
D=date(2026,10,7); W='NV01-20261007-Q01'; E=W+'-E01'; BODY=b'{"qa":"independent-r1"}'
def start(r):
    assert r.execute('begin','CMD_BEGIN','NV01',D,WorkKind.Q).ok
def finish(r, e=E):
    assert r.execute('finish_query','CMD_END',e,'EVIDENCE_COMPLETE',0).ok
def raw(r,a,body=BODY):
    return r.save_raw(a,datetime.now(timezone.utc),body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
def change(r,q):
    with closing(sqlite3.connect(r.path)) as c: c.execute(q);c.commit()
def rows(r,q):
    with closing(sqlite3.connect(r.path.as_uri()+'?mode=ro',uri=True)) as c:return c.execute(q).fetchall()
class Independent(unittest.TestCase):
    def test_L01_corrupt_unobserved_ledger_preserves_all_files(self):
        with WorkflowRuntime.create() as r:
            start(r);a=r.reserve_attempt(E,'REQ_READ','TRY_ONE')['attempt_code'];ref=raw(r,a)['ref'];r.log(E,'EVT_ONE','api',E+'-REQ001',1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=ref);finish(r)
            change(r,'DELETE FROM audit_trail WHERE audit_id=(SELECT MAX(audit_id) FROM audit_trail)')
            root=r._artifacts.root.path; files={p:p.read_bytes() for p in (root/'data').rglob('*') if p.is_file()}; db=r.path.read_bytes()
            with self.assertRaises(BoundaryError):r.cleanup()
            self.assertEqual(r.path.read_bytes(),db)
            self.assertTrue(files);self.assertEqual({p:p.read_bytes() for p in files},files)
    def test_L02_normal_incomplete_cleanup_does_not_freeze(self):
        with WorkflowRuntime.create() as r:
            start(r)
            with self.assertRaises(BoundaryError):r.cleanup()
            finish(r);path=r.path;r.cleanup();self.assertFalse(path.exists())
    def test_L03_late_response_with_unresolved_command(self):
        with WorkflowRuntime.create() as r:
            start(r);a=r.reserve_attempt(E,'REQ_READ','TRY_ONE')['attempt_code']
            # Simulate lost execution after dispatch reservation, before mutation.
            with patch.object(WorkflowStore,'_command',side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):r.execute('pause','CMD_INTERRUPTED',E,'EVIDENCE_PAUSE')
            self.assertEqual(raw(r,a)['sha256'],hashlib.sha256(BODY).hexdigest())
            self.assertEqual(rows(r,'SELECT state FROM request_attempts'),[('STORED',)])
            with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_DISPATCH'):r.reserve_attempt(E,'REQ_NEXT','TRY_ONE')
            self.assertFalse(r.execute('finish_query','CMD_NEXT',E,'EVIDENCE_COMPLETE',0).ok)
    def test_L04_failed_restart_save_immutable_and_resume(self):
        with WorkflowRuntime.create() as r:
            start(r);a=r.reserve_attempt(E,'REQ_READ','TRY_ONE')['attempt_code'];self.assertTrue(r.execute('pause','CMD_FAIL',E,'EVIDENCE_FAILED',failed=True).ok);receipt=r.receipt
        with WorkflowRuntime.open(receipt) as r:
            v=raw(r,a); self.assertEqual(raw(r,a),v)
            with self.assertRaises(BoundaryError):raw(r,a,BODY+b' ')
            self.assertEqual((r._artifacts.root.path/v['ref']).read_bytes(),BODY)
            self.assertTrue(r.execute('resume','CMD_RESUME',W).ok);finish(r,W+'-E02');r.cleanup()
    def test_L05_new_request_log_requires_exact_attempt(self):
        with WorkflowRuntime.create() as r:
            start(r);a=r.reserve_attempt(E,'REQ_READ','TRY_ONE')['attempt_code'];v=raw(r,a)
            for req,num in [(E+'-REQ002',1),(E+'-REQ001',2)]:
                with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):r.log(E,'EVT_WRONG','api',req,num,Operation.QUERY,Outcome.FAILED)
            self.assertEqual(rows(r,'SELECT count(*) FROM log_event_refs'),[(0,)])
            v1=r.log(E,'EVT_RIGHT','api',E+'-REQ001',1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=v['ref'])
            self.assertEqual(v1,r.recover_log(E,'EVT_RIGHT'));finish(r);r.cleanup()
    def test_L06_existing_log_missing_reservation_not_recoverable(self):
        with WorkflowRuntime.create() as r:
            start(r);r.reserve_attempt(E,'REQ_READ','TRY_ONE');r.log(E,'EVT_ONE','api',E+'-REQ001',1,Operation.QUERY,Outcome.FAILED)
            change(r,'DELETE FROM request_attempts')
            with self.assertRaisesRegex(BoundaryError,'LOG_REQUEST_NOT_RESERVED'):r.recover_log(E,'EVT_ONE')
            self.assertEqual(rows(r,'SELECT count(*) FROM log_event_refs'),[(1,)])
    def test_L07_known_corruption_must_block_new_request_intent(self):
        with WorkflowRuntime.create() as r:
            start(r);change(r,'DELETE FROM audit_trail')
            observed=r.history('CMD_BEGIN');self.assertEqual(observed.error,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            # New request intent is distinct from preserving already received evidence.
            try:r.reserve_attempt(E,'REQ_NEW','TRY_ONE')
            except BoundaryError:pass
            self.assertEqual(rows(r,'SELECT count(*) FROM request_attempts'),[(0,)],'new request intent written after known ledger mismatch')
    def test_L08_missing_response_not_inferred_nonapplication(self):
        with WorkflowRuntime.create() as r:
            start(r);r.reserve_attempt(E,'REQ_READ','TRY_ONE');r.log(E,'EVT_FAIL','api',E+'-REQ001',1,Operation.QUERY,Outcome.FAILED)
            self.assertTrue(r.execute('pause','CMD_FAIL',E,'EVIDENCE_FAILED',failed=True).ok)
            self.assertEqual(rows(r,'SELECT state FROM request_attempts'),[('RESERVED',)])
            self.assertEqual(r.execute('resume','CMD_RESUME',W).error,'UNRESOLVED_RAW_REFERENCE')
if __name__=='__main__':unittest.main(verbosity=2)
