"""Independent Win32 contract tests, not native Windows emulation. No network or real paths."""
import ctypes, importlib.util, os, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
root=Path(os.environ['QA04_PROJECT'])
spec=importlib.util.spec_from_file_location('candidate',root/'scripts/prepare_data02.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
class IndependentWinfix(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.p=Path(t.name).resolve()/'a'/'b'; self.p.mkdir(parents=True); self.chain=[*reversed(self.p.parents),self.p]; self.n=len(self.chain)
        def info(h,kind,out,size): out._obj[0]=0x10; return 1
        self.k=SimpleNamespace(CreateFileW=Mock(side_effect=range(1,self.n+1)),CloseHandle=Mock(),GetFileInformationByHandleEx=Mock(side_effect=info))
    def fake(self): return patch.object(ctypes,'WinDLL',return_value=self.k,create=True)
    def test_W01_all_ancestors_participate_in_share_check(self):
        # Directory data access must be present, and delete sharing must be absent.
        with self.fake(),m.windows_parent_guard(self.p):
            args=[x.args for x in self.k.CreateFileW.call_args_list]
            self.assertEqual([a[0] for a in args],list(map(str,self.chain)))
            self.assertTrue(all(a[1]&1 and a[1]&0x80 and not a[2]&4 and a[4]==3 and a[5]&0x200000 for a in args))
            self.k.CloseHandle.assert_not_called()
        self.assertEqual([c.args[0] for c in self.k.CloseHandle.call_args_list],list(range(self.n,0,-1)))
    def test_W02_body_error_releases_all_handles(self):
        with self.fake(),self.assertRaisesRegex(RuntimeError,'SYNTHETIC'):
            with m.windows_parent_guard(self.p): raise RuntimeError('SYNTHETIC')
        self.assertEqual([c.args[0] for c in self.k.CloseHandle.call_args_list],list(range(self.n,0,-1)))
    def test_W03_attribute_query_failure_at_leaf_stops(self):
        def attrs(h,kind,out,size): out._obj[0]=0x10; return h!=self.n
        self.k.GetFileInformationByHandleEx.side_effect=attrs
        with self.fake(),self.assertRaisesRegex(m.Stop,'UNSAFE_PATH'):
            with m.windows_parent_guard(self.p): self.fail('body executed')
        self.assertEqual([c.args[0] for c in self.k.CloseHandle.call_args_list],list(range(self.n,0,-1)))
    def test_W04_post_open_path_recheck_failure_stops(self):
        with self.fake(),patch.object(m,'checked',side_effect=m.Stop('UNSAFE_PATH')),self.assertRaisesRegex(m.Stop,'UNSAFE_PATH'):
            with m.windows_parent_guard(self.p): self.fail('body executed')
        self.assertEqual([c.args[0] for c in self.k.CloseHandle.call_args_list],list(range(self.n,0,-1)))
if __name__=='__main__':unittest.main(verbosity=2)
