"""Synthetic-only probe of prepared new-engine raw directories; no API/DB access."""
import argparse
from datetime import datetime, timezone
import errno
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import time
from unittest.mock import patch

from logistics_core.paths import PathLayout, PathError
from logistics_core.raw_store import (save_response, ContentDisposition, ResponsePurpose,
                                      RawStoreError)
from logistics_core.retry import Budget


def probe(layout, channel, prefix):
    # Reserve an exclusive synthetic account-shaped namespace; never use a real
    # account/date, and never recursively remove arbitrary contents.
    account = prefix + str(10**17 + secrets.randbelow(9*10**17))
    base = layout.root / 'data' / channel / 'raw' / 'logistics_core'
    layout.require_directory(base)
    namespace = base / account
    namespace.mkdir()  # If it exists, fail before entering cleanup.
    directory = namespace / '20000101' / 'Q01' / 'E01'
    files = []
    body = b' {"synthetic_probe":true}\r\n'
    code = account + '-20000101-Q01-E01-REQ001-A01'
    counts = {'channel': channel, 'stored': False, 'collision_blocked': False,
              'retry_verified': False, 'cleanup': False}

    def save(data, attempt_code):
        return save_response(layout, channel, attempt_code, datetime.now(timezone.utc),
                             data, ContentDisposition.ORIGINAL,
                             Budget(time.monotonic()+30, 0, 3),
                             purpose=ResponsePurpose.ORDER_RESPONSE)
    try:
        first = save(body, code)
        if not first.success or first.stored.warning:
            raise RawStoreError(first.error_code or first.stored.warning)
        file = layout.root / first.stored.relative_path
        files.append(file)
        if file != directory / 'REQ001-A01.json' or file.read_bytes() != body or first.stored.sha256 != hashlib.sha256(body).hexdigest():
            raise RawStoreError('PROBE_CONTENT_MISMATCH')
        counts['stored'] = True
        counts['path_utf16_units'] = len(str(file).encode('utf-16-le'))//2
        collision = save(b'{"synthetic_probe":false}', code)
        if collision.success or collision.error_code != 'TARGET_EXISTS' or file.read_bytes() != body:
            raise RawStoreError('PROBE_COLLISION_FAILED')
        counts['collision_blocked'] = True
        real_fsync = os.fsync
        calls = 0
        def once(fd):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError(errno.EBUSY, 'synthetic temporary failure')
            real_fsync(fd)
        with patch('logistics_core.raw_store.os.fsync', side_effect=once):
            recovered = save(body, code[:-2]+'02')
        if not recovered.success or recovered.stored.warning:
            raise RawStoreError(recovered.error_code or recovered.stored.warning)
        second = layout.root / recovered.stored.relative_path
        files.append(second)
        if second != directory / 'REQ001-A02.json' or second.read_bytes()!=body or calls!=2 or len(recovered.retry.attempts)!=2:
            raise RawStoreError('PROBE_RETRY_FAILED')
        counts['retry_verified'] = True
    finally:
        # Delete only exact paths positively returned by this invocation.
        for file in files:
            layout.require_file(file)
            if file.parent != directory or file.name not in ('REQ001-A01.json','REQ001-A02.json'):
                raise RawStoreError('PROBE_CLEANUP_SCOPE')
            file.unlink()
        for path in (directory, directory.parent, directory.parent.parent, namespace):
            try:
                layout.require_directory(path)
            except PathError as exc:
                if exc.code == 'PATH_NOT_FOUND':
                    continue
                raise
            path.rmdir()  # Refuse nonempty directories; never recursive cleanup.
        counts['cleanup'] = True
    return counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', required=True, type=Path)
    args = p.parse_args()
    result = {'status':'BLOCKED', 'python':sys.version.split()[0], 'verified':[],
              'api_calls':0,'db_content_reads':0,'db_writes':0,
              'failure_injection':'synthetic fsync EBUSY once per channel'}
    try:
        if os.name!='nt' or not args.root.drive or args.root.drive.startswith('\\\\'):
            raise RawStoreError('WINDOWS_LOCAL_DRIVE_REQUIRED')
        layout = PathLayout.connect_live(args.root)
        for channel,prefix in [('naver','NV'),('coupang','CP')]:
            result['verified'].append(probe(layout,channel,prefix))
        result['status']='RAW_STORAGE_VERIFIED'
    except (RawStoreError,PathError) as exc:
        result['error']=exc.code
    except OSError:
        result['error']='PROBE_IO_OR_CLEANUP_FAILED'
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='RAW_STORAGE_VERIFIED' else 1


if __name__=='__main__':
    raise SystemExit(main())
