"""CORE-06B1 tests: real disposable DB and explicit SQL fault injection."""
from dataclasses import FrozenInstanceError, replace
import hashlib
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState
from logistics_core.operation_store import OperationStore, OperationStatus, SyntheticPlan

WORK = 'NV01-20261130-Q01'


def plan(step='STEP_A', target='ITEM_A', version=0, value=42, work=WORK):
    return SyntheticPlan(work,step,target,version,value)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = OperationStore()
        self.assertTrue(self.store.initialize().ok)
        self.addCleanup(self.finish)

    def finish(self):
        if self.store._db._removed:
            return
        self.store.cleanup()
        self.assertFalse(self.store.path.parent.exists())

    def query(self, sql):
        self.store._db._root.validate()
        conn = dbm._connect(self.store.path,True)
        try:
            cur = conn.cursor()
            try:
                cur.execute(sql)
                return cur.fetchall()
            finally:
                cur.close()
        finally:
            conn.close()

    def snapshot(self):
        return (self.query('SELECT target,value,version FROM synthetic_item ORDER BY target'),
                self.query('SELECT operation_id,state FROM operation_registry ORDER BY operation_id'),
                self.query('SELECT operation_id,event_no FROM audit_trail ORDER BY operation_id'))

    def assert_pending_and_dispose_fixture(self,expected):
        # Test-only explicit disposal after confirming intended preservation and
        # inspecting actual synthetic state. Never a product recovery mechanism.
        self.assertTrue(self.store.cleanup_blocked)
        with self.assertRaises(BoundaryError):
            self.store.cleanup()
        self.assertTrue(self.store.path.exists())
        self.assertEqual(self.snapshot(),expected)
        self.store._db._root.cleanup()
        self.store._db._removed = True

    def test_normal_atomic_create(self):
        r = self.store.submit(plan())
        self.assertTrue(r.ok)
        self.assertEqual(r.operation_id,WORK+'-D001')
        self.assertEqual(self.snapshot(),([('ITEM_A',42,1)],[(r.operation_id,'APPLIED')],[(r.operation_id,1)]))
        self.assertEqual(self.query('SELECT before_json,after_json,reason,evidence_ref FROM audit_trail'),[('{"value":null,"version":0}','{"value":42,"version":1}','SYNTHETIC_SET','EVIDENCE_TEST')])
        self.assertEqual(r.evidence.plan_sha256,hashlib.sha256(plan().canonical().encode()).hexdigest())

    def test_duplicate_existing_result_no_write(self):
        first = self.store.submit(plan())
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            second = self.store.submit(plan())
        self.assertTrue(second.ok and second.existing)
        self.assertEqual(first.evidence,second.evidence)
        self.assertEqual(connect.call_count,1)
        self.assertTrue(connect.call_args.args[1])
        self.assertEqual(self.query('SELECT COUNT(*) FROM audit_trail'),[(1,)])

    def test_same_key_different_plan_conflict(self):
        self.store.submit(plan())
        result = self.store.submit(plan(value=43))
        self.assertIs(result.status,OperationStatus.CONFLICT)
        self.assertEqual(self.query('SELECT value FROM synthetic_item'),[(42,)])

    def test_inspect_different_plan_conflict_from_db(self):
        self.store.submit(plan())
        result = self.store.inspect(plan(value=43))
        self.assertIs(result.status,OperationStatus.CONFLICT)
        self.assertEqual(result.reason,'PLAN_CONFLICT')

    def test_work_sequence_independent(self):
        one = self.store.submit(plan())
        two = self.store.submit(plan('STEP_B','ITEM_B'))
        three = self.store.submit(plan('STEP_A','ITEM_C',work='CP01-20261130-P01'))
        self.assertEqual([r.operation_id for r in (one,two,three)],[WORK+'-D001',WORK+'-D002','CP01-20261130-P01-D001'])
        self.assertTrue(all(r.ok for r in (one,two,three)))

    def test_update_before_after_and_prior_evidence(self):
        first = self.store.submit(plan())
        second = self.store.submit(plan('STEP_B',version=1,value=10))
        self.assertTrue(second.ok)
        self.assertEqual((second.evidence.before_value,second.evidence.after_value,second.evidence.after_version),(42,10,2))
        self.assertEqual(self.store.inspect(plan()).evidence,first.evidence)
        self.assertEqual(self.query('SELECT value,version FROM synthetic_item'),[(10,2)])

    def test_noop_no_false_audit(self):
        self.store.submit(plan())
        r = self.store.submit(plan('STEP_B',version=1))
        self.assertTrue(r.ok)
        self.assertFalse(r.evidence.changed)
        self.assertEqual(r.evidence.after_version,1)
        self.assertEqual(self.query('SELECT COUNT(*) FROM audit_trail'),[(1,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM operation_registry WHERE state='APPLIED'"),[(2,)])

    def test_stale_version_held_no_replay(self):
        self.store.submit(plan())
        p = plan('STEP_B',value=1)
        r = self.store.submit(p)
        self.assertIs(r.status,OperationStatus.NOT_APPLIED)
        self.assertEqual(r.reason,'STALE_VERSION')
        with patch.object(dbm,'_connect',wraps=dbm._connect) as connect:
            self.assertEqual(self.store.submit(p),r)
            connect.assert_not_called()
        self.assertEqual(self.store.inspect(p).reason,'REGISTERED_NOT_REPLAYED')
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[(WORK+'-D001','APPLIED'),(WORK+'-D002','REGISTERED')],[(WORK+'-D001',1)]))

    def test_stable_registered_lookup_from_database(self):
        p = plan()
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kw):
            if statement.startswith('INSERT INTO synthetic_item'):
                raise sqlite3.IntegrityError('synthetic failure')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            first = self.store.submit(p)
        self.assertEqual(first.operation_id,WORK+'-D001')
        # Emulate loss of in-memory knowledge within this owned fixture; existing
        # durable REGISTERED record never authorizes a second business write.
        self.store._seen.clear(); self.store._results.clear()
        r = self.store.submit(p)
        self.assertIs(r.status,OperationStatus.HELD)
        self.assertEqual(r.operation_id,first.operation_id)
        self.assert_pending_and_dispose_fixture(([],[(WORK+'-D001','REGISTERED')],[]))

    def fault_after_work(self,prefix):
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kw):
            if statement.startswith(prefix):
                raise sqlite3.IntegrityError('synthetic failure')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit(plan())
        self.assertTrue(r.registration.ok)
        self.assertIs(r.status,OperationStatus.NOT_APPLIED)
        self.assertEqual(r.application.state,DbState.NOT_APPLIED)
        self.assert_pending_and_dispose_fixture(([],[(WORK+'-D001','REGISTERED')],[]))

    def test_audit_failure_rolls_back(self):
        self.fault_after_work('INSERT INTO audit_trail')

    def test_evidence_failure_rolls_back(self):
        self.fault_after_work('UPDATE operation_registry SET state=')

    def test_actual_fk_failure_rolls_back(self):
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kw):
            if statement.startswith('INSERT INTO audit_trail'):
                parameters = ('NONEXISTENT',*parameters[1:])
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.NOT_APPLIED)
        self.assert_pending_and_dispose_fixture(([],[(WORK+'-D001','REGISTERED')],[]))

    def test_registration_lock_no_second_attempt(self):
        conn = dbm._connect(self.store.path,False)
        try:
            cur = conn.cursor()
            try:
                cur.execute('BEGIN IMMEDIATE')
                r = self.store.submit(plan())
                self.assertIs(r.status,OperationStatus.NOT_APPLIED)
                self.assertEqual(r.registration.failure_stage,'BEGIN')
                cur.execute('ROLLBACK')
            finally:
                cur.close()
        finally:
            conn.close()
        self.assertEqual(self.store.submit(plan()),r)
        self.assertEqual(self.snapshot(),([],[],[]))

    def test_registration_unknown_preserves_root(self):
        original = dbm._Sql.execute
        def fault(sql,statement,parameters=(),**kw):
            if statement == 'COMMIT':
                original(sql,statement,parameters)  # commit before response lost
                raise sqlite3.OperationalError('response lost')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.UNKNOWN)
        self.assertIsNone(r.application)
        with self.assertRaises(BoundaryError):
            self.store.submit(plan())
        self.assert_pending_and_dispose_fixture(([],[(WORK+'-D001','REGISTERED')],[]))

    def test_apply_commit_response_lost_preserves_evidence(self):
        original = dbm._Sql.execute
        commits = 0
        def fault(sql,statement,parameters=(),**kw):
            nonlocal commits
            if statement == 'COMMIT':
                commits += 1
                if commits == 2:
                    original(sql,statement,parameters)
                    raise sqlite3.OperationalError('response lost')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.UNKNOWN)
        self.assertEqual(r.operation_id,WORK+'-D001')
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[(WORK+'-D001','APPLIED')],[(WORK+'-D001',1)]))

    def test_registration_close_failure_stops_application(self):
        from test_core_database_a import inject
        connections = []
        with inject(connections,fail_close=True):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.HELD)
        self.assertIs(r.registration.state,DbState.APPLIED)
        self.assertTrue(r.registration.cleanup_errors)
        self.assertIsNone(r.application)
        self.assertTrue(self.store.cleanup_blocked)
        with self.assertRaises(BoundaryError):
            self.store.cleanup()
        for c in connections:
            c.fail_close = False
            c.close()
            with self.assertRaises(sqlite3.ProgrammingError):
                c.cursor()
        self.assert_pending_and_dispose_fixture(([],[(WORK+'-D001','REGISTERED')],[]))

    def test_application_cursor_close_error_preserves_confirmed_commit(self):
        original = dbm._Sql.execute
        commits = 0
        def fault(sql,statement,parameters=(),**kw):
            nonlocal commits
            if statement == 'COMMIT':
                commits += 1
                if commits == 2:
                    original(sql,statement,parameters,**kw)
                    sql._cleanup_errors.append('CURSOR_CLOSE:OperationalError')
                    raise sqlite3.OperationalError('synthetic close error')
            return original(sql,statement,parameters,**kw)
        with patch.object(dbm._Sql,'execute',fault):
            r = self.store.submit(plan())
        self.assertIs(r.status,OperationStatus.APPLIED)
        self.assertFalse(r.ok)
        self.assertIs(r.application.state,DbState.APPLIED)
        self.assertTrue(r.application.cleanup_errors)
        self.assertEqual(r.evidence.after_value,42)
        with self.assertRaises(BoundaryError):
            self.store.submit(plan())
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[(WORK+'-D001','APPLIED')],[(WORK+'-D001',1)]))

    def test_applied_evidence_tampering_blocks(self):
        r = self.store.submit(plan())
        self.assertTrue(r.ok)
        self.assertTrue(self.store._db._run(lambda sql: sql.execute('DELETE FROM audit_trail')).ok)
        observed = self.store.inspect(plan())
        self.assertIs(observed.status,OperationStatus.UNKNOWN)
        self.assertEqual(observed.reason,'APPLIED_EVIDENCE_MISMATCH')
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[(WORK+'-D001','APPLIED')],[]))

    def test_wrong_database_identity_blocks(self):
        self.assertTrue(self.store._db._run(lambda sql: sql.execute("UPDATE db_identity SET identity='other'")).ok)
        self.assertEqual(self.store.submit(plan()).status,OperationStatus.UNKNOWN)
        self.assert_pending_and_dispose_fixture(([],[],[]))

    def test_known_applied_state_downgrade_blocks(self):
        self.assertTrue(self.store.submit(plan()).ok)
        def downgrade(sql):
            sql.execute('DELETE FROM audit_trail')
            sql.execute("UPDATE operation_registry SET state='REGISTERED',applied_at=NULL,result_json=NULL,result_sha256=NULL")
        self.assertTrue(self.store._db._run(downgrade).ok)
        result = self.store.inspect(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertEqual(result.reason,'APPLIED_EVIDENCE_MISMATCH')
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[(WORK+'-D001','REGISTERED')],[]))

    def test_known_registration_missing_blocks(self):
        self.assertTrue(self.store.submit(plan()).ok)
        def remove(sql):
            sql.execute('DELETE FROM audit_trail')
            sql.execute('DELETE FROM operation_registry')
        self.assertTrue(self.store._db._run(remove).ok)
        result = self.store.inspect(plan())
        self.assertIs(result.status,OperationStatus.UNKNOWN)
        self.assertEqual(result.reason,'REGISTRATION_MISSING')
        self.assert_pending_and_dispose_fixture(([('ITEM_A',42,1)],[],[]))

    def test_inspect_missing_is_held_not_proof(self):
        r = self.store.inspect(plan())
        self.assertIs(r.status,OperationStatus.HELD)
        self.assertEqual(r.reason,'REGISTRATION_NOT_FOUND')

    def test_plan_frozen_and_canonical(self):
        p = plan()
        with self.assertRaises(FrozenInstanceError):
            p.value = 12
        self.assertEqual(p.canonical(),'{"evidence_ref":"EVIDENCE_TEST","expected_version":0,"operation_kind":"SYNTHETIC_SET","plan_version":1,"reason":"SYNTHETIC_SET","step_key":"STEP_A","target":"ITEM_A","value":42,"work_code":"NV01-20261130-Q01"}')
        self.assertNotEqual(p.canonical(),replace(p,value=43).canonical())

    def test_plan_rejects_invalid_values(self):
        for kwargs in ({'value':True},{'value':1.0},{'value':2**63},{'expected_version':-1},{'expected_version':True},{'step_key':'real data'},{'target':'ITEM_/'},{'work_code':WORK+'-E01'},{'evidence_ref':'not a reference'},{'reason':'OTHER'}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                replace(plan(),**kwargs)
        with self.assertRaises(ValueError):
            self.store.submit({'plan':1})
        self.assertEqual(self.snapshot(),([],[],[]))

    def test_no_public_arbitrary_path_or_sql(self):
        with self.assertRaises(TypeError):
            OperationStore('some-path')
        self.assertFalse(hasattr(self.store,'execute'))
        self.assertFalse(hasattr(self.store,'connect'))
        self.assertFalse(hasattr(self.store,'transaction'))


if __name__ == '__main__':
    unittest.main()
