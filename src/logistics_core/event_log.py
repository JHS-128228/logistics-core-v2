"""Execution-scoped JSONL and Korean work view; not a durable DB audit trail.

Single writer per exclusive file, no reopen/resume. No arbitrary payload/text.
Only retry a failed open before writing; preserve uncertain tails. Path checks
are point-in-time; hostile concurrent path replacement is outside this contract.
"""
from datetime import datetime, timezone
from enum import Enum
import json
import math
import os
from pathlib import Path
import re
import stat
from threading import Lock

from .errors import Action, ErrorDecision, ErrorFacts, ErrorKind, Safety
from .identifiers import IdentifierKind, parse_identifier, make_attempt_code
from .paths import PathLayout, PathError
from .raw_store import (StoredResponse, StorageResult, ContentDisposition, PublicationState,
                        RawStoreError, _check_length, _check_dir, _ensure_dirs,
                        _transient)
from .retry import (AttemptOutcome, AttemptRecord, Budget, Dependencies,
                    OperationContext, RetryPolicy, RetryResult, Status, execute,
                    FILE_RETRY_STOP_REASONS)


class LogError(ValueError):
    def __init__(self, code, *, stop_reason=None, first_io_code=None,
                 last_io_code=None, attempt_count=None, retry_status=None,
                 append_uncertain=False):
        self.code = code
        self.stop_reason = stop_reason
        self.first_io_code = first_io_code
        self.last_io_code = last_io_code
        self.attempt_count = attempt_count
        self.retry_status = retry_status
        self.append_uncertain = append_uncertain
        # Only bounded internal codes; never include the OS exception text.
        super().__init__(code if last_io_code in (None, code) else f'{code}: {last_io_code}')


class Level(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Stage(str, Enum):
    WORK = 'WORK'
    QUERY = 'QUERY'
    STORAGE = 'STORAGE'
    APPLY = 'APPLY'
    EXPORT = 'EXPORT'
    VERIFY = 'VERIFY'
    MUTATION = 'MUTATION'


class Outcome(str, Enum):
    STARTED = 'STARTED'
    SUCCEEDED = 'SUCCEEDED'
    PARTIAL = 'PARTIAL'
    FAILED = 'FAILED'
    BLOCKED = 'BLOCKED'
    CANCELLED = 'CANCELLED'
    VERIFY_REQUIRED = 'VERIFY_REQUIRED'
    COMMIT_CHECK_REQUIRED = 'COMMIT_CHECK_REQUIRED'
    UNKNOWN = 'UNKNOWN'


class Operation(str, Enum):
    QUERY = 'QUERY'
    DETAIL = 'DETAIL'
    CLAIM_QUERY = 'CLAIM_QUERY'
    AUTH = 'AUTH'
    ACK = 'ACK'
    INVOICE = 'INVOICE'
    VERIFY = 'VERIFY'


class AuditKind(str, Enum):
    DB_APPLIED = 'DB_APPLIED'
    MUTATION_INTENT = 'MUTATION_INTENT'
    MUTATION_SENT = 'MUTATION_SENT'
    MUTATION_VERIFIED = 'MUTATION_VERIFIED'


_PREFIX = {'naver': 'NV', 'coupang': 'CP'}
_REASONS = frozenset('REJECTION_CONFIRMED NO_REPLAY CHECK_COMMIT CHECK_MUTATION INVALID_FACTS INVALID_HTTP_FACTS CONFLICTING_FACTS TOKEN_EXPIRED AUTH_REJECTED HTTP_NOT_RETRYABLE TRANSIENT READ_INCOMPLETE LOCAL_REPLAY_CONFIRMED LOCAL_REPLAY_UNCONFIRMED NOT_RETRYABLE PUBLISH_UNCERTAIN'.split())
_DIAGNOSTICS = frozenset(('RETRY_AFTER_LIMIT', 'INVALID_RETRY_AFTER'))
_STORAGE_FAILURE_CODES = frozenset('TARGET_EXISTS SIZE_MISMATCH HASH_MISMATCH ATOMIC_PUBLISH_UNSUPPORTED PUBLISH_UNCERTAIN TEMPORARY_IO STORAGE_IO_ERROR TEMP_CLEANUP_FAILED PATH_TOO_LONG UNSAFE_DIRECTORY INVALID_PATH_COMPONENT INVALID_ABSOLUTE_PATH LIVE_ACCESS_NOT_ENABLED LIVE_PATH_NOT_APPROVED LIVE_LINK_OR_REPARSE_POINT PATH_NOT_FOUND PATH_WRONG_TYPE PATH_ACCESS_ERROR PATH_OUTSIDE_ROOT ROOT_NOT_DIRECTORY'.split())
_STORAGE_CODES = _STORAGE_FAILURE_CODES | (FILE_RETRY_STOP_REASONS - {'SUCCESS'})


def _number(value, *, positive=False):
    if type(value) is not int or value < int(positive):
        raise LogError('INVALID_NUMBER')
    return value


def _enum(value, cls):
    if not isinstance(value, cls):
        raise LogError('INVALID_ENUM')
    return value.value


def _time(value):
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise LogError('AWARE_TIME_REQUIRED')
    return value.astimezone(timezone.utc).isoformat()


def _level(outcome):
    if outcome in ('FAILED', 'BLOCKED', 'VERIFY_REQUIRED', 'COMMIT_CHECK_REQUIRED'):
        return 'ERROR'
    if outcome in ('PARTIAL', 'UNKNOWN', 'CANCELLED'):
        return 'WARNING'
    return 'INFO'


class EventLog:
    def __init__(self, layout: PathLayout, channel: str, execution_code: str):
        if not isinstance(layout, PathLayout) or type(channel) is not str or channel not in _PREFIX:
            raise LogError('INVALID_LOG_CONTEXT')
        try:
            p = parse_identifier(execution_code)
        except ValueError:
            raise LogError('INVALID_EXECUTION') from None
        if p.kind is not IdentifierKind.EXECUTION or p.prefix != _PREFIX[channel]:
            raise LogError('INVALID_EXECUTION')
        self.layout, self.channel, self.execution_code = layout, channel, execution_code
        account, day, work, execution = execution_code.split('-')
        self.work_code = '-'.join((account, day, work))
        self.path = layout.logs_dir / day / account / (work+'-'+execution+'.jsonl')
        self._lock = Lock()
        self._seq = 0
        self._blocked = False
        try:
            _check_length(self.path)
            _ensure_dirs(layout, layout.logs_dir, self.path.parent)
            # Exclusive creation; no append to a previous run.
            with self.path.open('xb') as stream:
                info = os.fstat(stream.fileno())
                self._identity = (info.st_dev, info.st_ino)
        except FileExistsError:
            raise LogError('LOG_EXISTS') from None
        except (PathError, RawStoreError) as exc:
            raise LogError(exc.code) from None
        except OSError:
            raise LogError('LOG_CREATE_FAILED') from None

    def _request(self, code, *, attempt=False):
        try:
            p = parse_identifier(code)
        except ValueError:
            raise LogError('INVALID_REQUEST_REF') from None
        expected = IdentifierKind.ATTEMPT if attempt else IdentifierKind.REQUEST
        if p.kind is not expected or not code.startswith(self.execution_code+'-REQ'):
            raise LogError('INVALID_REQUEST_REF')
        return p

    def _raw_ref(self, ref, attempt_code=None):
        if type(ref) is not str:
            raise LogError('INVALID_RAW_REF')
        base = self.layout.raw_dir(self.channel, self.execution_code).relative_to(self.layout.root).as_posix()
        if not ref.startswith(base+'/'):
            raise LogError('INVALID_RAW_REF')
        leaf = ref[len(base)+1:]
        match = re.fullmatch(r'(REQ[0-9]+-A[0-9]+)(?:\.redacted)?\.(?:json|bin)', leaf)
        if match is None:
            raise LogError('INVALID_RAW_REF')
        actual = self.execution_code+'-'+match[1]
        self._request(actual, attempt=True)
        if attempt_code is not None and actual != attempt_code:
            raise LogError('RAW_REF_MISMATCH')
        return ref

    def _event_payload(self, category, event_code, outcome, fields, level=None):
        # Idempotent payload comparison must not allocate another timestamp
        # or sequence. Preserve the existing insertion order for the wire row.
        row = dict(schema_version=1, channel=self.channel,
                   work_code=self.work_code, execution_code=self.execution_code,
                   category=category, level=_enum(level, Level) if level is not None else _level(outcome),
                   event_code=event_code, outcome=outcome, **fields)
        if getattr(self,'_durable_event_key',None) is not None:
            row['event_key']=self._durable_event_key
        return row

    def _build_row(self, category, event_code, outcome, fields, level=None):
        row = dict(schema_version=1, event_seq=self._seq+1,
                   occurred_at=_time(datetime.now(timezone.utc)))
        row.update(self._event_payload(category,event_code,outcome,fields,level))
        return row

    @staticmethod
    def _line_bytes(row):
        return (json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(',', ':'))+'\n').encode('utf-8')

    def _emit(self, category, event_code, outcome, fields, *, budget=None, dependencies=None, level=None):
        return self._append_row(lambda: self._build_row(category,event_code,outcome,fields,level),
                                budget=budget, dependencies=dependencies)

    def _emit_prepared(self, row, line):
        # Only the existing managed typed-event path supplies a prepared row.
        # The regular lock, identity check, fsync and sequence advancement are
        # still the responsibility of the existing writer, not the manager.
        return self._append_row(lambda: row, expected_line=line)

    def _append_row(self, build, *, budget=None, dependencies=None, expected_line=None):
        if not self._lock.acquire(blocking=False):
            raise LogError('LOG_WRITER_BUSY')
        try:
            if self._blocked:
                raise LogError('LOG_WRITER_BLOCKED')
            row = build()
            line = self._line_bytes(row)
            if expected_line is not None and (type(expected_line) is not bytes or line != expected_line or
                    row['event_seq'] != self._seq+1 or row['execution_code'] != self.execution_code or
                    row['work_code'] != self.work_code or row['channel'] != self.channel or
                    row.get('event_key') != getattr(self,'_durable_event_key',None)):
                raise LogError('LOG_PREPARED_ROW_MISMATCH')
            if budget is None:
                # For Dependencies.record: no nested execute and no silent loss.
                self._write_once(line)
            else:
                # Explicit shared budget; never call another record callback for logging itself.
                deps = dependencies or Dependencies()
                safe_deps = Dependencies(deps.monotonic, deps.utc_now, deps.wait, deps.cancelled, deps.jitter)
                failure = None
                first_failure = None
                def operation(_n, _remaining):
                    nonlocal failure, first_failure
                    try:
                        self._write_once(line)
                        return AttemptOutcome.ok()
                    except LogError as exc:
                        failure = exc.code
                        if first_failure is None:
                            first_failure = failure
                        transient = failure == 'LOG_OPEN_TRANSIENT'
                        return AttemptOutcome.fail(ErrorFacts(ErrorKind.FILE_TRANSIENT if transient else ErrorKind.STORAGE_ERROR, replay_safe=transient))
                result = execute(operation, OperationContext(self.work_code, self.execution_code, self.execution_code, Safety.LOCAL_REPLAY_SAFE), RetryPolicy.FILE_RETRY, budget, safe_deps)
                if result.status is not Status.SUCCEEDED:
                    # A control stop is distinct from the last I/O error.
                    # Keep the original code for a definitive I/O failure.
                    code = (failure if result.stop_reason == 'NOT_RETRYABLE' and failure
                            else result.stop_reason)
                    raise LogError(code, stop_reason=result.stop_reason,
                                   first_io_code=first_failure, last_io_code=failure,
                                   attempt_count=len(result.attempts),
                                   retry_status=result.status.value,
                                   append_uncertain=self._blocked)
            self._seq += 1
            return row
        finally:
            self._lock.release()

    def _write_once(self, line):
        try:
            self.layout.require_file(self.path)
            _check_dir(self.path.parent)
            info = self.path.lstat()
            if not stat.S_ISREG(info.st_mode) or getattr(info, 'st_file_attributes', 0)&0x400 or (info.st_dev, info.st_ino)!=self._identity:
                raise LogError('LOG_FILE_CHANGED')
            fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | getattr(os,'O_BINARY',0) | getattr(os,'O_NOFOLLOW',0))
        except (PathError, RawStoreError) as exc:
            raise LogError(exc.code) from None
        except OSError as exc:
            raise LogError('LOG_OPEN_TRANSIENT' if _transient(exc) else 'LOG_OPEN_FAILED') from None
        started = False
        try:
            info = os.fstat(fd)
            if (info.st_dev, info.st_ino)!=self._identity or not stat.S_ISREG(info.st_mode):
                raise LogError('LOG_FILE_CHANGED')
            started = True
            if os.write(fd, line) != len(line):
                raise OSError('short write')
            os.fsync(fd)
            _check_dir(self.path.parent)
            current = self.path.lstat()
            if (current.st_dev, current.st_ino) != self._identity:
                raise OSError('log identity changed')
        except (OSError, RawStoreError):
            if started:
                self._blocked = True
                raise LogError('LOG_APPEND_UNCERTAIN') from None
            raise LogError('LOG_OPEN_FAILED') from None
        finally:
            try:
                os.close(fd)
            except OSError:
                self._blocked = True
                raise LogError('LOG_CLOSE_UNCERTAIN') from None

    def execution(self, stage: Stage, outcome: Outcome, *, count=None, budget=None, dependencies=None):
        stage, outcome = _enum(stage, Stage), _enum(outcome, Outcome)
        if count is not None:
            _number(count)
        return self._emit('EXECUTION', 'STAGE_STATUS', outcome, {'stage':stage,'count':count}, budget=budget, dependencies=dependencies)

    def api(self, request_code, attempt_no, operation: Operation, outcome: Outcome, *, method=None, http_status=None, elapsed_ms=None, page_no=None, raw_ref=None, budget=None, dependencies=None):
        self._request(request_code)
        _number(attempt_no, positive=True)
        op, outcome = _enum(operation, Operation), _enum(outcome, Outcome)
        if method is not None and (type(method) is not str or method not in ('GET','POST','PATCH','PUT','DELETE','HEAD')):
            raise LogError('INVALID_METHOD')
        if http_status is not None and not 100 <= _number(http_status) <= 599:
            raise LogError('INVALID_HTTP_STATUS')
        if elapsed_ms is not None: _number(elapsed_ms)
        if page_no is not None: _number(page_no, positive=True)
        if raw_ref is not None:
            if operation is Operation.AUTH: raise LogError('AUTH_RAW_FORBIDDEN')
            self._raw_ref(raw_ref, make_attempt_code(request_code,attempt_no))
        return self._emit('API','API_ATTEMPT',outcome,dict(request_code=request_code,attempt_no=attempt_no,operation=op,role='AUTH' if operation is Operation.AUTH else 'REQUEST',method=method,http_status=http_status,elapsed_ms=elapsed_ms,page_no=page_no,raw_ref=raw_ref),budget=budget,dependencies=dependencies)

    def record_attempt(self, record: AttemptRecord):
        """Use directly as retry.Dependencies.record, OR post-process, not both."""
        if not isinstance(record, AttemptRecord) or record.context.execution_code!=self.execution_code or record.context.work_code!=self.work_code:
            raise LogError('ATTEMPT_CONTEXT_MISMATCH')
        c = record.context
        policy, safety = _enum(record.policy,RetryPolicy), _enum(c.safety,Safety)
        local = c.safety is Safety.LOCAL_REPLAY_SAFE
        if c.auth_parent_ref is not None:
            if c.safety is not Safety.AUTH or c.auth_parent_ref != c.request_ref:
                raise LogError('INVALID_AUTH_PARENT')
            self._request(c.auth_parent_ref)
        role = ('AUTH_REFRESH' if c.auth_parent_ref is not None else 'AUTH') if c.safety is Safety.AUTH else ('LOCAL' if local else 'REQUEST')
        self._request(c.request_ref,attempt=local)  # raw_store uses attempt ref; other local refs need later contract
        _number(record.number,positive=True)
        if type(record.success) is not bool or type(record.delay) not in (int,float) or not math.isfinite(record.delay) or record.delay<0:
            raise LogError('INVALID_ATTEMPT')
        d = record.decision
        if record.success != (d is None): raise LogError('INVALID_ATTEMPT')
        if d is not None and (not isinstance(d,ErrorDecision) or d.reason not in _REASONS): raise LogError('INVALID_DECISION')
        if record.diagnostic is not None and record.diagnostic not in _DIAGNOSTICS: raise LogError('INVALID_DIAGNOSTIC')
        if record.raw_ref is not None:
            if c.safety is Safety.AUTH: raise LogError('AUTH_RAW_FORBIDDEN')
            self._raw_ref(record.raw_ref,c.request_ref if local else make_attempt_code(c.request_ref,record.number))
        # External order refs not yet verified. Do not serialize arbitrary values.
        fields=dict(request_ref=c.request_ref,attempt_no=record.number,policy=policy,safety=safety,role=role,auth_parent_ref=c.auth_parent_ref,error_kind=_enum(d.error_kind,ErrorKind) if d else None,action=_enum(d.action,Action) if d else None,reason=d.reason if d else None,delay=record.delay,diagnostic=record.diagnostic,raw_ref=record.raw_ref)
        outcome='SUCCEEDED' if record.success else ('VERIFY_REQUIRED' if d.action is Action.VERIFY_ONLY else 'COMMIT_CHECK_REQUIRED' if d.action is Action.RECONCILE_COMMIT else 'BLOCKED' if d.action is Action.RECONCILE_STORAGE else 'FAILED')
        return self._emit('RETRY','ATTEMPT_RESULT',outcome,fields)

    def storage(self, result: StorageResult, attempt_code: str, *, budget=None, dependencies=None):
        self._request(attempt_code,attempt=True)
        if not isinstance(result,StorageResult) or not isinstance(result.retry,RetryResult):
            raise LogError('INVALID_STORAGE_RESULT')
        status=_enum(result.retry.status,Status)
        stop_reason=result.retry.stop_reason
        if type(stop_reason) is not str or stop_reason not in FILE_RETRY_STOP_REASONS:
            raise LogError('INVALID_STORAGE_STOP_REASON')
        if result.error_code is not None and (type(result.error_code) is not str or result.error_code not in _STORAGE_CODES):
            raise LogError('INVALID_STORAGE_CODE')
        for code in (result.first_storage_error_code,result.last_storage_error_code):
            if code is not None and (type(code) is not str or code not in _STORAGE_FAILURE_CODES):
                raise LogError('INVALID_STORAGE_CODE')
        attempts=result.retry.attempts
        if not isinstance(attempts,tuple) or len(attempts)>3:
            raise LogError('INVALID_STORAGE_RESULT')
        s=result.stored
        publication_state=_enum(result.publication_state,PublicationState)
        if (result.publication_state is PublicationState.PUBLISHED) != (s is not None):
            raise LogError('INVALID_STORAGE_RESULT')
        if result.publication_state is PublicationState.UNCERTAIN and (result.retry.status is not Status.BLOCKED or result.error_code != 'PUBLISH_UNCERTAIN'):
            raise LogError('INVALID_STORAGE_RESULT')
        if result.cleanup_error not in (None,'TEMP_CLEANUP_FAILED'):
            raise LogError('INVALID_STORAGE_RESULT')
        if result.target_ref is not None:
            self._raw_ref(result.target_ref,attempt_code)
            if type(result.expected_sha256) is not str or not re.fullmatch('[0-9a-f]{64}',result.expected_sha256):
                raise LogError('INVALID_STORAGE_RESULT')
            _number(result.expected_byte_count)
        elif result.publication_state is PublicationState.UNCERTAIN:
            raise LogError('INVALID_STORAGE_RESULT')
        fields=dict(attempt_code=attempt_code,published=s is not None,error_code=result.error_code,raw_ref=None,sha256=None,byte_count=None,received_at=None,stored_at=None,disposition=None,warning=None)
        fields.update(publication_state=publication_state,target_ref=result.target_ref,expected_sha256=result.expected_sha256,expected_byte_count=result.expected_byte_count,cleanup_error=result.cleanup_error)
        fields.update(retry_stop_reason=stop_reason,attempt_count=len(attempts),
                      first_storage_error_code=result.first_storage_error_code,
                      last_storage_error_code=result.last_storage_error_code)
        if s is not None:
            if not isinstance(s,StoredResponse) or s.attempt_code!=attempt_code or type(s.sha256) is not str or not re.fullmatch('[0-9a-f]{64}',s.sha256) or s.warning not in (None,'TEMP_CLEANUP_FAILED'):
                raise LogError('INVALID_STORED_RESPONSE')
            if s.disposition not in (ContentDisposition.ORIGINAL,ContentDisposition.REDACTED): raise LogError('INVALID_DISPOSITION')
            ref=self._raw_ref(s.relative_path,attempt_code)
            if ('.redacted.' in ref)!=(s.disposition is ContentDisposition.REDACTED): raise LogError('INVALID_DISPOSITION')
            fields.update(raw_ref=ref,sha256=s.sha256,byte_count=_number(s.byte_count),received_at=_time(s.received_at),stored_at=_time(s.stored_at),disposition=_enum(s.disposition,ContentDisposition),warning=s.warning)
        elif result.success:
            raise LogError('INVALID_STORAGE_RESULT')
        return self._emit('STORAGE','RAW_STORAGE',status,fields,budget=budget,dependencies=dependencies)

    def error(self, stage: Stage, kind: ErrorKind, outcome: Outcome, *, critical=False, budget=None, dependencies=None):
        if type(critical) is not bool or outcome not in (Outcome.FAILED, Outcome.BLOCKED, Outcome.PARTIAL, Outcome.VERIFY_REQUIRED, Outcome.COMMIT_CHECK_REQUIRED, Outcome.UNKNOWN):
            raise LogError('INVALID_ERROR_OUTCOME')
        return self._emit('ERROR','STAGE_ERROR',_enum(outcome,Outcome),dict(stage=_enum(stage,Stage),error_kind=_enum(kind,ErrorKind)),budget=budget,dependencies=dependencies,level=Level.CRITICAL if critical else None)

    def diagnostic(self, stage: Stage, *, budget=None, dependencies=None):
        return self._emit('EXECUTION','STAGE_DIAGNOSTIC','UNKNOWN',dict(stage=_enum(stage,Stage),count=None),budget=budget,dependencies=dependencies,level=Level.DEBUG)

    def db_cycle(self, report):
        """One diagnostic summary; the SQLite audit trail remains authoritative."""
        from .operation_store import CycleResult, OperationStatus
        from .paths import PathMode
        if type(report) is not CycleResult or self.layout.mode is not PathMode.TEST:
            raise LogError('INVALID_DB_LOG_CONTEXT')
        result = report.result
        if result.operation_id is not None and not re.fullmatch(re.escape(self.work_code)+r'-D[0-9]{3,19}', result.operation_id):
            raise LogError('INVALID_DB_OPERATION_ID')
        history = []
        for attempt in report.attempts:
            r = attempt.result
            if attempt.phase not in ('REGISTER','APPLY','OBSERVE') or not 1 <= attempt.number <= 3:
                raise LogError('INVALID_DB_ATTEMPT')
            code = r.sqlite_code if type(r.sqlite_code) is int else None
            stage = r.failure_stage if r.failure_stage in (None,'BOUNDARY','CONNECT','SETUP','BEGIN','WORK','COMMIT') else 'UNKNOWN'
            history.append(dict(phase=attempt.phase, number=attempt.number,
                                db_state=r.state.value, failure_stage=stage,
                                error_code=_db_error_code(r), sqlite_code=code,
                                nonapply_confirmed=r.nonapply_confirmed,
                                rollback_failed=bool(r.rollback_error),
                                cleanup_failed=bool(r.cleanup_errors)))
        errors = [a['error_code'] for a in history if a['error_code']]
        outcome = ('SUCCEEDED' if result.ok else 'PARTIAL' if result.status is OperationStatus.APPLIED
                   else 'COMMIT_CHECK_REQUIRED' if result.status is OperationStatus.UNKNOWN
                   else 'BLOCKED')
        return self._emit('DB','DB_CYCLE',outcome,dict(
            operation_id=result.operation_id, operation_status=result.status.value,
            reconciled=result.reconciled, existing=result.existing, durable_audit=False,
            first_error_code=errors[0] if errors else None,
            last_error_code=errors[-1] if errors else None,
            stop_reason=report.stop_reason if report.stop_reason in _DB_STOP_CODES else 'DB_ERROR',
            attempt_count=len(history), attempts=history))

    def audit_notice(self, kind: AuditKind, outcome: Outcome, *, budget=None, dependencies=None):
        # Diagnostic event only; never proof of DB transaction or external state.
        return self._emit('AUDIT','AUDIT_NOTICE',_enum(outcome,Outcome),dict(audit_kind=_enum(kind,AuditKind),durable_audit=False),budget=budget,dependencies=dependencies)


_STAGE_KO={'WORK':'업무','QUERY':'주문조회','STORAGE':'원본 저장','APPLY':'DB 반영','EXPORT':'출력','VERIFY':'결과 검증','MUTATION':'외부 변경'}
_OUTCOME_KO={'STARTED':'시작','SUCCEEDED':'완료','PARTIAL':'일부 완료','FAILED':'실패','BLOCKED':'진행 보류','CANCELLED':'중단','VERIFY_REQUIRED':'반영 여부 확인 필요','COMMIT_CHECK_REQUIRED':'DB 반영 여부 확인 필요','UNKNOWN':'미확인'}


def work_view(row):
    """Projection of trusted, typed events returned by EventLog; no second write.

    GUI and a validated file-reader are future work. Technical retries do not
    imply business completion; show only meaningful work events by default.
    """
    if row['level']=='DEBUG': return None
    category, outcome = row['category'], row['outcome']
    status = _OUTCOME_KO[outcome]
    if category in ('EXECUTION','ERROR'):
        text = _STAGE_KO[row['stage']]+' '+status
        if row.get('count') is not None: text += f" ({row['count']}건)"
    elif category=='DB':
        text=status if outcome=='COMMIT_CHECK_REQUIRED' else 'DB 반영 '+status
        if row.get('reconciled') and row.get('operation_status')!='UNKNOWN': text+=' (대사 확인)'
    elif category=='STORAGE':
        text='원본 저장 '+status
        if row['published'] and outcome!='SUCCEEDED': text+=' (파일 생성됨, 기록 확인 필요)'
    elif category=='RETRY' and outcome!='SUCCEEDED':
        text='작업 시도 실패'
        if row['delay']>0: text+=' — 재시도 대기 설정 (실제 재실행 여부는 후속 기록 확인)'
        elif outcome in ('VERIFY_REQUIRED','COMMIT_CHECK_REQUIRED'): text+=' — '+status
    else:
        return None
    cause = _ERROR_CAUSE.get(row.get('error_kind'))
    next_action = _OUTCOME_ACTION.get(outcome)
    if category == 'DB' and outcome != 'SUCCEEDED':
        code = row.get('last_error_code')
        stop = row.get('stop_reason')
        cause = _DB_CAUSE.get(code, 'DB 처리 상태 확인 필요')
        if stop and stop != code:
            cause += ' / '+_DB_CAUSE.get(stop, '상세 중단 사유 확인 필요')
        next_action = ('이미 반영된 DB 변경을 다시 실행하지 말고 연결 종료 및 기록 상태를 확인하십시오.'
                       if row['operation_status']=='APPLIED' else
                       '미완료 작업 및 DB 반영 상태를 확인하십시오. 임의 재실행 금지.')
    if category == 'STORAGE':
        code = row.get('error_code') or row.get('warning') or row.get('cleanup_error')
        if code:
            cause, storage_action = _STORAGE_VIEW.get(code, (
                '저장 오류 원인 미확인', '상세 기록과 원본 저장 상태를 확인하십시오.'))
            next_action = storage_action
        stop_reason = row.get('retry_stop_reason')
        # Add the final control stop separately from the I/O cause. Older
        # schema-1 rows lack this field; preserve their existing projection.
        if outcome != 'SUCCEEDED' and stop_reason != code and stop_reason in _STORAGE_VIEW:
            stop_cause, stop_action = _STORAGE_VIEW[stop_reason]
            cause = (cause + ' / 중단 사유: ' + stop_cause) if cause else stop_cause
            next_action = (next_action + ' ' + stop_action) if next_action else stop_action
        if row.get('publication_state') == 'UNCERTAIN':
            next_action = '자동 재저장 및 API 재호출 금지. 대상 파일의 존재와 무결성을 확인하십시오.'
        elif row.get('published') and outcome != 'SUCCEEDED':
            next_action = '이미 생성된 원본을 유지하고 기록 실패 원인을 확인하십시오. API 재호출 금지.'
    if outcome not in ('STARTED', 'SUCCEEDED'):
        cause = cause or '원인 미확인 — 상세 기록 확인 필요'
        next_action = next_action or '상세 기록과 현재 처리 상태를 확인하십시오. 임의로 재실행하지 마십시오.'
    return dict(occurred_at=row['occurred_at'],work_code=row['work_code'],level=row['level'],message=text,cause=cause,next_action=next_action)


# Closed vocabulary: the work view never displays arbitrary error text.
_ERROR_CAUSE = {
    'TRANSIENT_SERVER':'일시적 서버 오류', 'TRANSIENT_NETWORK':'일시적 연결 오류',
    'TIMEOUT':'응답 시간 초과', 'RATE_LIMIT':'호출 제한', 'TOKEN_EXPIRED':'토큰 만료 확인',
    'AUTH_ERROR':'인증 또는 권한 오류', 'INVALID_REQUEST':'잘못된 요청',
    'PARSE_ERROR':'응답 형식 분석 실패', 'SCHEMA_ERROR':'응답 구조 불일치',
    'MISSING_TARGET':'필요한 대상 미확인', 'VERIFY_PENDING':'결과 검증 미완료',
    'IDENTITY_CONFLICT':'식별번호 불일치', 'MAPPING_ERROR':'상품 매핑 오류',
    'RATE_NOT_FOUND':'운임 정보 없음', 'DB_BUSY':'DB 잠금',
    'FILE_TRANSIENT':'일시적 파일 오류', 'STORAGE_ERROR':'저장 오류',
    'INTEGRITY_ERROR':'파일 무결성 오류', 'PUBLISH_UNKNOWN':'원본 파일 생성 여부 미확인',
    'MUTATION_UNKNOWN':'외부 변경 결과 미확인', 'COMMIT_UNKNOWN':'DB 반영 결과 미확인',
}
_OUTCOME_ACTION = {
    'VERIFY_REQUIRED':'자동 재전송 금지. 외부 반영 여부 확인 필요',
    'COMMIT_CHECK_REQUIRED':'재실행 전 DB 반영 여부 확인 필요',
}
_STORAGE_VIEW = {
    'TARGET_EXISTS':('같은 식별번호의 원본 파일 또는 저장 점유가 이미 존재함','덮어쓰기 금지. 기존 파일과 저장 대상의 일치 여부를 확인하십시오.'),
    'PUBLISH_UNCERTAIN':('원본 파일 생성 여부 미확인','자동 재저장 금지. 대상 파일의 존재와 무결성을 확인하십시오.'),
    'TEMPORARY_IO':('일시적 파일 접근 오류','재시도 결과 및 저장 상태를 확인하십시오.'),
    'STORAGE_IO_ERROR':('저장 장치 접근 오류 (권한·용량 등 세부 원인 미확인)','저장 경로의 권한과 여유 공간을 확인하십시오.'),
    'PATH_ACCESS_ERROR':('경로 접근 실패','저장 경로 및 접근 권한을 확인하십시오.'),
    'PATH_NOT_FOUND':('지정된 저장 경로가 존재하지 않음','저장 경로의 존재 여부를 확인하십시오.'),
    'PATH_WRONG_TYPE':('저장 경로의 파일·디렉터리 유형 불일치','지정된 경로의 파일·디렉터리 유형을 확인하십시오.'),
    'ROOT_NOT_DIRECTORY':('저장 루트가 디렉터리가 아님','저장 루트 설정과 경로 유형을 확인하십시오.'),
    'PATH_TOO_LONG':('저장 경로 길이 제한 초과','저장 경로 길이와 환경 설정을 확인하십시오.'),
    'UNSAFE_DIRECTORY':('허용되지 않는 디렉터리 유형 또는 링크 발견','링크 및 디렉터리 유형을 확인하십시오. 다른 경로로 임의 저장하지 마십시오.'),
    'INVALID_PATH_COMPONENT':('잘못된 경로 구성 요소','경로 설정과 업무 식별번호를 확인하십시오.'),
    'INVALID_ABSOLUTE_PATH':('유효하지 않은 절대경로','저장 루트의 절대경로 설정을 확인하십시오.'),
    'LIVE_ACCESS_NOT_ENABLED':('운영 경로 연결 미활성화','운영 경로 연결 상태를 확인하십시오.'),
    'LIVE_PATH_NOT_APPROVED':('승인되지 않은 운영 저장 경로','신규 엔진 전용 경로 설정을 확인하십시오.'),
    'LIVE_LINK_OR_REPARSE_POINT':('운영 경로에서 링크 또는 재분석 지점 발견','경로 구성과 링크 여부를 확인하십시오.'),
    'PATH_OUTSIDE_ROOT':('지정된 저장 루트 범위 이탈','저장 루트와 대상 경로를 확인하십시오. 다른 경로로 임의 저장하지 마십시오.'),
    'SIZE_MISMATCH':('저장 파일 크기 불일치','원본을 정상 처리하지 말고 저장 결과를 확인하십시오.'),
    'HASH_MISMATCH':('저장 파일 해시 불일치','원본을 정상 처리하지 말고 무결성을 확인하십시오.'),
    'TEMP_CLEANUP_FAILED':('임시 파일 정리 실패','확인된 원본을 유지하고 임시 파일을 점검하십시오.'),
    'ATTEMPT_RECORD_FAILED':('저장 시도 기록 실패','원본 저장 상태와 기록 누락 여부를 확인하십시오.'),
    'ATOMIC_PUBLISH_UNSUPPORTED':('안전한 파일 게시 방식 미지원','저장 환경을 확인하십시오. 다른 경로로 임의 저장하지 마십시오.'),
    'ATTEMPT_BUDGET':('실행 예산 소진','실행 이력과 미완료 작업을 확인하십시오.'),
    'MAX_ATTEMPTS':('최대 저장 시도 횟수 도달','저장 오류 원인과 기존 파일을 확인하십시오.'),
    'DEADLINE':('실행 시간 제한 도달','저장 상태를 확인하십시오.'),
    'DEADLINE_BEFORE_WAIT':('재시도 대기시간 부족','저장 상태를 확인하십시오.'),
    'CANCELLED':('실행 중단','미완료 작업과 저장 상태를 확인하십시오.'),
    'CANCELLED_DURING_WAIT':('재시도 대기 중 중단','미완료 작업과 저장 상태를 확인하십시오.'),
    'CLOCK_DEPENDENCY_ERROR':('실행 시간 확인 실패','시간 확인 기능과 실행 이력을 점검하십시오.'),
    'CANCEL_DEPENDENCY_ERROR':('실행 중단 여부 확인 실패','중단 상태와 실행 이력을 점검하십시오.'),
    'WAIT_DEPENDENCY_ERROR':('재시도 대기 처리 실패','대기 처리 기능과 실행 이력을 점검하십시오.'),
    'DELAY_DEPENDENCY_ERROR':('재시도 간격 계산 실패','재시도 설정과 실행 이력을 점검하십시오.'),
    'NESTED_RETRY':('중첩 재시도 차단','실행 구조를 점검하십시오.'),
    'POLICY_SAFETY_MISMATCH':('재시도 정책과 작업 유형 불일치','작업 유형 및 재시도 정책을 점검하십시오.'),
}


_DB_CAUSE = {
    'DB_BUSY':'DB 잠금', 'COMMIT_UNKNOWN':'DB 반영 결과 미확인',
    'DB_CLEANUP_ERROR':'DB 연결 또는 커서 종료 실패', 'DB_ROLLBACK_ERROR':'Rollback 확인 실패',
    'DB_ERROR':'DB 처리 오류', 'PLAN_CONFLICT':'동일 작업의 내용 불일치',
    'STALE_VERSION':'업무 데이터 버전 불일치', 'REGISTRATION_MISSING':'작업 등록 증거 누락',
    'REGISTRY_INTEGRITY_ERROR':'작업 등록 무결성 오류', 'APPLIED_EVIDENCE_MISMATCH':'반영 증거 불일치',
    'DB_IDENTITY_MISMATCH':'DB 식별정보 불일치', 'DB_INTEGRITY_CHECK_FAILED':'DB 무결성 검증 실패',
    'RECONCILIATION_EVIDENCE_UNCONFIRMED':'대사 증거 확인 실패',
    'REGISTRATION_CLEANUP_ERROR':'등록 후 자원 종료 실패',
    'APPLICATION_CLEANUP_ERROR':'업무 반영 후 자원 종료 실패',
    'REGISTERED_NOT_REPLAYED':'등록 작업 자동 재실행 보류',
    'PREVIOUS_CYCLE_NOT_REPLAYED':'이전 실행 자동 재실행 보류',
    'MAX_ATTEMPTS':'최대 시도 횟수 도달', 'ATTEMPT_BUDGET':'공유 실행 예산 소진',
    'DEADLINE':'실행 시간 제한 도달', 'DEADLINE_BEFORE_WAIT':'재시도 대기시간 부족',
    'CANCELLED':'실행 중단', 'CANCELLED_DURING_WAIT':'재시도 대기 중 중단',
    'CLOCK_DEPENDENCY_ERROR':'실행 시간 확인 실패', 'WAIT_DEPENDENCY_ERROR':'재시도 대기 실패',
    'CANCEL_DEPENDENCY_ERROR':'실행 중단 여부 확인 실패', 'DB_EXECUTION_INTERRUPTED':'DB 실행 중단 — 반영 증거 확인 필요',
    'OBSERVATION_LIMIT':'최대 대사 횟수 도달', 'NOT_RETRYABLE':'자동 재실행 불가',
    'OBSERVATION_CLEANUP_ERROR':'대사 후 자원 종료 실패',
    'SUCCESS':'완료',
}
_DB_STOP_CODES = frozenset(_DB_CAUSE)


def _db_error_code(result):
    if result.error is None:
        if result.cleanup_errors:
            return 'DB_CLEANUP_ERROR'
        if result.rollback_error:
            return 'DB_ROLLBACK_ERROR'
        return None
    if type(result.sqlite_code) is int and result.sqlite_code & 255 in (5,6):
        return 'DB_BUSY'
    if result.error in _DB_STOP_CODES:
        return result.error
    if result.state.value == 'UNKNOWN':
        return 'COMMIT_UNKNOWN'
    return 'DB_ERROR'
