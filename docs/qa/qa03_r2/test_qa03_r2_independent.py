"""QA03-R2 independent acceptance checks; synthetic owned roots only.
Oracle: confirmed integrity mismatch blocks new writes; non-corruption does not
become an integrity hold; existing confirmed evidence is immutable. No live API.
"""
import sqlite3, unittest, hashlib
from contextlib import closing
from datetime import date, datetime, timezone
from unittest.mock import patch
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState, _Sql
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.event_log import Operation, Outcome
DAY=date(2026,11,15); E='NV01-20261115-Q01-E01'; C='CP01-20261115-Q01-E01'
BODY=b'{"independent":"R2","items":[]}'
def sql(r,q,write=False):
    with closing(sqlite3.connect(r.path if write else r.path.as_uri()+'?mode=ro',uri=not write)) as c:
        cur=c.execute(q); result=cur.fetchall()
        if write: c.commit()
        return result
def start(r,key='CMD_START',account='NV01'):
    v=r.execute('begin',key,account,DAY,WorkKind.Q); assert v.ok,v
    return v
def reserve(r,execution=E,key='REQ_ORIG'):
    return r.reserve_attempt(execution,key,'TRY_ORIG')['attempt_code']
def save(r,a):
    return r.save_raw(a,datetime.now(timezone.utc),BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
def finish(r,execution=E,key='CMD_FINISH'):
    v=r.execute('finish_query',key,execution,'EVIDENCE_ZERO',0);assert v.ok,v
    return v
class Independent(unittest.TestCase):
    def test_M01_cleanup_dispatch_loss_latches_other_account(self):
        with WorkflowRuntime.create() as r:
            start(r);start(r,'CMD_CP','CP01')
            sql(r,"DELETE FROM workflow_dispatches WHERE command_key='CMD_START'",True)
            before=r.path.read_bytes()
            with self.assertRaisesRegex(BoundaryError,'DISPATCH_EVIDENCE_MISSING'):r.cleanup()
            self.assertEqual(r.path.read_bytes(),before)
            with self.assertRaisesRegex(BoundaryError,'WORKFLOW_STORE_BLOCKED'):reserve(r,C)
            self.assertEqual(sql(r,'SELECT count(*) FROM request_attempts'),[(0,)])
    def test_M02_temporary_history_hold_after_actual_commit_ack_loss(self):
        with WorkflowRuntime.create() as r:
            start(r);finish(r)
            original=_Sql.execute; flag={'audit':False}
            def execute(s,statement,*args,**kwargs):
                if statement.startswith('INSERT INTO audit_trail'):flag['audit']=True
                if statement=='COMMIT' and flag['audit']:
                    original(s,statement);raise OSError('synthetic lost ACK')
                return original(s,statement,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):
                result=r.execute('begin','CMD_NEXT','NV01',DAY,WorkKind.Q)
            self.assertEqual(result.state,DbState.UNKNOWN)
            self.assertTrue(r._eligible_closed_commit())
            self.assertEqual(sql(r,"SELECT count(*) FROM operation_registry WHERE step_key='CMD_NEXT'"),[(1,)])
            sql(r,"DELETE FROM audit_trail WHERE evidence_ref='CMD_START'",True)
            observed=r.history('CMD_NEXT')
            self.assertEqual(observed.error,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            self.assertTrue(r._store._integrity_hold)
            self.assertFalse(r._eligible_closed_commit())
            before=sql(r,'SELECT count(*) FROM request_attempts')
            with self.assertRaises(BoundaryError):reserve(r,E)
            self.assertEqual(sql(r,'SELECT count(*) FROM request_attempts'),before)
            self.assertTrue(r.path.exists())
    def test_M03_conflicting_command_is_not_integrity_corruption(self):
        with WorkflowRuntime.create() as r:
            start(r)
            self.assertEqual(r.execute('begin','CMD_START','CP01',DAY,WorkKind.Q).error,'WORKFLOW_COMMAND_CONFLICT')
            a=reserve(r);v=save(r,a);self.assertEqual(v['sha256'],hashlib.sha256(BODY).hexdigest())
            finish(r);r.cleanup()
    def test_M04_known_corruption_blocks_new_evidence_preserves_existing(self):
        with WorkflowRuntime.create() as r:
            start(r);a=reserve(r);raw=save(r,a)
            log=r.log(E,'EVT_OK','api',E+'-REQ001',1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=raw['ref'])
            pending=reserve(r,key='REQ_NEXT')
            sql(r,"UPDATE audit_trail SET evidence_ref='CMD_ALTERED' WHERE evidence_ref='CMD_START'",True)
            self.assertEqual(r.history('CMD_START').error,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            before=sql(r,'SELECT * FROM request_attempts');data=r._artifacts.root.path/'data'
            files={p:p.read_bytes() for p in data.rglob('*') if p.is_file()}
            self.assertEqual(r.recover_raw(a),raw);self.assertEqual(r.recover_log(E,'EVT_OK'),log)
            with self.assertRaises(BoundaryError):save(r,pending)
            with self.assertRaises(BoundaryError):r.log(E,'EVT_NEW','api',E+'-REQ002',1,Operation.QUERY,Outcome.FAILED)
            self.assertEqual(sql(r,'SELECT * FROM request_attempts'),before)
            self.assertEqual({p:p.read_bytes() for p in data.rglob('*') if p.is_file()},files)
    def test_M05_normal_failed_late_response_then_resume(self):
        with WorkflowRuntime.create() as r:
            start(r);a=reserve(r)
            self.assertTrue(r.execute('pause','CMD_FAILED',E,'EVIDENCE_FAILURE',failed=True).ok)
            with self.assertRaises(BoundaryError):reserve(r,key='REQ_LATE_NEW')
            self.assertEqual(save(r,a)['sha256'],hashlib.sha256(BODY).hexdigest())
            self.assertTrue(r.execute('resume','CMD_RESUME',E.rsplit('-',1)[0]).ok)
            finish(r,E.rsplit('-',1)[0]+'-E02');r.cleanup()
    def test_M06_failed_read_not_positive_integrity_finding(self):
        with WorkflowRuntime.create() as r:
            start(r)
            with patch('logistics_core.workflow_recovery._snapshot',side_effect=sqlite3.OperationalError('synthetic read unavailable')):
                self.assertEqual(r.history('CMD_START').error,'OperationalError')
            self.assertTrue(r.history('CMD_START').ok)
            save(r,reserve(r));finish(r);r.cleanup()
if __name__=='__main__':unittest.main(verbosity=2)
