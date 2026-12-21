"""Conservative native Windows owner/DACL gate. No PowerShell or external dependency.

Rejects unsupported ACEs and any untrusted allow ACE granting relevant write
rights, even if a deny ACE could make it harmless. This is deliberately stricter
than effective-access calculation. No guarantee against trusted same-user/admin.
"""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
from threading import Lock
from ._db_boundary import BoundaryError


OWNER_RIGHTS_SID = 'S-1-3-4'


def _trusted_ace_principal(sid, owner_sid, trusted, allowed_owners):
    # OWNER RIGHTS represents the owner of *this object*, not a global
    # trusted group. Only resolve it after validating this object's owner
    # from the same security descriptor. Never add it to self.trusted.
    if sid == OWNER_RIGHTS_SID:
        return owner_sid in trusted and owner_sid in allowed_owners
    return sid in trusted


# Only the native library wrappers and their fixed signatures are shared.
# No token, SID, ACL, path, file identity or security result is cached.
_bindings_lock = Lock()
_bindings = None


def _native_bindings():
    global _bindings
    with _bindings_lock:
        if _bindings is None:
            # Build locally; a failed load or prototype assignment publishes
            # nothing. Preserve the original exception for the caller.
            k = c.WinDLL('kernel32', use_last_error=True)
            a = c.WinDLL('advapi32', use_last_error=True)
            s = c.WinDLL('shell32', use_last_error=True)
            o = c.WinDLL('ole32', use_last_error=True)
            P = c.c_void_p
            D = w.DWORD
            B = w.BOOL
            k.GetCurrentProcess.argtypes = []
            k.GetCurrentProcess.restype = w.HANDLE
            k.CloseHandle.argtypes = [w.HANDLE]
            k.CloseHandle.restype = B
            k.LocalFree.argtypes = [P]
            k.LocalFree.restype = P
            a.OpenProcessToken.argtypes = [w.HANDLE, D, c.POINTER(w.HANDLE)]
            a.OpenProcessToken.restype = B
            a.GetTokenInformation.argtypes = [w.HANDLE, c.c_int, P, D, c.POINTER(D)]
            a.GetTokenInformation.restype = B
            a.ConvertSidToStringSidW.argtypes = [P, c.POINTER(P)]
            a.ConvertSidToStringSidW.restype = B
            a.GetNamedSecurityInfoW.argtypes = [w.LPWSTR, c.c_int, D, c.POINTER(P), c.POINTER(P), c.POINTER(P), c.POINTER(P), c.POINTER(P)]
            a.GetNamedSecurityInfoW.restype = D
            a.GetAce.argtypes = [P, D, c.POINTER(P)]
            a.GetAce.restype = B
            a.IsValidAcl.argtypes = [P]
            a.IsValidAcl.restype = B
            a.IsValidSid.argtypes = [P]
            a.IsValidSid.restype = B
            k.GetDriveTypeW.argtypes = [w.LPCWSTR]
            k.GetDriveTypeW.restype = w.UINT
            k.GetVolumeInformationW.argtypes = [w.LPCWSTR, w.LPWSTR, D, c.POINTER(D), c.POINTER(D), c.POINTER(D), w.LPWSTR, D]
            k.GetVolumeInformationW.restype = B
            o.CLSIDFromString.argtypes = [w.LPCWSTR, P]
            o.CLSIDFromString.restype = c.c_long  # HRESULT (Windows LONG)
            s.SHGetKnownFolderPath.argtypes = [P, D, w.HANDLE, c.POINTER(P)]
            s.SHGetKnownFolderPath.restype = c.c_long
            o.CoTaskMemFree.argtypes = [P]
            o.CoTaskMemFree.restype = None
            # No production mutation of these function signatures after publication.
            _bindings = (k, a, s, o)
        return _bindings


class WindowsBoundary:
    def __init__(self):
        self.k, self.a, self.s, self.o = _native_bindings()
        P = c.c_void_p
        D = w.DWORD
        token = w.HANDLE()
        if not self.a.OpenProcessToken(self.k.GetCurrentProcess(), 8, c.byref(token)):
            raise BoundaryError('TOKEN_UNVERIFIED')
        try:
            size = D()
            self.a.GetTokenInformation(token, 1, None, 0, c.byref(size))
            if not size.value:
                raise BoundaryError('TOKEN_UNVERIFIED')
            buf = c.create_string_buffer(size.value)
            if not self.a.GetTokenInformation(token, 1, buf, size, c.byref(size)):
                raise BoundaryError('TOKEN_UNVERIFIED')
            self.sid = self._sid(c.cast(buf, c.POINTER(P))[0])
        finally:
            self.k.CloseHandle(token)
        self.trusted = {self.sid, 'S-1-5-18', 'S-1-5-32-544',
                        'S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464'}

    def _sid(self, pointer):
        out = c.c_void_p()
        if not pointer or not self.a.IsValidSid(pointer) or not self.a.ConvertSidToStringSidW(pointer, c.byref(out)):
            raise BoundaryError('SID_UNVERIFIED')
        try:
            return c.wstring_at(out)
        finally:
            self.k.LocalFree(out)

    def parent(self):
        guid = (c.c_ubyte * 16)()
        out = c.c_void_p()
        if self.o.CLSIDFromString('{F1B32785-6FBA-4FCF-9D55-7B8E7F157091}', guid) != 0:
            raise BoundaryError('KNOWN_FOLDER_UNVERIFIED')
        if self.s.SHGetKnownFolderPath(guid, 0, None, c.byref(out)) != 0 or not out.value:
            raise BoundaryError('KNOWN_FOLDER_UNVERIFIED')
        try:
            result = Path(c.wstring_at(out)) / 'Temp'
        finally:
            self.o.CoTaskMemFree(out)
        if not result.is_absolute() or any(p.casefold() == 'companydata' for p in result.parts):
            raise BoundaryError('TEMP_PARENT_UNTRUSTED')
        return result

    def filesystem(self, path):
        root = path.anchor
        name = c.create_unicode_buffer(32)
        if self.k.GetDriveTypeW(root) != 3 or not self.k.GetVolumeInformationW(root, None, 0, None, None, None, name, len(name)) or name.value != 'NTFS':
            raise BoundaryError('FILESYSTEM_UNVERIFIED')

    def check(self, path, *, private, ancestor):
        owner, acl, sd = c.c_void_p(), c.c_void_p(), c.c_void_p()
        result = self.a.GetNamedSecurityInfoW(str(path), 1, 5, c.byref(owner), None, c.byref(acl), None, c.byref(sd))
        try:
            if result or not owner.value or not acl.value or not self.a.IsValidAcl(acl):
                raise BoundaryError('DACL_UNVERIFIED')
            owner_sid = self._sid(owner)
            allowed_owners = {self.sid} if private else self.trusted
            if owner_sid not in allowed_owners:
                raise BoundaryError('UNTRUSTED_OWNER')
            # ACL header: AceCount uint16 at offset 4. ACE header: type/flags/size.
            count = c.c_ushort.from_address(acl.value + 4).value
            forbidden = 0x10000 | 0x40000 | 0x80000 | 0x40000000 | 0x10000000 | 0x10 | 0x40 | 0x100
            if not ancestor:
                forbidden |= 0x2 | 0x4
            for i in range(count):
                ace = c.c_void_p()
                if not self.a.GetAce(acl, i, c.byref(ace)) or not ace.value:
                    raise BoundaryError('ACE_UNVERIFIED')
                addr = ace.value
                kind, flags = c.c_ubyte.from_address(addr).value, c.c_ubyte.from_address(addr + 1).value
                size = c.c_ushort.from_address(addr + 2).value
                if flags & 0x08:  # inherit-only, not applicable to this object
                    continue
                if kind not in (0, 1) or size < 16:
                    raise BoundaryError('ACE_UNSUPPORTED')
                if kind == 0 and not _trusted_ace_principal(
                        self._sid(addr + 8), owner_sid, self.trusted, allowed_owners):
                    mask = c.c_uint32.from_address(addr + 4).value
                    # Unknown/object-specific rights are not assumed harmless.
                    known = 0xF0000000 | 0x001F0000 | 0x1FF
                    if mask & forbidden or mask & ~known:
                        raise BoundaryError('UNTRUSTED_WRITE_ACE')
        finally:
            if sd.value:
                self.k.LocalFree(sd)
