"""CORE-06B2A: real SQLite COMMIT ambiguity, bounded read-only observation.

Fault injection is at the SQL response boundary. No production paths.
"""
import sqlite3
import threading
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core import operation_store as osm
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState
from logistics_core.operation_store import OperationStore, OperationStatus, SyntheticPlan

WORK = 'NV01-20261130-Q01'


def plan(step='STEP_A', value=42, version=0):
    return SyntheticPlan(WORK,step,'ITEM_A',version,value)


class CommitReconcileTests(unittest.TestCase):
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
            # Test-only teardown after all real connections have closed; this
            # does not represent a product recovery/cleanup path.
            self.store._db._root.cleanup()
            self.store._db._removed = True
        else:
            self.store.cleanup()
        self.assertFalse(self.store.path.parent.exists())

    def query(self, statement, write=False):
        self.store._db._root.validate()
        conn = dbm._connect(self.store.path,not write)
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
                self.query('SELECT operation_id,state FROM operation_registry ORDER BY operation_id'),
                self.query('SELECT COUNT(*) FROM audit_trail'))

    def uncertain(self, phase=2, after=True, p=None, cleanup=False):
        original = dbm._Sql.execute
        count = 0
        def fault(sql,statement,parameters=(),**kw):
            nonlocal count
            if statement == 'COMMIT':
                count += 1
                if count == phase:
                    if after:
                        original(sql,statement,parameters) # actual commit; discard ack
                    if cleanup:
                        sql._cleanup_errors.append('CURSOR_CLOSE:OperationalError')
                    raise sqlite3.OperationalError('synthetic commit response failure')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            result = self.store.submit(p or plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertTrue(self.store.cleanup_blocked)
        return result

    def test_apply_response_loss_recovers_existing_evidence_no_write(self):
        prior = self.uncertain()
        self.assertEqual(self.snapshot(), ([(42,1)],[(WORK+'-D001','APPLIED')],[(1,)]))
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            result = self.store.reconcile(plan())
        self.assertTrue(result.ok and result.reconciled and result.existing)
        self.assertEqual(connect.call_count,1)
        self.assertIs(result.application,prior.application)
        self.assertIs(result.application.state,DbState.UNKNOWN)
        self.assertEqual(result.evidence.after_value,42)
        self.assertEqual(self.snapshot(), ([(42,1)],[(WORK+'-D001','APPLIED')],[(1,)]))
        self.assertEqual(self.store.submit(plan()).evidence,result.evidence)
        self.assertFalse(self.store.cleanup_blocked)
        self.store.cleanup()

    def test_registration_response_loss_recovers_id_without_apply(self):
        prior = self.uncertain(phase=1)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.HELD)
        self.assertTrue(result.reconciled)
        self.assertEqual(result.operation_id,WORK+'-D001')
        self.assertIs(result.registration,prior.registration)
        self.assertEqual(self.snapshot(), ([],[(WORK+'-D001','REGISTERED')],[(0,)]))
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            self.assertEqual(self.store.submit(plan()),result)
            connect.assert_not_called()
        self.assertTrue(self.store.cleanup_blocked)

    def test_application_commit_before_failure_rollback_positive(self):
        self.uncertain(after=False)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.NOT_APPLIED)
        self.assertTrue(result.reconciled)
        self.assertEqual(self.snapshot(), ([],[(WORK+'-D001','REGISTERED')],[(0,)]))
        self.assertTrue(self.store.cleanup_blocked)
        self.assertEqual(self.store.submit(plan()),result)

    def test_registration_missing_stays_unknown_even_after_rollback(self):
        self.uncertain(phase=1,after=False)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertEqual(result.reason,'RECONCILIATION_EVIDENCE_UNCONFIRMED')
        self.assertEqual(self.snapshot(),([],[],[(0,)]))

    def test_noop_response_lost_no_duplicate_audit(self):
        self.assertTrue(self.store.submit(plan()).ok)
        p = plan('STEP_B',version=1)
        self.uncertain(p=p)
        r = self.store.reconcile(p)
        self.assertTrue(r.ok)
        self.assertFalse(r.evidence.changed)
        self.assertEqual(self.snapshot(), ([(42,1)],[(WORK+'-D001','APPLIED'),(WORK+'-D002','APPLIED')],[(1,)]))

    def test_missing_audit_remains_unknown(self):
        self.uncertain()
        self.query('DELETE FROM audit_trail',write=True)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertEqual(result.reason,'APPLIED_EVIDENCE_MISMATCH')
        self.assertTrue(self.store.cleanup_blocked)

    def test_identity_mismatch_remains_unknown(self):
        self.uncertain()
        self.query("UPDATE db_identity SET identity='other'",write=True)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertEqual(result.reason,'DB_IDENTITY_MISMATCH')

    def test_registration_missing_after_application_remains_unknown(self):
        self.uncertain()
        self.query('DELETE FROM audit_trail',write=True)
        self.query('DELETE FROM operation_registry',write=True)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)

    def test_downgraded_registry_without_positive_rollback_remains_unknown(self):
        self.uncertain()
        self.query('DELETE FROM audit_trail',write=True)
        self.query("UPDATE operation_registry SET state='REGISTERED',applied_at=NULL,result_json=NULL,result_sha256=NULL",write=True)
        result = self.store.reconcile(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)

    def test_cleanup_error_not_eligible(self):
        self.uncertain(cleanup=True)
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            with self.assertRaises(BoundaryError):
                self.store.reconcile(plan())
            connect.assert_not_called()

    def test_unrelated_plan_cannot_consume_ticket(self):
        self.uncertain()
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            with self.assertRaises(BoundaryError):
                self.store.reconcile(plan(value=44))
            connect.assert_not_called()
        self.assertTrue(self.store.reconcile(plan()).ok)

    def test_only_one_observation_even_if_failed(self):
        self.uncertain()
        with patch.object(dbm,'_connect',side_effect=sqlite3.OperationalError('connect failed')) as connect:
            r = self.store.reconcile(plan())
            self.assertIs(r.status,OperationStatus.UNKNOWN)
            with self.assertRaises(BoundaryError):
                self.store.reconcile(plan())
            self.assertEqual(connect.call_count,1)

    def test_deadline_not_reset_by_reentry(self):
        with patch.object(osm.time,'monotonic',return_value=100):
            self.uncertain()
        with patch.object(osm.time,'monotonic',return_value=161),patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            r = self.store.reconcile(plan())
            self.assertEqual(r.reason,'DEADLINE')
            connect.assert_not_called()
        with self.assertRaises(BoundaryError):
            self.store.reconcile(plan())

    def test_shared_budget_consumption(self):
        self.uncertain()
        b = self.store._cycles[(WORK,'STEP_A')]
        self.assertEqual(b.local_remaining,1)
        self.assertTrue(self.store.reconcile(plan()).ok)
        self.assertEqual(b.local_remaining,0)
        with self.assertRaises(BoundaryError):
            self.store.reconcile(plan())

    def test_clock_error_preserves_unknown(self):
        prior = self.uncertain()
        with patch.object(osm.time,'monotonic',side_effect=RuntimeError),patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            r = self.store.reconcile(plan())
            self.assertEqual(r.reason,'CLOCK_DEPENDENCY_ERROR')
            self.assertIs(r.application,prior.application)
            connect.assert_not_called()

    def test_other_thread_cannot_reconcile(self):
        self.uncertain()
        errors = []
        def other():
            try:
                self.store.reconcile(plan())
            except BoundaryError as e:
                errors.append(str(e))
        t = threading.Thread(target=other); t.start(); t.join()
        self.assertEqual(errors,['DB_RECONCILIATION_BLOCKED'])
        self.assertTrue(self.store.reconcile(plan()).ok)

    def test_real_writer_lock_blocks_reconciliation(self):
        self.uncertain()
        conn = dbm._connect(self.store.path,False)
        try:
            cur = conn.cursor()
            try:
                cur.execute('BEGIN IMMEDIATE')
                r = self.store.reconcile(plan())
                self.assertIs(r.status,OperationStatus.UNKNOWN)
                self.assertEqual(r.observation.failure_stage,'BEGIN')
                cur.execute('ROLLBACK')
            finally:
                cur.close()
        finally:
            conn.close()
        with self.assertRaises(BoundaryError):
            self.store.reconcile(plan())

    def test_reconcile_without_unknown_never_opens(self):
        self.assertTrue(self.store.submit(plan()).ok)
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            with self.assertRaises(BoundaryError):
                self.store.reconcile(plan())
            connect.assert_not_called()

    def test_reconciliation_commit_response_failure_keeps_original_unknown(self):
        prior = self.uncertain()
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kw):
            if statement == 'COMMIT':
                original(sql,statement,parameters)
                raise sqlite3.OperationalError('lost observation ack')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.reconcile(plan())
        self.assertIs(r.status,OperationStatus.UNKNOWN)
        self.assertIs(r.application,prior.application)
        self.assertTrue(self.store.cleanup_blocked)
        with self.assertRaises(BoundaryError):
            self.store.reconcile(plan())

    def test_observation_enforces_sqlite_query_only(self):
        self.uncertain()
        original = dbm._Sql.execute
        guarded = []
        def verify_guard(sql,statement,parameters=(),**kw):
            if statement == 'PRAGMA quick_check':
                with self.assertRaises(sqlite3.OperationalError):
                    original(sql,'UPDATE synthetic_item SET value=99')
                guarded.append(True)
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',verify_guard):
            self.assertTrue(self.store.reconcile(plan()).ok)
        self.assertEqual(guarded,[True])
        self.assertEqual(self.snapshot(), ([(42,1)],[(WORK+'-D001','APPLIED')],[(1,)]))

    def test_post_state_mismatch_remains_unknown(self):
        self.uncertain()
        self.query('UPDATE synthetic_item SET value=99',write=True)
        r = self.store.reconcile(plan())
        self.assertIs(r.status,OperationStatus.UNKNOWN)
        self.assertEqual(r.reason,'RECONCILIATION_EVIDENCE_UNCONFIRMED')

    def test_observation_connection_close_failure_blocks_cleanup(self):
        from test_core_database_a import inject
        self.uncertain()
        connections = []
        try:
            with inject(connections,fail_close=True):
                r = self.store.reconcile(plan())
            self.assertIs(r.status,OperationStatus.UNKNOWN)
            self.assertTrue(r.observation.cleanup_errors)
            self.assertTrue(self.store.cleanup_blocked)
            with self.assertRaises(BoundaryError):
                self.store.cleanup()
        finally:
            for conn in connections:
                conn.fail_close = False
                conn.close()
                with self.assertRaises(sqlite3.ProgrammingError):
                    conn.cursor()

    def test_original_writer_close_failure_blocks_observation(self):
        from test_core_database_a import inject
        connections = []
        original = dbm._Sql.execute
        count = 0
        def fault(sql,statement,parameters=(),**kw):
            nonlocal count
            if statement == 'COMMIT':
                count += 1
                if count == 2:
                    original(sql,statement,parameters)
                    sql._conn.fail_close = True
                    raise sqlite3.OperationalError('lost writer ack')
            return original(sql,statement,parameters,**kw)
        try:
            with inject(connections),patch.object(dbm._Sql,'execute',fault):
                r = self.store.submit(plan())
            self.assertIs(r.status,OperationStatus.UNKNOWN)
            self.assertTrue(r.application.cleanup_errors)
            with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
                with self.assertRaises(BoundaryError):
                    self.store.reconcile(plan())
                connect.assert_not_called()
            with self.assertRaises(BoundaryError):
                self.store.cleanup()
        finally:
            for conn in connections:
                conn.fail_close = False
                conn.close()
                with self.assertRaises(sqlite3.ProgrammingError):
                    conn.cursor()

    def test_boundary_revalidation_failure_after_observation_blocks(self):
        self.uncertain()
        original = self.store._db._root.validate
        calls = 0
        def fail_second():
            nonlocal calls
            calls += 1
            if calls == 2:
                raise BoundaryError('ROOT_IDENTITY_CHANGED')
            return original()
        with patch.object(self.store._db._root,'validate',side_effect=fail_second):
            r = self.store.reconcile(plan())
        self.assertIs(r.status,OperationStatus.UNKNOWN)
        self.assertEqual(r.reason,'ROOT_IDENTITY_CHANGED')
        self.assertTrue(self.store.cleanup_blocked)

    def test_expired_budget_between_registration_and_application(self):
        with patch.object(osm.time,'monotonic',side_effect=[100,100,161]):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.HELD)
        self.assertEqual(r.reason,'DEADLINE')
        self.assertEqual(self.snapshot(),([],[(WORK+'-D001','REGISTERED')],[(0,)]))
        self.assertEqual(self.store.submit(plan()),r)


if __name__ == '__main__':
    unittest.main()
