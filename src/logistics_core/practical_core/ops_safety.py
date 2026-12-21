"""CP4 Operational Safety: Cross-Platform Live Owner Lock, SQLite Online Backup,
Inactive Restore Candidate Verification, and Bounded Retry/HTTP Policy.

Implements docs/PROJECT_STATUS.md §4.4 (Q11~Q14), §4.7 (O05~O08), §6, §7 (CP4):
- Live OS file lock (fcntl on POSIX, msvcrt on Windows) prevents stealing an active owner
  and never guesses ownership loss merely from a DB 'RUNNING' status or old timestamp (O06, §6).
- SQLite Online Backup API (conn.backup) produces atomic, integrity-checked backups with
  SHA-256 manifests; FAILED/PARTIAL/HOLD/RUNNING DB records alone do NOT block backup (O07).
- Restore staging verifies an INACTIVE candidate copy without overwriting or activating the
  live operational DB; corrupted backups are never marked valid (O08).
- Flat bounded retry policy enforces Q11 budgets (READ=2, AUTH=3, VERIFY=5, STORAGE=3,
  MUTATION=1), Q12 HTTP rules (429 Retry-After>60s -> HOLD, 400/403 no retry, 401 refresh once),
  and Q14 protection (UNKNOWN external mutations never retried).
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
from typing import Any, Callable, Optional, TypeVar

from .schema import utc_now_iso

try:
    import fcntl  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - Windows
    fcntl = None  # type: ignore[assignment]

try:
    import msvcrt  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None  # type: ignore[assignment]

T = TypeVar("T")


class ActiveOwnerLockError(RuntimeError):
    """Raised when another live process/handle holds the operational lock (O06)."""


class UnknownMutationRetryBlockedError(RuntimeError):
    """Raised if code attempts to blindly retry an UNKNOWN external mutation (Q14/C14)."""


class RuntimeOwnerLock:
    """Non-blocking OS-level exclusive lock preventing active owner theft (O06, §6)."""

    def __init__(self, lock_path: str | Path) -> None:
        self.lock_path = Path(lock_path)
        self._fh: Optional[Any] = None

    @property
    def is_held(self) -> bool:
        return self._fh is not None

    def acquire(self) -> None:
        if self._fh is not None:
            return
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        fh = self.lock_path.open("a+b")
        try:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif msvcrt is not None:  # pragma: no cover - Windows
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            fh.seek(0)
            fh.truncate()
            fh.write(f"pid={os.getpid()} acquired_at={utc_now_iso()}\n".encode("utf-8"))
            fh.flush()
            self._fh = fh
        except OSError as exc:
            fh.close()
            raise ActiveOwnerLockError(f"ACTIVE_OWNER_LOCK_HELD:{self.lock_path}") from exc

    def release(self) -> None:
        if self._fh is None:
            return
        fh = self._fh
        self._fh = None
        try:
            if fcntl is not None:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            elif msvcrt is not None:  # pragma: no cover - Windows
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            fh.close()

    def __enter__(self) -> RuntimeOwnerLock:
        self.acquire()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.release()


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_sqlite_db_integrity(
    db_path: str | Path,
    *,
    expected_db_role: str = "logistics_operations",
) -> tuple[bool, str, Optional[int]]:
    """Run PRAGMA integrity_check, foreign_key_check, and schema_meta role validation."""
    p = Path(db_path)
    if not p.exists():
        return False, "FILE_NOT_FOUND", None
    conn: Optional[sqlite3.Connection] = None
    try:
        conn = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        integ = conn.execute("PRAGMA integrity_check").fetchone()
        if integ is None or str(integ[0]).lower() != "ok":
            return False, f"INTEGRITY_FAILED:{integ[0] if integ else 'NONE'}", None
        fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_rows:
            return False, f"FOREIGN_KEY_VIOLATIONS:{len(fk_rows)}", None
        meta = conn.execute("SELECT schema_version, db_role FROM schema_meta WHERE id = 1").fetchone()
        if meta is None:
            return False, "MISSING_SCHEMA_META", None
        if str(meta["db_role"]) != expected_db_role:
            return False, f"WRONG_DB_ROLE:{meta['db_role']}", None
        return True, "OK", int(meta["schema_version"])
    except sqlite3.DatabaseError as exc:
        return False, f"SQLITE_ERROR:{exc}", None
    finally:
        if conn is not None:
            conn.close()


@dataclass(frozen=True)
class BackupResult:
    status: str  # 'VALID_BACKUP' | 'FAILED'
    backup_path: Optional[Path]
    manifest_path: Optional[Path]
    sha256: Optional[str]
    schema_version: Optional[int]
    reason: str = "OK"


@dataclass(frozen=True)
class RestoreCandidateResult:
    status: str  # 'INACTIVE_CANDIDATE_VERIFIED' | 'REJECTED'
    candidate_path: Optional[Path]
    sha256: Optional[str]
    schema_version: Optional[int]
    reason: str = "OK"


def backup_operations_db(
    source_db_path: str | Path,
    backup_dir: str | Path,
    *,
    label: str = "ops",
    owner_lock_path: Optional[str | Path] = None,
) -> BackupResult:
    """Create an atomic, verified SQLite online backup with SHA-256 manifest (O07, O08).

    Note (O07): DB rows with status FAILED/PARTIAL/HOLD/RUNNING do NOT block backup.
    Only a live active OS owner lock (if owner_lock_path is supplied and currently held)
    or source DB corruption blocks backup.
    """
    src = Path(source_db_path)
    out_dir = Path(backup_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    lock: Optional[RuntimeOwnerLock] = None
    if owner_lock_path is not None:
        lock = RuntimeOwnerLock(owner_lock_path)
        try:
            lock.acquire()
        except ActiveOwnerLockError as exc:
            return BackupResult("FAILED", None, None, None, None, str(exc))

    ts = utc_now_iso().replace(":", "").replace("-", "").replace(".", "_")
    final_db = out_dir / f"{label}_{ts}.db"
    tmp_db = out_dir / f"{label}_{ts}.db.tmp"
    manifest_path = out_dir / f"{label}_{ts}.manifest.json"
    tmp_manifest = out_dir / f"{label}_{ts}.manifest.json.tmp"

    try:
        ok, reason, _ver = verify_sqlite_db_integrity(src)
        if not ok:
            return BackupResult("FAILED", None, None, None, None, f"SOURCE_{reason}")

        src_conn = sqlite3.connect(str(src))
        dst_conn = sqlite3.connect(str(tmp_db))
        try:
            src_conn.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()

        ok_b, reason_b, schema_ver = verify_sqlite_db_integrity(tmp_db)
        if not ok_b:
            if tmp_db.exists():
                tmp_db.unlink()
            return BackupResult("FAILED", None, None, None, None, f"BACKUP_{reason_b}")

        digest = _file_sha256(tmp_db)
        manifest = {
            "status": "VALID_BACKUP",
            "source_name": src.name,
            "backup_file": final_db.name,
            "sha256": digest,
            "schema_version": schema_ver,
            "db_role": "logistics_operations",
            "created_at_utc": utc_now_iso(),
        }
        tmp_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp_db, final_db)
        os.replace(tmp_manifest, manifest_path)
        return BackupResult("VALID_BACKUP", final_db, manifest_path, digest, schema_ver, "OK")
    except Exception as exc:
        for p in (tmp_db, tmp_manifest):
            if p.exists():
                p.unlink()
        return BackupResult("FAILED", None, None, None, None, str(exc))
    finally:
        if lock is not None:
            lock.release()


def stage_restore_candidate(
    backup_path: str | Path,
    manifest_path: str | Path,
    staging_dir: str | Path,
) -> RestoreCandidateResult:
    """Verify a backup and stage an INACTIVE restore candidate without touching the live DB (O08)."""
    bpath = Path(backup_path)
    mpath = Path(manifest_path)
    sdir = Path(staging_dir)
    sdir.mkdir(parents=True, exist_ok=True)

    if not bpath.exists() or not mpath.exists():
        return RestoreCandidateResult("REJECTED", None, None, None, "MISSING_BACKUP_OR_MANIFEST")

    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except Exception as exc:
        return RestoreCandidateResult("REJECTED", None, None, None, f"INVALID_MANIFEST:{exc}")

    if manifest.get("status") != "VALID_BACKUP":
        return RestoreCandidateResult("REJECTED", None, None, None, "MANIFEST_NOT_VALID_BACKUP")

    actual_sha = _file_sha256(bpath)
    if actual_sha != manifest.get("sha256"):
        return RestoreCandidateResult("REJECTED", None, None, None, "SHA256_MISMATCH")

    ok, reason, schema_ver = verify_sqlite_db_integrity(bpath)
    if not ok:
        return RestoreCandidateResult("REJECTED", None, None, None, f"CANDIDATE_{reason}")

    candidate_path = sdir / f"inactive_candidate_{bpath.name}"
    tmp_cand = candidate_path.with_name(candidate_path.name + ".tmp")
    shutil.copy2(bpath, tmp_cand)
    os.replace(tmp_cand, candidate_path)
    return RestoreCandidateResult(
        status="INACTIVE_CANDIDATE_VERIFIED",
        candidate_path=candidate_path,
        sha256=actual_sha,
        schema_version=schema_ver,
        reason="OK",
    )


# --- Q11 / Q12 / Q14 Flat Bounded Retry Policy ---

RETRY_CEILINGS: dict[str, int] = {
    "READ": 2,
    "AUTH": 3,
    "VERIFY": 5,
    "STORAGE": 3,
    "MUTATION_INTENT": 1,
}


@dataclass(frozen=True)
class HttpAttemptOutcome:
    status_code: int
    value: Any = None
    retry_after_seconds: Optional[int] = None
    mutation_unknown: bool = False


@dataclass(frozen=True)
class HttpAttemptRecord:
    attempt_no: int
    status_code: Optional[int]
    outcome: str  # 'SUCCESS' | 'RETRYABLE_ERROR' | 'FATAL_ERROR'
    error_code: Optional[str] = None


@dataclass(frozen=True)
class BoundedRetryResult:
    status: str  # 'SUCCESS' | 'HOLD' | 'FAILED'
    attempts: int
    value: Any = None
    reason: str = "OK"
    attempt_logs: tuple[HttpAttemptRecord, ...] = ()


def execute_bounded_http(
    category: str,
    call_fn: Callable[[int], HttpAttemptOutcome],
    *,
    refresh_auth_fn: Optional[Callable[[], None]] = None,
) -> BoundedRetryResult:
    """Execute a flat bounded retry loop respecting Q11, Q12, and Q14 (no nested multiplication)."""
    if category not in RETRY_CEILINGS:
        raise ValueError(f"UNKNOWN_RETRY_CATEGORY:{category}")
    max_attempts = RETRY_CEILINGS[category]
    auth_refreshed = False
    logs: list[HttpAttemptRecord] = []

    for attempt in range(1, max_attempts + 1):
        out = call_fn(attempt)
        if out.mutation_unknown:
            raise UnknownMutationRetryBlockedError("UNKNOWN_MUTATION_MUST_NOT_BE_RETRIED")

        code = out.status_code
        if 200 <= code < 300:
            logs.append(HttpAttemptRecord(attempt, code, "SUCCESS", None))
            return BoundedRetryResult("SUCCESS", attempt, out.value, "OK", tuple(logs))

        # Q12: 400 / 403 -> terminal fail immediately, no meaningless repeat
        if code in (400, 403):
            reason = f"TERMINAL_HTTP_{code}"
            logs.append(HttpAttemptRecord(attempt, code, "FATAL_ERROR", reason))
            return BoundedRetryResult("FAILED", attempt, None, reason, tuple(logs))

        # Q12: 429 with Retry-After > 60s -> immediate HOLD
        if code == 429 and out.retry_after_seconds is not None and out.retry_after_seconds > 60:
            reason = f"HTTP_429_RETRY_AFTER_{out.retry_after_seconds}S"
            logs.append(HttpAttemptRecord(attempt, code, "RETRYABLE_ERROR", reason))
            return BoundedRetryResult("HOLD", attempt, None, reason, tuple(logs))

        # Q12: 401 -> refresh auth at most once if attempts remain
        if code == 401:
            if not auth_refreshed and refresh_auth_fn is not None and attempt < max_attempts:
                logs.append(HttpAttemptRecord(attempt, code, "RETRYABLE_ERROR", "HTTP_401_REFRESH"))
                refresh_auth_fn()
                auth_refreshed = True
                continue
            logs.append(HttpAttemptRecord(attempt, code, "FATAL_ERROR", "HTTP_401_AUTH_EXHAUSTED"))
            return BoundedRetryResult("FAILED", attempt, None, "HTTP_401_AUTH_EXHAUSTED", tuple(logs))

        # Retryable 5xx / 429 (<=60s) only if budget remains
        is_retryable = code >= 500 or code == 429 or code == 0
        logs.append(
            HttpAttemptRecord(
                attempt,
                code,
                "RETRYABLE_ERROR" if is_retryable else "FATAL_ERROR",
                f"HTTP_{code}",
            )
        )
        if attempt >= max_attempts:
            return BoundedRetryResult(
                "FAILED", attempt, None, f"RETRY_BUDGET_EXHAUSTED_HTTP_{code}", tuple(logs)
            )

    return BoundedRetryResult("FAILED", max_attempts, None, "RETRY_BUDGET_EXHAUSTED", tuple(logs))
