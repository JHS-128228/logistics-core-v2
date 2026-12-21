"""Windows directory handle contract: simulated Win32, no network or real data."""
import ctypes
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from types import SimpleNamespace

spec = importlib.util.spec_from_file_location('data02_winfix', Path(__file__).resolve().parents[2] / 'scripts' / 'prepare_data02.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class WindowsGuardContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve() / 'parent'
        self.parent.mkdir()
        self.chain = [*reversed(self.parent.parents), self.parent]
        def attrs(h, kind, out, size):
            out._obj[0] = 0x10
            return 1
        self.k = SimpleNamespace(CreateFileW=Mock(side_effect=range(1, len(self.chain)+1)), CloseHandle=Mock(), GetFileInformationByHandleEx=Mock(side_effect=attrs))
    def guard(self):
        return patch.object(ctypes, 'WinDLL', return_value=self.k, create=True)
    def test_all_ancestors_request_directory_data_access_without_delete_sharing(self):
        with self.guard(), m.windows_parent_guard(self.parent):
            calls = self.k.CreateFileW.call_args_list
            self.assertEqual([c.args[0] for c in calls], [str(p) for p in self.chain])
            self.assertTrue(all(c.args[1:] == (0x81, 3, None, 3, 0x02200000, None) for c in calls))
            self.k.CloseHandle.assert_not_called()
        self.assertEqual([c.args[0] for c in self.k.CloseHandle.call_args_list], list(range(len(self.chain), 0, -1)))
    def test_failed_handle_open_closes_prior_handle_and_prevents_work(self):
        self.k.CreateFileW.side_effect = [1, ctypes.c_void_p(-1).value]
        with self.guard(), self.assertRaisesRegex(m.Stop, 'WINDOWS_PATH_HANDLE_UNVERIFIED'):
            with m.windows_parent_guard(self.parent):
                self.fail('guard must fail closed')
        self.k.CloseHandle.assert_called_once_with(1)
    def test_reparse_handle_stops_and_releases(self):
        def attrs(h, kind, out, size):
            out._obj[0] = 0x410
            return 1
        self.k.GetFileInformationByHandleEx.side_effect = attrs
        with self.guard(), self.assertRaisesRegex(m.Stop, 'UNSAFE_PATH'):
            with m.windows_parent_guard(self.parent):
                self.fail('guard must fail closed')
        self.k.CloseHandle.assert_called_once_with(1)

if __name__ == '__main__': unittest.main()
