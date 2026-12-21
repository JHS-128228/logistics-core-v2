"""Approved M04 probe only; never opens an existing backup or operating DB."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from logistics_core._db_boundary import BoundaryError, _stat, _identity, _platform, _posix_check, _linux_filesystem
from logistics_core.operation_store import OperationStore, SyntheticPlan
from logistics_core.backup import create_backup


def source_check():
    manifest = json.loads((ROOT / 'docs/logic/domain/CORE_08_SOURCE_SHA256.json').read_text(encoding='utf-8'))
    files = {p.relative_to(ROOT).as_posix() for d, glob in [('src/logistics_core', '*.py'), ('tests/unit', 'test_core_*.py')] for p in (ROOT / d).glob(glob)} | {'pyproject.toml'}
    if set(manifest) != files or any(hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != h for p,h in manifest.items()):
        raise BoundaryError('SOURCE_MISMATCH')
    return len(manifest)


def probe(parent):
    # Main accepts no caller path; this function also supports an isolated Linux test.
    win = _platform()
    def check(p, directory, private=False, ancestor=False):
        info = _stat(p, directory)
        if win:
            win.check(p, private=private, ancestor=ancestor)
        else:
            _posix_check(p, info, private=private, ancestor=ancestor)
        return _identity(info)
    def chain():
        (win.filesystem if win else _linux_filesystem)(parent)
        return tuple((p, check(p, True, ancestor=p != parent)) for p in (*reversed(parent.parents), parent))
    baseline = chain()
    store = OperationStore()
    snap = None
    folder = None
    try:
        if not store.initialize().ok or not store.submit(SyntheticPlan('NV01-20261130-Q01','STEP_M04','ITEM_M04',0,7)).ok:
            raise BoundaryError('SYNTHETIC_INIT_FAILED')
        snap = create_backup(store)
        info = snap.verify()
        if info.counts != (1,1,1):
            raise BoundaryError('SYNTHETIC_COUNTS_MISMATCH')
        db_bytes, manifest_bytes = snap.path.read_bytes(), snap.manifest_path.read_bytes()
        if hashlib.sha256(db_bytes).hexdigest() != info.sha256 or len(db_bytes) != info.byte_count:
            raise BoundaryError('SOURCE_BACKUP_MISMATCH')
        if chain() != baseline:
            raise BoundaryError('PARENT_CHANGED')
        folder = Path(tempfile.mkdtemp(prefix='core08-m04-', dir=parent))
        identity = check(folder, True, private=True)
        owned = {}
        def validate():
            if chain() != baseline or check(folder, True, private=True) != identity:
                raise BoundaryError('PATH_CHANGED')
            if {p.name for p in folder.iterdir()} != set(owned):
                raise BoundaryError('UNEXPECTED_ENTRY')
            for name, (fid, _) in owned.items():
                if check(folder / name, False, private=True) != fid:
                    raise BoundaryError('FILE_CHANGED')
        for name, content in [('synthetic.sqlite3',db_bytes),('manifest.json',manifest_bytes)]:
            validate()
            path = folder / name
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0), 0o600), 'wb') as f:
                f.write(content)
                f.flush()
                os.fsync(f.fileno())
            owned[name] = (check(path, False, private=True), content)
            validate()
        for name, (_, content) in owned.items():
            if (folder / name).read_bytes() != content:
                raise BoundaryError('COPY_MISMATCH')
        validate()
        # Immutable read-only connection prevents journal creation. This is a
        # closed synthetic snapshot, not an active database.
        conn = sqlite3.connect((folder / 'synthetic.sqlite3').as_uri() + '?mode=ro&immutable=1', uri=True)
        try:
            cursor = conn.cursor()
            try:
                for query, expected in [('PRAGMA integrity_check',[('ok',)]), ('PRAGMA foreign_key_check',[]), ('SELECT COUNT(*) FROM synthetic_item',[(1,)]), ('SELECT COUNT(*) FROM operation_registry',[(1,)]), ('SELECT COUNT(*) FROM audit_trail',[(1,)])]:
                    if cursor.execute(query).fetchall() != expected:
                        raise BoundaryError('COPIED_DB_CHECK_FAILED')
            finally:
                cursor.close()
        finally:
            conn.close()
        validate()
        for name, (_, content) in owned.items():
            if (folder / name).read_bytes() != content:
                raise BoundaryError('COPY_CHANGED')
        snap.cleanup()
        store.cleanup()
        for name in tuple(owned):
            validate()
            (folder / name).unlink()
            del owned[name]
        validate()
        folder.rmdir()
        if folder.exists():
            raise BoundaryError('CLEANUP_FAILED')
        return {'backup_copy_verified':True,'manifest_verified':True,'readonly_integrity_verified':True,'cleanup_verified':True}
    except BaseException as exc:
        if folder is not None:
            exc.add_note('Preserved trial folder (if still present): ' + folder.name)
        exc.add_note('Synthetic source preserved if not already cleaned: ' + str(store.path.parent))
        raise


def main():
    if os.name != 'nt' or len(sys.argv) != 1:
        print(json.dumps({'status':'M04_BLOCKED','error':'WINDOWS_ONLY_NO_PATH_ARGUMENT'}))
        return 1
    try:
        count = source_check()
        parent = ROOT.parent / 'CompanyData' / 'backup' / 'logistics' / 'manual'
        result = probe(parent)
    except Exception as exc:
        print(json.dumps({'status':'M04_BLOCKED','error':type(exc).__name__, 'detail':str(exc),'notes':getattr(exc,'__notes__',[])},indent=2))
        return 1
    print(json.dumps({'status':'M04_WINDOWS_PATH_VERIFIED','source_files_checked':count,'source_match':True,**result,'actual_backup_path_verified':True,'operating_db_access':0,'existing_backup_access':0,'api_calls':0},indent=2))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
