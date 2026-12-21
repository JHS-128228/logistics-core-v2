"""Pure error classification; no I/O, channel knowledge or raw exception logging."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ErrorKind(str, Enum):
    HTTP = 'HTTP'
    TRANSIENT_NETWORK = 'TRANSIENT_NETWORK'
    TIMEOUT = 'TIMEOUT'
    RATE_LIMIT = 'RATE_LIMIT'
    TRANSIENT_SERVER = 'TRANSIENT_SERVER'
    TOKEN_EXPIRED = 'TOKEN_EXPIRED'
    AUTH_ERROR = 'AUTH_ERROR'
    INVALID_REQUEST = 'INVALID_REQUEST'
    PARSE_ERROR = 'PARSE_ERROR'
    SCHEMA_ERROR = 'SCHEMA_ERROR'
    MISSING_TARGET = 'MISSING_TARGET'
    VERIFY_PENDING = 'VERIFY_PENDING'
    IDENTITY_CONFLICT = 'IDENTITY_CONFLICT'
    MAPPING_ERROR = 'MAPPING_ERROR'
    RATE_NOT_FOUND = 'RATE_NOT_FOUND'
    DB_BUSY = 'DB_BUSY'
    FILE_TRANSIENT = 'FILE_TRANSIENT'
    STORAGE_ERROR = 'STORAGE_ERROR'
    INTEGRITY_ERROR = 'INTEGRITY_ERROR'
    PUBLISH_UNKNOWN = 'PUBLISH_UNKNOWN'
    COMMIT_UNKNOWN = 'COMMIT_UNKNOWN'
    MUTATION_UNKNOWN = 'MUTATION_UNKNOWN'
    UNKNOWN = 'UNKNOWN'


class Safety(str, Enum):
    READ = 'READ'
    AUTH = 'AUTH'
    LOCAL_REPLAY_SAFE = 'LOCAL_REPLAY_SAFE'
    EXTERNAL_MUTATION = 'EXTERNAL_MUTATION'


class Action(str, Enum):
    RETRY = 'RETRY'
    REFRESH_AUTH = 'REFRESH_AUTH'
    STOP = 'STOP'
    VERIFY_ONLY = 'VERIFY_ONLY'
    RECONCILE_COMMIT = 'RECONCILE_COMMIT'
    RECONCILE_STORAGE = 'RECONCILE_STORAGE'


@dataclass(frozen=True)
class ErrorFacts:
    kind: ErrorKind
    http_status: Optional[int] = None
    token_expired_confirmed: bool = False
    retry_after: Optional[str] = field(default=None, repr=False)
    replay_safe: bool = False
    # Must be positively established by the adapter, not inferred from HTTP alone.
    definitive_rejection: bool = False
    raw_ref: Optional[str] = field(default=None, repr=False)


@dataclass(frozen=True)
class ErrorDecision:
    error_kind: ErrorKind
    action: Action
    reason: str


def classify(facts: ErrorFacts, safety: Safety) -> ErrorDecision:
    """Return only a bounded classification, never arbitrary error text."""
    def decision(kind, action, reason):
        return ErrorDecision(kind, action, reason)

    valid = (isinstance(facts, ErrorFacts) and isinstance(facts.kind, ErrorKind)
             and isinstance(safety, Safety)
             and all(type(flag) is bool for flag in (facts.replay_safe,
                     facts.token_expired_confirmed, facts.definitive_rejection)))
    if not valid:
        if safety is Safety.EXTERNAL_MUTATION:
            return decision(ErrorKind.MUTATION_UNKNOWN, Action.VERIFY_ONLY, 'NO_REPLAY')
        return decision(ErrorKind.UNKNOWN, Action.STOP, 'INVALID_FACTS')
    if safety is Safety.EXTERNAL_MUTATION:
        # Unknown is the default after an attempted mutation, even for 4xx.
        if (facts.definitive_rejection is True and facts.kind is ErrorKind.HTTP
                and type(facts.http_status) is int
                and facts.http_status in (400, 401, 403, 404, 429)
                and (not facts.token_expired_confirmed or facts.http_status == 401)):
            return decision(ErrorKind.HTTP, Action.STOP, 'REJECTION_CONFIRMED')
        return decision(ErrorKind.MUTATION_UNKNOWN, Action.VERIFY_ONLY, 'NO_REPLAY')
    if facts.kind is ErrorKind.PUBLISH_UNKNOWN and safety is Safety.LOCAL_REPLAY_SAFE:
        return decision(facts.kind, Action.RECONCILE_STORAGE, 'PUBLISH_UNCERTAIN')
    if facts.kind is ErrorKind.COMMIT_UNKNOWN:
        return decision(facts.kind, Action.RECONCILE_COMMIT, 'CHECK_COMMIT')
    if facts.kind is ErrorKind.MUTATION_UNKNOWN:
        return decision(facts.kind, Action.VERIFY_ONLY, 'CHECK_MUTATION')
    kind = facts.kind
    network = safety in (Safety.READ, Safety.AUTH)
    if kind is ErrorKind.HTTP:
        status = facts.http_status
        if not network or type(status) is not int:
            return decision(ErrorKind.UNKNOWN, Action.STOP, 'INVALID_HTTP_FACTS')
        if facts.token_expired_confirmed is True and status != 401:
            return decision(ErrorKind.UNKNOWN, Action.STOP, 'CONFLICTING_FACTS')
        if status == 401:
            if facts.token_expired_confirmed is True and safety is Safety.READ:
                return decision(ErrorKind.TOKEN_EXPIRED, Action.REFRESH_AUTH, 'TOKEN_EXPIRED')
            return decision(ErrorKind.AUTH_ERROR, Action.STOP, 'AUTH_REJECTED')
        if status == 429:
            kind = ErrorKind.RATE_LIMIT
        elif status == 408:
            kind = ErrorKind.TIMEOUT
        elif status in (500, 502, 503, 504):
            kind = ErrorKind.TRANSIENT_SERVER
        elif status == 403:
            return decision(ErrorKind.AUTH_ERROR, Action.STOP, 'AUTH_REJECTED')
        else:
            return decision(ErrorKind.INVALID_REQUEST, Action.STOP, 'HTTP_NOT_RETRYABLE')
    elif facts.http_status is not None or facts.token_expired_confirmed is True or kind in (ErrorKind.TOKEN_EXPIRED, ErrorKind.RATE_LIMIT, ErrorKind.TRANSIENT_SERVER):
        return decision(ErrorKind.UNKNOWN, Action.STOP, 'CONFLICTING_FACTS')

    if network and kind in (ErrorKind.TRANSIENT_NETWORK, ErrorKind.TIMEOUT, ErrorKind.RATE_LIMIT, ErrorKind.TRANSIENT_SERVER):
        return decision(kind, Action.RETRY, 'TRANSIENT')
    if safety is Safety.READ and kind in (ErrorKind.PARSE_ERROR, ErrorKind.MISSING_TARGET, ErrorKind.VERIFY_PENDING):
        return decision(kind, Action.RETRY, 'READ_INCOMPLETE')
    if safety is Safety.LOCAL_REPLAY_SAFE and kind in (ErrorKind.DB_BUSY, ErrorKind.FILE_TRANSIENT):
        if facts.replay_safe is True:
            return decision(kind, Action.RETRY, 'LOCAL_REPLAY_CONFIRMED')
        return decision(kind, Action.STOP, 'LOCAL_REPLAY_UNCONFIRMED')
    return decision(kind, Action.STOP, 'NOT_RETRYABLE')
