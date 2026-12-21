"""Real spawn/exit evidence tests; synthetic roots only."""
from datetime import date
import os
import threading
import unittest
from unittest.mock import patch

from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState, _Sql
from logistics_core.identifiers import WorkKind
from logistics_core.workflow_recovery import (WorkflowRecoveryScope, _attach_owned,
                                              _LEASE, _worker)

DAY = date(2026, 11, 30)
Q = 'NV01-20261130-Q01'
BEGIN = ('begin', ('CMD_BEGIN', 'NV01', DAY, WorkKind.Q), {})
FINISH = ('finish_query', ('CMD_FINISH', Q+'-E01', 'EVIDENCE_OK', 0), {})


def _die_after_commit(ref, identity, gate, commands, pipe):
    with gate.hold(_LEASE):
        store = _attach_owned(ref, identity)
        result = store.begin('CMD_CRASH', 'NV01', DAY, WorkKind.Q)
        if not result.ok:
            os._exit(92)
        # Connection has closed; lose the entire worker before returning ACK.
        os._exit(91)


def _die_before_commit(ref, identity, gate, commands, pipe):
    with gate.hold(_LEASE):
        store = _attach_owned(ref, identity)
        original = _Sql.execute
        def execute(sql, statement, *args, **kwargs):
            if statement == 'COMMIT':
                os._exit(93)
            return original(sql, statement, *args, **kwargs)
        with patch.object(_Sql, 'execute', execute):
            store.begin('CMD_CRASH', 'NV01', DAY, WorkKind.Q)
        os._exit(94)


def _die_before_work(ref, identity, gate, commands, pipe):
    with gate.hold(_LEASE):
        _attach_owned(ref, identity)
        os._exit(95)


class WorkflowRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.s = WorkflowRecoveryScope()

    def tearDown(self):
        # Preserve any uncertain/held root, including real crash artifacts.
        if not self.s.cleanup_blocked and not self.s._removed:
            self.s.cleanup()

    def run_query(self):
        r = self.s.run((BEGIN, FINISH))
        self.assertEqual(r.status, 'COMPLETED', r)
        return r

    def test_fresh_worker_historical_result_without_replay(self):
        r = self.run_query()
        obs = self.s.observe('CMD_FINISH')
        self.assertEqual(obs.state, DbState.APPLIED)
        self.assertEqual(obs.value, r.results[-1].value)
        before = self.s._store.state().value
        # Different spawned worker starts the next logical operation.
        r2 = self.s.run((('begin', ('CMD_CLOSE','NV01',DAY,WorkKind.F), {}),
                         ('finish_close', ('CMD_CLOSE_DONE','NV01-20261130-F01-E01','EVIDENCE_DONE'), {'empty':True})))
        self.assertEqual(r2.status, 'COMPLETED', r2)
        self.assertEqual(self.s.observe('CMD_FINISH'), obs)
        self.assertEqual(len(before['operation_registry']), 2)
        self.assertEqual(len(self.s._store.state().value['operation_registry']), 4)
        path = self.s.path
        self.s.cleanup()
        self.assertFalse(path.exists())

    def test_command_keys_not_redispatched(self):
        self.run_query()
        with self.assertRaisesRegex(BoundaryError, 'COMMAND_ALREADY_DISPATCHED'):
            self.s.run((BEGIN,))
        self.assertEqual(len(self.s._store.state().value['operation_registry']), 2)

    def test_worker_exit_after_commit_observes_applied_no_replay(self):
        r = self.s._launch(_die_after_commit, ())
        self.assertEqual((r.status, r.exitcode), ('HELD', 91))
        self.assertTrue(self.s.cleanup_blocked)
        obs = self.s.observe('CMD_CRASH')
        self.assertEqual(obs.state, DbState.APPLIED, obs)
        self.assertEqual(obs.value['work'], Q)
        self.assertEqual(obs.value['operation_id'], Q+'-D001')
        with self.assertRaisesRegex(BoundaryError, 'RECOVERY_WRITE_BLOCKED'):
            self.s.run((BEGIN,))
        with self.assertRaisesRegex(BoundaryError, 'RECOVERY_CLEANUP_BLOCKED'):
            self.s.cleanup()
        self.assertTrue(self.s.path.exists())

    def test_worker_exit_before_commit_never_guesses_nonapply(self):
        r = self.s._launch(_die_before_commit, ())
        self.assertEqual((r.status, r.exitcode), ('HELD', 93))
        self.assertEqual(self.s.observe('CMD_CRASH').state, DbState.UNKNOWN)
        self.assertTrue(self.s.path.exists())
        with self.assertRaisesRegex(BoundaryError, 'RECOVERY_WRITE_BLOCKED'):
            self.s.run((BEGIN,))
        with self.assertRaisesRegex(BoundaryError, 'RECOVERY_CLEANUP_BLOCKED'):
            self.s.cleanup()

    def test_previous_success_readable_after_later_worker_death(self):
        r = self.run_query()
        crashed = self.s._launch(_die_before_work, ())
        self.assertEqual((crashed.status, crashed.exitcode), ('HELD', 95))
        self.assertEqual(self.s.observe('CMD_FINISH').value, r.results[-1].value)
        self.assertEqual(self.s.observe('CMD_UNSEEN').state, DbState.UNKNOWN)
        self.assertTrue(self.s.cleanup_blocked)

    def test_identity_mismatch_blocks_observation(self):
        self.run_query()
        self.s._store._db._run(lambda sql: sql.execute("UPDATE db_identity SET identity='wrong'"))
        self.assertEqual(self.s.observe('CMD_FINISH').state, DbState.UNKNOWN)
        self.assertTrue(self.s.cleanup_blocked)

    def test_marker_mismatch_blocks_before_sqlite_connect(self):
        self.run_query()
        self.s._store._db._root.marker.write_bytes(b'changed')
        with patch('logistics_core.database._connect', side_effect=AssertionError('must not connect')) as connect:
            obs = self.s.observe('CMD_FINISH')
        self.assertEqual(obs.state, DbState.UNKNOWN)
        connect.assert_not_called()
        self.assertTrue(self.s.cleanup_blocked)

    def test_missing_audit_blocks_observation(self):
        self.run_query()
        self.s._store._db._run(lambda sql: sql.execute('DELETE FROM audit_trail'))
        obs = self.s.observe('CMD_FINISH')
        self.assertEqual(obs.state, DbState.UNKNOWN)
        self.assertTrue(self.s.cleanup_blocked)

    def test_live_lease_blocks_observation(self):
        self.run_query()
        with self.s._gate.hold(_LEASE):
            self.assertEqual(self.s.observe('CMD_FINISH').state, DbState.UNKNOWN)
        self.assertTrue(self.s.cleanup_blocked)

    def test_wrong_thread_cannot_observe_or_cleanup(self):
        errors = []
        def call():
            for f in (lambda: self.s.observe('CMD_BEGIN'), self.s.cleanup):
                try: f()
                except BoundaryError as exc: errors.append(str(exc))
        t = threading.Thread(target=call); t.start(); t.join(10)
        self.assertEqual(errors, ['RECOVERY_SCOPE_BLOCKED']*2)
        self.assertFalse(self.s.cleanup_blocked)

    def test_failed_spawn_blocks_future_observation_and_cleanup(self):
        with patch.object(self.s._ctx, 'Process') as factory:
            factory.return_value.start.side_effect = OSError('synthetic launch failure')
            with self.assertRaises(OSError):
                self.s.run((BEGIN,))
        self.assertTrue(self.s.cleanup_blocked)
        with self.assertRaisesRegex(BoundaryError, 'RECOVERY_SCOPE_BLOCKED'):
            self.s.observe('CMD_BEGIN')

    def test_worker_rejects_transition_and_preserves_previous_result(self):
        r = self.run_query()
        bad = self.s.run((('begin', ('CMD_BAD','NV01',DAY,WorkKind.Q), {}),
                          ('finish_close', ('CMD_WRONG','NV01-20261130-Q02-E01','EVIDENCE_NO'), {'empty':True})))
        self.assertEqual(bad.status, 'HELD')
        self.assertTrue(self.s.cleanup_blocked)
        self.assertEqual(self.s.observe('CMD_FINISH').value,r.results[-1].value)
        self.assertEqual(self.s.observe('CMD_WRONG').state,DbState.UNKNOWN)


if __name__ == '__main__':
    unittest.main()
