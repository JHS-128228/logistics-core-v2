"""Disposable, account-scoped OS locks; no operating path or DB attachment.

One trusted coordinator creates a scope, shares it with spawn workers, and
joins workers before explicit cleanup. Lock release never proves business success.
"""
from contextlib import contextmanager
import errno
import os
import threading
from ._db_boundary import BoundaryError, OwnedRoot, _platform, _identity
from .identifiers import parse_identifier, IdentifierKind


class AccountBusy(RuntimeError):
    pass


def _lock(fd):
    try:
        if os.name == 'nt':
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as exc:
        if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EWOULDBLOCK) or getattr(exc, 'winerror', None) in (32, 33):
            raise AccountBusy('ACCOUNT_BUSY') from None
        raise


def _unlock(fd):
    if os.name == 'nt':
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_UN)


class AccountGate:
    def __init__(self, accounts):
        accounts = tuple(accounts)
        if not accounts or len(set(accounts)) != len(accounts) or any(
                parse_identifier(a).kind is not IdentifierKind.ACCOUNT for a in accounts):
            raise ValueError('INVALID_ACCOUNTS')
        self._owner = os.getpid()
        self._roots = {a: OwnedRoot(lock_file=True) for a in accounts}
        self._local_init()

    def _local_init(self):
        self._mutex = threading.Lock()
        self._active = set()
        self._blocked = False
        self._removed = False
        self._quarantined_fds = []

    def __getstate__(self):
        # Trusted multiprocessing spawn only. No caller-supplied path entrypoint.
        with self._mutex:
            if self._blocked or self._removed:
                raise BoundaryError('GATE_BLOCKED')
            return self._owner, {a: {k: v for k, v in vars(root).items() if k != '_win'}
                                 for a, root in self._roots.items()}

    def __setstate__(self, state):
        self._owner, refs = state
        self._roots = {}
        self._local_init()
        for account, ref in refs.items():
            root = object.__new__(OwnedRoot)
            root.__dict__.update(ref)
            root._win = _platform()
            root.validate()
            self._roots[account] = root

    @contextmanager
    def hold(self, code, *, _retain_on=None):
        account = parse_identifier(code).account_code
        with self._mutex:
            if self._removed or self._blocked or account not in self._roots:
                raise BoundaryError('GATE_BLOCKED')
            if account in self._active:
                raise AccountBusy('ACCOUNT_BUSY')
            self._active.add(account)
        root = self._roots[account]
        fd = None
        acquired = False
        try:
            try:
                root.validate()
                fd = os.open(root.db, os.O_RDWR | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0))
                if _identity(os.fstat(fd)) != root._db_id:
                    raise BoundaryError('LOCK_FILE_CHANGED')
                _lock(fd)
                acquired = True
                root.validate()
            except (BoundaryError, OSError):
                self._blocked = True
                raise
            try:
                yield
            finally:
                try:
                    root.validate()
                except (BoundaryError, OSError):
                    self._blocked = True
                    raise
        finally:
            try:
                try:
                    # The isolated runtime uses this only for an owner lease
                    # when a resource could not be closed. Keep its native
                    # handle until process exit; never grant a new owner while
                    # the old process might retain a DB/file handle.
                    retain = False
                    if acquired and _retain_on is not None:
                        try:
                            retain = bool(_retain_on())
                        except BaseException:
                            retain = True
                        if retain:
                            self._blocked = True
                            self._quarantined_fds.append(fd)
                            fd = None
                            acquired = False
                    if acquired:
                        _unlock(fd)
                finally:
                    if fd is not None:
                        os.close(fd)
            except BaseException:
                self._blocked = True
                raise
            finally:
                with self._mutex:
                    self._active.remove(account)

    def cleanup(self):
        # Coordinator must have joined all workers before cleanup. A held OS
        # lock is an additional check, not a replacement for lifecycle ownership.
        if os.getpid() != self._owner:
            raise BoundaryError('GATE_OWNER_REQUIRED')
        from contextlib import ExitStack
        with ExitStack() as stack:
            for account in self._roots:
                stack.enter_context(self.hold(account))
        with self._mutex:
            if self._active or self._blocked or self._removed:
                raise BoundaryError('GATE_BLOCKED')
            self._removed = True
            for root in self._roots.values():
                root.cleanup()
