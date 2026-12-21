import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from logistics_core.paths import PathLayout, PathMode, PathError


class LivePathTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve() / 'CompanyData'
        self.layout = PathLayout(self.root, PathMode.LIVE)
        for leaf in self.layout._live_leaves():
            leaf.mkdir(parents=True, exist_ok=True)

    def error(self, code, fn, *args):
        with self.assertRaises(PathError) as ctx:
            fn(*args)
        self.assertEqual(ctx.exception.code, code)

    def test_explicit_connect(self):
        live = PathLayout.connect_live(self.root)
        for leaf in live._live_leaves():
            self.assertEqual(live.require_directory(leaf), leaf)
        self.error('LIVE_ACCESS_NOT_ENABLED', self.layout.require_directory, self.layout.inputs_dir)

    def test_missing_leaf_no_creation(self):
        self.layout.logs_dir.rmdir()
        self.error('PATH_NOT_FOUND', PathLayout.connect_live, self.root)
        self.assertFalse(self.layout.logs_dir.exists())

    def test_wrong_leaf_type(self):
        self.layout.logs_dir.rmdir()
        self.layout.logs_dir.touch()
        self.error('PATH_WRONG_TYPE', PathLayout.connect_live, self.root)

    def test_wrong_root(self):
        self.error('INVALID_LIVE_ROOT', PathLayout.connect_live, self.root.parent)

    def test_unapproved_paths_no_io(self):
        live = PathLayout.connect_live(self.root)
        with patch.object(Path, 'lstat', side_effect=AssertionError('unexpected I/O')):
            for target in (live.products_db, live.operations_db, self.root / 'env',
                           self.root / 'data/naver/output', self.root / 'backup/coupang',
                           self.root.parent / 'outside', self.root / 'data/other/raw/logistics_core'):
                self.error('LIVE_PATH_NOT_APPROVED', live.require_file, target)

    def test_metadata_only(self):
        live = PathLayout.connect_live(self.root)
        p = live.inputs_dir / 'synthetic.json'
        p.write_text('{}')
        with patch.object(Path, 'open', side_effect=AssertionError('content access')):
            self.assertEqual(live.require_file(p), p)
        self.error('PATH_WRONG_TYPE', live.require_directory, p)

    def test_missing_nested(self):
        live = PathLayout.connect_live(self.root)
        target = live.raw_dir('naver', 'NV01-20261130-Q01-E01')
        self.error('PATH_NOT_FOUND', live.require_directory, target)
        self.assertFalse(target.exists())

    def test_recheck_after_connection(self):
        live = PathLayout.connect_live(self.root)
        live.logs_dir.rmdir()
        self.error('PATH_NOT_FOUND', live.require_directory, live.logs_dir)

    def test_link_inside_root_rejected(self):
        live = PathLayout.connect_live(self.root)
        link = live.inputs_dir / 'link'
        try:
            link.symlink_to(live.outputs_dir, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest('directory symlink creation unavailable: ' + type(exc).__name__)
        self.error('LIVE_LINK_OR_REPARSE_POINT', live.require_directory, link)

    def test_permission_error(self):
        live = PathLayout.connect_live(self.root)
        with patch.object(Path, 'lstat', side_effect=PermissionError('private path')):
            self.error('PATH_ACCESS_ERROR', live.require_directory, live.inputs_dir)

    def test_reparse_metadata(self):
        from types import SimpleNamespace
        import stat
        with patch.object(Path, 'lstat', return_value=SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)):
            self.error('LIVE_LINK_OR_REPARSE_POINT', PathLayout.connect_live, self.root)
