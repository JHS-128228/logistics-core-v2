"""Read-only diagnostic for a preserved CORE-06A synthetic root.

No ACL changes, SQLite connections, DB content reads, creation, or cleanup.
Only fixed KnownFolder Temp and a single synthetic basename are accepted.
Never emit raw SIDs, account names, absolute paths or unexpected entry names.
"""
import argparse
import ctypes as c
import json
import os
from pathlib import Path
import re
import sys


def _sid_role(sid, win):
    if sid == win.sid:
        return 'CURRENT_USER'
    if sid in win.trusted:
        return 'TRUSTED_SYSTEM_OR_ADMIN'
    return {
        'S-1-1-0': 'EVERYONE',
        'S-1-3-0': 'CREATOR_OWNER',
        'S-1-3-1': 'CREATOR_GROUP',
        'S-1-3-4': 'OWNER_RIGHTS',
        'S-1-5-11': 'AUTHENTICATED_USERS',
        'S-1-5-32-545': 'BUILTIN_USERS',
        'S-1-5-32-546': 'BUILTIN_GUESTS',
        'S-1-15-2-1': 'ALL_APPLICATION_PACKAGES',
        'S-1-15-2-2': 'ALL_RESTRICTED_APPLICATION_PACKAGES',
    }.get(sid, 'OTHER_UNTRUSTED_PRINCIPAL')


def _rights(mask):
    return [name for bit, name in (
        (0x2, 'WRITE_DATA_OR_ADD_FILE'), (0x4, 'APPEND_DATA_OR_ADD_SUBDIRECTORY'),
        (0x10, 'WRITE_EA'), (0x40, 'DELETE_CHILD'), (0x100, 'WRITE_ATTRIBUTES'),
        (0x10000, 'DELETE'), (0x40000, 'WRITE_DAC'), (0x80000, 'WRITE_OWNER'),
        (0x10000000, 'GENERIC_ALL'), (0x40000000, 'GENERIC_WRITE'),
    ) if mask & bit]


def _acl_summary(win, path, *, ancestor, private):
    from logistics_core._db_windows_boundary import _trusted_ace_principal
    owner, acl, sd = c.c_void_p(), c.c_void_p(), c.c_void_p()
    result = win.a.GetNamedSecurityInfoW(str(path), 1, 5, c.byref(owner), None,
                                        c.byref(acl), None, c.byref(sd))
    try:
        if result or not owner.value or not acl.value or not win.a.IsValidAcl(acl):
            return {'metadata_status': 'DACL_UNVERIFIED', 'win32_code': result}
        owner_sid = win._sid(owner)
        owner_role = _sid_role(owner_sid, win)
        allowed_owners = {win.sid} if private else win.trusted
        forbidden = 0x10000 | 0x40000 | 0x80000 | 0x40000000 | 0x10000000 | 0x10 | 0x40 | 0x100
        if not ancestor:
            forbidden |= 0x2 | 0x4
        known = 0xF0000000 | 0x001F0000 | 0x1FF
        count = c.c_ushort.from_address(acl.value + 4).value
        rows = []
        for i in range(count):
            ace = c.c_void_p()
            if not win.a.GetAce(acl, i, c.byref(ace)) or not ace.value:
                return {'metadata_status': 'ACE_UNVERIFIED'}
            addr = ace.value
            kind = c.c_ubyte.from_address(addr).value
            flags = c.c_ubyte.from_address(addr + 1).value
            size = c.c_ushort.from_address(addr + 2).value
            if kind not in (0, 1) or size < 16:
                rows.append({'index': i, 'type': kind, 'flags': f'0x{flags:02X}', 'unsupported': True})
                continue
            sid = win._sid(addr + 8)
            mask = c.c_uint32.from_address(addr + 4).value
            rows.append({'index': i, 'type': 'ALLOW' if kind == 0 else 'DENY',
                         'principal_role': _sid_role(sid, win),
                         'flags': f'0x{flags:02X}', 'inherited': bool(flags & 0x10),
                         'inherit_only': bool(flags & 0x08), 'mask': f'0x{mask:08X}',
                         'write_rights': _rights(mask),
                         'matches_current_write_rejection': bool(kind == 0 and not flags & 0x08
                            and not _trusted_ace_principal(sid, owner_sid, win.trusted, allowed_owners)
                            and (mask & forbidden or mask & ~known))})
        return {'metadata_status': 'READ', 'owner_role': owner_role, 'ace_count': count, 'aces': rows}
    finally:
        if sd.value:
            win.k.LocalFree(sd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root_name', help='Preserved logistics-core06-* basename only')
    args = parser.parse_args()
    if not re.fullmatch(r'logistics-core06-[a-z0-9_]{8}', args.root_name):
        print(json.dumps({'status': 'INVALID_SYNTHETIC_ROOT_NAME'}))
        return 1
    if os.name != 'nt':
        print(json.dumps({'status': 'WINDOWS_ONLY'}))
        return 1
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
    from logistics_core._db_boundary import _stat, BoundaryError
    from logistics_core._db_windows_boundary import WindowsBoundary
    report = {'status': 'ACL_DIAGNOSTIC_INCOMPLETE', 'checks': [], 'sqlite_connections': 0,
              'file_content_reads': 0, 'acl_changes': 0, 'cleanup': False}
    def finish(code):
        print(json.dumps(report, indent=2))
        return code
    def check(path, label, directory, private, ancestor):
        row = {'object': label}
        report['checks'].append(row)
        try:
            _stat(path, directory)
        except (OSError, BoundaryError) as exc:
            row['result'] = str(exc) if isinstance(exc, BoundaryError) else type(exc).__name__
            return False
        try:
            win.check(path, private=private, ancestor=ancestor)
        except BoundaryError as exc:
            row['result'] = str(exc)
            if str(exc) in ('UNTRUSTED_WRITE_ACE', 'UNTRUSTED_OWNER', 'ACE_UNSUPPORTED', 'DACL_UNVERIFIED'):
                row['acl'] = _acl_summary(win, path, ancestor=ancestor, private=private)
            return False
        row['result'] = 'PASS'
        return True
    try:
        win = WindowsBoundary()
        parent = win.parent()
        win.filesystem(parent)
        for i, p in enumerate(reversed(parent.parents)):
            if not check(p, f'TEMP_ANCESTOR_{i}', True, False, True):
                report['status'] = 'ACL_DIAGNOSTIC_BLOCK_FOUND'
                return finish(0)
        if not check(parent, 'TEMP_PARENT', True, True, False):
            report['status'] = 'ACL_DIAGNOSTIC_BLOCK_FOUND'
            return finish(0)
        root = parent / args.root_name
        if not check(root, 'SYNTHETIC_ROOT', True, True, False):
            report['status'] = 'ACL_DIAGNOSTIC_BLOCK_FOUND'
            return finish(0)
        names = {p.name for p in root.iterdir()}
        report['unexpected_entry_count'] = len(names - {'owner.marker', 'core06-test.sqlite3'})
        if report['unexpected_entry_count']:
            report['status'] = 'UNEXPECTED_ROOT_ENTRY'
            return finish(1)
        for name, label in (('owner.marker', 'OWNER_MARKER'), ('core06-test.sqlite3', 'SYNTHETIC_DB')):
            if name not in names:
                report['checks'].append({'object': label, 'result': 'NOT_PRESENT'})
                continue
            if not check(root / name, label, False, True, False):
                report['status'] = 'ACL_DIAGNOSTIC_BLOCK_FOUND'
                return finish(0)
        report['status'] = 'ACL_BLOCK_NOT_REPRODUCED'
        return finish(0)
    except Exception as exc:
        report['error'] = str(exc) if isinstance(exc, BoundaryError) else type(exc).__name__
        return finish(1)


if __name__ == '__main__':
    raise SystemExit(main())
