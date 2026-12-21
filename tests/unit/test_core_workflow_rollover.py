"""Synthetic lifecycle integration: no external orders or operating paths."""
import sqlite3
import unittest
from datetime import date
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core.database import DbState
from logistics_core.identifiers import WorkKind
from logistics_core.workflow_store import WorkflowStore
from logistics_core.backup import create_workflow_backup
from logistics_core._db_boundary import BoundaryError

DAY=date(2026,11,30)
NEXT=date(2026,12,1)


class RolloverTests(unittest.TestCase):
    def setUp(self):
        self.s=WorkflowStore()
        self.ok(self.s.initialize())
        self.n=0

    def tearDown(self):
        if not self.s.cleanup_blocked:
            self.s.cleanup()

    def ok(self,r):
        self.assertTrue(r.ok,r)
        return r.value

    def run_cmd(self,f,*args,**kwargs):
        self.n+=1
        return self.ok(f('CMD_'+str(self.n),*args,**kwargs))

    def query(self,account='NV01'):
        w=self.run_cmd(self.s.begin,account,DAY,WorkKind.Q)['work']
        self.run_cmd(self.s.finish_query,w+'-E01','EVIDENCE_Q',0)
        return w

    def prior_run(self):
        self.query()
        w=self.run_cmd(self.s.begin,'NV01',DAY,WorkKind.P)['work']
        e=w+'-E01'
        self.run_cmd(self.s.freeze,e,['TARGET_A','TARGET_B'],'EVIDENCE_FREEZE')
        self.run_cmd(self.s.revise,e,1,{'TARGET_A':'ELIGIBLE','TARGET_B':'HELD'},'EVIDENCE_HOLD')
        self.run_cmd(self.s.pause,e,'EVIDENCE_PAUSE')
        return w

    def start_next(self):
        w=self.run_cmd(self.s.begin_rollover,'NV01',NEXT)['work']
        return w+'-E01'

    def view(self):
        return self.ok(self.s.rollover_view('NV01'))

    def resolutions(self,w):
        return {w:{'evidence':'EVIDENCE_CONFIRMED','targets':{'TARGET_A':'CARRIED_FORWARD','TARGET_B':'EXCLUDED'}}}

    def finish(self,e,resolutions=None,key='CMD_ROLLOVER',digest=None):
        return self.s.finish_rollover(key,e,digest or self.view()['digest'],'EVIDENCE_PRIOR','EVIDENCE_TODAY',0,resolutions or {})

    def state(self):
        return self.ok(self.s.state())

    def test_rollover_prior_scope_and_atomic_next_session(self):
        old=self.prior_run(); self.query('CP01'); e=self.start_next()
        digest=self.view()['digest'];body=self.ok(self.finish(e,self.resolutions(old),digest=digest))
        self.assertEqual(body['before']['previous']['session'][0][3],'OPEN')
        self.assertEqual(body['after']['previous']['session'][0][3],'CLOSED')
        st=self.state();self.assertEqual([(r[0],r[3]) for r in st['work_sessions']], [('CP01-20261130','OPEN'),('NV01-20261130','CLOSED'),('NV01-20261201','OPEN')])
        self.assertEqual(st['close_runs'][0][3],'ROLLED_OVER')
        self.assertEqual(len(st['run_scope_revisions']),2)
        self.assertEqual(next(r[6] for r in st['work_executions'] if r[0]==old),'ROLLED_OVER')
        self.assertEqual(next(r[3] for r in st['execution_attempts'] if r[1]==old),'PARTIAL')
        self.assertEqual(self.ok(self.s.history('CMD_ROLLOVER')),body)
        self.assertEqual(self.ok(self.finish(e,self.resolutions(old),digest=digest)),body)
        self.assertEqual(self.state(),st)
        w=self.run_cmd(self.s.begin,'NV01',NEXT,WorkKind.F)['work']
        self.run_cmd(self.s.finish_close,w+'-E01','EVIDENCE_FINISH',empty=True)

    def test_rollover_initial_failure_keeps_prior_open_and_same_q01(self):
        self.query();e=self.start_next()
        self.run_cmd(self.s.pause,e,'EVIDENCE_FAILED',failed=True)
        self.assertEqual([(r[0],r[3]) for r in self.state()['work_sessions']],[('NV01-20261130','OPEN')])
        resumed=self.run_cmd(self.s.resume,e[:-4])['after']['attempts'][-1][0]
        self.assertEqual(resumed,'NV01-20261201-Q01-E02')
        self.ok(self.finish(resumed))

    def test_rollover_rejects_missing_target_and_missing_work(self):
        old=self.prior_run();e=self.start_next();before=self.state()
        self.assertEqual(self.finish(e).error,'UNRESOLVED_PREVIOUS_WORK')
        self.assertEqual(self.finish(e,{old:{'evidence':'EVIDENCE_OK','targets':{'TARGET_A':'CARRIED_FORWARD'}}}).error,'UNRESOLVED_PREVIOUS_SCOPE')
        self.assertEqual(self.state(),before)
        self.ok(self.finish(e,self.resolutions(old)))

    def test_rollover_rejects_stale_scope_digest(self):
        self.query();e=self.start_next();before=self.state()
        self.assertEqual(self.finish(e,digest='0'*64).error,'PREVIOUS_SCOPE_CHANGED')
        self.assertEqual(self.state(),before)
        self.ok(self.finish(e))

    def test_rollover_audit_failure_rolls_back_both_days(self):
        old=self.prior_run();e=self.start_next();before=self.state()
        self.ok(self.s._db._run(lambda sql:sql.execute("CREATE TRIGGER fail_rollover BEFORE INSERT ON audit_trail BEGIN SELECT RAISE(ABORT,'injected'); END")))
        result=self.finish(e,self.resolutions(old))
        self.assertEqual(result.state,DbState.NOT_APPLIED);self.assertTrue(result.nonapply_confirmed)
        self.assertEqual(self.state(),before)
        self.ok(self.s._db._run(lambda sql:sql.execute('DROP TRIGGER fail_rollover')))
        self.ok(self.finish(e,self.resolutions(old)))

    def test_regular_finish_cannot_bypass_rollover(self):
        self.query();e=self.start_next()
        self.assertEqual(self.s.finish_query('CMD_BYPASS',e,'EVIDENCE_Q',0).error,'PREVIOUS_SESSION_RECONCILIATION_REQUIRED')
        self.ok(self.finish(e))
        self.assertEqual(self.s.begin('CMD_PAST','NV01',DAY,WorkKind.Q).error,'WORK_DATE_REGRESSION')

    def test_workflow_backup_and_restore_include_prior_scope(self):
        old=self.prior_run();e=self.start_next();self.ok(self.finish(e,self.resolutions(old)))
        b=create_workflow_backup(self.s)
        try:
            self.assertEqual(b.verify().counts,(0,8,8,2,1,2,3,3,1,2))
            r=b.restore()
            try:
                self.assertEqual(r.verify().counts,b.info.counts)
                self.assertEqual(r.info.content_sha256,b.info.content_sha256)
                self.assertNotEqual(r.info.identity,b.info.identity)
                self.assertEqual(r.info.generation,2)
            finally:r.cleanup()
        finally:b.cleanup()

    def test_workflow_backup_rejects_unresolved(self):
        self.query();self.start_next()
        with self.assertRaisesRegex(BoundaryError,'UNRESOLVED_WORKFLOW'):
            create_workflow_backup(self.s)
        self.assertTrue(self.s.cleanup_blocked)

    def test_workflow_backup_rejects_current_state_without_audit(self):
        self.query()
        self.ok(self.s._db._run(lambda sql:sql.execute("UPDATE work_sessions SET initial_evidence='EVIDENCE_FORGED'")))
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            create_workflow_backup(self.s)
        self.assertTrue(self.s.cleanup_blocked)

    def test_workflow_backup_rejects_missing_audit(self):
        self.query()
        self.ok(self.s._db._run(lambda sql:sql.execute('DELETE FROM audit_trail WHERE audit_id=1')))
        with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            create_workflow_backup(self.s)
        self.assertTrue(self.s.cleanup_blocked)

    def test_rollover_ack_loss_reconciles_without_replay(self):
        old=self.prior_run();e=self.start_next();digest=self.view()['digest']
        execute=dbm._Sql.execute
        def lost(sql,stmt,parameters=(),*,on_executed=None):
            if stmt=='COMMIT':
                execute(sql,stmt,parameters)
                raise sqlite3.OperationalError('synthetic lost ACK')
            return execute(sql,stmt,parameters,on_executed=on_executed)
        with patch.object(dbm._Sql,'execute',lost):
            result=self.finish(e,self.resolutions(old),digest=digest)
        self.assertEqual(result.state,DbState.UNKNOWN);self.assertTrue(self.s.cleanup_blocked)
        with self.assertRaisesRegex(BoundaryError,'WORKFLOW_RECONCILIATION_BLOCKED'):
            self.s.reconcile_command('CMD_WRONG')
        reconciled=self.s.reconcile_command('CMD_ROLLOVER')
        self.assertEqual(reconciled.state,DbState.APPLIED);self.assertEqual(reconciled.prior,result)
        self.assertFalse(self.s.cleanup_blocked)
        st=self.state();self.assertEqual(self.ok(self.finish(e,self.resolutions(old),digest=digest)),reconciled.value)
        self.assertEqual(self.state(),st)
        with self.assertRaises(BoundaryError):self.s.reconcile_command('CMD_ROLLOVER')

    def test_rollover_commit_rollback_positive_evidence(self):
        self.query();e=self.start_next();digest=self.view()['digest'];before=self.state()
        execute=dbm._Sql.execute
        def fail(sql,stmt,parameters=(),*,on_executed=None):
            if stmt=='COMMIT':raise sqlite3.OperationalError('synthetic before commit')
            return execute(sql,stmt,parameters,on_executed=on_executed)
        with patch.object(dbm._Sql,'execute',fail):result=self.finish(e,digest=digest)
        self.assertEqual(result.state,DbState.UNKNOWN)
        reconciled=self.s.reconcile_command('CMD_ROLLOVER')
        self.assertEqual(reconciled.state,DbState.NOT_APPLIED);self.assertEqual(self.state(),before)
        # Explicit caller choice, no automatic replay during observation.
        self.ok(self.finish(e,digest=digest))

    def test_workflow_backup_after_multiple_work_and_session_close(self):
        self.query();self.query('CP01')
        w=self.run_cmd(self.s.begin,'NV01',DAY,WorkKind.Q)['work']
        self.run_cmd(self.s.finish_query,w+'-E01','EVIDENCE_SECOND',3)
        w=self.run_cmd(self.s.begin,'NV01',DAY,WorkKind.P)['work']
        self.run_cmd(self.s.freeze,w+'-E01',['TARGET_A'],'EVIDENCE_FREEZE')
        self.run_cmd(self.s.finish_close,w+'-E01','EVIDENCE_CLOSE')
        w=self.run_cmd(self.s.begin,'NV01',DAY,WorkKind.F)['work']
        self.run_cmd(self.s.finish_close,w+'-E01','EVIDENCE_FINAL',empty=True)
        backup=create_workflow_backup(self.s)
        try:self.assertEqual(backup.verify().counts,(0,11,11,1,2,2,5,5,1,1))
        finally:backup.cleanup()

    def test_wrong_thread_does_not_consume_commit_observation(self):
        from threading import Thread
        self.query();e=self.start_next();digest=self.view()['digest']
        execute=dbm._Sql.execute
        def lost(sql,stmt,parameters=(),*,on_executed=None):
            if stmt=='COMMIT':
                execute(sql,stmt,parameters)
                raise sqlite3.OperationalError('synthetic lost ACK')
            return execute(sql,stmt,parameters,on_executed=on_executed)
        with patch.object(dbm._Sql,'execute',lost):result=self.finish(e,digest=digest)
        self.assertEqual(result.state,DbState.UNKNOWN)
        errors=[]
        def other():
            try:self.s.reconcile_command('CMD_ROLLOVER')
            except BoundaryError as exc:errors.append(str(exc))
        t=Thread(target=other);t.start();t.join()
        self.assertEqual(errors,['WORKFLOW_RECONCILIATION_BLOCKED'])
        self.assertEqual(self.s.reconcile_command('CMD_ROLLOVER').state,DbState.APPLIED)
