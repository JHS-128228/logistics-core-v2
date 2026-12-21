"""CORE-06A: disposable database and explicit resource lifetime.

Not an operational database interface. No automatic retry, arbitrary paths,
public SQL callback or business operation registry in this increment.
"""
from dataclasses import dataclass
from enum import Enum
import sqlite3
import threading
from ._db_boundary import BoundaryError, OwnedRoot


class DbState(str, Enum):
    APPLIED = 'APPLIED'
    NOT_APPLIED = 'NOT_APPLIED'
    UNKNOWN = 'UNKNOWN'


@dataclass(frozen=True)
class DbResult:
    state: DbState
    value: object = None
    failure_stage: str | None = None
    error: str | None = None
    rollback_error: str | None = None
    cleanup_errors: tuple[str, ...] = ()

    sqlite_code: int | None = None
    nonapply_confirmed: bool = False

    @property
    def ok(self):
        return self.state is DbState.APPLIED and not self.error and not self.cleanup_errors


class _Sql:
    """Trusted internal SQL only. No cursor or connection escapes this helper."""
    def __init__(self, conn, cleanup_errors):
        self._conn = conn
        self._cleanup_errors = cleanup_errors
        self._live_journal = None
        self._business_gate = None

    def _variable_limit(self):
        """Read actual SQLite parameter capacity; never change it or expose a connection.

        MASTER reads use plain SQL. A live managed Journal must not be bypassed
        by this helper; a future caller with such a scope needs its own contract.
        """
        if self._live_journal is not None:
            self._live_journal._failed = True
            raise BoundaryError('PERSISTENT_JOURNAL_SQL_CONTEXT_REQUIRED')
        return self._conn.getlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER)

    def execute(self, sql, parameters=(), *, on_executed=None, _witness=None):
        if self._live_journal is not _witness:
            if self._live_journal is not None:
                self._live_journal._failed = True
            raise BoundaryError("PERSISTENT_JOURNAL_SQL_CONTEXT_REQUIRED")
        if self._business_gate is not None:
            return self._business_gate.execute(sql, parameters, on_executed, _witness, self._execute_cursor)
        return self._execute_cursor(sql, parameters, on_executed=on_executed)

    def _execute_cursor(self, sql, parameters, *, on_executed=None):
        cursor = self._conn.cursor()
        primary = None
        try:
            cursor.execute(sql, parameters)
            if on_executed is not None:
                on_executed()
            return cursor.fetchall(), cursor.rowcount
        except BaseException as exc:
            primary = exc
            raise
        finally:
            try:
                cursor.close()
            except BaseException as exc:
                self._cleanup_errors.append('CURSOR_CLOSE:' + type(exc).__name__)
                if primary is None or not isinstance(exc, Exception):
                    raise


def _connect(path, read_only):
    # The sole creation path is OwnedRoot's O_EXCL-created empty file.
    mode = 'ro' if read_only else 'rw'
    return sqlite3.connect(path.as_uri() + '?mode=' + mode, uri=True,
                           timeout=0.0, isolation_level=None,
                           autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL)


class DisposableDatabase:
    """Single-thread-owned, single synthetic DB. Explicit cleanup only.

    The owner is trusted Python code, not a sandbox against arbitrary Python.
    UNKNOWN or any failed close blocks reuse and cleanup. Only a single-use
    internal commit observation capability may resolve eligible UNKNOWN results.
    Cleanup errors and other boundary failures cannot enter that path.
    """
    def __init__(self, *, _backup_manifest=False):
        self._root = OwnedRoot(manifest_file=_backup_manifest)
        self._local_init()

    def _local_init(self):
        self._thread = threading.get_ident()
        self._busy = False
        self._active_write_sql = None
        self._blocked = False
        self._removed = False
        self._initialization_attempted = False
        self._initialized = False
        self.last_result = None
        self._commit_ticket = None
        self._reconcile_result = None

    @property
    def path(self):
        return self._root.db

    @property
    def cleanup_blocked(self):
        return self._blocked or self._busy

    def _check_owner(self):
        if threading.get_ident() != self._thread or self._busy or self._blocked or self._removed:
            raise BoundaryError('DB_ACCESS_BLOCKED')

    def _run(self, action, *, read_only=False, _reconcile_ticket=None):
        # Private trusted implementation boundary, not a caller SQL facility.
        if _reconcile_ticket is None:
            self._check_owner()
        elif (threading.get_ident() != self._thread or self._busy or self._removed
              or not self._blocked or self._commit_ticket is not _reconcile_ticket
              or read_only):
            raise BoundaryError('DB_RECONCILIATION_BLOCKED')
        # Consume the capability before opening a second connection. No repeat
        # observation via this ticket, even if the observation fails.
        self._commit_ticket = None
        self._reconcile_result = None
        self._busy = True
        conn = sql = None
        state = DbState.NOT_APPLIED
        stage = 'BOUNDARY'
        error = rollback_error = None
        cleanup_errors = []
        value = None
        fatal = None
        sqlite_code = None
        begun = commit_attempted = commit_confirmed = rollback_confirmed = False

        def confirm_commit():
            nonlocal commit_confirmed
            commit_confirmed = True
        try:
            self._root.validate()
            stage = 'CONNECT'
            conn = _connect(self.path, read_only)
            sql = _Sql(conn, cleanup_errors)
            stage = 'SETUP'
            # Only the internal persistent file adapter opts in. Keep the
            # established disposable transaction contract unchanged.
            if getattr(self._root, '_persistent_file', False):
                self._root.validate()
                if not read_only:
                    sql.execute('PRAGMA synchronous=FULL')
                    if sql.execute('PRAGMA synchronous')[0] != [(2,)]:
                        raise BoundaryError('PERSISTENT_SYNCHRONOUS_UNCONFIRMED')
            sql.execute('PRAGMA foreign_keys=ON')
            if sql.execute('PRAGMA foreign_keys')[0] != [(1,)]:
                raise BoundaryError('FOREIGN_KEYS_DISABLED')
            if sql.execute('PRAGMA journal_mode')[0] != [('delete',)]:
                raise BoundaryError('JOURNAL_MODE_UNEXPECTED')
            if read_only:
                sql.execute('PRAGMA query_only=ON')
                if sql.execute('PRAGMA query_only')[0] != [(1,)]:
                    raise BoundaryError('QUERY_ONLY_DISABLED')
            stage = 'BEGIN'
            # A cursor-close failure may occur after BEGIN succeeds. In that
            # case inspect in_transaction and rollback; do not assume no BEGIN.
            sql.execute('BEGIN' if read_only else 'BEGIN IMMEDIATE')
            begun = True
            if _reconcile_ticket is not None:
                # Acquire the writer reservation first, then enforce SQL-level
                # read-only observation for the rest of the transaction.
                sql.execute('PRAGMA query_only=ON')
                if sql.execute('PRAGMA query_only')[0] != [(1,)]:
                    raise BoundaryError('QUERY_ONLY_DISABLED')
            stage = 'WORK'
            if not read_only and _reconcile_ticket is None:
                self._active_write_sql = sql
            value = action(sql)
            if sql._business_gate is not None:
                raise BoundaryError("B2_SCOPE_NOT_CLOSED")
            if sql._live_journal is not None:
                sql._live_journal._before_commit()
                sql._live_journal._revoke()
                sql._live_journal = None
            self._active_write_sql = None
            stage = 'COMMIT'
            commit_attempted = True
            sql.execute('COMMIT', on_executed=confirm_commit)
            state = DbState.APPLIED
            stage = None
        except BaseException as exc:
            self._active_write_sql = None
            if sql is not None and sql._business_gate is not None:
                try:
                    sql._business_gate.close()
                except BaseException as cleanup_exc:
                    # A failed removal cannot prevent rollback, close or error recording.
                    # Keep the gate attached if removal is unconfirmed.
                    cleanup_errors.append("B2_SCOPE_CLEANUP:" + type(cleanup_exc).__name__)
                    if not isinstance(cleanup_exc, Exception):
                        fatal = cleanup_exc
            if sql is not None and sql._live_journal is not None:
                sql._live_journal._revoke()
                sql._live_journal = None
            error = str(exc) if isinstance(exc, BoundaryError) else type(exc).__name__
            if isinstance(exc, sqlite3.Error):
                code = getattr(exc, "sqlite_errorcode", None)
                if type(code) is int:
                    sqlite_code = code
            if not isinstance(exc, Exception):
                fatal = exc
            if stage == 'BOUNDARY':
                self._blocked = True
            # A COMMIT exception is ambiguous even when in_transaction=False.
            # Do not claim non-application without positive evidence.
            if commit_confirmed:
                state = DbState.APPLIED
            elif commit_attempted:
                state = DbState.UNKNOWN
            if conn is not None:
                try:
                    if conn.in_transaction:
                        sql.execute('ROLLBACK')
                        if conn.in_transaction:
                            raise BoundaryError('ROLLBACK_NOT_CONFIRMED')
                        rollback_confirmed = True
                    elif begun and not commit_attempted:
                        # Trusted work must not end the transaction itself.
                        state = DbState.UNKNOWN
                except BaseException as rb:
                    rollback_error = type(rb).__name__
                    if not commit_confirmed:
                        state = DbState.UNKNOWN
                    if not isinstance(rb, Exception) and fatal is None:
                        fatal = rb
        finally:
            self._active_write_sql = None
            if conn is not None:
                try:
                    conn.close()
                except BaseException as close_exc:
                    cleanup_errors.append('CONNECTION_CLOSE:' + type(close_exc).__name__)
                    if not isinstance(close_exc, Exception) and fatal is None:
                        fatal = close_exc
            if getattr(self._root, '_persistent_file', False):
                try:
                    self._root.validate()
                except BaseException as boundary_exc:
                    cleanup_errors.append('PERSISTENT_POST_CLOSE:' + type(boundary_exc).__name__)
                    if not isinstance(boundary_exc, Exception) and fatal is None:
                        fatal = boundary_exc
            if getattr(self._root, '_persistent_file', False) and (cleanup_errors or rollback_error):
                self._root.quarantine()
            if state is DbState.UNKNOWN or cleanup_errors:
                self._blocked = True
            self._busy = False
            self.last_result = DbResult(state, value if state is DbState.APPLIED else None,
                                        stage if error else None, error, rollback_error,
                                        tuple(cleanup_errors), sqlite_code,
                                        state is DbState.NOT_APPLIED and not cleanup_errors
                                        and not rollback_error and not self._blocked
                                        and not commit_attempted and
                                        (rollback_confirmed or stage in ("CONNECT", "SETUP", "BEGIN")))
        if fatal is not None:
            raise fatal
        if _reconcile_ticket is not None:
            self._reconcile_result = self.last_result
        elif (state is DbState.UNKNOWN and stage == 'COMMIT' and commit_attempted
              and not commit_confirmed and not rollback_error and not cleanup_errors
              and conn is not None and value is not None):
            # The connection and all cursors have closed without error. This is
            # only a candidate observation capability, not proof of a commit.
            self._commit_ticket = (self.last_result, value, rollback_confirmed)
        return self.last_result

    def _accept_reconciliation(self, result):
        # Only the trusted operation store calls this after validating evidence.
        if (threading.get_ident() != self._thread or self._busy or self._removed
                or not self._blocked or result is not self._reconcile_result
                or not result.ok):
            raise BoundaryError('DB_RECONCILIATION_BLOCKED')
        self._root.validate()
        self._reconcile_result = None
        self._blocked = False

    def initialize(self):
        self._check_owner()
        if self._initialization_attempted:
            raise BoundaryError('INITIALIZATION_ALREADY_ATTEMPTED')
        self._initialization_attempted = True
        result = self._run(lambda sql: sql.execute(
            'CREATE TABLE probe (id INTEGER PRIMARY KEY, value INTEGER NOT NULL)'))
        self._initialized = result.ok
        return result

    def probe_write(self, value):
        if not self._initialized or type(value) is not int:
            raise BoundaryError('INVALID_PROBE')
        return self._run(lambda sql: sql.execute('INSERT INTO probe(value) VALUES(?)', (value,))[1])

    def probe_read(self):
        if not self._initialized:
            raise BoundaryError('NOT_INITIALIZED')
        return self._run(lambda sql: tuple(sql.execute('SELECT value FROM probe ORDER BY id')[0]), read_only=True)

    def cleanup(self):
        self._check_owner()
        try:
            self._root.cleanup()
        except BaseException:
            self._blocked = True
            raise
        self._removed = True
