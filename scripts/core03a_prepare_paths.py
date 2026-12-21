"""CORE-03A: one-time, explicit directory provisioning and synthetic I/O probe.
No production database or credential content is opened. No existing file is changed.
"""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import uuid

EXISTING_DIRS = ('.', 'database', 'data', 'data/naver', 'data/naver/raw',
                 'data/naver/output', 'data/coupang', 'backup')
NEW_DIRS = ('data/naver/raw/logistics_core', 'data/coupang/raw',
            'data/coupang/raw/logistics_core', 'data/logistics',
            'data/logistics/inputs', 'data/logistics/outputs', 'data/logistics/logs',
            'backup/logistics') + tuple('backup/logistics/' + k for k in (
                'day_start', 'sync', 'partial_close', 'final_close', 'invoice',
                'recovery', 'manual', 'legacy', 'manifests'))
RAW_DIRS = ('data/naver/raw/logistics_core', 'data/coupang/raw/logistics_core')
LEAVES = RAW_DIRS + ('data/logistics/inputs', 'data/logistics/outputs',
                     'data/logistics/logs') + NEW_DIRS[8:]
PROBE_BYTES = b'{"synthetic":true,"purpose":"CORE-03A"}\n'


class Blocked(Exception):
    pass


def checked_stat(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
        raise Blocked('LINK_OR_REPARSE_POINT')
    return info


def check_dir_chain(path):
    for part in (*reversed(path.parents), path):
        if not stat.S_ISDIR(checked_stat(part).st_mode):
            raise Blocked('NOT_DIRECTORY')


def require_absent(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return
    raise Blocked('EXPECTED_NEW_PATH_ALREADY_EXISTS')


def probe(folder):
    check_dir_chain(folder)
    path = folder / ('CORE03A_PROBE_' + uuid.uuid4().hex + '.json')
    created = False
    try:
        with path.open('xb') as handle:
            created = True
            handle.write(PROBE_BYTES)
            handle.flush()
            os.fsync(handle.fileno())
        check_dir_chain(folder)
        if not stat.S_ISREG(checked_stat(path).st_mode):
            raise Blocked('PROBE_WRONG_TYPE')
        if path.read_bytes() != PROBE_BYTES:
            raise Blocked('PROBE_CONTENT_MISMATCH')
    finally:
        if created:
            check_dir_chain(folder)
            if not stat.S_ISREG(checked_stat(path).st_mode):
                raise Blocked('PROBE_CLEANUP_UNSAFE')
            path.unlink()
            require_absent(path)


def raw_nested_probe(folder):
    # Unique synthetic directory, then realistic account/date/work/execution levels.
    created = []
    current = folder
    try:
        for component in ('CORE03A_' + uuid.uuid4().hex, 'NV999', '20991231', 'Q999', 'E999'):
            check_dir_chain(current)
            current = current / component
            current.mkdir(exist_ok=False)
            created.append(current)
        probe(current)
    finally:
        for directory in reversed(created):
            check_dir_chain(directory)
            directory.rmdir()  # Only our own empty directories; never recursive removal.


def run(root, apply=False):
    result = {'status': 'BLOCKED', 'python': sys.version.split()[0],
              'created': [], 'verified': [], 'nested_raw_verified': [],
              'api_calls': 0, 'db_content_reads': 0, 'db_writes': 0}
    step = 'root'
    try:
        if not root.is_absolute() or '..' in root.parts or root.name != 'CompanyData':
            raise Blocked('INVALID_EXPLICIT_ROOT')
        for step in EXISTING_DIRS:
            check_dir_chain(root / step)
        step = 'database/ProductsDB.db'
        if not stat.S_ISREG(checked_stat(root / step).st_mode):
            raise Blocked('PRODUCTS_DB_WRONG_TYPE')
        step = 'database/LogisticsOperations.db'
        require_absent(root / step)
        for step in NEW_DIRS:
            require_absent(root / step)
        # Representative full names, including an execution hierarchy. No claim
        # that an arbitrarily long identifier or later filename will fit.
        lengths = []
        for step in LEAVES:
            folder = root / step
            if step in RAW_DIRS:
                folder = folder / 'NV999' / '20991231' / 'Q999' / 'E999'
            sample = folder / 'NV999-20991231-Q999-E999-REQ999-A99.json'
            lengths.append(len(str(sample).encode('utf-16-le')) // 2)
        result['representative_max_path_utf16_units'] = max(lengths)
        if max(lengths) > 259:
            raise Blocked('REPRESENTATIVE_PATH_TOO_LONG')
        if not apply:
            result['status'] = 'READY'
            return result
        for step in NEW_DIRS:
            target = root / step
            check_dir_chain(target.parent)
            target.mkdir(exist_ok=False)
            result['created'].append(step)
            check_dir_chain(target)
        for step in LEAVES:
            probe(root / step)
            result['verified'].append(step)
        for step in RAW_DIRS:
            raw_nested_probe(root / step)
            result['nested_raw_verified'].append(step)
        result['status'] = 'PATHS_PREPARED'
    except (Blocked, OSError, ValueError) as exc:
        result['failed_step'] = step
        result['error'] = str(exc) if isinstance(exc, Blocked) else type(exc).__name__
        if isinstance(exc, OSError):
            result['errno'] = exc.errno
            result['winerror'] = getattr(exc, 'winerror', None)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--apply', action='store_true', help='Authorize creation and synthetic probes')
    args = parser.parse_args()
    if os.name != 'nt' or not args.root.drive or args.root.drive.startswith('\\\\'):
        print(json.dumps({'status': 'BLOCKED', 'error': 'WINDOWS_LOCAL_DRIVE_REQUIRED'}))
        return 1
    result = run(args.root, args.apply)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] in ('READY', 'PATHS_PREPARED') else 1


if __name__ == '__main__':
    raise SystemExit(main())
