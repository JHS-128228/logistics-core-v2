"""DATA-04 D2 private bootstrap primitives, not a persistent DB entry point.

Private synthetic scratch roots only. Reuse CORE native file checks and locks.
Windows publication is a candidate for native execution verification, not a
power-loss guarantee or authorization of operating paths.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import threading
import uuid

from ._db_boundary import BoundaryError, _identity, _stat, _posix_check, _linux_filesystem
from .account_gate import _lock, _unlock
from .raw_store import _write_temp

_PREFIX = 'logistics-core04-pair-'
_LOCK = 'bootstrap.lock'
_INITIAL = 'initializing.json'
_STAGE = '.initializing.stage'
_MAX_BYTES = 2 * 1024 * 1024
_MODE = 'SYNTHETIC_PERSISTENT'
_TOKEN = re.compile(r'[0-9a-f]{32}')


def _require_platform():
    if not ((sys.platform == 'linux' and os.name == 'posix') or
            (sys.platform == 'win32' and os.name == 'nt')):
        raise BoundaryError('PERSISTENT_PUBLICATION_PLATFORM_UNSUPPORTED')


def _canonical(value, *, limit=_MAX_BYTES):
    try:
        raw = json.dumps(value, sort_keys=True, ensure_ascii=False,
                         separators=(',', ':'), allow_nan=False).encode('utf-8')
    except (TypeError, ValueError, UnicodeError, RecursionError) as exc:
        raise BoundaryError('PERSISTENT_METADATA_INVALID') from exc
    if limit is not None and len(raw) > limit:
        raise BoundaryError('PERSISTENT_METADATA_LIMIT')
    return raw


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise BoundaryError('PERSISTENT_METADATA_DUPLICATE_KEY')
        result[key] = value
    return result


def _constant(_):
    raise BoundaryError('PERSISTENT_METADATA_INVALID')


def _parse(raw, *, limit=_MAX_BYTES):
    if type(raw) is not bytes or (limit is not None and len(raw) > limit):
        raise BoundaryError('PERSISTENT_METADATA_LIMIT')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_object,
                           parse_constant=_constant)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise BoundaryError('PERSISTENT_METADATA_INVALID') from exc
    if type(value) is not dict or _canonical(value,limit=limit) != raw:
        raise BoundaryError('PERSISTENT_METADATA_NOT_CANONICAL')
    return value


def _checked_stat(path, directory, *, private, ancestor=False):
    _require_platform()
    info = _stat(path, directory)
    if os.name == 'nt':
        from ._db_windows_boundary import WindowsBoundary
        WindowsBoundary().check(path, private=private, ancestor=ancestor)
    else:
        _posix_check(path, info, private=private, ancestor=ancestor)
    return info


def _check(path, directory, *, private):
    return _identity(_checked_stat(path, directory, private=private, ancestor=not private))


def _parent_path():
    _require_platform()
    if os.name == 'nt':
        from ._db_windows_boundary import WindowsBoundary
        return WindowsBoundary().parent()
    return Path('/tmp')


def _parent():
    path = _parent_path()
    if os.name == 'nt':
        from ._db_windows_boundary import WindowsBoundary
        WindowsBoundary().filesystem(path)
        return tuple(_check(p, True, private=(p == path)) for p in (*reversed(path.parents), path))
    _linux_filesystem(path)
    return tuple(_check(p, True, private=False) for p in (Path('/'), path))


def _fsync_dir(path, expected):
    if os.name == 'nt':
        from ._persistent_windows import flush_directory
        if _check(path, True, private=True) != expected:
            raise BoundaryError('PERSISTENT_DIRECTORY_CHANGED')
        flush_directory(path, expected)
        if _check(path, True, private=True) != expected:
            raise BoundaryError('PERSISTENT_DIRECTORY_CHANGED')
        return
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        if _identity(os.fstat(fd)) != expected:
            raise BoundaryError('PERSISTENT_DIRECTORY_CHANGED')
        os.fsync(fd)
    finally:
        os.close(fd)


def _file_flags():
    return getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NONBLOCK', 0)


def _read_role_marker(fd, path, identity):
    """Observe the leased byte, including malformed length, without writing."""
    info = os.fstat(fd)
    named = _checked_stat(path, False, private=True)
    if _identity(info) != identity or _identity(named) != identity:
        raise BoundaryError('PERSISTENT_CLOSE_BARRIER_INVALID')
    if info.st_size != 1 or named.st_size != 1:
        return None
    if os.lseek(fd, 0, os.SEEK_SET) != 0:
        raise BoundaryError('PERSISTENT_CLOSE_BARRIER_INVALID')
    value = os.read(fd, 1)
    if len(value) != 1:
        raise BoundaryError('PERSISTENT_CLOSE_BARRIER_INVALID')
    return value


def _role_marker(fd, path, identity, expected, *, update=None, flush=False):
    """Exact role-lock byte I/O on the caller's already leased descriptor."""
    if expected not in (b'\x00', b'\x01') or update not in (None, b'\x00', b'\x01'):
        raise BoundaryError('PERSISTENT_CLOSE_BARRIER_INVALID')
    def read():
        value = _read_role_marker(fd, path, identity)
        if value is None:
            raise BoundaryError('PERSISTENT_CLOSE_BARRIER_INVALID')
        return value
    if read() != expected:
        raise BoundaryError('PERSISTENT_CLOSE_BARRIER_UNCONFIRMED')
    if update is not None:
        if os.lseek(fd, 0, os.SEEK_SET) != 0 or os.write(fd, update) != 1:
            raise BoundaryError('PERSISTENT_CLOSE_BARRIER_WRITE_UNCONFIRMED')
    if flush or update is not None:
        os.fsync(fd)
        if read() != (expected if update is None else update):
            raise BoundaryError('PERSISTENT_CLOSE_BARRIER_UNCONFIRMED')


def _move_stage(stage, target, stage_id, *, old_id=None):
    """Checked same-parent publication; caller holds the stable lease.

    Windows WRITE_THROUGH uses the exact native operation tested by the probe.
    A failed native operation is not retried or silently replaced with another.
    Caller must flush the parent and validate its own metadata afterwards.
    """
    if stage.parent != target.parent or stage == target or _check(stage, False, private=True) != stage_id:
        raise BoundaryError('PERSISTENT_STAGE_CHANGED')
    if old_id is not None and _check(target, False, private=True) != old_id:
        raise BoundaryError('PERSISTENT_PUBLICATION_STALE')
    if os.name == 'nt':
        from ._persistent_windows import move_file
        move_file(stage, target, replace=old_id is not None)
    elif old_id is None:
        os.link(stage, target, follow_symlinks=False)
        a, b = target.lstat(), stage.lstat()
        if _identity(a) != stage_id or _identity(b) != stage_id or a.st_nlink != 2 or b.st_nlink != 2:
            raise BoundaryError('PERSISTENT_PUBLICATION_CHANGED')
        stage.unlink()
    else:
        os.replace(stage, target)
    if stage.exists() or stage.is_symlink() or _check(target, False, private=True) != stage_id:
        raise BoundaryError('PERSISTENT_PUBLICATION_CHANGED')


def _new_file(path, raw):
    # CORE raw publication already owns and closes the descriptor, checks a
    # short write, flushes and fsyncs the file. Directory durability is ours.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | _file_flags(), 0o600)
    _write_temp(fd, raw)
    return _check(path, False, private=True)


def _read_bytes(path, *, limit=_MAX_BYTES, expected=None):
    """Exact private-file observation; None is explicit for workload metadata.

    Read at most the observed size in chunks, then check EOF and identity/size.
    The chunk size is a buffer size, not a workload limit.
    """
    named = _checked_stat(path, False, private=True)
    identity = _identity(named)
    if expected is not None and identity != expected:
        raise BoundaryError('PERSISTENT_METADATA_CHANGED')
    size = named.st_size
    if limit is not None and size > limit:
        raise BoundaryError('PERSISTENT_METADATA_LIMIT')
    fd = os.open(path, os.O_RDONLY | _file_flags())
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if _identity(before) != identity or before.st_size != size:
            raise BoundaryError('PERSISTENT_METADATA_CHANGED')
        remaining = size
        chunks = []
        while remaining:
            chunk = stream.read(min(remaining, 64 * 1024))
            if not chunk:
                raise BoundaryError('PERSISTENT_METADATA_CHANGED')
            chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(stream.fileno())
        if stream.read(1) or _identity(after) != identity or after.st_size != size:
            raise BoundaryError('PERSISTENT_METADATA_CHANGED')
        raw = b''.join(chunks)
    named = _checked_stat(path, False, private=True)
    if _identity(named) != identity or named.st_size != size:
        raise BoundaryError('PERSISTENT_METADATA_CHANGED')
    return raw


def _read_file(path, *, limit=_MAX_BYTES):
    return _parse(_read_bytes(path, limit=limit),limit=limit)


@dataclass(frozen=True)
class _BootstrapRef:
    """Trusted internal creation receipt; never a credential or DB capability."""
    path: Path
    parent_ids: tuple
    root_id: tuple
    lock_id: tuple
    pair_id: str
    creation_intent: str

    def _validate(self):
        # Check lexical canonical form before touching even the parent path.
        if (type(self.path) is not type(Path()) or self.path.parent != _parent_path()
                or not re.fullmatch(_PREFIX + r'[a-z0-9_]{8}', self.path.name)
                or type(self.pair_id) is not str or not _TOKEN.fullmatch(self.pair_id)
                or type(self.creation_intent) is not str or not _TOKEN.fullmatch(self.creation_intent)):
            raise BoundaryError('PERSISTENT_SCRATCH_REF_INVALID')
        if _parent() != self.parent_ids:
            raise BoundaryError('PERSISTENT_PARENT_CHANGED')
        if _check(self.path, True, private=True) != self.root_id:
            raise BoundaryError('PERSISTENT_ROOT_CHANGED')
        if _check(self.path / _LOCK, False, private=True) != self.lock_id:
            raise BoundaryError('PERSISTENT_ANCHOR_CHANGED')

    def _initial_record(self):
        return dict(bootstrap_version=1, mode=_MODE, state='INITIALIZING',
                    pair_id=self.pair_id, creation_intent=self.creation_intent,
                    parent_ids=[list(x) for x in self.parent_ids],
                    root_id=list(self.root_id), bootstrap_lock_id=list(self.lock_id))


class _BootstrapLease:
    """Nonblocking stable native lease; no public DB or lifecycle mutator."""
    def __init__(self, ref, fd, *, creating=False):
        self._ref = ref
        self._fd = fd
        self._thread = threading.get_ident()
        self._failed = False
        self._creating = creating

    def _check(self):
        if self._fd is None or self._failed or self._thread != threading.get_ident():
            raise BoundaryError('PERSISTENT_LEASE_BLOCKED')
        self._ref._validate()
        if _identity(os.fstat(self._fd)) != self._ref.lock_id:
            raise BoundaryError('PERSISTENT_ANCHOR_CHANGED')

    def _publish_initial(self):
        """Exclusive first publication; no replacement or stage promotion."""
        try:
            self._check()
            if not self._creating:
                raise BoundaryError('PERSISTENT_CREATION_LEASE_REQUIRED')
            self._creating = False
            root = self._ref.path
            if {p.name for p in root.iterdir()} != {_LOCK}:
                raise BoundaryError('PERSISTENT_INITIALIZATION_NOT_EMPTY')
            raw = _canonical(self._ref._initial_record())
            stage = root / _STAGE
            stage_id = _new_file(stage, raw)
            self._check()
            if _check(stage, False, private=True) != stage_id:
                raise BoundaryError('PERSISTENT_STAGE_CHANGED')
            _move_stage(stage, root / _INITIAL, stage_id)
            _fsync_dir(root, self._ref.root_id)
            self._check()
            if _canonical(_read_file(root / _INITIAL)) != raw:
                raise BoundaryError('PERSISTENT_PUBLICATION_CHANGED')
        except BaseException:
            self._failed = True
            raise

    def _inspect(self):
        """Non-authoritative diagnosis only, including after process restart."""
        self._check()
        root = self._ref.path
        entries = {p.name for p in root.iterdir()}
        if entries != {_LOCK, _INITIAL}:
            raise BoundaryError('PERSISTENT_PARTIAL_OR_UNEXPECTED_PUBLICATION')
        record = _read_file(root / _INITIAL)
        if _canonical(record) != _canonical(self._ref._initial_record()):
            raise BoundaryError('PERSISTENT_BOOTSTRAP_BINDING_MISMATCH')
        self._check()
        return 'PARTIAL_INIT', hashlib.sha256(_canonical(record)).hexdigest()


@contextmanager
def _hold_bootstrap(ref, *, _creating=False):
    if type(ref) is not _BootstrapRef:
        raise BoundaryError('PERSISTENT_SCRATCH_REF_INVALID')
    ref._validate()
    fd = os.open(ref.path / _LOCK, os.O_RDWR | _file_flags())
    acquired = False
    lease = None
    try:
        if _identity(os.fstat(fd)) != ref.lock_id:
            raise BoundaryError('PERSISTENT_ANCHOR_CHANGED')
        _lock(fd)
        acquired = True
        lease = _BootstrapLease(ref, fd, creating=_creating)
        lease._check()
        yield lease
    finally:
        try:
            if acquired:
                _unlock(fd)
        finally:
            if lease is not None:
                lease._fd = None
            os.close(fd)


def _create_bootstrap():
    """Reserve a new scratch root, durably publish INITIALIZING, no READY.

    No path argument, no fallback, no automatic cleanup on failure. The caller
    must retain the creation receipt; a future full descriptor entry point is
    not implemented here. Every return is diagnostic, not usable authority.
    """
    parent = _parent_path()
    parents = _parent()
    root = Path(tempfile.mkdtemp(prefix=_PREFIX, dir=parent))
    try:
        root_id = _check(root, True, private=True)
        _fsync_dir(parent, parents[-1])
        if _parent() != parents:
            raise BoundaryError('PERSISTENT_PARENT_CHANGED')
        lock_id = _new_file(root / _LOCK, b'\x00')
        _fsync_dir(root, root_id)
        ref = _BootstrapRef(root, parents, root_id, lock_id, uuid.uuid4().hex, uuid.uuid4().hex)
        with _hold_bootstrap(ref, _creating=True) as lease:
            lease._publish_initial()
            lease._inspect()
        return ref
    except BaseException as exc:
        exc.add_note(f'Preserved synthetic initialization root: {root}')
        raise
