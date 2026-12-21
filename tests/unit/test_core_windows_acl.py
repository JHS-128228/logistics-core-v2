"""Synthetic security descriptors; exercise actual WindowsBoundary.check logic.
No Windows native APIs, file ACLs or real user identifiers are used here.
"""
import ctypes as c
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from logistics_core._db_windows_boundary import WindowsBoundary, OWNER_RIGHTS_SID
from logistics_core._db_boundary import BoundaryError

USER = 'S-1-5-21-1-2-3-1001'
OTHER = 'S-1-5-21-1-2-3-1002'
SYSTEM = 'S-1-5-18'
ADMIN = 'S-1-5-32-544'
EVERYONE = 'S-1-1-0'
FULL = 0x001F01FF


def check(owner_sid, entries, *, private=True, ancestor=False):
    # Build stable synthetic buffers for the exact ACE headers and masks
    # read by check(). SID decoding is stubbed; the policy itself is real.
    win = WindowsBoundary.__new__(WindowsBoundary)
    win.sid = USER
    win.trusted = {USER, SYSTEM, ADMIN}
    owner = c.create_string_buffer(16)
    acl = c.create_string_buffer(struct.pack('<BBHHH', 2, 0, 8, len(entries), 0))
    aces = [c.create_string_buffer(struct.pack('<BBHI8s', kind, flags, 16, mask, b'\0'*8))
            for kind, flags, mask, sid in entries]
    sids = {c.addressof(owner): owner_sid}
    sids.update({c.addressof(buf)+8: entry[3] for buf, entry in zip(aces, entries)})
    win._sid = lambda p: sids[p.value if isinstance(p, c.c_void_p) else p]
    def setptr(out, val):
        c.cast(out, c.POINTER(c.c_void_p))[0] = val
    def get_info(path, kind, info, owner_out, group_out, acl_out, sacl_out, sd_out):
        setptr(owner_out, c.addressof(owner)); setptr(acl_out, c.addressof(acl))
        return 0
    def get_ace(acl_ptr, index, out):
        setptr(out, c.addressof(aces[index])); return 1
    win.a = SimpleNamespace(GetNamedSecurityInfoW=get_info, IsValidAcl=lambda _: 1, GetAce=get_ace)
    win.k = SimpleNamespace(LocalFree=lambda _: None)
    win.check(Path('synthetic'), private=private, ancestor=ancestor)
    assert OWNER_RIGHTS_SID not in win.trusted


class WindowsAclOwnerRights(unittest.TestCase):
    def test_reported_three_aces_pass(self):
        check(USER, [(0, 3, FULL, SYSTEM), (0, 3, FULL, ADMIN), (0, 3, FULL, OWNER_RIGHTS_SID)])

    def test_inherited_owner_rights_pass(self):
        check(USER, [(0, 0x10, FULL, OWNER_RIGHTS_SID)])

    def test_untrusted_owner_rejected_before_ace(self):
        with self.assertRaisesRegex(BoundaryError, '^UNTRUSTED_OWNER$'):
            check(OTHER, [(0, 3, FULL, OWNER_RIGHTS_SID)])

    def test_private_admin_owner_still_rejected(self):
        with self.assertRaisesRegex(BoundaryError, '^UNTRUSTED_OWNER$'):
            check(ADMIN, [(0, 3, FULL, OWNER_RIGHTS_SID)])

    def test_trusted_ancestor_owner_rights_pass(self):
        check(ADMIN, [(0, 3, FULL, OWNER_RIGHTS_SID)], private=False, ancestor=True)

    def test_everyone_write_still_rejected(self):
        with self.assertRaisesRegex(BoundaryError, '^UNTRUSTED_WRITE_ACE$'):
            check(USER, [(0, 3, FULL, OWNER_RIGHTS_SID), (0, 0, 2, EVERYONE)])

    def test_other_user_delete_child_still_rejected(self):
        with self.assertRaisesRegex(BoundaryError, '^UNTRUSTED_WRITE_ACE$'):
            check(USER, [(0, 3, FULL, OWNER_RIGHTS_SID), (0, 0, 0x40, OTHER)])

    def test_unsupported_ace_not_whitelisted(self):
        with self.assertRaisesRegex(BoundaryError, '^ACE_UNSUPPORTED$'):
            check(USER, [(5, 0, FULL, OWNER_RIGHTS_SID)])


if __name__ == '__main__':
    unittest.main()
