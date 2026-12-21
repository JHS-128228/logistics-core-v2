"""Standard SQLite connection & transactional retry/reconciliation wrapper for CP1-a.

Implements D09 / Q13:
- Standard SQLite WAL + foreign_keys=ON + busy_timeout.
- Same in-memory RAM payload retried up to max_attempts=3 on transient DB lock/I/O failures
  (zero extra API calls).
- Explicit COMMIT-UNKNOWN reconciliation hook via logical key against current DB state.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3
import threading
import time
from typing import Callable, Generic, Iterator, Optional, TypeVar

from .schema import SCHEMA_VERSION, initialize_schema

T = TypeVar("T")


class CommitOutcomeUnknownError(RuntimeError):
    """Raised when a commit acknowledgement is lost or ambiguous."""


class StorageRetryExhaustedError(RuntimeError):
    """Raised when local DB write retries are exhausted without confirmation."""


@dataclass(frozen=True)
class WriteResult(Generic[T]):
    value: T
    attempts: int
    reconciled_after_unknown: bool = False


class OperationsDB:
    """Thin, standard SQLite database owner for LogisticsOperations.db."""

    def __init__(
        self,
        db_path: str | Path,
        *,
        busy_timeout_ms: int = 5000,
        enable_wal: bool = True,
    ) -> None:
        self.db_path = Path(db_path)
        self.busy_timeout_ms = busy_timeout_ms
        self.enable_wal = enable_wal
        self._local = threading.local()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = self.connect(readonly=False)
        try:
            if self.enable_wal:
                conn.execute("PRAGMA journal_mode = WAL;")
            initialize_schema(conn)
        finally:
            conn.close()

    def connect(self, *, readonly: bool = False) -> sqlite3.Connection:
        if readonly:
            uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, isolation_level=None)
        else:
            conn = sqlite3.connect(self.db_path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {int(self.busy_timeout_ms)};")
        if not readonly and self.enable_wal:
            conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    def verify_schema_version(self) -> int:
        with self.read_connection() as conn:
            row = conn.execute(
                "SELECT schema_version FROM schema_meta WHERE id = 1"
            ).fetchone()
            if row is None or int(row["schema_version"]) != SCHEMA_VERSION:
                raise RuntimeError("INVALID_OPERATIONS_DB_SCHEMA")
            return int(row["schema_version"])

    @contextmanager
    def keep_open(self) -> Iterator[None]:
        """Keep one thread-local SQLite write connection open during a batch to avoid Windows WAL open/close thrashing."""
        depth = getattr(self._local, "keep_depth", 0)
        if depth == 0:
            self._local.conn = self.connect(readonly=False)
        self._local.keep_depth = depth + 1
        try:
            yield
        finally:
            self._local.keep_depth -= 1
            if self._local.keep_depth == 0:
                conn = getattr(self._local, "conn", None)
                self._local.conn = None
                if conn is not None:
                    conn.close()

    @contextmanager
    def write_transaction(self) -> Iterator[sqlite3.Connection]:
        shared = getattr(self._local, "conn", None)
        conn = shared if shared is not None else self.connect(readonly=False)
        try:
            conn.execute("BEGIN IMMEDIATE;")
            try:
                yield conn
                conn.execute("COMMIT;")
            except BaseException:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
                raise
        finally:
            if shared is None:
                conn.close()

    @contextmanager
    def read_connection(self) -> Iterator[sqlite3.Connection]:
        conn = self.connect(readonly=True)
        try:
            yield conn
        finally:
            conn.close()

    def execute_write_with_retry(
        self,
        write_fn: Callable[[sqlite3.Connection], T],
        *,
        reconcile_fn: Optional[Callable[[sqlite3.Connection], Optional[T]]] = None,
        max_attempts: int = 3,
        retry_delay_sec: float = 0.02,
    ) -> WriteResult[T]:
        """Run a DB write transaction with up to max_attempts (default 3) retries.

        - Retries transient sqlite3.OperationalError (locked/busy) using the SAME RAM input.
        - If CommitOutcomeUnknownError occurs, checks current DB state via reconcile_fn
          by logical key before deciding whether to retry or accept as already committed.
        """
        if max_attempts < 1:
            raise ValueError("max_attempts must be >= 1")

        last_exc: Optional[BaseException] = None
        for attempt in range(1, max_attempts + 1):
            try:
                with self.write_transaction() as conn:
                    result = write_fn(conn)
                return WriteResult(value=result, attempts=attempt, reconciled_after_unknown=False)
            except CommitOutcomeUnknownError as exc:
                last_exc = exc
                if reconcile_fn is not None:
                    with self.read_connection() as rconn:
                        reconciled = reconcile_fn(rconn)
                    if reconciled is not None:
                        return WriteResult(
                            value=reconciled,
                            attempts=attempt,
                            reconciled_after_unknown=True,
                        )
                if attempt < max_attempts and retry_delay_sec > 0:
                    time.sleep(retry_delay_sec)
            except sqlite3.OperationalError as exc:
                msg = str(exc).lower()
                transient = any(k in msg for k in ("locked", "busy", "i/o"))
                last_exc = exc
                if not transient or attempt == max_attempts:
                    raise StorageRetryExhaustedError(
                        f"DB write failed after {attempt} attempt(s): {exc}"
                    ) from exc
                if retry_delay_sec > 0:
                    time.sleep(retry_delay_sec)

        raise StorageRetryExhaustedError(
            f"DB write failed after {max_attempts} attempt(s): {last_exc}"
        ) from last_exc

    def checkpoint_wal(self) -> tuple[int, int, int]:
        """Run WAL checkpoint (TRUNCATE) and return (busy, log, checkpointed)."""
        conn = self.connect(readonly=False)
        try:
            row = conn.execute("PRAGMA wal_checkpoint(TRUNCATE);").fetchone()
            return (int(row[0]), int(row[1]), int(row[2]))
        finally:
            conn.close()

    def db_size_bytes(self) -> dict[str, int]:
        """Return actual file sizes in bytes for main DB, WAL, and SHM files."""
        wal = Path(f"{self.db_path}-wal")
        shm = Path(f"{self.db_path}-shm")
        return {
            "db_bytes": self.db_path.stat().st_size if self.db_path.exists() else 0,
            "wal_bytes": wal.stat().st_size if wal.exists() else 0,
            "shm_bytes": shm.stat().st_size if shm.exists() else 0,
        }
