"""Candidate adaptation of independent synthetic baseline tests (original preserved in audit intake), no native Windows API or filesystem writes.
Run against extracted candidate: PYTHONPATH=<project>/src python -m unittest -v test_windows_boundary_p1_bindings
"""
import ctypes as c
from ctypes import wintypes as w
from unittest.mock import MagicMock, patch
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import multiprocessing as mp
from logistics_core import _db_windows_boundary as m
from logistics_core._db_boundary import BoundaryError

class FakeNative:
    def __init__(self):
        self.libs = []
        self.closed = []
        self.freed = []
        self.tokens = 0
        self.token_fail = False
        self.query_fail = False
        self.invalid_sid = False
        self.sid = c.create_string_buffer(16)
        self.strings = []
    def dll(self, name, **kwargs):
        assert kwargs == {'use_last_error': True}
        self.libs.append(name)
        lib = MagicMock()
        if name == 'kernel32':
            lib.GetCurrentProcess.return_value = 42
            lib.CloseHandle.side_effect = lambda token: self.closed.append(token.value) or 1
            lib.LocalFree.side_effect = lambda ptr: self.freed.append(ptr.value) or None
        if name == 'advapi32':
            def open_token(process, access, out):
                assert process == 42 and access == 8
                if self.token_fail: return 0
                self.tokens += 1
                c.cast(out, c.POINTER(w.HANDLE))[0] = self.tokens
                return 1
            def info(token, kind, buf, size, out):
                assert kind == 1
                c.cast(out, c.POINTER(w.DWORD))[0] = 32
                if buf is None or self.query_fail: return 0
                c.cast(buf, c.POINTER(c.c_void_p))[0] = c.addressof(self.sid)
                return 1
            def convert(ptr, out):
                val = c.create_unicode_buffer('S-1-5-21-10-20-30-' + str(self.tokens))
                self.strings.append(val)
                c.cast(out, c.POINTER(c.c_void_p))[0] = c.addressof(val)
                return 1
            lib.OpenProcessToken.side_effect = open_token
            lib.GetTokenInformation.side_effect = info
            lib.IsValidSid.side_effect = lambda ptr: not self.invalid_sid
            lib.ConvertSidToStringSidW.side_effect = convert
        return lib

def _spawn_probe(conn):
    # Fresh interpreter, no inherited parent fake or published bindings.
    try:
        empty = m._bindings is None
        fake = FakeNative()
        with patch.object(m.c, 'WinDLL', fake.dll, create=True):
            m.WindowsBoundary(); m.WindowsBoundary()
        conn.send((empty, len(fake.libs), fake.tokens))
    finally:
        conn.close()


class BindingTests(unittest.TestCase):
    def setUp(self):
        state = patch.object(m, "_bindings", None)
        state.start(); self.addCleanup(state.stop)
        self.fake = FakeNative()
        p = patch.object(m.c, 'WinDLL', self.fake.dll, create=True)
        p.start(); self.addCleanup(p.stop)
    def test_fresh_token_and_instance_authority(self):
        first = m.WindowsBoundary(); second = m.WindowsBoundary()
        self.assertNotEqual(first.sid, second.sid)
        self.assertNotIn(first.sid, second.trusted)
        self.assertNotIn(second.sid, first.trusted)
        self.assertEqual(self.fake.tokens, 2)
        self.assertEqual(self.fake.closed, [1, 2])
        self.assertEqual(len(self.fake.freed), 2)
        self.assertEqual(self.fake.libs, ['kernel32','advapi32','shell32','ole32'])
    def test_token_open_failure_no_invalid_close(self):
        self.fake.token_fail = True
        with self.assertRaisesRegex(BoundaryError, '^TOKEN_UNVERIFIED$'):
            m.WindowsBoundary()
        self.assertEqual(self.fake.closed, [])
        self.assertEqual(self.fake.freed, [])
    def test_token_query_failure_closes_and_fresh_retry(self):
        self.fake.query_fail = True
        with self.assertRaisesRegex(BoundaryError, '^TOKEN_UNVERIFIED$'):
            m.WindowsBoundary()
        self.assertEqual(self.fake.closed, [1])
        self.fake.query_fail = False
        self.assertEqual(m.WindowsBoundary().sid, 'S-1-5-21-10-20-30-2')
        self.assertEqual(self.fake.closed, [1,2])
    def test_invalid_sid_closes_and_does_not_authorize(self):
        self.fake.invalid_sid = True
        with self.assertRaisesRegex(BoundaryError, '^SID_UNVERIFIED$'):
            m.WindowsBoundary()
        self.assertEqual(self.fake.closed, [1])
        self.assertEqual(self.fake.freed, [])

    def test_first_load_failure_retries(self):
        with patch.object(m.c, 'WinDLL', side_effect=OSError('synthetic loader failure')):
            with self.assertRaisesRegex(OSError, 'synthetic loader failure'):
                m.WindowsBoundary()
        self.assertIsNone(m._bindings)
        self.assertEqual(self.fake.tokens, 0)
        m.WindowsBoundary()
        self.assertEqual(len(self.fake.libs), 4)

    def test_late_prototype_failure_publishes_nothing(self):
        def load(name, **kw):
            lib = self.fake.dll(name, **kw)
            if name == 'ole32':
                class Broken:
                    @property
                    def CLSIDFromString(self):
                        raise AttributeError('synthetic missing symbol')
                return Broken()
            return lib
        with patch.object(m.c, 'WinDLL', side_effect=load):
            with self.assertRaisesRegex(AttributeError, 'synthetic missing symbol'):
                m.WindowsBoundary()
        self.assertIsNone(m._bindings)
        self.assertEqual(self.fake.tokens, 0)
        m.WindowsBoundary()
        self.assertEqual(len(self.fake.libs), 8)

    def test_concurrent_first_access_publishes_one_complete_tuple(self):
        barrier = Barrier(12)
        def call(_):
            barrier.wait(timeout=10)
            return m._native_bindings()
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(call, range(12)))
        self.assertEqual(len(self.fake.libs), 4)
        self.assertTrue(all(r is results[0] and len(r) == 4 for r in results))
        self.assertEqual(self.fake.tokens, 0)
        first = m.WindowsBoundary(); second = m.WindowsBoundary()
        self.assertIs(first.k, second.k)
        self.assertIsNot(first.trusted, second.trusted)
        self.assertEqual(self.fake.tokens, 2)

    def test_spawn_process_has_own_binding_initialization(self):
        m.WindowsBoundary()
        ctx = mp.get_context('spawn')
        read, write = ctx.Pipe(duplex=False)
        proc = ctx.Process(target=_spawn_probe, args=(write,))
        proc.start(); write.close()
        try:
            self.assertTrue(read.poll(15))
            self.assertEqual(read.recv(), (True, 4, 2))
            proc.join(5)
            self.assertEqual(proc.exitcode, 0)
            self.assertEqual(len(self.fake.libs), 4)
            self.assertEqual(self.fake.tokens, 1)
        finally:
            read.close()
            if proc.is_alive(): proc.terminate()
            proc.join()

    def test_signature_contract(self):
        k,a,s,o = m._native_bindings()
        self.assertEqual(k.GetCurrentProcess.argtypes, [])
        self.assertIs(k.GetCurrentProcess.restype, w.HANDLE)
        self.assertIs(k.CloseHandle.restype, w.BOOL)
        self.assertIs(k.LocalFree.restype, c.c_void_p)
        self.assertIs(a.GetNamedSecurityInfoW.restype, w.DWORD)
        self.assertEqual(len(a.GetNamedSecurityInfoW.argtypes), 8)
        self.assertEqual(a.GetNamedSecurityInfoW.argtypes[1], c.c_int)
        self.assertIs(k.GetDriveTypeW.restype, w.UINT)
        self.assertIs(s.SHGetKnownFolderPath.restype, c.c_long)
        self.assertIs(o.CLSIDFromString.restype, c.c_long)
        self.assertIsNone(o.CoTaskMemFree.restype)
        for f in (a.OpenProcessToken,a.GetTokenInformation,a.ConvertSidToStringSidW,
                  a.GetAce,a.IsValidAcl,a.IsValidSid,k.GetVolumeInformationW):
            self.assertIs(f.restype, w.BOOL)
            self.assertTrue(f.argtypes)

    def test_sid_conversion_failure_closes_and_next_call_rechecks(self):
        _,a,_,_ = m._native_bindings()
        old = a.ConvertSidToStringSidW.side_effect
        a.ConvertSidToStringSidW.side_effect = lambda *args: 0
        with self.assertRaisesRegex(BoundaryError, '^SID_UNVERIFIED$'):
            m.WindowsBoundary()
        self.assertEqual(self.fake.closed, [1])
        self.assertEqual(self.fake.freed, [])
        a.ConvertSidToStringSidW.side_effect = old
        self.assertEqual(m.WindowsBoundary().sid, 'S-1-5-21-10-20-30-2')
        self.assertEqual(self.fake.closed, [1,2])
        self.assertEqual(len(self.fake.libs), 4)

if __name__ == '__main__': unittest.main()

