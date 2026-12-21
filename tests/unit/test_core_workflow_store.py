"""CORE-09 initial lifecycle tests, all fixtures are synthetic."""
import json
import unittest
from datetime import date
from logistics_core.workflow_store import WorkflowStore
from logistics_core.identifiers import WorkKind
from logistics_core.database import DbState
from logistics_core._db_boundary import BoundaryError
from logistics_core.backup import create_backup

DAY = date(2026,11,30)
NEXT = date(2026,12,1)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.s = WorkflowStore()
        self.assertTrue(self.s.initialize().ok)
        self.n = 0

    def tearDown(self):
        # Tests normally finish their synthetic work. Unknown/integrity failures
        # preserve the root and do not force cleanup.
        if not self.s.cleanup_blocked:
            self.s.cleanup()

    def key(self):
        self.n += 1
        return f'CMD_{self.n}'

    def ok(self, result):
        self.assertTrue(result.ok, result)
        return result.value

    def denied(self,result,code):
        self.assertEqual(result.state,DbState.NOT_APPLIED)
        self.assertEqual(result.error,code)
        self.assertTrue(result.nonapply_confirmed)

    def begin(self,kind=WorkKind.Q,account='NV01',day=DAY,key=None):
        body=self.ok(self.s.begin(key or self.key(),account,day,kind))
        return body['work'],body['after']['attempts'][-1][0]

    def query(self,account='NV01'):
        work,e=self.begin(account=account)
        self.ok(self.s.finish_query(self.key(),e,'EVIDENCE_QUERY',0))
        return work,e

    def close(self,kind=WorkKind.P,targets=()):
        work,e=self.begin(kind)
        if targets:
            self.ok(self.s.freeze(self.key(),e,targets,'EVIDENCE_FREEZE'))
        self.ok(self.s.finish_close(self.key(),e,'EVIDENCE_CLOSE',empty=not targets))
        return work

    def state(self):
        return self.ok(self.s.state())

    def test_initial_failure_resume_no_open_until_success(self):
        work,e=self.begin()
        self.assertEqual(self.state()['work_sessions'],[])
        self.ok(self.s.pause(self.key(),e,'EVIDENCE_FAIL',failed=True))
        self.denied(self.s.begin(self.key(),'NV01',DAY,WorkKind.Q),'EXISTING_WORK_REQUIRES_RESUME')
        new=self.ok(self.s.resume(self.key(),work))['after']['attempts'][-1][0]
        self.assertEqual(new,work+'-E02')
        self.ok(self.s.finish_query(self.key(),new,'EVIDENCE_QUERY',0))
        st=self.state(); self.assertEqual(st['work_sessions'][0][3],'OPEN')
        self.assertEqual([r[3] for r in st['execution_attempts']],['FAILED','SUCCEEDED'])

    def test_two_accounts_independent(self):
        _,e1=self.begin(); _,e2=self.begin(account='CP01')
        self.denied(self.s.begin(self.key(),'NV01',DAY,WorkKind.Q),'ACCOUNT_WORK_RUNNING')
        self.ok(self.s.finish_query(self.key(),e1,'EVIDENCE_NV',2))
        self.ok(self.s.finish_query(self.key(),e2,'EVIDENCE_CP',0))
        st=self.state(); self.assertEqual(len(st['work_sessions']),2); self.assertEqual(len(st['business_days']),1)

    def test_final_requires_initial_query(self):
        self.denied(self.s.begin(self.key(),'NV01',DAY,WorkKind.F),'INITIAL_QUERY_REQUIRED')
        self.assertEqual(self.state()['work_executions'],[])
        self.query(); self.close(WorkKind.F)
        self.assertEqual(self.state()['work_sessions'][0][3],'CLOSED')
        self.assertEqual(self.state()['close_runs'],[])

    def test_sequences_independent_and_empty_close(self):
        self.query(); self.assertTrue(self.query()[0].endswith('Q02'))
        self.assertTrue(self.close().endswith('P01')); self.assertEqual(self.state()['work_sessions'][0][3],'OPEN')
        self.assertTrue(self.close(targets=['TARGET_X']).endswith('P02'))
        self.assertTrue(self.close(WorkKind.F).endswith('F01'))
        st=self.state(); self.assertEqual(len(st['close_runs']),1); self.assertEqual(st['close_runs'][0][2],1)
        self.assertEqual(st['work_sessions'][0][3],'CLOSED')

    def test_same_command_idempotent_history_and_conflict(self):
        work,e=self.begin(key='CMD_START')
        first=self.ok(self.s.history('CMD_START'))
        self.ok(self.s.finish_query('CMD_SUCCESS',e,'EVIDENCE_Q',1))
        self.assertEqual(self.ok(self.s.begin('CMD_START','NV01',DAY,WorkKind.Q)),first)
        self.assertEqual(self.ok(self.s.history('CMD_START')),first)
        self.denied(self.s.begin('CMD_START','CP01',DAY,WorkKind.Q),'WORKFLOW_COMMAND_CONFLICT')
        self.assertEqual(len(self.state()['operation_registry']),2)
        self.assertEqual(len(self.state()['audit_trail']),2)
        self.assertEqual(first['operation_id'],work+'-D001')

    def test_resume_keeps_run_and_scope_revisions(self):
        self.query(); work,e=self.begin(WorkKind.P)
        self.ok(self.s.freeze(self.key(),e,['TARGET_A','TARGET_B','TARGET_C'],'EVIDENCE_FREEZE'))
        self.ok(self.s.pause(self.key(),e,'EVIDENCE_HOLD'))
        self.denied(self.s.begin(self.key(),'NV01',DAY,WorkKind.F),'EXISTING_WORK_REQUIRES_RESUME')
        e2=self.ok(self.s.resume(self.key(),work))['after']['attempts'][-1][0]
        self.denied(self.s.freeze(self.key(),e2,['TARGET_A'],'EVIDENCE_REPEAT'),'FREEZE_NOT_ALLOWED')
        revised={'TARGET_A':'ELIGIBLE','TARGET_B':'EXCLUDED','TARGET_C':'HELD'}
        self.ok(self.s.revise(self.key(),e2,1,revised,'EVIDENCE_NEW'))
        self.denied(self.s.finish_close(self.key(),e2,'EVIDENCE_DONE'),'UNRESOLVED_SCOPE')
        self.denied(self.s.revise(self.key(),e2,1,revised,'EVIDENCE_STALE'),'SCOPE_REVISION_CONFLICT')
        self.denied(self.s.revise(self.key(),e2,2,{'TARGET_X':'ELIGIBLE'},'EVIDENCE_WRONG'),'SCOPE_REVISION_CONFLICT')
        revised['TARGET_C']='ELIGIBLE'
        self.ok(self.s.revise(self.key(),e2,2,revised,'EVIDENCE_RELEASE'))
        self.ok(self.s.finish_close(self.key(),e2,'EVIDENCE_DONE'))
        st=self.state(); self.assertEqual(len(st['close_runs']),1)
        self.assertEqual(json.loads(st['run_scope_revisions'][0][2]),{k:'ELIGIBLE' for k in revised})
        self.assertEqual(len(st['run_scope_revisions']),3)
        self.assertEqual(st['work_sessions'][0][3],'OPEN')

    def test_all_excluded_keeps_nonempty_original_run(self):
        self.query(); work,e=self.begin(WorkKind.F)
        self.ok(self.s.freeze(self.key(),e,['TARGET_A'],'EVIDENCE_FREEZE'))
        self.ok(self.s.revise(self.key(),e,1,{'TARGET_A':'EXCLUDED'},'EVIDENCE_CANCEL'))
        self.denied(self.s.finish_close(self.key(),e,'EVIDENCE_DONE',empty=True),'EXISTING_RUN_CANNOT_BE_EMPTY')
        self.ok(self.s.finish_close(self.key(),e,'EVIDENCE_DONE'))
        st=self.state(); self.assertEqual(st['close_runs'][0][3],'COMPLETED'); self.assertEqual(st['work_sessions'][0][3],'CLOSED')
        self.assertEqual(len(st['run_scope_revisions']),2)

    def test_previous_open_and_closed_same_day_blocked(self):
        self.query()
        self.denied(self.s.begin(self.key(),'NV01',NEXT,WorkKind.Q),'PREVIOUS_SESSION_RECONCILIATION_REQUIRED')
        self.query('CP01')
        self.close(WorkKind.F)
        self.denied(self.s.begin(self.key(),'NV01',DAY,WorkKind.Q),'SESSION_CLOSED')
        _,e=self.begin(day=NEXT); self.ok(self.s.finish_query(self.key(),e,'EVIDENCE_NEXT',1))
        self.assertEqual(len(self.state()['work_sessions']),3)

    def test_audit_failure_rolls_back_numbers_and_work(self):
        self.ok(self.s._db._run(lambda sql:sql.execute("CREATE TRIGGER fail_audit BEFORE INSERT ON audit_trail BEGIN SELECT RAISE(ABORT,'injected'); END")))
        r=self.s.begin('CMD_FAIL','NV01',DAY,WorkKind.Q)
        self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed)
        st=self.state(); self.assertEqual(st['work_executions'],[]); self.assertEqual(st['operation_registry'],[]); self.assertEqual(st['seller_accounts'],[])
        self.ok(self.s._db._run(lambda sql:sql.execute('DROP TRIGGER fail_audit')))
        _,e=self.begin(key='CMD_FAIL'); self.assertTrue(e.endswith('Q01-E01'))
        self.ok(self.s.finish_query(self.key(),e,'EVIDENCE_Q',0))

    def test_registry_failure_rolls_back_session_open(self):
        _,e=self.begin()
        self.ok(self.s._db._run(lambda sql:sql.execute("CREATE TRIGGER fail_reg BEFORE INSERT ON operation_registry BEGIN SELECT RAISE(ABORT,'injected'); END")))
        r=self.s.finish_query('CMD_FIN',''+e,'EVIDENCE_Q',0)
        self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed)
        st=self.state(); self.assertEqual(st['work_sessions'],[]); self.assertEqual(st['execution_attempts'][0][3],'RUNNING')
        self.ok(self.s._db._run(lambda sql:sql.execute('DROP TRIGGER fail_reg')))
        self.ok(self.s.finish_query('CMD_FIN',e,'EVIDENCE_Q',0))

    def test_cleanup_blocks_unresolved_and_backup_not_exposed(self):
        _,e=self.begin()
        with self.assertRaisesRegex(BoundaryError,'WORKFLOW_CLEANUP_BLOCKED'): self.s.cleanup()
        with self.assertRaisesRegex(BoundaryError,'BACKUP_REQUIRES_OWNED_STORE'): create_backup(self.s)
        self.ok(self.s.finish_query(self.key(),e,'EVIDENCE_Q',0))

    def test_input_rejection_and_cross_work_attempt(self):
        with self.assertRaises(ValueError): self.s.begin(self.key(),'NV01-20261130',DAY,WorkKind.Q)
        _,e=self.begin()
        self.denied(self.s.finish_query(self.key(),'CP01-20261130-Q01-E01','EVIDENCE_Q',1),'EXECUTION_NOT_ACTIVE')
        self.ok(self.s.finish_query(self.key(),e,'EVIDENCE_Q',0))
        with self.assertRaises(ValueError): self.s.begin('arbitrary','NV01',DAY,WorkKind.Q)

    def test_independent_query_during_paused_run_keeps_frozen_scope(self):
        self.query(); work,e=self.begin(WorkKind.P)
        self.ok(self.s.freeze(self.key(),e,['TARGET_A'],'EVIDENCE_FREEZE'))
        self.ok(self.s.pause(self.key(),e,'EVIDENCE_HOLD'))
        before=self.state(); q,qe=self.begin(WorkKind.Q)
        self.assertTrue(q.endswith('Q02'))
        self.ok(self.s.pause(self.key(),qe,'EVIDENCE_QUERY_FAIL',failed=True))
        self.denied(self.s.resume(self.key(),work),'QUERY_REQUIRES_RESUME')
        qe2=self.ok(self.s.resume(self.key(),q))['after']['attempts'][-1][0]
        self.ok(self.s.finish_query(self.key(),qe2,'EVIDENCE_QUERY',1))
        after=self.state()
        self.assertEqual(before['close_runs'],after['close_runs'])
        self.assertEqual(before['run_scope_revisions'],after['run_scope_revisions'])
        e2=self.ok(self.s.resume(self.key(),work))['after']['attempts'][-1][0]
        self.ok(self.s.finish_close(self.key(),e2,'EVIDENCE_CLOSE'))

    def test_sql_rejects_cross_account_session_binding(self):
        self.query(); work,_=self.query('CP01')
        result=self.s._db._run(lambda sql:sql.execute('UPDATE work_executions SET session=? WHERE work=?',('NV01-20261130',work)))
        self.assertEqual(result.state,DbState.NOT_APPLIED)
        self.assertTrue(result.nonapply_confirmed)
        self.assertEqual([r[5] for r in self.state()['work_executions']],['CP01-20261130','NV01-20261130'])

    def test_commit_ack_lost_preserves_root_and_blocks_automatic_write(self):
        from unittest.mock import patch
        import sqlite3
        from logistics_core import database as dbm
        original=dbm._Sql.execute
        def lose_ack(sql,stmt,parameters=(),*,on_executed=None):
            if stmt=='COMMIT':
                original(sql,stmt,parameters)  # commit actually succeeded; callback not invoked
                raise sqlite3.OperationalError('synthetic ACK lost')
            return original(sql,stmt,parameters,on_executed=on_executed)
        with patch.object(dbm._Sql,'execute',lose_ack):
            result=self.s.begin('CMD_UNKNOWN','NV01',DAY,WorkKind.Q)
        self.assertEqual(result.state,DbState.UNKNOWN)
        self.assertTrue(self.s.cleanup_blocked)
        with self.assertRaises(BoundaryError): self.s.begin('CMD_UNKNOWN','NV01',DAY,WorkKind.Q)
        with self.assertRaises(BoundaryError): self.s.cleanup()
        self.assertTrue(self.s.path.exists())
        # Separate test-only read verifies what actually happened. No product
        # reattachment or block clearing. Dispose only this known fixture.
        self.s._db._root.validate()
        conn=dbm._connect(self.s.path,True)
        try:
            cursor=conn.cursor()
            try:
                cursor.execute('SELECT work,state FROM work_executions')
                self.assertEqual(cursor.fetchall(),[('NV01-20261130-Q01','RUNNING')])
                cursor.execute('SELECT operation_id FROM audit_trail')
                self.assertEqual(cursor.fetchall(),[('NV01-20261130-Q01-D001',)])
            finally: cursor.close()
        finally: conn.close()
        self.s._db._root.cleanup()
        self.s._db._removed=True
