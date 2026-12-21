"""CORE-06B2B: real disposable SQLite, bounded cycle and JSONL diagnostics."""
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from logistics_core import database as dbm, operation_store as osm
from logistics_core._db_boundary import BoundaryError
from logistics_core.operation_store import OperationStore, OperationStatus, SyntheticPlan
from logistics_core.event_log import EventLog, LogError, work_view
from logistics_core.paths import PathLayout, PathMode

WORK = 'NV01-20261130-Q01'


def plan(value=42):
    return SyntheticPlan(WORK,'STEP_A','ITEM_A',0,value)


def busy_error():
    e = sqlite3.OperationalError('synthetic lock')
    e.sqlite_errorcode = sqlite3.SQLITE_BUSY
    return e


class DbCycleTests(unittest.TestCase):
    def setUp(self):
        self.store = OperationStore()
        self.assertTrue(self.store.initialize().ok)
        self.addCleanup(self.finish)

    def finish(self):
        if self.store._db._removed:
            return
        if self.store.cleanup_blocked:
            with self.assertRaises(BoundaryError):
                self.store.cleanup()
            self.assertTrue(self.store.path.exists())
            # Only test teardown after all real injected handles are closed.
            self.store._db._root.cleanup()
            self.store._db._removed = True
        else:
            self.store.cleanup()
        self.assertFalse(self.store.path.parent.exists())

    def query(self, statement):
        conn = dbm._connect(self.store.path,True)
        try:
            cur = conn.cursor()
            try:
                cur.execute(statement)
                return cur.fetchall()
            finally:
                cur.close()
        finally:
            conn.close()

    def snapshot(self):
        return (self.query('SELECT value,version FROM synthetic_item'),
                self.query('SELECT operation_id,state FROM operation_registry'),
                self.query('SELECT COUNT(*) FROM audit_trail'))

    def assert_applied_once(self, result):
        self.assertTrue(result.result.ok)
        self.assertEqual(self.snapshot(), ([(42,1)],[(WORK+'-D001','APPLIED')],[(1,)]))

    def log(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        layout = PathLayout(Path(t.name),PathMode.TEST)
        layout.logs_dir.mkdir(parents=True)
        return EventLog(layout,'naver',WORK+'-E01')

    def fault(self, statement_match, errors, *, after=False):
        original = dbm._Sql.execute
        errors = iter(errors)
        def execute(sql,statement,parameters=(),**kwargs):
            if statement_match(statement):
                exc = next(errors,None)
                if exc is not None:
                    if after:
                        original(sql,statement,parameters)
                    raise exc
            return original(sql,statement,parameters,**kwargs)
        return patch.object(dbm._Sql,'execute',execute)

    def test_success_duplicate_no_extra_io(self):
        r = self.store.submit_with_retry(plan())
        self.assert_applied_once(r)
        self.assertEqual([(a.phase,a.number) for a in r.attempts],[('REGISTER',1),('APPLY',1)])
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            self.assertIs(self.store.submit_with_retry(plan()),r)
            self.assertIs(self.store.submit_with_retry(plan(7)).result.status,OperationStatus.CONFLICT)
            connect.assert_not_called()

    def test_actual_second_connection_lock_then_release(self):
        conn = dbm._connect(self.store.path,False)
        cur = conn.cursor()
        try:
            cur.execute('BEGIN IMMEDIATE')
            with patch.object(osm.time,'sleep',side_effect=lambda _:conn.rollback()) as wait:
                r = self.store.submit_with_retry(plan())
            wait.assert_called_once_with(1)
        finally:
            cur.close(); conn.close()
        self.assert_applied_once(r)
        self.assertEqual(r.attempts[0].result.sqlite_code,sqlite3.SQLITE_BUSY)
        self.assertTrue(r.attempts[0].result.nonapply_confirmed)

    def test_registration_retry_limit(self):
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]*3),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assertEqual(r.stop_reason,'MAX_ATTEMPTS')
        self.assertEqual(len(r.attempts),3)
        self.assertEqual([c.args for c in wait.call_args_list],[(1,),(2,)])
        self.assertEqual(self.snapshot(),([],[],[(0,)]))
        self.assertIs(self.store.submit_with_retry(plan()),r)

    def test_application_retries_after_rollback(self):
        with self.fault(lambda s:s.startswith('INSERT INTO audit_trail'),[busy_error(),busy_error()]),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assert_applied_once(r)
        self.assertEqual([a.number for a in r.attempts if a.phase=='APPLY'],[1,2,3])
        self.assertEqual([c.args for c in wait.call_args_list],[(1,),(2,)])
        self.assertTrue(all(a.result.nonapply_confirmed for a in r.attempts[1:3]))

    def test_application_limit_preserves_pending(self):
        with self.fault(lambda s:s.startswith('INSERT INTO audit_trail'),[busy_error()]*3),patch.object(osm.time,'sleep'):
            r = self.store.submit_with_retry(plan())
        self.assertEqual(r.stop_reason,'MAX_ATTEMPTS')
        self.assertEqual(self.snapshot(),([],[(WORK+'-D001','REGISTERED')],[(0,)]))
        self.assertTrue(self.store.cleanup_blocked)

    def test_no_retry_on_exception_text_only(self):
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[sqlite3.OperationalError('database is locked')]),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assertEqual(len(r.attempts),1)
        wait.assert_not_called()

    def test_register_commit_ack_lost_then_first_apply(self):
        with self.fault(lambda s:s=='COMMIT',[sqlite3.OperationalError('lost')],after=True),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assert_applied_once(r)
        self.assertTrue(r.result.reconciled)
        self.assertEqual([a.phase for a in r.attempts],['REGISTER','OBSERVE','APPLY'])
        wait.assert_not_called()

    def test_apply_commit_ack_lost_no_replay(self):
        # skip registration commit, fault application commit
        original=dbm._Sql.execute; commits=0
        def fault(sql,statement,parameters=(),**kwargs):
            nonlocal commits
            if statement=='COMMIT':
                commits+=1
                if commits==2:
                    original(sql,statement,parameters)
                    raise sqlite3.OperationalError('lost')
            return original(sql,statement,parameters,**kwargs)
        with patch.object(dbm._Sql,'execute',fault),patch.object(osm.time,'sleep') as wait:
            r=self.store.submit_with_retry(plan())
        self.assert_applied_once(r)
        self.assertTrue(r.result.reconciled and r.result.existing)
        self.assertEqual([a.phase for a in r.attempts],['REGISTER','APPLY','OBSERVE'])
        wait.assert_not_called()

    def test_commit_busy_rollback_observe_and_retry_with_same_id(self):
        original=dbm._Sql.execute; commits=0
        def fault(sql,statement,parameters=(),**kwargs):
            nonlocal commits
            if statement=='COMMIT':
                commits+=1
                if commits in (2,4): # application 1 and 2; observation commits interleave
                    raise busy_error()
            return original(sql,statement,parameters,**kwargs)
        with patch.object(dbm._Sql,'execute',fault),patch.object(osm.time,'sleep') as wait:
            r=self.store.submit_with_retry(plan())
        self.assert_applied_once(r)
        self.assertEqual([a.phase for a in r.attempts],['REGISTER','APPLY','OBSERVE','APPLY','OBSERVE','APPLY'])
        self.assertEqual([c.args for c in wait.call_args_list],[(1,),(2,)])
        self.assertEqual(self.store._cycles[(WORK,'STEP_A')].local_remaining,3)

    def test_third_commit_busy_no_fourth_attempt(self):
        original=dbm._Sql.execute; commits=0
        def fault(sql,statement,parameters=(),**kwargs):
            nonlocal commits
            if statement=='COMMIT':
                commits+=1
                if commits in (2,4,6):
                    raise busy_error()
            return original(sql,statement,parameters,**kwargs)
        with patch.object(dbm._Sql,'execute',fault),patch.object(osm.time,'sleep') as wait:
            r=self.store.submit_with_retry(plan())
        self.assertEqual(r.stop_reason,'MAX_ATTEMPTS')
        self.assertEqual(r.result.status,OperationStatus.NOT_APPLIED)
        self.assertEqual([a.number for a in r.attempts if a.phase=='APPLY'],[1,2,3])
        self.assertEqual([a.number for a in r.attempts if a.phase=='OBSERVE'],[1,2,3])
        self.assertEqual(wait.call_count,2)
        self.assertEqual(self.snapshot(),([],[(WORK+'-D001','REGISTERED')],[(0,)]))

    def test_registration_commit_rollback_absence_remains_unknown(self):
        with self.fault(lambda s:s=='COMMIT',[busy_error()]),patch.object(osm.time,'sleep') as wait:
            r=self.store.submit_with_retry(plan())
        self.assertEqual(r.result.status,OperationStatus.UNKNOWN)
        self.assertTrue(self.store.cleanup_blocked)
        self.assertEqual([a.phase for a in r.attempts],['REGISTER','OBSERVE'])
        wait.assert_not_called()

    def test_cancel_before_first_entry(self):
        event=threading.Event(); event.set()
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            r=self.store.submit_with_retry(plan(),cancel_event=event)
            connect.assert_not_called()
        self.assertEqual(r.stop_reason,'CANCELLED')
        self.assertEqual(r.attempts,())
        event.clear()
        self.assertIs(self.store.submit_with_retry(plan(),cancel_event=event),r)

    def test_deadline_before_wait(self):
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]),patch.object(osm.time,'monotonic',side_effect=[100,100,159.5]),patch.object(osm.time,'sleep') as wait:
            r=self.store.submit_with_retry(plan())
        self.assertEqual(r.stop_reason,'DEADLINE_BEFORE_WAIT')
        wait.assert_not_called()

    def test_log_summary_actual_jsonl(self):
        log=self.log()
        with self.fault(lambda s:s.startswith('INSERT INTO audit_trail'),[busy_error()]),patch.object(osm.time,'sleep'):
            r=self.store.submit_with_retry(plan(),event_log=log)
        self.assert_applied_once(r)
        self.assertTrue(r.ok)
        row=json.loads(log.path.read_text(encoding='utf-8'))
        self.assertEqual(row['first_error_code'],'DB_BUSY')
        self.assertEqual(row['attempt_count'],3)
        self.assertEqual(row['stop_reason'],'SUCCESS')
        self.assertFalse(row['durable_audit'])
        self.assertIn('완료',work_view(row)['message'])
        self.assertIs(self.store.submit_with_retry(plan(),event_log=log),r)
        self.assertEqual(len(log.path.read_text(encoding='utf-8').splitlines()),1)

    def test_log_failure_does_not_repeat_successful_db(self):
        log=self.log()
        with patch.object(log,'_write_once',side_effect=LogError('LOG_OPEN_TRANSIENT')) as write:
            r=self.store.submit_with_retry(plan(),event_log=log)
        self.assert_applied_once(r)
        self.assertFalse(r.ok)
        self.assertEqual(r.log_error,'LOG_OPEN_TRANSIENT')
        write.assert_called_once()
        self.assertIs(self.store.submit_with_retry(plan(),event_log=log),r)
        self.assertEqual(log.path.read_bytes(),b'')

    def test_failure_view_keeps_cause_and_stop(self):
        log=self.log()
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]*3),patch.object(osm.time,'sleep'):
            r=self.store.submit_with_retry(plan(),event_log=log)
        row=json.loads(log.path.read_text(encoding='utf-8'))
        self.assertEqual(row['last_error_code'],'DB_BUSY')
        self.assertEqual(row['stop_reason'],'MAX_ATTEMPTS')
        view=work_view(row)
        self.assertIn('DB 잠금',view['cause']); self.assertIn('최대 시도',view['cause'])

    def test_legacy_failed_cycle_cannot_get_new_budget(self):
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]):
            self.store.submit(plan())
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            r=self.store.submit_with_retry(plan())
        self.assertEqual(r.stop_reason,'PREVIOUS_CYCLE_NOT_REPLAYED')
        connect.assert_not_called()

    def test_legacy_api_cannot_replay_managed_failure(self):
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]*3),patch.object(osm.time,'sleep'):
            r=self.store.submit_with_retry(plan())
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            self.assertEqual(self.store.submit(plan()),r.result)
        connect.assert_not_called()

    def test_cancel_during_wait(self):
        event = threading.Event()
        def stop(_):
            event.set()
            return True
        with self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]),patch.object(event,'wait',side_effect=stop):
            r = self.store.submit_with_retry(plan(),cancel_event=event)
        self.assertEqual(r.stop_reason,'CANCELLED_DURING_WAIT')
        self.assertEqual(len(r.attempts),1)

    def test_shared_budget_not_refilled_after_reconciliation(self):
        from logistics_core.retry import Budget
        # Registration commits then loses ACK; apply commits then loses ACK.
        # The first observation must not be reused when the second has no budget.
        original = dbm._Sql.execute
        commits = 0
        def fault(sql,statement,parameters=(),**kwargs):
            nonlocal commits
            if statement=='COMMIT':
                commits += 1
                if commits in (1,3):
                    original(sql,statement,parameters)
                    raise sqlite3.OperationalError('lost')
            return original(sql,statement,parameters,**kwargs)
        with patch.object(osm,'Budget',side_effect=lambda deadline,net,local:Budget(deadline,net,3)),patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit_with_retry(plan())
        self.assertEqual(r.result.status,OperationStatus.UNKNOWN)
        self.assertEqual(r.stop_reason,'ATTEMPT_BUDGET')
        self.assertEqual([a.phase for a in r.attempts],['REGISTER','OBSERVE','APPLY'])
        self.assertEqual(self.store._cycles[(WORK,'STEP_A')].local_remaining,0)
        self.assertTrue(self.store.cleanup_blocked)
        self.assertIs(self.store.submit_with_retry(plan()),r)

    def test_cleanup_failure_no_replay_even_if_busy(self):
        original = dbm._connect
        class Proxy:
            def __init__(self,conn): self.conn=conn
            def __getattr__(self,key): return getattr(self.conn,key)
            def close(self):
                self.conn.close()  # fault reports failure after actual close
                raise sqlite3.OperationalError('synthetic close response lost')
        with patch.object(dbm,'_connect',side_effect=lambda *a:Proxy(original(*a))),self.fault(lambda s:s=='BEGIN IMMEDIATE',[busy_error()]),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assertEqual(len(r.attempts),1)
        self.assertTrue(r.attempts[0].result.cleanup_errors)
        self.assertFalse(r.attempts[0].result.nonapply_confirmed)
        self.assertTrue(self.store.cleanup_blocked)
        wait.assert_not_called()

    def test_rollback_failure_no_retry_even_if_busy(self):
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kwargs):
            if statement.startswith('INSERT INTO audit_trail'):
                raise busy_error()
            if statement=='ROLLBACK':
                original(sql,statement,parameters)
                raise sqlite3.OperationalError('synthetic rollback response lost')
            return original(sql,statement,parameters,**kwargs)
        with patch.object(dbm._Sql,'execute',fault),patch.object(osm.time,'sleep') as wait:
            r = self.store.submit_with_retry(plan())
        self.assertIs(r.result.status,OperationStatus.UNKNOWN)
        self.assertTrue(r.result.application.rollback_error)
        self.assertTrue(self.store.cleanup_blocked)
        wait.assert_not_called()

    def test_log_interrupt_preserves_result_without_replay(self):
        log=self.log()
        with patch.object(log,'_write_once',side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.store.submit_with_retry(plan(),event_log=log)
        r=self.store.submit_with_retry(plan(),event_log=log)
        self.assert_applied_once(r)
        self.assertEqual(r.log_error,'DB_LOG_FAILED')

    def test_reentry_after_cleanup_rejected(self):
        self.assert_applied_once(self.store.submit_with_retry(plan()))
        self.store.cleanup()
        with self.assertRaises(BoundaryError):
            self.store.submit_with_retry(plan())


if __name__=='__main__': unittest.main()
