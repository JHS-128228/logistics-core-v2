"""Private, fail-closed boundary for the CORE-06 disposable SQLite tests.

Trusted OS administrators and processes running as this same user are outside
this boundary's adversarial model. No caller-provided parent or database path.
"""
from pathlib import Path
import errno
import os
import stat
import tempfile
import uuid


class BoundaryError(RuntimeError):
    pass


def _identity(info):
    return info.st_dev, info.st_ino


def _stat(path, directory):
    info = path.lstat()
    if (stat.S_ISLNK(info.st_mode) or
            getattr(info, 'st_file_attributes', 0) & 0x400 or
            not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) or
            not info.st_ino or (not directory and info.st_nlink != 1)):
        raise BoundaryError('UNTRUSTED_FILE_TYPE')
    return info


def _posix_acl(path):
    for key in ('system.posix_acl_access', 'system.posix_acl_default'):
        try:
            os.getxattr(path, key, follow_symlinks=False)
        except OSError as exc:
            if exc.errno == errno.ENODATA:
                continue
            raise BoundaryError('ACL_UNVERIFIED') from exc
        else:
            raise BoundaryError('EXTENDED_ACL_UNSUPPORTED')


def _linux_filesystem(path):
    # Only known local filesystems; overlay is used by the development container.
    # mountinfo escapes spaces etc.; do not guess on an unrecognized mount.
    candidates = []
    with open('/proc/self/mountinfo', encoding='utf-8') as f:
        for line in f:
            left, right = line.rstrip('\n').split(' - ', 1)
            mount = left.split()[4]
            for a, b in ((r'\040', ' '), (r'\011', '\t'), (r'\012', '\n'), (r'\134', '\\')):
                mount = mount.replace(a, b)
            mp = Path(mount)
            if path == mp or mp in path.parents:
                candidates.append((len(mp.parts), right.split()[0]))
    if not candidates or max(candidates)[1] not in {'ext4', 'xfs', 'btrfs', 'tmpfs', 'overlay'}:
        raise BoundaryError('FILESYSTEM_UNVERIFIED')


def _posix_check(path, info, *, private, ancestor):
    uid = os.geteuid()
    if info.st_uid not in ({uid} if private else {0, uid}):
        raise BoundaryError('UNTRUSTED_OWNER')
    _posix_acl(path)
    if private:
        if info.st_mode & 0o077:
            raise BoundaryError('PRIVATE_PERMISSIONS_REQUIRED')
    elif info.st_mode & 0o022:
        # Root-owned sticky /tmp protects a child owned by our user from
        # deletion/rename by other ordinary users, despite shared creation.
        if not (path == Path('/tmp') and info.st_uid == 0 and info.st_mode & stat.S_ISVTX):
            raise BoundaryError('UNTRUSTED_PARENT_PERMISSIONS')


def _platform():
    if os.name == 'nt':
        from ._db_windows_boundary import WindowsBoundary
        return WindowsBoundary()
    import sys
    if sys.platform != 'linux':
        raise BoundaryError('PLATFORM_UNSUPPORTED')
    return None


class OwnedRoot:
    """No finalizer; only explicit, validated deletion of our own fixed files."""
    def __init__(self, *, lock_file=False, manifest_file=False):
        self._win = _platform()
        self.parent = self._win.parent() if self._win else Path('/tmp')
        self._envelope = None
        self._chain = self._parent_chain()
        if not self._win:
            # Sticky system temp is only a bootstrap; create a private parent.
            self._envelope = Path(tempfile.mkdtemp(prefix='logistics-core06-parent-', dir=self.parent))
            self.parent = self._envelope
            self._check(self.parent, True, private=True)
            self._chain = self._parent_chain()
        # mkdtemp does not consult environment because dir is explicit.
        self.path = Path(tempfile.mkdtemp(prefix='logistics-core06-', dir=self.parent))
        try:
            self.marker = self.path / 'owner.marker'
            self.db = self.path / ('core07-account.lock' if lock_file else 'core06-test.sqlite3')
            self._root_id = _identity(self._check(self.path, True, private=True))
            self._marker_value = uuid.uuid4().hex.encode('ascii')
            self._create(self.marker, self._marker_value)
            self._marker_id = _identity(self._check(self.marker, False, private=True))
            self._db_id = None
            self.manifest = self.path / "manifest.json" if manifest_file else None
            self._manifest_id = None
            self.validate()
            self._create(self.db, b'\x00' if lock_file else b'')
            self._db_id = _identity(self._check(self.db, False, private=True))
            if self.manifest is not None:
                self._create(self.manifest, b'')
                self._manifest_id = _identity(self._check(self.manifest, False, private=True))
            self.validate()
        except BaseException as exc:
            exc.add_note(f"Preserved synthetic test root: {self.path}")
            raise

    def _check(self, path, directory, *, private=False, ancestor=False):
        info = _stat(path, directory)
        if self._win:
            self._win.check(path, private=private, ancestor=ancestor)
        else:
            _posix_check(path, info, private=private, ancestor=ancestor)
        return info

    def _parent_chain(self):
        if self._win:
            self._win.filesystem(self.parent)
        else:
            _linux_filesystem(self.parent)
        return tuple((p, _identity(self._check(p, True, private=(p == self.parent and (self._envelope is not None or self._win is not None)), ancestor=p != self.parent)))
                     for p in (*reversed(self.parent.parents), self.parent))

    @staticmethod
    def _create(path, content):
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
        fd = os.open(path, flags, 0o600)
        with os.fdopen(fd, 'wb') as f:
            f.write(content)

    def validate(self):
        if self._parent_chain() != self._chain:
            raise BoundaryError('PARENT_IDENTITY_CHANGED')
        if _identity(self._check(self.path, True, private=True)) != self._root_id:
            raise BoundaryError('ROOT_IDENTITY_CHANGED')
        expected = {self.marker.name}
        if self._db_id is not None:
            expected.add(self.db.name)
        if self._manifest_id is not None:
            expected.add(self.manifest.name)
            if _identity(self._check(self.manifest, False, private=True)) != self._manifest_id:
                raise BoundaryError("MANIFEST_IDENTITY_CHANGED")
        data_id = getattr(self, '_data_id', None)
        if data_id is not None:
            expected.add('data')
            if _identity(self._check(self.path / 'data', True, private=True)) != data_id:
                raise BoundaryError('ARTIFACT_ROOT_IDENTITY_CHANGED')
        if {p.name for p in self.path.iterdir()} != expected:
            raise BoundaryError('UNEXPECTED_ROOT_ENTRY')
        if _identity(self._check(self.marker, False, private=True)) != self._marker_id or self.marker.read_bytes() != self._marker_value:
            raise BoundaryError('MARKER_CHANGED')
        if self._db_id is not None and _identity(self._check(self.db, False, private=True)) != self._db_id:
            raise BoundaryError('DB_IDENTITY_CHANGED')

    def cleanup(self):
        self.validate()
        if getattr(self, '_data_id', None) is not None:
            raise BoundaryError('ARTIFACT_WORKSPACE_NOT_EMPTY_OR_UNRELEASED')
        if self._db_id is not None:
            self.db.unlink()
            self._db_id = None
        self.validate()
        if self._manifest_id is not None:
            self.manifest.unlink()
            self._manifest_id = None
        self.validate()
        self.marker.unlink()
        self.path.rmdir()
        if self._envelope is not None:
            if self._parent_chain() != self._chain:
                raise BoundaryError('PARENT_IDENTITY_CHANGED')
            self._envelope.rmdir()
