"""Local immutable response storage. No network, parsing of business fields or DB.

Caller must establish content eligibility before passing bytes. LIVE is restricted
 to explicitly connected, prepared channel roots; directory checks are not a
 defence against an adversary replacing directories concurrently.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import errno
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

from .errors import ErrorFacts, ErrorKind, Safety
from .identifiers import IdentifierKind, parse_identifier
from .paths import PathLayout, PathError
from .retry import (AttemptOutcome, Budget, Dependencies, OperationContext,
                    RetryPolicy, RetryResult, Status, execute)


class ContentDisposition(str, Enum):
    ORIGINAL = 'ORIGINAL'
    REDACTED = 'REDACTED'
    FORBIDDEN = 'FORBIDDEN'
    UNKNOWN = 'UNKNOWN'


class ResponsePurpose(str, Enum):
    ORDER_RESPONSE = 'ORDER_RESPONSE'
    AUTH_RESPONSE = 'AUTH_RESPONSE'
    UNKNOWN = 'UNKNOWN'


class PublicationState(str, Enum):
    # State of this invocation, not a claim that the target path is empty.
    NOT_PUBLISHED = 'NOT_PUBLISHED'
    PUBLISHED = 'PUBLISHED'
    UNCERTAIN = 'UNCERTAIN'


class RawStoreError(ValueError):
    """Fixed diagnostic code only; never includes payload or OS exception text."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class StoredResponse:
    attempt_code: str
    relative_path: str
    received_at: datetime
    stored_at: datetime
    sha256: str
    byte_count: int
    disposition: ContentDisposition
    warning: str | None = None


@dataclass(frozen=True)
class StorageResult:
    retry: RetryResult[StoredResponse] = field(repr=False)
    error_code: str | None = None
    published_response: StoredResponse | None = None
    publication_state: PublicationState = PublicationState.NOT_PUBLISHED
    target_ref: str | None = None
    expected_sha256: str | None = None
    expected_byte_count: int | None = None
    cleanup_error: str | None = None
    temp_ref: str | None = None
    first_storage_error_code: str | None = None
    last_storage_error_code: str | None = None

    @property
    def success(self):
        return self.retry.status is Status.SUCCEEDED

    @property
    def stored(self):
        return self.published_response


_PREFIXES = {'naver': 'NV', 'coupang': 'CP'}
_SUFFIXES = ('.json', '.bin', '.redacted.json', '.redacted.bin')


def _reject_constant(_):
    raise ValueError('NON_JSON_CONSTANT')


def _suffix(body, disposition):
    try:
        json.loads(body, parse_constant=_reject_constant, parse_int=str, parse_float=str)
        ext = '.json'
    except (ValueError, UnicodeError, RecursionError):
        ext = '.bin'
    return ('.redacted' if disposition is ContentDisposition.REDACTED else '') + ext


def _check_length(path):
    # Conservative legacy Win32 policy; longer paths require explicit validation.
    def units(value):
        return len(value.encode('utf-16-le')) // 2
    if units(str(path)) > 259 or any(units(p) > 255 for p in path.parts[1:]):
        raise RawStoreError('PATH_TOO_LONG')


def _check_dir(path):
    for p in (*reversed(path.parents), path):
        info = p.lstat()
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or getattr(info, 'st_file_attributes', 0) & 0x400):
            raise RawStoreError('UNSAFE_DIRECTORY')


def _dir_identity(path):
    _check_dir(path)
    info = path.lstat()
    return info.st_dev, info.st_ino


def _require_same_dir(path, identity):
    if _dir_identity(path) != identity:
        raise RawStoreError('UNSAFE_DIRECTORY')


def _ensure_dirs(layout, base, target):
    layout.require_directory(base)
    _check_dir(base)
    current = base
    for component in target.relative_to(base).parts:
        current = current / component
        _check_length(current)
        _check_dir(current.parent)
        try:
            current.mkdir()
        except FileExistsError:
            pass
        _check_dir(current)
    layout.require_directory(target)


def _exists(path):
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False


def _write_temp(fd, body):
    # Ownership of fd transferred here, including on failure.
    with os.fdopen(fd, 'wb') as stream:
        if stream.write(body) != len(body):
            raise OSError(errno.EIO, 'SHORT_WRITE')
        stream.flush()
        os.fsync(stream.fileno())


def _transient(exc):
    return (getattr(exc, 'winerror', None) in (32, 33)
            or exc.errno in (errno.EAGAIN, errno.EBUSY, errno.EINTR))


def save_response(layout: PathLayout, channel: str, attempt_code: str,
                  received_at: datetime, body: bytes, disposition: ContentDisposition,
                  budget: Budget, dependencies: Dependencies | None = None, *,
                  purpose: ResponsePurpose, _publication_identity=None) -> StorageResult:
    """Store eligible response bytes exactly; explicit classification is mandatory.

    No response is represented by not calling this function. Empty bytes are a
    received response. Invalid inputs raise RawStoreError before filesystem I/O.
    The caller owns shared budget and must call outside other retry callbacks.
    """
    if not isinstance(layout, PathLayout):
        raise RawStoreError('INVALID_LAYOUT')
    if type(channel) is not str or channel not in _PREFIXES:
        raise RawStoreError('UNSUPPORTED_CHANNEL')
    try:
        parts = parse_identifier(attempt_code)
    except ValueError:
        raise RawStoreError('INVALID_ATTEMPT_CODE') from None
    if parts.kind is not IdentifierKind.ATTEMPT or parts.prefix != _PREFIXES[channel]:
        raise RawStoreError('INVALID_ATTEMPT_CODE')
    if type(body) is not bytes:
        raise RawStoreError('IMMUTABLE_BYTES_REQUIRED')
    if purpose is not ResponsePurpose.ORDER_RESPONSE:
        raise RawStoreError('RESPONSE_PURPOSE_NOT_APPROVED')
    if not isinstance(disposition, ContentDisposition) or disposition not in (
            ContentDisposition.ORIGINAL, ContentDisposition.REDACTED):
        raise RawStoreError('CONTENT_NOT_APPROVED')
    if not isinstance(received_at, datetime) or received_at.utcoffset() is None:
        raise RawStoreError('AWARE_RECEIVED_TIME_REQUIRED')
    received_at = received_at.astimezone(timezone.utc)
    work, execution, request, attempt = attempt_code.rsplit('-', 3)
    execution_code = work + '-' + execution
    base = layout.root / 'data' / channel / 'raw' / 'logistics_core'
    directory = layout.raw_dir(channel, execution_code)
    stem = request + '-' + attempt
    target = directory / (stem + _suffix(body, disposition))
    claim = directory / ('.' + stem + '.claim')
    _check_length(claim)
    _check_length(target)
    _check_length(directory / ('.raw-' + 'x' * 8 + '.tmp'))
    digest = hashlib.sha256(body).hexdigest()
    context = OperationContext(work, execution_code, attempt_code, Safety.LOCAL_REPLAY_SAFE)
    failure = None
    first_storage_error = None
    last_storage_error = None
    published_response = None
    publication_state = PublicationState.NOT_PUBLISHED
    cleanup_error = None
    temp_ref = None
    target_ref = target.relative_to(layout.root).as_posix()

    def operation(_number, _remaining):
        nonlocal failure, published_response, publication_state, cleanup_error, temp_ref
        nonlocal first_storage_error, last_storage_error
        temp = None
        claim_id = directory_id = None
        native_id = None
        published = False
        stage = 'prepare'
        warning = None
        failure = None
        cleanup_error = None
        temp_ref = None
        publication_state = PublicationState.NOT_PUBLISHED
        kind = ErrorKind.STORAGE_ERROR
        try:
            _ensure_dirs(layout, base, directory)
            directory_id = _dir_identity(directory)
            try:
                claim.mkdir()
            except FileExistsError:
                raise RawStoreError('TARGET_EXISTS') from None
            claim_id = _dir_identity(claim)
            _require_same_dir(directory, directory_id)
            if any(_exists(directory / (stem + ext)) for ext in _SUFFIXES):
                raise RawStoreError('TARGET_EXISTS')
            stage = 'write'
            fd, name = tempfile.mkstemp(prefix='.raw-', suffix='.tmp', dir=directory)
            temp = Path(name)
            if _publication_identity is not None:
                try:
                    info = os.fstat(fd)
                    native_id = (info.st_dev, info.st_ino)
                except BaseException:
                    os.close(fd)
                    raise
            _write_temp(fd, body)
            if temp.stat().st_size != len(body):
                raise RawStoreError('SIZE_MISMATCH')
            with temp.open('rb') as stream:
                info = os.fstat(stream.fileno())
                if _publication_identity is not None and (info.st_dev, info.st_ino) != native_id:
                    raise RawStoreError('PUBLISH_UNCERTAIN')
                if hashlib.file_digest(stream, 'sha256').hexdigest() != digest:
                    raise RawStoreError('HASH_MISMATCH')
            _require_same_dir(directory, directory_id)
            _require_same_dir(claim, claim_id)
            if any(_exists(directory / (stem + ext)) for ext in _SUFFIXES):
                raise RawStoreError('TARGET_EXISTS')
            stage = 'publish'
            publication_state = PublicationState.UNCERTAIN
            try:
                os.link(temp, target)
                published = True
            except FileExistsError:
                publication_state = PublicationState.NOT_PUBLISHED
                raise RawStoreError('TARGET_EXISTS') from None
            except OSError as exc:
                # Never blindly replay an uncertain publication.
                target_absent = False
                try:
                    target_absent = not _exists(target)
                    published = not target_absent and os.path.samefile(temp, target)
                except OSError:
                    published = False
                if not published:
                    if target_absent and (exc.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EXDEV) or getattr(exc, 'winerror', None) in (1, 50)):
                        publication_state = PublicationState.NOT_PUBLISHED
                        raise RawStoreError('ATOMIC_PUBLISH_UNSUPPORTED') from None
                    raise RawStoreError('PUBLISH_UNCERTAIN') from None
            if published:
                try:
                    _require_same_dir(directory, directory_id)
                    _require_same_dir(claim, claim_id)
                except (OSError, RawStoreError):
                    # A pathname change may already have moved the published
                    # bytes. Do not claim success or delete through that path.
                    published = False
                    raise RawStoreError('PUBLISH_UNCERTAIN') from None
                publication_state = PublicationState.PUBLISHED
        except (RawStoreError, PathError) as exc:
            failure = exc.code
        except OSError as exc:
            if stage != 'publish' and _transient(exc):
                failure, kind = 'TEMPORARY_IO', ErrorKind.FILE_TRANSIENT
            else:
                failure = 'STORAGE_IO_ERROR'
        finally:
            if temp is not None:
                try:
                    _require_same_dir(directory, directory_id)
                    _require_same_dir(claim, claim_id)
                    temp.unlink()
                except (OSError, RawStoreError):
                    cleanup_error = 'TEMP_CLEANUP_FAILED'
                    temp_ref = temp.relative_to(layout.root).as_posix()
                    if published:
                        warning = cleanup_error
                    else:
                        # Preserve the original cause; do not retry with a
                        # possibly retained temp file after failed cleanup.
                        failure = failure or cleanup_error
                        kind = ErrorKind.STORAGE_ERROR
            if (claim_id is not None and cleanup_error is None
                    and publication_state is not PublicationState.UNCERTAIN):
                try:
                    _require_same_dir(directory, directory_id)
                    _require_same_dir(claim, claim_id)
                    claim.rmdir()
                except (OSError, RawStoreError):
                    cleanup_error = 'TEMP_CLEANUP_FAILED'
                    if published:
                        warning = cleanup_error
                    else:
                        failure = failure or cleanup_error
                        kind = ErrorKind.STORAGE_ERROR
        if published and _publication_identity is not None and cleanup_error is None:
            # The original writer supplies the checked temp identity, not an
            # identity inferred from the target after publication.
            try:
                _require_same_dir(directory, directory_id)
                info = target.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                        (info.st_dev, info.st_ino) != native_id):
                    raise RawStoreError('PUBLISH_UNCERTAIN')
                _publication_identity(native_id)
            except (OSError, RawStoreError):
                published = False
                publication_state = PublicationState.UNCERTAIN
        if published:
            failure = None
            result = StoredResponse(attempt_code, target.relative_to(layout.root).as_posix(),
                                    received_at, datetime.now(timezone.utc), digest,
                                    len(body), disposition, warning)
            published_response = result
            return AttemptOutcome.ok(result, raw_ref=result.relative_path)
        if publication_state is PublicationState.UNCERTAIN:
            failure = 'PUBLISH_UNCERTAIN'
            kind = ErrorKind.PUBLISH_UNKNOWN
        if failure is not None:
            first_storage_error = first_storage_error or failure
            last_storage_error = failure
        return AttemptOutcome.fail(ErrorFacts(kind, replay_safe=kind is ErrorKind.FILE_TRANSIENT))

    retry = execute(operation, context, RetryPolicy.FILE_RETRY, budget, dependencies)
    return StorageResult(retry, None if retry.status is Status.SUCCEEDED else failure or retry.stop_reason,
                         published_response, publication_state, target_ref, digest,
                         len(body), cleanup_error, temp_ref,
                         first_storage_error, last_storage_error)
