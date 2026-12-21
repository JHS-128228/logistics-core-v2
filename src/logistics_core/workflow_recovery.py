"""Isolated CORE-09 recovery proof: one trusted coordinator, spawned workers.

The coordinator survives. It passes only the root it created through trusted
multiprocessing spawn (no user paths, no disk discovery). An abnormal worker
exit freezes writes and cleanup for the entire scope; observation never grants
replay authority. This is not an operational attach or a durable retry engine.
"""
from dataclasses import dataclass
import multiprocessing as mp
import os
import threading

from ._db_boundary import BoundaryError, OwnedRoot, _platform
from .account_gate import AccountGate
from .backup import _snapshot
from .database import DisposableDatabase, DbState
from .workflow_store import WorkflowStore, _token


# A scope-wide lease for the controlled handoff, not a sales account lock.
_LEASE = 'SC01'
_COMMANDS = frozenset(('begin', 'finish_query', 'finish_query_cycle', 'finish_day_start_query', 'day_start_switch', 'pause', 'resume', 'freeze',
                       'revise', 'finish_close', 'finish_close_cycle', 'start_close', 'handoff_query_scope', 'close_prior_session', 'begin_rollover', 'finish_rollover'))


@dataclass(frozen=True)
class WorkerResult:
    status: str
    results: tuple
    exitcode: int | None


@dataclass(frozen=True)
class HistoryObservation:
    state: DbState
    value: object = None
    error: str | None = None


def _attach_owned(ref, identity, *, store_type=WorkflowStore):
    """Private trusted spawn capability; no public deserialization/path API."""
    root = object.__new__(OwnedRoot)
    root.__dict__.update(ref)
    root._win = _platform()
    # Must validate before even opening the fixed DB file.
    root.validate()
    db = object.__new__(DisposableDatabase)
    db._root = root
    db._local_init()
    store = object.__new__(store_type)
    store._db = db
    store._identity = identity
    store._ready = store._init_attempted = True
    store._integrity_hold = False
    store._pending_command = None
    return store


# Only positive integrity findings latch the existing scope-wide hold.
# Incomplete work, unresolved requests, connection errors and ordinary
# command conflicts are not proof of history corruption.
_HISTORY_INTEGRITY_ERRORS = frozenset((
    'BACKUP_WORKFLOW_EVIDENCE_MISMATCH', 'BACKUP_RECOVERY_EVIDENCE_MISMATCH',
    'BACKUP_INTEGRITY_FAILED', 'BACKUP_FOREIGN_KEY_FAILED',
    'BACKUP_IDENTITY_INVALID', 'BACKUP_SCHEMA_UNSUPPORTED',
    'DB_IDENTITY_MISMATCH', 'WORKFLOW_SCHEMA_REQUIRED',
    'RUNTIME_RECEIPT_MISMATCH', 'RUNTIME_SCOPE_EVIDENCE_INVALID',
    'DISPATCH_EVIDENCE_MISMATCH', 'DISPATCH_EVIDENCE_MISSING',
    'ARTIFACT_LEDGER_MISMATCH', 'ARTIFACT_IDENTITY_INVALID',
    'WORKFLOW_EVIDENCE_MISMATCH', 'BACKUP_IDENTITY_MISMATCH',
    'ORDER_DOMAIN_EVIDENCE_MISMATCH', 'PERSISTENT_BINDING_MISMATCH',
))


def _hold_confirmed_integrity(store, error):
    if error in _HISTORY_INTEGRITY_ERRORS:
        store._integrity_hold = True


def _validate_history(store, sql):
    try:
        store._check(sql)
        # OPEN/RUNNING and unresolved intent are not themselves corruption.
        binding=getattr(store,'_persistent_binding',None)
        if binding is None:
            identity, generation, _, _ = _snapshot(sql, allow_unresolved_workflow=True)
        else:
            identity, generation, _, _ = _snapshot(sql,allow_unresolved_workflow=True,
                        persistent_binding=binding,allow_unresolved_refs=True)
        if (identity, generation) != (store._identity, 1):
            raise BoundaryError('DB_IDENTITY_MISMATCH')
        if not sql.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='work_executions'")[0]:
            raise BoundaryError('WORKFLOW_SCHEMA_REQUIRED')
    except BoundaryError as exc:
        _hold_confirmed_integrity(store, str(exc))
        raise


def _worker(ref, identity, gate, commands, pipe):
    try:
        with gate.hold(_LEASE):
            store = _attach_owned(ref, identity)
            checked = store._db._run(lambda sql: _validate_history(store, sql), read_only=True)
            if not checked.ok:
                raise BoundaryError(checked.error or 'WORKFLOW_HISTORY_BLOCKED')
            results = []
            for name, args, kwargs in commands:
                if name not in _COMMANDS:
                    raise BoundaryError('INVALID_WORKER_COMMAND')
                result = getattr(store, name)(*args, **kwargs)
                results.append(result)
                if not result.ok:
                    break
            store._db._root.validate()
        # ACK is sent only after connection closure and lease release.
        pipe.send(tuple(results))
    finally:
        pipe.close()


class WorkflowRecoveryScope:
    """Controlled test coordinator. Do not use as a production process manager.

    One worker batch at a time. A failed/uncertain batch stops this scope's
    writes permanently. The coordinator may inspect committed history after
    join; a missing command is UNKNOWN, not proof of non-application.
    """
    def __init__(self):
        self._owner = (os.getpid(), threading.get_ident())
        self._store = WorkflowStore()
        initialized = self._store.initialize()
        if not initialized.ok:
            raise BoundaryError(initialized.error or 'WORKFLOW_INIT_FAILED')
        self._gate = AccountGate((_LEASE,))
        self._ctx = mp.get_context('spawn')
        self._held = False
        self._active = False
        self._removed = False
        self._keys = set()

    @property
    def path(self):
        return self._store.path

    @property
    def cleanup_blocked(self):
        return self._held or self._active or self._store.cleanup_blocked

    def _check(self):
        if self._owner != (os.getpid(), threading.get_ident()) or self._active or self._removed:
            raise BoundaryError('RECOVERY_SCOPE_BLOCKED')

    def _ref(self):
        root = self._store._db._root
        root.validate()
        return {k: v for k, v in vars(root).items() if k != '_win'}

    def run(self, commands):
        """Run a bounded, fixed batch; never silently re-run a failed batch."""
        self._check()
        if self.cleanup_blocked:
            raise BoundaryError('RECOVERY_WRITE_BLOCKED')
        commands = tuple(commands)
        if not commands:
            raise ValueError('EMPTY_WORKER_BATCH')
        keys = []
        for name, args, kwargs in commands:
            if name not in _COMMANDS or type(args) is not tuple or not args or type(kwargs) is not dict:
                raise ValueError('INVALID_WORKER_COMMAND')
            keys.append(_token(args[0], 'CMD_'))
        if len(set(keys)) != len(keys) or self._keys.intersection(keys):
            raise BoundaryError('COMMAND_ALREADY_DISPATCHED')
        # Reserve before launch; even a lost launch acknowledgment cannot
        # reset this coordinator's budget. Full durable budget is future work.
        self._keys.update(keys)
        return self._launch(_worker, commands)

    def _launch(self, target, commands):
        self._check()
        if self.cleanup_blocked:
            raise BoundaryError('RECOVERY_WRITE_BLOCKED')
        self._active = True
        recv = send = process = None
        started = False
        launch_attempted = False
        try:
            ref = self._ref()
            recv, send = self._ctx.Pipe(duplex=False)
            process = self._ctx.Process(target=target, args=(ref, self._store._identity, self._gate, commands, send))
            launch_attempted = True
            process.start()
            started = True
            send.close()
            payload = None
            if recv.poll(30):
                try:
                    payload = recv.recv()
                except EOFError:
                    pass
            process.join(10)
            if process.is_alive():
                self._held = True
                process.terminate()
                process.join(10)
            if process.is_alive():
                # Cannot confirm writer exit: preserve active flag and handles.
                raise BoundaryError('WORKER_EXIT_UNCONFIRMED')
            if (process.exitcode == 0 and isinstance(payload, tuple) and
                    len(payload) == len(commands) and all(r.ok for r in payload)):
                return WorkerResult('COMPLETED', payload, process.exitcode)
            self._held = True
            return WorkerResult('HELD', payload if isinstance(payload, tuple) else (), process.exitcode)
        except BaseException:
            self._held = True
            raise
        finally:
            try:
                if process is not None and started and process.is_alive():
                    process.terminate()
                    process.join(10)
                alive = process is not None and started and process.is_alive()
                if process is not None and not alive:
                    process.close()
                # A failed start can be ambiguous on a platform. Do not
                # grant even observation when writer creation is unconfirmed.
                if not alive and (started or not launch_attempted):
                    self._active = False
            finally:
                if recv is not None:
                    recv.close()
                if send is not None:
                    send.close()

    def observe(self, key):
        """Read a historical command only; current workflow may remain held."""
        self._check()
        _token(key, 'CMD_')
        try:
            with self._gate.hold(_LEASE):
                store = _attach_owned(self._ref(), self._store._identity)
                def observe(sql):
                    _validate_history(store, sql)
                    found = store._historical(sql, key)
                    return None if found is None else found[1]
                result = store._db._run(observe, read_only=True)
                store._db._root.validate()
            if not result.ok:
                self._held = True
                return HistoryObservation(DbState.UNKNOWN, error=result.error or 'OBSERVATION_FAILED')
            if result.value is None:
                return HistoryObservation(DbState.UNKNOWN, error='COMMAND_EVIDENCE_NOT_FOUND')
            return HistoryObservation(DbState.APPLIED, result.value)
        except Exception as exc:
            self._held = True
            return HistoryObservation(DbState.UNKNOWN, error=str(exc) if isinstance(exc, BoundaryError) else type(exc).__name__)

    def cleanup(self):
        self._check()
        if self.cleanup_blocked:
            raise BoundaryError('RECOVERY_CLEANUP_BLOCKED')
        try:
            with self._gate.hold(_LEASE):
                self._store.cleanup()
            self._gate.cleanup()
        except BaseException:
            self._held = True
            raise
        self._removed = True
