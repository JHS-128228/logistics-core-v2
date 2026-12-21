"""Explicit data-root layout; LIVE checks require explicit connection to prepared new-engine directories."""
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import re
import stat

from .identifiers import IdentifierKind, parse_identifier


class PathMode(str, Enum):
    TEST = 'TEST'
    LIVE = 'LIVE'


class PathError(ValueError):
    """Safe diagnostic code, without potentially sensitive path text."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


_BACKUP_KINDS = frozenset({
    'day_start', 'sync', 'partial_close', 'final_close', 'invoice',
    'recovery', 'manual', 'legacy', 'manifests',
})
_RESERVED = frozenset({'CON', 'PRN', 'AUX', 'NUL', 'CONIN$', 'CONOUT$'} | {
    f'{prefix}{number}' for prefix in ('COM', 'LPT') for number in '123456789¹²³'
})


def _safe_component(value: str) -> None:
    # Use portable Windows restrictions even when running tests on POSIX.
    if (not value or value in ('.', '..') or value.endswith(('.', ' '))
            or any(ord(c) < 32 or ord(c) == 127 or c in '<>:"/\\|?*' for c in value)
            or value.split('.', 1)[0].rstrip(' ').upper() in _RESERVED):
        raise PathError('INVALID_PATH_COMPONENT')


def _absolute(value) -> Path:
    try:
        if not isinstance(value, (str, Path)) or not value:
            raise ValueError
        path = Path(value)
        if not path.is_absolute():
            raise ValueError
    except (TypeError, ValueError, OSError):
        raise PathError('INVALID_ABSOLUTE_PATH') from None
    for part in path.parts[1:]:
        _safe_component(part)
    return path


def company_data_root(project_root) -> Path:
    """Compute a sibling root only when the caller explicitly requests it."""
    root = _absolute(project_root)
    if root == root.parent:
        raise PathError('INVALID_PROJECT_ROOT')
    return root.parent / 'CompanyData'


@dataclass(frozen=True)
class PathLayout:
    root: Path
    mode: PathMode
    _live_connected: bool = field(default=False, init=False, repr=False)

    def __post_init__(self):
        if not isinstance(self.mode, PathMode):
            raise PathError('INVALID_PATH_MODE')
        object.__setattr__(self, 'root', _absolute(self.root))

    @classmethod
    def connect_live(cls, root) -> "PathLayout":
        """Explicit metadata-only connection; never create or open data files.

        Local caller must have completed the preparation/probe procedure.
        This checks current path topology, not past write-probe evidence.
        """
        layout = cls(root, PathMode.LIVE)
        if layout.root.name != 'CompanyData':
            raise PathError('INVALID_LIVE_ROOT')
        if layout.root.drive.startswith(('\\', '//')):
            raise PathError('INVALID_LIVE_ROOT')
        for leaf in layout._live_leaves():
            layout._live_stat(leaf, directory=True)
        object.__setattr__(layout, '_live_connected', True)
        return layout

    def _live_leaves(self):
        return (self.inputs_dir, self.outputs_dir, self.logs_dir,
                *(self.backup_dir(kind) for kind in sorted(_BACKUP_KINDS)),
                *(self.root / 'data' / channel / 'raw' / 'logistics_core'
                  for channel in ('naver', 'coupang')))

    def _live_stat(self, target: Path, *, directory: bool) -> Path:
        # Reject symlinks and Windows reparse points, including all ancestors.
        # Metadata check only; subsequent I/O must recheck its own boundaries.
        try:
            for part in (*reversed(target.parents), target):
                info = part.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                    raise PathError('LIVE_LINK_OR_REPARSE_POINT')
                if part != target and not stat.S_ISDIR(info.st_mode):
                    raise PathError('PATH_WRONG_TYPE')
            mode = info.st_mode
        except FileNotFoundError:
            raise PathError('PATH_NOT_FOUND') from None
        except NotADirectoryError:
            raise PathError('PATH_WRONG_TYPE') from None
        except (OSError, RuntimeError):
            raise PathError('PATH_ACCESS_ERROR') from None
        if not (stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode)):
            raise PathError('PATH_WRONG_TYPE')
        return target

    @property
    def database_dir(self) -> Path:
        return self.root / 'database'

    @property
    def products_db(self) -> Path:
        return self.database_dir / 'ProductsDB.db'

    @property
    def operations_db(self) -> Path:
        return self.database_dir / 'LogisticsOperations.db'

    @property
    def inputs_dir(self) -> Path:
        return self.root / 'data' / 'logistics' / 'inputs'

    @property
    def outputs_dir(self) -> Path:
        return self.root / 'data' / 'logistics' / 'outputs'

    @property
    def logs_dir(self) -> Path:
        return self.root / 'data' / 'logistics' / 'logs'

    def backup_dir(self, kind: str) -> Path:
        if type(kind) is not str or kind not in _BACKUP_KINDS:
            raise PathError('INVALID_BACKUP_KIND')
        return self.root / 'backup' / 'logistics' / kind

    def raw_dir(self, channel: str, execution_code: str) -> Path:
        if type(channel) is not str or re.fullmatch(r'[a-z][a-z0-9_]*', channel) is None:
            raise PathError('INVALID_CHANNEL')
        _safe_component(channel)
        try:
            parts = parse_identifier(execution_code)
        except ValueError:
            raise PathError('INVALID_EXECUTION_CODE') from None
        if parts.kind is not IdentifierKind.EXECUTION:
            raise PathError('INVALID_EXECUTION_CODE')
        account, day, work, execution = execution_code.split('-')
        return self.root / 'data' / channel / 'raw' / 'logistics_core' / account / day / work / execution

    def require_directory(self, path) -> Path:
        return self._require(path, directory=True)

    def require_file(self, path) -> Path:
        return self._require(path, directory=False)

    def _require(self, path, *, directory: bool) -> Path:
        """Validate existing approved paths; no creation, fallback, or write access.

        The resolved explicit root is the trust anchor. Descendant links must
        remain within it. This is a point-in-time check, not a secure open.
        """
        if self.mode is PathMode.LIVE:
            if not self._live_connected:
                raise PathError('LIVE_ACCESS_NOT_ENABLED')
            target = _absolute(path)
            if not any(target.is_relative_to(leaf) for leaf in self._live_leaves()):
                raise PathError('LIVE_PATH_NOT_APPROVED')
            return self._live_stat(target, directory=directory)
        target = _absolute(path)
        try:
            relative = target.relative_to(self.root)
        except ValueError:
            raise PathError('PATH_OUTSIDE_ROOT') from None
        try:
            anchor = self.root.resolve(strict=True)
            if not stat.S_ISDIR(anchor.stat().st_mode):
                raise PathError('ROOT_NOT_DIRECTORY')
            current = anchor
            for part in relative.parts:
                current = (current / part).resolve(strict=True)
                if not current.is_relative_to(anchor):
                    raise PathError('PATH_OUTSIDE_ROOT')
            mode = current.stat().st_mode
        except FileNotFoundError:
            raise PathError('PATH_NOT_FOUND') from None
        except NotADirectoryError:
            raise PathError('PATH_WRONG_TYPE') from None
        except (OSError, RuntimeError):
            raise PathError('PATH_ACCESS_ERROR') from None
        if not (stat.S_ISDIR(mode) if directory else stat.S_ISREG(mode)):
            raise PathError('PATH_WRONG_TYPE')
        return current
