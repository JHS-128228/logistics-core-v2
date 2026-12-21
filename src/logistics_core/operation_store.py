"""CORE-06B1: fixed synthetic plans, durable registry and atomic audit/evidence.

Only a newly owned disposable database. Single-shot submit/reconcile and a
bounded managed retry cycle. No arbitrary SQL, caller DB path or restart attach.
"""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import re
import time
import threading
import math
import uuid

from ._db_boundary import BoundaryError
from .database import DisposableDatabase, DbResult, DbState
from .identifiers import IdentifierKind, parse_identifier
from .retry import Budget, DB_RETRY_DELAYS
from .errors import Safety, Action, ErrorKind, ErrorFacts, classify
import sqlite3

_MAX = 2**63 - 1


def _canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def _token(value, prefix):
    if type(value) is not str or not re.fullmatch(prefix + r'[A-Z0-9_]{1,48}', value):
        raise ValueError('INVALID_SYNTHETIC_REFERENCE')


@dataclass(frozen=True, slots=True)
class SyntheticPlan:
    work_code: str
    step_key: str
    target: str
    expected_version: int
    value: int
    reason: str = 'SYNTHETIC_SET'
    evidence_ref: str = 'EVIDENCE_TEST'

    def __post_init__(self):
        if type(self.work_code) is not str or len(self.work_code) > 80 or parse_identifier(self.work_code).kind is not IdentifierKind.WORK:
            raise ValueError('INVALID_WORK_CODE')
        _token(self.step_key, 'STEP_')
        _token(self.target, 'ITEM_')
        _token(self.evidence_ref, 'EVIDENCE_')
        if self.reason != 'SYNTHETIC_SET' or type(self.reason) is not str:
            raise ValueError('INVALID_REASON')
        if type(self.expected_version) is not int or not 0 <= self.expected_version < _MAX:
            raise ValueError('INVALID_EXPECTED_VERSION')
        if type(self.value) is not int or not -_MAX-1 <= self.value <= _MAX:
            raise ValueError('INVALID_SYNTHETIC_VALUE')

    def canonical(self):
        return _canonical({'plan_version': 1, 'operation_kind': 'SYNTHETIC_SET',
                           'work_code': self.work_code, 'step_key': self.step_key,
                           'target': self.target, 'expected_version': self.expected_version,
                           'value': self.value, 'reason': self.reason, 'evidence_ref': self.evidence_ref})


class OperationStatus(str, Enum):
    APPLIED = 'APPLIED'
    NOT_APPLIED = 'NOT_APPLIED'
    UNKNOWN = 'UNKNOWN'
    HELD = 'HELD'
    CONFLICT = 'CONFLICT'


@dataclass(frozen=True, slots=True)
class AppliedEvidence:
    operation_id: str
    plan_sha256: str
    changed: bool
    before_value: int | None
    before_version: int
    after_value: int
    after_version: int


@dataclass(frozen=True, slots=True)
class OperationResult:
    status: OperationStatus
    operation_id: str | None = None
    evidence: AppliedEvidence | None = None
    existing: bool = False
    reason: str | None = None
    registration: DbResult | None = None
    application: DbResult | None = None
    observation: DbResult | None = None
    reconciled: bool = False

    @property
    def ok(self):
        return self.status is OperationStatus.APPLIED and not self.reason and all(
            r is None or r.ok or (self.reconciled and r.state is DbState.UNKNOWN
                                  and r.failure_stage == "COMMIT" and not r.cleanup_errors
                                  and not r.rollback_error)
            for r in (self.registration, self.application, self.observation))



@dataclass(frozen=True, slots=True)
class CycleAttempt:
    phase: str
    number: int
    result: DbResult


@dataclass(frozen=True, slots=True)
class CycleResult:
    result: OperationResult
    attempts: tuple[CycleAttempt, ...]
    stop_reason: str
    log_error: str | None = None

    @property
    def ok(self):
        return self.result.ok and self.log_error is None


def _applied_evidence(plan, op, digest, state, result, result_digest, applied_at, audit):
    try:
        if state != 'APPLIED' or _digest(result) != result_digest:
            raise ValueError
        body = json.loads(result)
        if set(body) != {'before_value','before_version','after_value','after_version','changed'} or _canonical(body) != result:
            raise ValueError
        b, bv, a, av, changed = (body[k] for k in ('before_value','before_version','after_value','after_version','changed'))
        if type(bv) is not int or type(av) is not int or type(a) is not int or type(changed) is not bool or (b is not None and type(b) is not int):
            raise ValueError
        if bv != plan.expected_version or a != plan.value or (b is None) != (bv == 0) or changed != (b != a) or av != bv + int(changed):
            raise ValueError
        expected_audit = [(1,'SYNTHETIC_ITEM',plan.target,_canonical({'value':b,'version':bv}),_canonical({'value':a,'version':av}),plan.reason,plan.evidence_ref,applied_at)] if changed else []
        if audit != expected_audit:
            raise ValueError
    except (TypeError, ValueError, KeyError):
        raise BoundaryError('APPLIED_EVIDENCE_MISMATCH') from None
    return op, AppliedEvidence(op,digest,changed,b,bv,a,av)


_SCHEMA = (
    'CREATE TABLE db_identity (singleton INTEGER PRIMARY KEY CHECK(singleton=1), identity TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation>0)) STRICT',
    '''CREATE TABLE operation_registry (
        operation_id TEXT PRIMARY KEY, work_code TEXT NOT NULL, step_key TEXT NOT NULL,
        sequence_no INTEGER NOT NULL CHECK(sequence_no>0), operation_kind TEXT NOT NULL CHECK(operation_kind='SYNTHETIC_SET'),
        plan_version INTEGER NOT NULL CHECK(plan_version=1), plan_json TEXT NOT NULL, plan_sha256 TEXT NOT NULL CHECK(length(plan_sha256)=64),
        state TEXT NOT NULL CHECK(state IN ('REGISTERED','APPLIED')), registered_at TEXT NOT NULL,
        applied_at TEXT, result_json TEXT, result_sha256 TEXT,
        UNIQUE(work_code,step_key), UNIQUE(work_code,sequence_no),
        CHECK((state='REGISTERED' AND applied_at IS NULL AND result_json IS NULL AND result_sha256 IS NULL)
           OR (state='APPLIED' AND applied_at IS NOT NULL AND result_json IS NOT NULL AND result_sha256 IS NOT NULL AND length(result_sha256)=64))) STRICT''',
    'CREATE TABLE synthetic_item (target TEXT PRIMARY KEY, value INTEGER NOT NULL, version INTEGER NOT NULL CHECK(version>0)) STRICT',
    '''CREATE TABLE audit_trail (
        audit_id INTEGER PRIMARY KEY, operation_id TEXT NOT NULL REFERENCES operation_registry(operation_id),
        event_no INTEGER NOT NULL CHECK(event_no=1), target_kind TEXT NOT NULL CHECK(target_kind='SYNTHETIC_ITEM'), target_ref TEXT NOT NULL,
        before_json TEXT NOT NULL, after_json TEXT NOT NULL, reason TEXT NOT NULL, evidence_ref TEXT NOT NULL,
        recorded_at TEXT NOT NULL, UNIQUE(operation_id,event_no)) STRICT''',
)


class OperationStore:
    """Trusted owner of one synthetic DB; all business SQL is fixed internally."""
    def __init__(self):
        self._db = DisposableDatabase()
        self._identity = uuid.uuid4().hex
        self._ready = False
        self._init_attempted = False
        self._seen = {}
        self._results = {}
        self._pending = set()
        self._integrity_hold = False
        self._cycles = {}
        self._uncertain = None
        self._managed_results = {}
        self._managed_active = False

    @property
    def path(self):
        return self._db.path

    @property
    def cleanup_blocked(self):
        return self._db.cleanup_blocked or self._integrity_hold or bool(self._pending)

    def initialize(self):
        self._db._check_owner()
        if self._init_attempted:
            raise BoundaryError('INITIALIZATION_ALREADY_ATTEMPTED')
        self._init_attempted = True
        def create(sql):
            for ddl in _SCHEMA:
                sql.execute(ddl)
            sql.execute('INSERT INTO db_identity VALUES(1,?,1)', (self._identity,))
        result = self._db._run(create)
        self._ready = result.ok
        return result

    def _check(self):
        self._db._check_owner()
        if not self._ready or self._integrity_hold:
            raise BoundaryError('OPERATION_STORE_BLOCKED')

    def _identity_check(self, sql):
        if sql.execute('SELECT singleton,identity,generation FROM db_identity')[0] != [(1,self._identity,1)]:
            raise BoundaryError('DB_IDENTITY_MISMATCH')

    @staticmethod
    def _plan(plan):
        if type(plan) is not SyntheticPlan:
            raise ValueError('INVALID_SYNTHETIC_PLAN')
        text = plan.canonical()
        data = json.loads(text)
        del data['plan_version']; del data['operation_kind']
        frozen = SyntheticPlan(**data)
        return frozen, text, _digest(text)

    def _row(self, sql, plan, text, digest):
        self._identity_check(sql)
        rows = sql.execute('SELECT operation_id,sequence_no,plan_json,plan_sha256,state,result_json,result_sha256,applied_at FROM operation_registry WHERE work_code=? AND step_key=?', (plan.work_code,plan.step_key))[0]
        if not rows:
            return None
        op, seq, saved, saved_digest, state, result, result_digest, applied_at = rows[0]
        if op != f'{plan.work_code}-D{seq:03d}' or _digest(saved) != saved_digest:
            raise BoundaryError('REGISTRY_INTEGRITY_ERROR')
        if saved != text or saved_digest != digest:
            raise BoundaryError('PLAN_CONFLICT')
        audit = sql.execute('SELECT event_no,target_kind,target_ref,before_json,after_json,reason,evidence_ref,recorded_at FROM audit_trail WHERE operation_id=? ORDER BY event_no', (op,))[0]
        if state == 'REGISTERED':
            if audit or result is not None or result_digest is not None or applied_at is not None:
                raise BoundaryError('REGISTRY_INTEGRITY_ERROR')
            return op, None
        return _applied_evidence(plan,op,digest,state,result,result_digest,applied_at,audit)

    @staticmethod
    def _status(result):
        if result.error == 'PLAN_CONFLICT':
            return OperationStatus.CONFLICT
        if result.state is DbState.UNKNOWN or result.error in ('REGISTRY_INTEGRITY_ERROR','APPLIED_EVIDENCE_MISMATCH','DB_IDENTITY_MISMATCH','REGISTRATION_MISSING'):
            return OperationStatus.UNKNOWN
        return OperationStatus.NOT_APPLIED

    def _hold_if_integrity(self, result):
        if self._status(result) is OperationStatus.UNKNOWN:
            self._integrity_hold = True

    def inspect(self, plan):
        """Read-only verification. Not a recovery path for a blocked DB."""
        if self._managed_active:
            raise BoundaryError('DB_ACCESS_BLOCKED')
        self._check()
        plan,text,digest = self._plan(plan)
        result = self._db._run(lambda sql: self._row(sql,plan,text,digest),read_only=True)
        self._hold_if_integrity(result)
        if not result.ok:
            # A read error is not proof of non-application.
            if result.state is DbState.APPLIED and result.value and result.value[1] is not None:
                op,ev = result.value
                return OperationResult(OperationStatus.APPLIED,op,ev,True,'OBSERVATION_CLEANUP_ERROR',observation=result)
            if result.error != 'PLAN_CONFLICT':
                self._integrity_hold = True
            return OperationResult(OperationStatus.CONFLICT if result.error == 'PLAN_CONFLICT' else OperationStatus.UNKNOWN,reason=result.error or 'OBSERVATION_FAILED',observation=result)
        if result.value is None:
            prior = self._results.get((plan.work_code,plan.step_key))
            if prior is not None and prior.operation_id is not None:
                self._integrity_hold = True
                return OperationResult(OperationStatus.UNKNOWN,prior.operation_id,reason='REGISTRATION_MISSING',observation=result)
            return OperationResult(OperationStatus.HELD,reason='REGISTRATION_NOT_FOUND',observation=result)
        op,ev = result.value
        prior = self._results.get((plan.work_code,plan.step_key))
        if prior is not None and prior.operation_id is not None and (
            op != prior.operation_id or (prior.evidence is not None and ev != prior.evidence)
        ):
            self._integrity_hold = True
            return OperationResult(OperationStatus.UNKNOWN,prior.operation_id,reason='APPLIED_EVIDENCE_MISMATCH',observation=result)
        return OperationResult(OperationStatus.APPLIED if ev else OperationStatus.HELD,op,ev,True,None if ev else 'REGISTERED_NOT_REPLAYED',observation=result)

    def submit(self, plan):
        if self._managed_active:
            raise BoundaryError('DB_ACCESS_BLOCKED')
        self._check()
        plan,text,digest = self._plan(plan)
        key = (plan.work_code,plan.step_key)
        if key in self._seen:
            if self._seen[key] != digest:
                return OperationResult(OperationStatus.CONFLICT,reason='PLAN_CONFLICT')
            # No new write budget on reentry, even when the first registration failed.
            prior = self._results.get(key)
            if prior is None or not prior.ok:
                return prior if prior is not None else OperationResult(OperationStatus.HELD,reason='PREVIOUS_EXECUTION_INTERRUPTED')
            return self.inspect(plan)
        self._seen[key] = digest
        # Synthetic-only bound: at most registration, application and one
        # observation. A later increment may add bounded write retries.
        try:
            budget = Budget(time.monotonic() + 60.0, 0, 3)
        except Exception:
            result = OperationResult(OperationStatus.HELD,reason='CLOCK_DEPENDENCY_ERROR')
            self._results[key] = result
            return result
        self._cycles[key] = budget
        result = self._submit_once(plan,text,digest,budget)
        self._results[key] = result
        ticket = self._db._commit_ticket
        failed = result.application or result.registration
        if (result.status is OperationStatus.UNKNOWN and ticket is not None
                and ticket[0] is failed):
            self._uncertain = (key,digest,ticket)
        return result

    @staticmethod
    def _consume(budget):
        try:
            now = time.monotonic()
            if not math.isfinite(now):
                return 'CLOCK_DEPENDENCY_ERROR'
        except Exception:
            return 'CLOCK_DEPENDENCY_ERROR'
        if now >= budget.deadline:
            return 'DEADLINE'
        if budget.local_remaining == 0:
            return 'ATTEMPT_BUDGET'
        budget.consume(Safety.LOCAL_REPLAY_SAFE)
        return None

    def _register_action(self,plan,text,digest):
        def register(sql):
            old = self._row(sql,plan,text,digest)
            if old is not None:
                return old[0],False,old[1]
            seq = sql.execute('SELECT COALESCE(MAX(sequence_no),0) FROM operation_registry WHERE work_code=?',(plan.work_code,))[0][0][0] + 1
            if seq > _MAX:
                raise BoundaryError('DB_OPERATION_SEQUENCE_EXHAUSTED')
            op = f'{plan.work_code}-D{seq:03d}'
            sql.execute('INSERT INTO operation_registry(operation_id,work_code,step_key,sequence_no,operation_kind,plan_version,plan_json,plan_sha256,state,registered_at) VALUES(?,?,?,?,\'SYNTHETIC_SET\',1,?,?,\'REGISTERED\',?)',(op,plan.work_code,plan.step_key,seq,text,digest,_now()))
            return op,True,None

        return register

    def _apply_action(self,plan,text,digest,op):
        def apply(sql):
            registered = self._row(sql,plan,text,digest)
            if registered is None or registered[0] != op:
                raise BoundaryError('REGISTRATION_MISSING')
            if registered[1] is not None:
                return registered[1],True
            rows = sql.execute('SELECT value,version FROM synthetic_item WHERE target=?',(plan.target,))[0]
            b,bv = rows[0] if rows else (None,0)
            if bv != plan.expected_version:
                raise BoundaryError('STALE_VERSION')
            changed = b != plan.value
            av = bv + int(changed)
            at = _now()
            if changed:
                if rows:
                    count = sql.execute('UPDATE synthetic_item SET value=?,version=? WHERE target=? AND version=?',(plan.value,av,plan.target,bv))[1]
                else:
                    count = sql.execute('INSERT INTO synthetic_item VALUES(?,?,?)',(plan.target,plan.value,av))[1]
                if count != 1:
                    raise BoundaryError('UNEXPECTED_ROWCOUNT')
                if sql.execute('SELECT value,version FROM synthetic_item WHERE target=?',(plan.target,))[0] != [(plan.value,av)]:
                    raise BoundaryError('UNEXPECTED_POST_STATE')
                sql.execute('INSERT INTO audit_trail(operation_id,event_no,target_kind,target_ref,before_json,after_json,reason,evidence_ref,recorded_at) VALUES(?,1,\'SYNTHETIC_ITEM\',?,?,?,?,?,?)',(op,plan.target,_canonical({'value':b,'version':bv}),_canonical({'value':plan.value,'version':av}),plan.reason,plan.evidence_ref,at))
            body = _canonical({'before_value':b,'before_version':bv,'after_value':plan.value,'after_version':av,'changed':changed})
            if sql.execute("UPDATE operation_registry SET state='APPLIED',applied_at=?,result_json=?,result_sha256=? WHERE operation_id=? AND state='REGISTERED'",(at,body,_digest(body),op))[1] != 1:
                raise BoundaryError('UNEXPECTED_ROWCOUNT')
            # Verify actual recorded evidence before commit, not only row counts.
            recorded = self._row(sql,plan,text,digest)
            if recorded is None or recorded[0] != op or recorded[1] is None:
                raise BoundaryError('APPLIED_EVIDENCE_MISMATCH')
            return recorded[1],False

        return apply

    def _submit_once(self,plan,text,digest,budget):
        stop = self._consume(budget)
        if stop:
            return OperationResult(OperationStatus.HELD,reason=stop)
        reg = self._db._run(self._register_action(plan,text,digest))
        self._hold_if_integrity(reg)
        if not reg.ok:
            if reg.state is DbState.APPLIED and reg.value:
                op,new,ev = reg.value
                if ev is None:
                    self._pending.add(op)
                return OperationResult(OperationStatus.APPLIED if ev else OperationStatus.HELD,op,ev,not new,'REGISTRATION_CLEANUP_ERROR',registration=reg)
            return OperationResult(self._status(reg),reason=reg.error or 'REGISTRATION_FAILED',registration=reg)
        op,new,ev = reg.value
        if ev is None:
            self._pending.add(op)
        if not new:
            return OperationResult(OperationStatus.APPLIED if ev else OperationStatus.HELD,op,ev,True,None if ev else 'REGISTERED_NOT_REPLAYED',registration=reg)

        stop = self._consume(budget)
        if stop:
            return OperationResult(OperationStatus.HELD,op,reason=stop,registration=reg)
        applied = self._db._run(self._apply_action(plan,text,digest,op))
        self._hold_if_integrity(applied)
        if applied.state is DbState.APPLIED and applied.value:
            ev,existing = applied.value
            self._pending.discard(op)
            return OperationResult(OperationStatus.APPLIED,op,ev,existing,None if applied.ok else 'APPLICATION_CLEANUP_ERROR',registration=reg,application=applied)
        return OperationResult(self._status(applied),op,reason=applied.error or 'APPLICATION_FAILED',registration=reg,application=applied)

    def reconcile(self, plan):
        """One bounded evidence observation; never apply or register a plan.

        Only an uncertain COMMIT of this store, with confirmed writer closure,
        can enter this path. The prior result is retained as evidence.
        """
        if (threading.get_ident() != self._db._thread or self._db._busy
                or self._db._removed or not self._ready):
            raise BoundaryError('DB_RECONCILIATION_BLOCKED')
        plan,text,digest = self._plan(plan)
        key = (plan.work_code,plan.step_key)
        context = self._uncertain
        if context is None:
            raise BoundaryError('DB_RECONCILIATION_BLOCKED')
        if context[:2] != (key,digest):
            raise BoundaryError('DB_RECONCILIATION_PLAN_MISMATCH')
        self._uncertain = None  # consume before clock, SQL or logging
        prior = self._results[key]
        ticket = context[2]
        failed, expected, rolled_back = ticket
        stop = self._consume(self._cycles[key])
        if stop:
            result = replace(prior,reason=stop)
            self._results[key] = result
            return result

        def observe(sql):
            if sql.execute('PRAGMA quick_check')[0] != [('ok',)] or sql.execute('PRAGMA foreign_key_check')[0]:
                raise BoundaryError('DB_INTEGRITY_CHECK_FAILED')
            row = self._row(sql,plan,text,digest)
            if prior.application is not None:
                evidence, existing = expected
                if not rolled_back and row == (prior.operation_id,evidence):
                    # This owner was blocked immediately after COMMIT. For a
                    # fresh application, no later legitimate write occurred.
                    # An existing historical result need not match today's row.
                    actual = sql.execute('SELECT value,version FROM synthetic_item WHERE target=?',(plan.target,))[0]
                    if existing or actual == [(evidence.after_value,evidence.after_version)]:
                        return 'APPLIED', row
                if (rolled_back and row == (prior.operation_id,None)
                        and evidence.operation_id == prior.operation_id):
                    actual = sql.execute('SELECT value,version FROM synthetic_item WHERE target=?',(plan.target,))[0]
                    before = [] if evidence.before_version == 0 else [(evidence.before_value,evidence.before_version)]
                    if actual == before:
                        return 'NOT_APPLIED', row
            else:
                op,new,ev = expected
                if (not rolled_back or not new) and row == (op,ev):
                    return ('APPLIED' if ev is not None else 'REGISTERED'), row
            raise BoundaryError('RECONCILIATION_EVIDENCE_UNCONFIRMED')

        observation = self._db._run(observe,_reconcile_ticket=ticket)
        if not observation.ok:
            result = replace(prior,reason=observation.error or 'OBSERVATION_CLEANUP_ERROR',observation=observation)
        else:
            outcome,(op,ev) = observation.value
            try:
                self._db._accept_reconciliation(observation)
            except Exception as exc:
                result = replace(prior,reason=str(exc) if isinstance(exc,BoundaryError) else type(exc).__name__,observation=observation)
            else:
                self._integrity_hold = False
                if outcome == 'APPLIED':
                    self._pending.discard(op)
                    result = OperationResult(OperationStatus.APPLIED,op,ev,True,
                                             registration=prior.registration,application=prior.application,
                                             observation=observation,reconciled=True)
                else:
                    self._pending.add(op)
                    result = OperationResult(OperationStatus.NOT_APPLIED if outcome == 'NOT_APPLIED' else OperationStatus.HELD,
                                             op,reason='RECONCILED_NOT_REPLAYED',registration=prior.registration,
                                             application=prior.application,observation=observation,reconciled=True)
        self._results[key] = result
        return result

    def _remember_cycle(self, key, report):
        self._results[key] = report.result
        self._managed_results[key] = report
        return report

    def submit_with_retry(self, plan, *, event_log=None, cancel_event=None):
        """Managed synthetic cycle. One budget across registration/apply/observation.

        The legacy submit/reconcile path remains single-shot. No restart attach,
        callbacks executing business SQL, or automatic budget replenishment.
        """
        from .event_log import EventLog, LogError
        from .paths import PathMode
        if (threading.get_ident() != self._db._thread or self._managed_active
                or self._db._removed or self._db._busy):
            raise BoundaryError('DB_ACCESS_BLOCKED')
        plan,text,digest = self._plan(plan)
        if event_log is not None and (type(event_log) is not EventLog or
                event_log.work_code != plan.work_code or event_log.layout.mode is not PathMode.TEST
                or any(part.casefold() == 'companydata' for part in event_log.layout.root.parts)):
            raise ValueError('INVALID_DB_LOG_CONTEXT')
        if cancel_event is not None and type(cancel_event) is not threading.Event:
            raise ValueError('INVALID_CANCEL_EVENT')
        key = (plan.work_code,plan.step_key)
        if key in self._seen:
            if self._seen[key] != digest:
                return CycleResult(OperationResult(OperationStatus.CONFLICT,reason='PLAN_CONFLICT'),(), 'PLAN_CONFLICT')
            cached = self._managed_results.get(key)
            if cached is not None:
                if cached.result.ok and (self._db.cleanup_blocked or self._integrity_hold):
                    raise BoundaryError('OPERATION_STORE_BLOCKED')
                return cached
            return CycleResult(OperationResult(OperationStatus.HELD,reason='PREVIOUS_CYCLE_NOT_REPLAYED'),(), 'PREVIOUS_CYCLE_NOT_REPLAYED')
        self._check()
        self._seen[key] = digest
        self._managed_active = True
        try:
            try:
                budget = Budget(time.monotonic()+60.0,0,9)
            except Exception:
                report = CycleResult(OperationResult(OperationStatus.HELD,reason='CLOCK_DEPENDENCY_ERROR'),(), 'CLOCK_DEPENDENCY_ERROR')
            except BaseException:
                self._remember_cycle(key, CycleResult(OperationResult(OperationStatus.HELD,reason='DB_EXECUTION_INTERRUPTED'),(), 'DB_EXECUTION_INTERRUPTED'))
                raise
            else:
                self._cycles[key] = budget
                report = self._execute_cycle(plan,text,digest,key,budget,cancel_event)
            # Cache the DB outcome before attempting any fallible logging.
            self._remember_cycle(key,report)
            if event_log is not None:
                try:
                    event_log.db_cycle(report)
                except BaseException as exc:
                    report = replace(report,log_error=exc.code if isinstance(exc,LogError) else 'DB_LOG_FAILED')
                    self._managed_results[key] = report
                    if not isinstance(exc,Exception):
                        raise
            return report
        finally:
            self._managed_active = False

    def _execute_cycle(self,plan,text,digest,key,budget,cancel_event):
        attempts = []
        op = None
        reg = app = obs = None
        reconciled = False

        def finish(status, reason, ev=None, existing=False):
            result = OperationResult(status,op,ev,existing, None if status is OperationStatus.APPLIED and reason == 'SUCCESS' else reason,
                                     reg,app,obs,reconciled)
            return self._remember_cycle(key,CycleResult(result,tuple(attempts),reason))

        def cancellation():
            try:
                return 'CANCELLED' if cancel_event is not None and cancel_event.is_set() else None
            except Exception:
                return 'CANCEL_DEPENDENCY_ERROR'

        def control():
            return cancellation() or self._consume(budget)

        def record(phase, number, r):
            nonlocal op, reg, app, obs, reconciled
            attempts.append(CycleAttempt(phase,number,r))
            if phase == 'REGISTER':
                reg = r
            else:
                app = r
            self._hold_if_integrity(r)
            if self._status(r) is OperationStatus.UNKNOWN:
                obs, reconciled = None, False
            if r.state is DbState.APPLIED and r.value is not None:
                if phase == 'REGISTER':
                    op,new,ev = r.value
                    if ev is None:
                        self._pending.add(op)
                    return finish(OperationStatus.APPLIED if ev else OperationStatus.HELD,
                                  'REGISTRATION_CLEANUP_ERROR' if not r.ok else
                                  'SUCCESS' if ev else 'REGISTERED_NOT_REPLAYED',ev,
                                  not new if ev is not None or not r.ok else False)
                else:
                    ev,existing = r.value
                    self._pending.discard(op)
                    return finish(OperationStatus.APPLIED,'SUCCESS' if r.ok else 'APPLICATION_CLEANUP_ERROR',ev,existing)
            return finish(self._status(r),r.error or 'NOT_RETRYABLE')

        def run_phase(phase,number,action):
            before = self._db.last_result
            try:
                r = self._db._run(action)
            except BaseException:
                # _run publishes last_result after explicit connection cleanup,
                # even when it propagates KeyboardInterrupt/SystemExit.
                fresh = self._db.last_result
                if fresh is not None and fresh is not before:
                    record(phase,number,fresh)
                raise
            return r,record(phase,number,r)

        def delay(number):
            # Same DB_RETRY policy: wait 1s then 2s, no new local budget.
            seconds = DB_RETRY_DELAYS[number-1]
            try:
                remaining = budget.deadline-time.monotonic()
                if not math.isfinite(remaining):
                    return 'CLOCK_DEPENDENCY_ERROR'
            except Exception:
                return 'CLOCK_DEPENDENCY_ERROR'
            if remaining <= seconds:
                return 'DEADLINE_BEFORE_WAIT'
            if budget.local_remaining == 0:
                return 'ATTEMPT_BUDGET'
            try:
                if cancel_event is not None:
                    if cancel_event.wait(seconds):
                        return 'CANCELLED_DURING_WAIT'
                else:
                    time.sleep(seconds)
            except Exception:
                return 'WAIT_DEPENDENCY_ERROR'
            return None

        def busy(result, confirmed):
            code = result.sqlite_code
            return (not result.cleanup_errors and not result.rollback_error and
                    type(code) is int and code & 255 in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)
                    and classify(ErrorFacts(ErrorKind.DB_BUSY,replay_safe=confirmed),
                                 Safety.LOCAL_REPLAY_SAFE).action is Action.RETRY)

        try:
            for phase in ('REGISTER','APPLY'):
                for number in range(1,len(DB_RETRY_DELAYS)+2):
                    stop = control()
                    if stop:
                        return finish(OperationStatus.HELD,stop)
                    action = self._register_action(plan,text,digest) if phase == 'REGISTER' else self._apply_action(plan,text,digest,op)
                    r,progress = run_phase(phase,number,action)
                    if r.state is DbState.APPLIED and r.value is not None:
                        if phase == 'REGISTER' and r.ok and r.value[1] and r.value[2] is None:
                            break  # new registration, first application only
                        return progress
                    confirmed = r.nonapply_confirmed
                    if r.state is DbState.UNKNOWN:
                        ticket = self._db._commit_ticket
                        if ticket is None or ticket[0] is not r:
                            return finish(OperationStatus.UNKNOWN,r.error or 'COMMIT_UNKNOWN')
                        stop = cancellation()
                        if stop:
                            return finish(OperationStatus.UNKNOWN,stop)
                        if sum(a.phase == 'OBSERVE' for a in attempts) >= 3:
                            return finish(OperationStatus.UNKNOWN,'OBSERVATION_LIMIT')
                        # A fresh uncertainty must not inherit the previous
                        # observation's success or be counted as its DB entry.
                        self._uncertain = (key,digest,ticket)
                        before = self._db.last_result
                        try:
                            observed = self.reconcile(plan)
                        except BaseException:
                            fresh = self._db.last_result
                            if fresh is not None and fresh is not before:
                                obs = fresh
                                attempts.append(CycleAttempt('OBSERVE',sum(a.phase == 'OBSERVE' for a in attempts)+1,obs))
                            published = self._results[key]
                            if (fresh is not before and published.reconciled
                                    and published.observation is fresh
                                    and not self._db.cleanup_blocked and not self._integrity_hold):
                                op, reconciled = published.operation_id, True
                                finish(published.status,'DB_EXECUTION_INTERRUPTED',published.evidence,published.existing)
                            else:
                                # SQL completion alone is not accepted evidence.
                                self._db._blocked = True
                                self._integrity_hold = True
                                finish(OperationStatus.UNKNOWN,'DB_EXECUTION_INTERRUPTED')
                            raise
                        if observed.observation is not None:
                            obs = observed.observation
                            attempts.append(CycleAttempt('OBSERVE',sum(a.phase == 'OBSERVE' for a in attempts)+1,obs))
                        if not observed.reconciled:
                            return finish(OperationStatus.UNKNOWN,observed.reason or 'COMMIT_UNKNOWN')
                        reconciled = True
                        op = observed.operation_id
                        finish(observed.status,observed.reason or 'SUCCESS',observed.evidence,observed.existing)
                        if observed.status is OperationStatus.APPLIED:
                            return finish(OperationStatus.APPLIED,'SUCCESS',observed.evidence,True)
                        if phase == 'REGISTER' and observed.status is OperationStatus.HELD and op is not None:
                            # The exact registration is confirmed, first application only.
                            break
                        confirmed = observed.status is OperationStatus.NOT_APPLIED
                    if not busy(r,confirmed) or self._db.cleanup_blocked or self._integrity_hold:
                        status = self._status(r) if not confirmed else OperationStatus.NOT_APPLIED
                        return finish(status,'DB_BUSY' if type(r.sqlite_code) is int and r.sqlite_code & 255 in (5,6) else r.error or 'NOT_RETRYABLE')
                    if number == len(DB_RETRY_DELAYS)+1:
                        return finish(OperationStatus.NOT_APPLIED,'MAX_ATTEMPTS')
                    stop = delay(number)
                    if stop:
                        return finish(OperationStatus.NOT_APPLIED,stop)
            raise AssertionError('UNREACHABLE_CYCLE')
        except BaseException:
            self._uncertain = None  # no new observation or write permission
            prior = self._managed_results.get(key)
            if prior is None:
                finish(OperationStatus.HELD,'DB_EXECUTION_INTERRUPTED')
            else:
                self._remember_cycle(key,replace(prior,
                    result=replace(prior.result,reason='DB_EXECUTION_INTERRUPTED'),
                    stop_reason='DB_EXECUTION_INTERRUPTED'))
            raise

    def cleanup(self):
        if self._managed_active:
            raise BoundaryError('DB_ACCESS_BLOCKED')
        self._db._check_owner()
        if self._integrity_hold:
            raise BoundaryError('OPERATION_STORE_BLOCKED')
        if self._pending:
            raise BoundaryError('UNRESOLVED_OPERATION')
        if self._ready:
            def check(sql):
                self._identity_check(sql)
                return sql.execute("SELECT COUNT(*) FROM operation_registry WHERE state='REGISTERED'")[0][0][0]
            result = self._db._run(check,read_only=True)
            if not result.ok:
                self._integrity_hold = True
                raise BoundaryError('CLEANUP_STATE_UNVERIFIED')
            if result.value:
                raise BoundaryError('UNRESOLVED_OPERATION')
        self._db.cleanup()
