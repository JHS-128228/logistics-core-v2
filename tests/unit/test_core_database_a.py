"""CORE-06A fixed synthetic DB tests. No operating paths/data/API.

Fault-injection cleanup is test-only: first assert that product cleanup is
blocked, then close the retained real handles and verify the synthetic state
with a separate read-only connection before removing the owned fixture.
"""
import os
import sqlite3
import threading
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError, OwnedRoot
from logistics_core.database import DisposableDatabase, DbState


class FaultCursor(sqlite3.Cursor):
    def execute(self, sql, parameters=()):
        self.command = sql
        if sql == self.connection.fail_before:
            raise sqlite3.OperationalError('synthetic before execute')
        result = super().execute(sql, parameters)
        if sql == self.connection.fail_after:
            raise sqlite3.OperationalError('synthetic lost response')
        return result

    def close(self):
        command = getattr(self, 'command', None)
        super().close()
        if command is not None and command == self.connection.fail_cursor_close:
            raise sqlite3.OperationalError('synthetic cursor close response failure')


class FaultConnection(sqlite3.Connection):
    fail_before = fail_after = fail_cursor_close = None
    fail_close = False

    def cursor(self, *args, **kwargs):
        return super().cursor(factory=FaultCursor)

    def close(self):
        if self.fail_close:
            raise sqlite3.OperationalError('synthetic connection not closed')
        super().close()


def inject(connections, **settings):
    def connect(path, read_only):
        conn = sqlite3.connect(path.as_uri() + ('?mode=ro' if read_only else '?mode=rw'),
                               uri=True, factory=FaultConnection, timeout=0,
                               isolation_level=None, autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL)
        for k, v in settings.items():
            setattr(conn, k, v)
        connections.append(conn)
        return conn
    return patch.object(dbm, '_connect', side_effect=connect)


class DatabaseA(unittest.TestCase):
    def make_db(self, initialize=True):
        db = DisposableDatabase()
        self.addCleanup(self.cleanup_normal, db)
        if initialize:
            self.assertTrue(db.initialize().ok)
        return db

    def cleanup_normal(self, db):
        if db._removed:
            return
        if db.cleanup_blocked:
            self.fail(f'Blocked synthetic root retained: {db.path.parent}')
        db.cleanup()

    def assert_closed(self, conn):
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.cursor()

    def inspect_fixture_and_remove(self, db, expected, connections=()):
        self.assertTrue(db.cleanup_blocked)
        with self.assertRaises(BoundaryError):
            db.cleanup()
        self.assertTrue(db.path.is_file())
        for conn in connections:
            conn.fail_close = False
            conn.close()
            self.assert_closed(conn)
        # Product recovery is intentionally not implemented here. This is
        # explicit fixture verification, with the known test-only expectations.
        db._root.validate()
        conn = dbm._connect(db.path, True)
        try:
            cursor = conn.cursor()
            try:
                cursor.execute('SELECT value FROM probe ORDER BY id')
                self.assertEqual(cursor.fetchall(), [(v,) for v in expected])
            finally:
                cursor.close()
        finally:
            conn.close()
        self.assert_closed(conn)
        db._root.cleanup()
        db._removed = True

    def test_normal_commit_read(self):
        db = self.make_db()
        self.assertTrue(db.probe_write(7).ok)
        self.assertEqual(db.probe_read().value, ((7,),))

    def test_normal_connection_closed(self):
        db = self.make_db()
        connections = []
        with inject(connections):
            self.assertTrue(db.probe_write(2).ok)
        self.assert_closed(connections[0])

    def test_work_exception_rolls_back_and_closes(self):
        db = self.make_db()
        connections = []
        def work(sql):
            sql.execute('INSERT INTO probe(value) VALUES(9)')
            raise ValueError('synthetic')
        with inject(connections):
            result = db._run(work)
        self.assertIs(result.state, DbState.NOT_APPLIED)
        self.assertEqual(result.error, 'ValueError')
        self.assert_closed(connections[0])
        self.assertEqual(db.probe_read().value, ())

    def test_return_materialized_value(self):
        db = self.make_db()
        connections = []
        with inject(connections):
            result = db._run(lambda sql: sql.execute('SELECT 42')[0], read_only=True)
        self.assertEqual(result.value, [(42,)])
        self.assert_closed(connections[0])

    def test_setup_failure_closes(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_before='PRAGMA foreign_keys=ON'):
            result = db.probe_write(1)
        self.assertEqual(result.failure_stage, 'SETUP')
        self.assertIs(result.state, DbState.NOT_APPLIED)
        self.assert_closed(connections[0])
        self.assertEqual(db.probe_read().value, ())

    def test_begin_failure_closes(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_before='BEGIN IMMEDIATE'):
            result = db.probe_write(1)
        self.assertEqual(result.failure_stage, 'BEGIN')
        self.assertIs(result.state, DbState.NOT_APPLIED)
        self.assert_closed(connections[0])

    def test_commit_before_failure_blocks(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_before='COMMIT'):
            result = db.probe_write(3)
        self.assertIs(result.state, DbState.UNKNOWN)
        self.assert_closed(connections[0])
        self.inspect_fixture_and_remove(db, [])

    def test_commit_response_lost_blocks(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_after='COMMIT'):
            result = db.probe_write(3)
        self.assertIs(result.state, DbState.UNKNOWN)
        self.assert_closed(connections[0])
        with self.assertRaises(BoundaryError):
            db.probe_write(3)
        self.inspect_fixture_and_remove(db, [3])

    def test_rollback_failure_preserves_primary(self):
        db = self.make_db()
        connections = []
        def work(sql):
            sql.execute('INSERT INTO probe(value) VALUES(8)')
            raise ValueError('synthetic')
        with inject(connections, fail_before='ROLLBACK'):
            result = db._run(work)
        self.assertIs(result.state, DbState.UNKNOWN)
        self.assertEqual(result.error, 'ValueError')
        self.assertEqual(result.rollback_error, 'OperationalError')
        self.assert_closed(connections[0])
        self.inspect_fixture_and_remove(db, [])

    def test_cursor_close_failure_keeps_connection_close(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_cursor_close='PRAGMA foreign_keys=ON'):
            result = db.probe_write(1)
        self.assertIn('CURSOR_CLOSE:OperationalError', result.cleanup_errors)
        self.assert_closed(connections[0])
        self.inspect_fixture_and_remove(db, [])

    def test_commit_cursor_close_failure_preserves_applied(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_cursor_close='COMMIT'):
            result = db.probe_write(1)
        self.assertIs(result.state, DbState.APPLIED)
        self.assertFalse(result.ok)
        self.assertEqual(result.value, 1)
        self.assert_closed(connections[0])
        self.inspect_fixture_and_remove(db, [1])

    def test_connection_close_failure_preserves_applied(self):
        db = self.make_db()
        connections = []
        with inject(connections, fail_close=True):
            result = db.probe_write(1)
        self.assertIs(result.state, DbState.APPLIED)
        self.assertIn('CONNECTION_CLOSE:OperationalError', result.cleanup_errors)
        with self.assertRaises(BoundaryError):
            db.probe_read()
        self.inspect_fixture_and_remove(db, [1], connections)

    def test_keyboard_interrupt_propagates_and_closes(self):
        db = self.make_db()
        connections = []
        def work(sql):
            sql.execute('INSERT INTO probe(value) VALUES(9)')
            raise KeyboardInterrupt
        with inject(connections):
            with self.assertRaises(KeyboardInterrupt):
                db._run(work)
        self.assert_closed(connections[0])
        self.assertIs(db.last_result.state, DbState.NOT_APPLIED)
        self.assertEqual(db.probe_read().value, ())

    def test_1000_real_connections_and_rename_delete(self):
        db = self.make_db()
        # Hold the closed objects to prove destruction/GC is not the mechanism.
        connections = []
        with inject(connections):
            for _ in range(1000):
                self.assertTrue(db.probe_read().ok)
                self.assert_closed(connections[-1])
        original = db.path
        moved = original.with_suffix('.rename-check')
        original.rename(moved)
        moved.rename(original)
        root = original.parent
        db.cleanup()
        self.assertFalse(original.exists())
        self.assertFalse(root.exists())
        self.assertEqual(len(connections), 1000)

    def test_missing_rw_db_no_creation(self):
        db = self.make_db()
        db.path.unlink()
        with patch.object(dbm, '_connect') as connect:
            result = db.probe_read()
            connect.assert_not_called()
        self.assertEqual(result.failure_stage, 'BOUNDARY')
        self.assertFalse(db.path.exists())
        with self.assertRaises(BoundaryError):
            db.cleanup()
        # Do not recreate or pretend old DB identity exists. Only the test's
        # deliberately deleted fixture and its marker remain; verify ownership.
        self.assertEqual({p.name for p in db.path.parent.iterdir()}, {'owner.marker'})
        db._root._db_id = None
        db._root.cleanup()
        db._removed = True

    def test_read_only_write_rejected(self):
        db = self.make_db()
        result = db._run(lambda sql: sql.execute('INSERT INTO probe(value) VALUES(1)'), read_only=True)
        self.assertIs(result.state, DbState.NOT_APPLIED)
        self.assertEqual(db.probe_read().value, ())

    def test_untrusted_parent_stops_before_create(self):
        with patch.object(OwnedRoot, '_parent_chain', side_effect=BoundaryError('ACL_UNVERIFIED')):
            with patch('logistics_core._db_boundary.tempfile.mkdtemp') as create:
                with self.assertRaisesRegex(BoundaryError, 'ACL_UNVERIFIED'):
                    DisposableDatabase()
                create.assert_not_called()

    def test_no_caller_supplied_path(self):
        with self.assertRaises(TypeError):
            DisposableDatabase('synthetic-arbitrary.sqlite3')

    def test_unknown_sidecar_rejected_before_sqlite_open(self):
        db = self.make_db()
        sidecar = db.path.with_name(db.path.name + '-wal')
        sidecar.write_bytes(b'synthetic unexpected')
        with patch.object(dbm, '_connect') as connect:
            result = db.probe_read()
            connect.assert_not_called()
        self.assertEqual(result.error, 'UNEXPECTED_ROOT_ENTRY')
        with self.assertRaises(BoundaryError):
            db.cleanup()
        self.assertEqual(sidecar.read_bytes(), b'synthetic unexpected')
        sidecar.unlink()
        self.inspect_fixture_and_remove(db, [])

    def test_hardlink_rejected(self):
        db = self.make_db()
        link = db.path.with_name('extra-link')
        os.link(db.path, link)
        # Root entry check detects link; also verify file nlink separately.
        from logistics_core._db_boundary import _stat
        with self.assertRaises(BoundaryError):
            _stat(db.path, False)
        with patch.object(dbm, '_connect') as connect:
            self.assertEqual(db.probe_read().failure_stage, 'BOUNDARY')
            connect.assert_not_called()
        link.unlink()
        self.inspect_fixture_and_remove(db, [])

    def test_root_replacement_rejected(self):
        db = self.make_db()
        root = db.path.parent
        moved = root.with_name(root.name + '-moved')
        root.rename(moved)
        root.mkdir(mode=0o700)
        try:
            with patch.object(dbm, '_connect') as connect:
                self.assertEqual(db.probe_read().failure_stage, 'BOUNDARY')
                connect.assert_not_called()
            self.assertTrue((moved / db.path.name).exists())
        finally:
            root.rmdir()
            moved.rename(root)
        self.inspect_fixture_and_remove(db, [])

    def test_thread_owner_rejected(self):
        db = self.make_db()
        failures = []
        def other():
            try:
                db.probe_write(1)
            except BoundaryError as exc:
                failures.append(str(exc))
        t = threading.Thread(target=other)
        t.start(); t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(failures, ['DB_ACCESS_BLOCKED'])
        self.assertEqual(db.probe_read().value, ())

    def test_reentrant_cleanup_rejected(self):
        db = self.make_db()
        def work(sql):
            with self.assertRaises(BoundaryError):
                db.cleanup()
            return 42
        self.assertTrue(db._run(work).ok)

    def test_initialization_once(self):
        db = self.make_db()
        with self.assertRaisesRegex(BoundaryError, 'INITIALIZATION_ALREADY_ATTEMPTED'):
            db.initialize()

    def test_initialization_failure_closes_and_no_recreate(self):
        db = self.make_db(False)
        connections = []
        with inject(connections, fail_before='BEGIN IMMEDIATE'):
            self.assertIs(db.initialize().state, DbState.NOT_APPLIED)
        self.assert_closed(connections[0])
        with self.assertRaises(BoundaryError):
            db.initialize()


if __name__ == '__main__':
    unittest.main()
