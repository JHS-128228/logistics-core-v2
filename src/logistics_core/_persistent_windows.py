"""NTFS native publication adapter for synthetic persistent storage only.

Same-volume MoveFileExW with WRITE_THROUGH and checked directory flush. The
caller supplies an already validated private path under a stable CORE lease.
No fallback, privilege changes, recovery, or power-loss guarantee.
"""
import ctypes as c
from ctypes import wintypes as w
import os
from ._db_boundary import BoundaryError


def _kernel():
    if os.name != 'nt':
        raise BoundaryError('PERSISTENT_PUBLICATION_PLATFORM_UNSUPPORTED')
    k = c.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.argtypes = [w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE]
    k.CreateFileW.restype = w.HANDLE
    k.CloseHandle.argtypes = [w.HANDLE]
    k.CloseHandle.restype = w.BOOL
    k.FlushFileBuffers.argtypes = [w.HANDLE]
    k.FlushFileBuffers.restype = w.BOOL
    k.GetFileInformationByHandleEx.argtypes = [w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.GetFileInformationByHandleEx.restype = w.BOOL
    k.MoveFileExW.argtypes = [w.LPCWSTR,w.LPCWSTR,w.DWORD]
    k.MoveFileExW.restype = w.BOOL
    return k


class _FileIdInfo(c.Structure):
    _fields_ = [('volume',c.c_uint64),('fileid',c.c_ubyte*16)]


def _failure(code):
    # Keep the business-facing error stable; native error available as cause.
    return BoundaryError(code)


def move_file(stage,target,*,replace):
    k = _kernel()
    if stage.parent != target.parent or stage == target or type(replace) is not bool:
        raise BoundaryError('PERSISTENT_PUBLICATION_PATH_INVALID')
    if not k.MoveFileExW(str(stage),str(target),8 | (1 if replace else 0)):
        err=c.get_last_error()
        raise _failure('PERSISTENT_NATIVE_MOVE_FAILED') from c.WinError(err)


def flush_directory(path,expected):
    k = _kernel()
    # GENERIC_WRITE, share read/write/delete, OPEN_EXISTING,
    # FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT.
    handle = k.CreateFileW(str(path),0x40000000,7,None,3,0x02200000,None)
    if handle in (None,c.c_void_p(-1).value):
        err=c.get_last_error()
        raise _failure('PERSISTENT_NATIVE_DIRECTORY_OPEN_FAILED') from c.WinError(err)
    try:
        info = _FileIdInfo()
        if not k.GetFileInformationByHandleEx(handle,18,c.byref(info),c.sizeof(info)):
            err=c.get_last_error()
            raise _failure('PERSISTENT_NATIVE_DIRECTORY_ID_FAILED') from c.WinError(err)
        native=(info.volume,int.from_bytes(bytes(info.fileid),'little'))
        if native != expected:
            raise BoundaryError('PERSISTENT_DIRECTORY_CHANGED')
        if not k.FlushFileBuffers(handle):
            err=c.get_last_error()
            raise _failure('PERSISTENT_NATIVE_DIRECTORY_FLUSH_FAILED') from c.WinError(err)
    finally:
        if not k.CloseHandle(handle):
            err=c.get_last_error()
            raise _failure('PERSISTENT_NATIVE_DIRECTORY_CLOSE_FAILED') from c.WinError(err)


class _AttributeTagInfo(c.Structure):
    _fields_ = [('attributes',w.DWORD),('reparse_tag',w.DWORD)]


def journal_identity(path,expected):
    """Observe a journal's native file ID; never retain a handle across COMMIT.

    Caller checks the private path/ACL both before and after this observation.
    Read attributes only, with delete sharing. No Windows execution evidence yet.
    """
    k=_kernel()
    handle=k.CreateFileW(str(path),0x80,7,None,3,0x00200000,None)
    if handle in (None,c.c_void_p(-1).value):
        raise _failure('PERSISTENT_JOURNAL_OPEN_FAILED') from c.WinError(c.get_last_error())
    try:
        attrs=_AttributeTagInfo(); info=_FileIdInfo()
        if not k.GetFileInformationByHandleEx(handle,9,c.byref(attrs),c.sizeof(attrs)):
            raise _failure('PERSISTENT_JOURNAL_ATTRIBUTES_FAILED') from c.WinError(c.get_last_error())
        if attrs.attributes & (0x400|0x10):
            raise BoundaryError('PERSISTENT_JOURNAL_TYPE_INVALID')
        if not k.GetFileInformationByHandleEx(handle,18,c.byref(info),c.sizeof(info)):
            raise _failure('PERSISTENT_JOURNAL_ID_FAILED') from c.WinError(c.get_last_error())
        if (info.volume,int.from_bytes(bytes(info.fileid),'little'))!=expected:
            raise BoundaryError('PERSISTENT_JOURNAL_CHANGED')
    finally:
        if not k.CloseHandle(handle):
            raise _failure('PERSISTENT_JOURNAL_CLOSE_FAILED') from c.WinError(c.get_last_error())
    return expected
