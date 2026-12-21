"""Bounded synchronous retry for one logical operation, with explicit shared budget.

Callbacks perform one attempt, not a workflow. One budget is owned by one
execution thread; actual multi-request verification accounting belongs to the
future adapter. No network, disk, credential, or database access here.
"""
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from enum import Enum
import math
import random
import time
from threading import Lock
from typing import Callable, Generic, Optional, Tuple, TypeVar

from .errors import Action, ErrorDecision, ErrorFacts, ErrorKind, Safety, classify

T = TypeVar('T')


class RetryPolicy(str, Enum):
    READ_RETRY = 'READ_RETRY'
    DETAIL_RETRY = 'DETAIL_RETRY'
    AUTH_RETRY = 'AUTH_RETRY'
    VERIFY_RETRY = 'VERIFY_RETRY'
    FILE_RETRY = 'FILE_RETRY'
    DB_RETRY = 'DB_RETRY'
    EXPORT_RETRY = 'EXPORT_RETRY'
    NO_REPLAY = 'NO_REPLAY'


DB_RETRY_DELAYS = (1, 2)


_POLICIES = {
    RetryPolicy.READ_RETRY: (Safety.READ, (1,)),
    RetryPolicy.DETAIL_RETRY: (Safety.READ, (1,)),
    RetryPolicy.AUTH_RETRY: (Safety.AUTH, (1, 2)),
    RetryPolicy.VERIFY_RETRY: (Safety.READ, (1, 2, 4, 8)),
    RetryPolicy.FILE_RETRY: (Safety.LOCAL_REPLAY_SAFE, (1, 2)),
    RetryPolicy.DB_RETRY: (Safety.LOCAL_REPLAY_SAFE, DB_RETRY_DELAYS),
    RetryPolicy.EXPORT_RETRY: (Safety.LOCAL_REPLAY_SAFE, (1, 2)),
    RetryPolicy.NO_REPLAY: (Safety.EXTERNAL_MUTATION, ()),
}


CLOCK_DEPENDENCY_ERROR = 'CLOCK_DEPENDENCY_ERROR'
CANCEL_DEPENDENCY_ERROR = 'CANCEL_DEPENDENCY_ERROR'
DELAY_DEPENDENCY_ERROR = 'DELAY_DEPENDENCY_ERROR'
WAIT_DEPENDENCY_ERROR = 'WAIT_DEPENDENCY_ERROR'
CONTROL_FAILURE_CODES = frozenset((CLOCK_DEPENDENCY_ERROR, CANCEL_DEPENDENCY_ERROR,
                                   DELAY_DEPENDENCY_ERROR, WAIT_DEPENDENCY_ERROR))
# Closed result vocabulary for the raw-store FILE_RETRY contract. Shared by
# the storage log consumer; no exception text may be admitted as a reason.
FILE_RETRY_STOP_REASONS = CONTROL_FAILURE_CODES | frozenset((
    'SUCCESS', 'NESTED_RETRY', 'POLICY_SAFETY_MISMATCH', 'ATTEMPT_RECORD_FAILED',
    'CANCELLED', 'DEADLINE', 'ATTEMPT_BUDGET', 'MAX_ATTEMPTS',
    'DEADLINE_BEFORE_WAIT', 'CANCELLED_DURING_WAIT', 'NOT_RETRYABLE',
    'PUBLISH_UNCERTAIN',
))


class Status(str, Enum):
    SUCCEEDED = 'SUCCEEDED'
    FAILED = 'FAILED'
    BLOCKED = 'BLOCKED'
    CANCELLED = 'CANCELLED'
    VERIFY_REQUIRED = 'VERIFY_REQUIRED'
    COMMIT_CHECK_REQUIRED = 'COMMIT_CHECK_REQUIRED'


@dataclass(frozen=True)
class OperationContext:
    work_code: str
    execution_code: str
    request_ref: str
    safety: Safety
    # Internal refresh records share the parent request, but have a separate role.
    auth_parent_ref: Optional[str] = None


@dataclass
class Budget:
    """Absolute monotonic deadline and separate remaining attempt counters.

    Network counts callback entries, including auth, not hidden HTTP calls.
    Pass the same instance across sequential operations in one workflow.
    """
    deadline: float
    network_remaining: int
    local_remaining: int

    def __post_init__(self):
        if not math.isfinite(self.deadline):
            raise ValueError('FINITE_DEADLINE_REQUIRED')
        for count in (self.network_remaining, self.local_remaining):
            if type(count) is not int or count < 0:
                raise ValueError('INVALID_ATTEMPT_BUDGET')

    def remaining(self, safety):
        return self.local_remaining if safety is Safety.LOCAL_REPLAY_SAFE else self.network_remaining

    def consume(self, safety):
        if self.remaining(safety) <= 0:
            raise ValueError('ATTEMPT_BUDGET_EXHAUSTED')
        if safety is Safety.LOCAL_REPLAY_SAFE:
            self.local_remaining -= 1
        else:
            self.network_remaining -= 1


@dataclass(frozen=True)
class AttemptOutcome(Generic[T]):
    success: bool
    value: Optional[T] = field(default=None, repr=False)
    error: Optional[ErrorFacts] = field(default=None, repr=False)
    raw_ref: Optional[str] = field(default=None, repr=False)
    verified_refs: Tuple[str, ...] = field(default=(), repr=False)
    unresolved_refs: Tuple[str, ...] = field(default=(), repr=False)

    @classmethod
    def ok(cls, value=None, **refs):
        return cls(True, value=value, **refs)

    @classmethod
    def fail(cls, error, **refs):
        return cls(False, error=error, **refs)


@dataclass(frozen=True)
class AttemptRecord:
    context: OperationContext
    policy: RetryPolicy
    number: int
    success: bool
    decision: Optional[ErrorDecision] = None
    raw_ref: Optional[str] = field(default=None, repr=False)
    verified_refs: Tuple[str, ...] = field(default=(), repr=False)
    unresolved_refs: Tuple[str, ...] = field(default=(), repr=False)
    delay: float = 0
    diagnostic: Optional[str] = None


@dataclass(frozen=True)
class RetryResult(Generic[T]):
    status: Status
    stop_reason: str
    attempts: Tuple[AttemptRecord, ...] = ()
    auth_attempts: Tuple[AttemptRecord, ...] = ()
    # May be present even when status is BLOCKED/VERIFY_REQUIRED/
    # COMMIT_CHECK_REQUIRED: completed operation, failed attempt recording.
    # The final attempt.success distinguishes a successful None from no result.
    value: Optional[T] = field(default=None, repr=False)
    last_error: Optional[ErrorDecision] = None


def _utc_now():
    return datetime.now(timezone.utc)


def _not_cancelled():
    return False


@dataclass(frozen=True)
class Dependencies:
    monotonic: Callable[[], float] = time.monotonic
    utc_now: Callable[[], datetime] = _utc_now
    # A cancellation-aware wait (e.g. Event.wait) returns True if interrupted.
    wait: Callable[[float], Optional[bool]] = time.sleep
    cancelled: Callable[[], bool] = _not_cancelled
    jitter: Callable[[], float] = random.random
    record: Optional[Callable[[AttemptRecord], None]] = None


_active = ContextVar('logistics_retry_active', default=False)
_entry_lock = Lock()
_active_executions = set()
_active_budgets = set()


class _ControlFailure(Exception):
    """Bounded reason only; never include dependency exception text."""


def _control(callback, reason, *args):
    try:
        return callback(*args)
    except Exception:
        raise _ControlFailure(reason) from None


def _remaining_time(budget, deps):
    now = _control(deps.monotonic, CLOCK_DEPENDENCY_ERROR)
    try:
        if type(now) not in (int, float) or not math.isfinite(now):
            raise ValueError
        remaining = budget.deadline - now
        if not math.isfinite(remaining):
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise _ControlFailure(CLOCK_DEPENDENCY_ERROR) from None
    return remaining


def _delay(policy, index, seconds, diagnostic, deps):
    # Called only for an available next attempt.
    delay = float(_POLICIES[policy][1][index - 1])
    if policy in (RetryPolicy.READ_RETRY, RetryPolicy.DETAIL_RETRY):
        jitter = _control(deps.jitter, DELAY_DEPENDENCY_ERROR)
        if type(jitter) not in (int, float) or not 0 <= jitter <= 1:
            raise _ControlFailure(DELAY_DEPENDENCY_ERROR)
        delay += jitter
    if diagnostic == 'RETRY_AFTER_LIMIT':
        return 0, diagnostic
    return max(delay, seconds), diagnostic


def _retry_after(facts, decision, deps):
    if decision.error_kind is not ErrorKind.RATE_LIMIT or facts.retry_after is None:
        return 0, None
    try:
        if type(facts.retry_after) not in (int, str):
            raise ValueError('INVALID_RETRY_AFTER_TYPE')
        if type(facts.retry_after) is int and facts.retry_after > 60:
            return 61, 'RETRY_AFTER_LIMIT'
        raw = str(facts.retry_after).strip()
        if raw.isascii() and raw.isdecimal():
            # Avoid integer conversion limits and huge float overflow.
            digits = raw.lstrip('0') or '0'
            seconds = 61 if len(digits) > 2 else int(digits)
        else:
            date = parsedate_to_datetime(raw)
            if date.tzinfo is None:
                raise ValueError('TIMEZONE_REQUIRED')
            now = _control(deps.utc_now, 'UTC_DEPENDENCY_ERROR')
            try:
                if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
                    raise ValueError
                seconds = max(0, (date - now).total_seconds())
            except Exception:
                raise _ControlFailure('UTC_DEPENDENCY_ERROR') from None
        if seconds > 60:
            return seconds, 'RETRY_AFTER_LIMIT'
        return seconds, None
    except (ValueError, TypeError, AttributeError, OverflowError):
        return 0, 'INVALID_RETRY_AFTER'


def execute(operation, context: OperationContext, policy: RetryPolicy,
            budget: Budget, dependencies: Optional[Dependencies] = None,
            refresh_auth=None) -> RetryResult:
    """Run a single attempt callback `(number, remaining_seconds)` under policy.

    `refresh_auth` has the same signature, and must actually update caller-owned
    credentials on success. No secrets should enter error facts or identifiers.
    Cancel during wait via a cancellation-aware wait or the cancelled callback.
    Callback timeout and durable mutation intent are caller responsibilities.
    """
    if _active.get():
        return RetryResult(Status.BLOCKED, 'NESTED_RETRY')
    if (not isinstance(policy, RetryPolicy) or not isinstance(context.safety, Safety)
            or _POLICIES[policy][0] is not context.safety
            or context.auth_parent_ref is not None):
        return RetryResult(Status.BLOCKED, 'POLICY_SAFETY_MISMATCH')
    # Same execution or budget cannot be used concurrently even if the
    # callback starts a new thread with a fresh ContextVar context.
    key, budget_key = context.execution_code, id(budget)
    with _entry_lock:
        if key in _active_executions or budget_key in _active_budgets:
            return RetryResult(Status.BLOCKED, 'NESTED_RETRY')
        _active_executions.add(key)
        _active_budgets.add(budget_key)
    token = _active.set(True)
    try:
        return _run(operation, context, policy, budget, dependencies or Dependencies(), refresh_auth)
    finally:
        _active.reset(token)
        with _entry_lock:
            _active_executions.remove(key)
            _active_budgets.remove(budget_key)


def _run(operation, context, policy, budget, deps, refresh_auth=None, reserve=0):
    records = []
    auth_records = []
    last_error = None
    refreshed = False
    maximum = 1 + len(_POLICIES[policy][1])

    def result(status, reason, value=None):
        return RetryResult(status, reason, tuple(records), tuple(auth_records), value, last_error)

    def check():
        if _control(deps.cancelled, CANCEL_DEPENDENCY_ERROR):
            return Status.CANCELLED, 'CANCELLED'
        if _remaining_time(budget, deps) <= 0:
            return Status.BLOCKED, 'DEADLINE'
        if budget.remaining(context.safety) <= reserve:
            return Status.BLOCKED, 'ATTEMPT_BUDGET'
        return None

    for number in range(1, maximum + 1):
        try:
            blocked = check()
            if blocked:
                return result(*blocked)
            remaining = _remaining_time(budget, deps)
            if remaining <= 0:
                return result(Status.BLOCKED, 'DEADLINE')
        except _ControlFailure as exc:
            return result(Status.BLOCKED, str(exc))
        budget.consume(context.safety)
        try:
            outcome = operation(number, remaining)
            if (not isinstance(outcome, AttemptOutcome) or type(outcome.success) is not bool
                    or (outcome.success and outcome.error is not None)
                    or (not outcome.success and not isinstance(outcome.error, ErrorFacts))):
                outcome = AttemptOutcome.fail(ErrorFacts(
                    ErrorKind.COMMIT_UNKNOWN if policy is RetryPolicy.DB_RETRY else ErrorKind.UNKNOWN))
        except Exception:
            # Unexpected local DB exceptions may be after commit. Fail closed.
            kind = ErrorKind.COMMIT_UNKNOWN if policy is RetryPolicy.DB_RETRY else ErrorKind.UNKNOWN
            outcome = AttemptOutcome.fail(ErrorFacts(kind))
        decision = None if outcome.success else classify(outcome.error, context.safety)
        if policy is RetryPolicy.DB_RETRY and decision is not None:
            # A generic failure is not evidence of rollback. Only a valid,
            # explicitly replay-safe DB result may leave the commit-check path.
            if (outcome.error.replay_safe is not True
                    or decision.error_kind in (ErrorKind.UNKNOWN, ErrorKind.COMMIT_UNKNOWN,
                                               ErrorKind.MUTATION_UNKNOWN, ErrorKind.FILE_TRANSIENT)
                    or decision.action in (Action.VERIFY_ONLY, Action.RECONCILE_COMMIT, Action.RECONCILE_STORAGE)):
                decision = classify(ErrorFacts(ErrorKind.COMMIT_UNKNOWN), context.safety)
        if decision is not None:
            last_error = decision
        # Preserve the attempt before any clock/cancel/delay/record callback.
        record = AttemptRecord(context, policy, number, outcome.success, decision,
                               outcome.raw_ref or (outcome.error.raw_ref if outcome.error else None),
                               outcome.verified_refs, outcome.unresolved_refs)
        records.append(record)
        delay = 0
        diagnostic = None
        terminal = None
        do_refresh = False
        try:
            if outcome.success:
                terminal = (Status.SUCCEEDED, 'SUCCESS')
            elif decision.action is Action.VERIFY_ONLY:
                terminal = (Status.VERIFY_REQUIRED, decision.reason)
            elif decision.action is Action.RECONCILE_COMMIT:
                terminal = (Status.COMMIT_CHECK_REQUIRED, decision.reason)
            elif decision.action is Action.RECONCILE_STORAGE:
                terminal = (Status.BLOCKED, decision.reason)
            elif decision.action is Action.STOP:
                terminal = (Status.FAILED, decision.reason)
            else:
                # Evaluate Retry-After exactly once, including the final attempt.
                seconds, diagnostic = _retry_after(outcome.error, decision, deps)
                if diagnostic == 'RETRY_AFTER_LIMIT':
                    terminal = (Status.BLOCKED, diagnostic)
                elif decision.error_kind is ErrorKind.VERIFY_PENDING and policy is not RetryPolicy.VERIFY_RETRY:
                    terminal = (Status.FAILED, 'VERIFY_POLICY_REQUIRED')
                elif decision.error_kind is ErrorKind.DB_BUSY and policy is not RetryPolicy.DB_RETRY:
                    terminal = (Status.FAILED, 'DB_POLICY_REQUIRED')
                elif decision.error_kind is ErrorKind.FILE_TRANSIENT and policy not in (RetryPolicy.FILE_RETRY, RetryPolicy.EXPORT_RETRY):
                    terminal = (Status.FAILED, 'FILE_POLICY_REQUIRED')
                elif number == maximum:
                    terminal = (Status.FAILED, 'MAX_ATTEMPTS')
                elif (blocked := check()) is not None:
                    terminal = blocked
                elif decision.action is Action.REFRESH_AUTH:
                    if refreshed or refresh_auth is None:
                        terminal = (Status.FAILED, 'AUTH_REFRESH_UNAVAILABLE')
                    elif budget.network_remaining < 2:
                        terminal = (Status.BLOCKED, 'AUTH_AND_READ_BUDGET_REQUIRED')
                    else:
                        do_refresh = True
                else:
                    delay, diagnostic = _delay(policy, number, seconds, diagnostic, deps)
                    if delay >= _remaining_time(budget, deps):
                        terminal = (Status.BLOCKED, 'DEADLINE_BEFORE_WAIT')
        except _ControlFailure as exc:
            terminal = (Status.BLOCKED, str(exc))
        record = replace(record, delay=delay, diagnostic=diagnostic)
        records[-1] = record
        if deps.record is not None:
            try:
                deps.record(record)
            except Exception:
                status = Status.BLOCKED
                if context.safety is Safety.EXTERNAL_MUTATION or (decision and decision.action is Action.VERIFY_ONLY):
                    status = Status.VERIFY_REQUIRED
                elif (policy is RetryPolicy.DB_RETRY and outcome.success) or (decision and decision.action is Action.RECONCILE_COMMIT):
                    status = Status.COMMIT_CHECK_REQUIRED
                return result(status, 'ATTEMPT_RECORD_FAILED', value=outcome.value if outcome.success else None)
        if terminal:
            return result(*terminal, value=outcome.value if outcome.success else None)
        if do_refresh:
            refreshed = True
            auth_context = OperationContext(context.work_code, context.execution_code,
                                            context.request_ref, Safety.AUTH,
                                            auth_parent_ref=context.request_ref)
            auth = _run(refresh_auth, auth_context, RetryPolicy.AUTH_RETRY, budget, deps, reserve=1)
            auth_records.extend(auth.attempts)
            if auth.status is not Status.SUCCEEDED:
                return result(auth.status, 'AUTH_REFRESH_' + auth.stop_reason)
            continue
        try:
            blocked = check()
            if blocked:
                return result(*blocked)
            if delay >= _remaining_time(budget, deps):
                return result(Status.BLOCKED, 'DEADLINE_BEFORE_WAIT')
            if (_control(deps.wait, WAIT_DEPENDENCY_ERROR, delay)
                    or _control(deps.cancelled, CANCEL_DEPENDENCY_ERROR)):
                return result(Status.CANCELLED, 'CANCELLED_DURING_WAIT')
        except _ControlFailure as exc:
            return result(Status.BLOCKED, str(exc))
    return result(Status.FAILED, 'MAX_ATTEMPTS')
