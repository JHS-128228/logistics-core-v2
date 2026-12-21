"""F04: known integrity violations latch writes; synthetic scopes only."""
from contextlib import closing
from datetime import date, datetime, timezone
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.event_log import Operation, Outcome

DAY = date(2026, 10, 7)
E = 'NV01-20261007-Q01-E01'
CP = 'CP01-20261007-Q01-E01'
BODY = b'{"synthetic":true}'


def change(r, statement):
    with closing(sqlite3.connect(r.path)) as c:
        c.execute(statement)
        c.commit()


def read(r, statement):
    with closing(sqlite3.connect(r.path.as_uri()+'?mode=ro', uri=True)) as c:
        return c.execute(statement).fetchall()


def begin(r, account='NV01'):
    assert r.execute('begin', 'CMD_'+account, account, DAY, WorkKind.Q).ok


def reserve(r, execution=E):
    return r.reserve_attempt(execution, 'REQ_READ', 'TRY_ONE')


def raw(r, attempt):
    return r.save_raw(attempt, datetime.now(timezone.utc), BODY,
                      ContentDisposition.ORIGINAL, purpose=ResponsePurpose.ORDER_RESPONSE)


class KnownIntegrity(unittest.TestCase):
    def assert_blocked(self, r):
        self.assertTrue(r._store._integrity_hold)
        before = read(r, 'SELECT * FROM request_attempts')
        with self.assertRaisesRegex(BoundaryError, 'WORKFLOW_STORE_BLOCKED|DB_ACCESS_BLOCKED'):
            r.reserve_attempt(E, 'REQ_NEW', 'TRY_ONE')
        self.assertEqual(read(r, 'SELECT * FROM request_attempts'), before)

    def test_history_latches_scope_across_accounts(self):
        with WorkflowRuntime.create() as r:
            begin(r); begin(r, 'CP01')
            change(r, 'DELETE FROM audit_trail')
            self.assertEqual(r.history('CMD_NV01').error, 'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            self.assert_blocked(r)
            with self.assertRaisesRegex(BoundaryError, 'WORKFLOW_STORE_BLOCKED'):
                reserve(r, CP)
            self.assertEqual(read(r, 'SELECT * FROM request_attempts'), [])

    def test_command_detection_latches(self):
        with WorkflowRuntime.create() as r:
            begin(r); change(r, 'DELETE FROM audit_trail')
            self.assertEqual(r.execute('finish_query','CMD_DONE', E, 'EVIDENCE_DONE', 0).error,
                             'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            self.assert_blocked(r)
            self.assertEqual(len(read(r, 'SELECT * FROM workflow_dispatches')), 1)

    def test_rollover_detection_latches(self):
        with WorkflowRuntime.create() as r:
            begin(r); change(r, 'DELETE FROM audit_trail')
            self.assertEqual(r.rollover_view('NV01').error, 'BACKUP_WORKFLOW_EVIDENCE_MISMATCH')
            self.assert_blocked(r)

    def test_backup_detection_latches(self):
        with WorkflowRuntime.create() as r:
            begin(r); change(r, 'DELETE FROM audit_trail')
            with self.assertRaisesRegex(BoundaryError, 'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                r.backup()
            self.assert_blocked(r)

    def test_reopen_does_not_clear_persistent_corruption(self):
        with WorkflowRuntime.create() as r:
            begin(r); receipt=r.receipt
            change(r, 'DELETE FROM audit_trail')
            self.assertFalse(r.history('CMD_NV01').ok)
        with self.assertRaisesRegex(BoundaryError, 'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
            with WorkflowRuntime.open(receipt):
                self.fail('corrupt scope attached')

    def test_known_corruption_preserves_existing_evidence_and_blocks_new_writes(self):
        with WorkflowRuntime.create() as r:
            begin(r); a=reserve(r)['attempt_code']; evidence=raw(r,a)
            log=r.log(E,'EVT_READ','api',E+'-REQ001',1,Operation.QUERY,Outcome.SUCCEEDED,raw_ref=evidence['ref'])
            pending=r.reserve_attempt(E,'REQ_SECOND','TRY_ONE')['attempt_code']
            change(r, 'DELETE FROM audit_trail')
            self.assertFalse(r.history('CMD_NV01').ok)
            before={p:p.read_bytes() for p in (r._artifacts.root.path/'data').rglob('*') if p.is_file()}
            self.assertEqual(r.recover_raw(a),evidence)
            self.assertEqual(r.recover_log(E,'EVT_READ'),log)
            with self.assertRaisesRegex(BoundaryError,'WORKFLOW_STORE_BLOCKED'):
                raw(r,pending)
            with self.assertRaisesRegex(BoundaryError,'WORKFLOW_STORE_BLOCKED'):
                r.log(E,'EVT_NEW','api',E+'-REQ002',1,Operation.QUERY,Outcome.FAILED)
            self.assertEqual(read(r,"SELECT state FROM request_attempts WHERE attempt_code LIKE '%REQ002-A01'"),[('RESERVED',)])
            self.assertEqual({p:p.read_bytes() for p in (r._artifacts.root.path/'data').rglob('*') if p.is_file()},before)
            self.assert_blocked(r)

    def test_transient_history_error_does_not_latch(self):
        with WorkflowRuntime.create() as r:
            begin(r)
            with patch('logistics_core.workflow_recovery._snapshot',side_effect=sqlite3.OperationalError('synthetic transient')):
                self.assertEqual(r.history('CMD_NV01').error,'OperationalError')
            self.assertFalse(r._store._integrity_hold)
            a=reserve(r)['attempt_code'];raw(r,a)
            self.assertTrue(r.execute('finish_query','CMD_DONE',E,'EVIDENCE_DONE',0).ok);r.cleanup()

    def test_normal_unresolved_evidence_not_corruption(self):
        with WorkflowRuntime.create() as r:
            begin(r);a=reserve(r)['attempt_code']
            self.assertTrue(r.history('CMD_NV01').ok)
            self.assertFalse(r._store._integrity_hold)
            self.assertEqual(r.execute('finish_query','CMD_DONE',E,'EVIDENCE_DONE',0).error,'UNRESOLVED_RAW_REFERENCE')
            self.assertFalse(r._store._integrity_hold)
            raw(r,a);self.assertTrue(r.execute('finish_query','CMD_DONE',E,'EVIDENCE_DONE',0).ok);r.cleanup()
