import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from logistics_core.paths import PathError, PathLayout, PathMode, company_data_root


class TestPathLayout(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / 'synthetic'
        self.layout = PathLayout(self.root, PathMode.TEST)

    def error(self, code, call, *args):
        with self.assertRaises(PathError) as cm:
            call(*args)
        self.assertEqual(cm.exception.code, code)

    def test_explicit_root(self):
        self.assertEqual(self.layout.root, self.root)
        self.assertEqual(self.layout.database_dir, self.root / 'database')

    def test_relative_and_empty(self):
        for root in ('', 'relative', None, self.root / '..' / 'other'):
            with self.subTest(root=root):
                with self.assertRaises(PathError):
                    PathLayout(root, PathMode.TEST)

    def test_mode_required(self):
        with self.assertRaises(TypeError):
            PathLayout(self.root)
        for mode in ('TEST', None, 'other'):
            self.error('INVALID_PATH_MODE', PathLayout, self.root, mode)

    def test_cwd_independence(self):
        expected = self.layout.outputs_dir
        old = Path.cwd()
        try:
            os.chdir(self.base)
            self.assertEqual(self.layout.outputs_dir, expected)
        finally:
            os.chdir(old)

    def test_explicit_project_root(self):
        for project in ('core', 'adapter'):
            self.assertEqual(company_data_root(self.base / project), self.base / 'CompanyData')
        self.error('INVALID_ABSOLUTE_PATH', company_data_root, 'relative')
        self.error('INVALID_PROJECT_ROOT', company_data_root, Path(self.base.anchor))

    def test_products_db(self):
        self.assertEqual(self.layout.products_db, self.root / 'database' / 'ProductsDB.db')

    def test_operations_db(self):
        self.assertEqual(self.layout.operations_db, self.root / 'database' / 'LogisticsOperations.db')

    def test_shared_paths(self):
        for name in ('inputs', 'outputs', 'logs'):
            self.assertEqual(getattr(self.layout, name + '_dir'), self.root / 'data' / 'logistics' / name)

    def test_backup_kinds(self):
        for kind in ('day_start', 'sync', 'partial_close', 'final_close', 'invoice', 'recovery', 'manual', 'legacy', 'manifests'):
            self.assertEqual(self.layout.backup_dir(kind), self.root / 'backup' / 'logistics' / kind)

    def test_invalid_backup(self):
        for kind in ('unknown', '../sync', 'SYNC', None, []):
            self.error('INVALID_BACKUP_KIND', self.layout.backup_dir, kind)

    def test_raw_naver(self):
        self.assertEqual(self.layout.raw_dir('naver', 'NV01-20261130-Q02-E01'),
                         self.root / 'data/naver/raw/logistics_core/NV01/20261130/Q02/E01')

    def test_distinct_accounts_and_channels(self):
        paths = [self.layout.raw_dir(channel, code) for channel, code in (
            ('naver', 'NV01-20261130-Q01-E01'), ('naver', 'NV02-20261130-Q01-E01'),
            ('coupang', 'CP01-20261130-Q01-E01'))]
        self.assertEqual(len(set(paths)), 3)

    def test_execution_isolation(self):
        self.assertNotEqual(self.layout.raw_dir('naver', 'NV01-20261130-P01-E01'),
                            self.layout.raw_dir('naver', 'NV01-20261130-P01-E02'))

    def test_previous_day_recovery(self):
        self.assertEqual(self.layout.raw_dir('naver', 'NV01-20261129-F01-E02').parts[-3:],
                         ('20261129', 'F01', 'E02'))

    def test_invalid_execution(self):
        for code in ('NV01', 'NV01-20261130-Q02', 'NV01-20261130-Q02-E01-REQ001',
                     'NV01-20260230-Q02-E01', 'NV01-20261130-Q02-E0', None):
            self.error('INVALID_EXECUTION_CODE', self.layout.raw_dir, 'naver', code)

    def test_channel_escape(self):
        for channel in ('../naver', '/naver', r'C:\naver', r'naver\raw', 'naver/raw', '..', ''):
            self.error('INVALID_CHANNEL', self.layout.raw_dir, channel, 'NV01-20261130-Q02-E01')

    def test_portable_names(self):
        for channel in ('con', 'nul', 'com1', 'lpt9'):
            self.error('INVALID_PATH_COMPONENT', self.layout.raw_dir, channel, 'NV01-20261130-Q02-E01')
        for name in ('NUL.txt', 'COM¹', 'CONIN$', 'trailing.', 'trailing ', 'a\x00b', 'a:b', 'a?b'):
            # On Windows, Path may normalize a drive-like component; use a full absolute path.
            self.error('INVALID_PATH_COMPONENT', self.layout.require_file, str(self.root) + os.sep + name)

    def test_no_io_when_calculating(self):
        with patch.object(Path, 'stat', side_effect=AssertionError('unexpected I/O')), \
             patch.object(Path, 'resolve', side_effect=AssertionError('unexpected I/O')), \
             patch.object(Path, 'mkdir', side_effect=AssertionError('unexpected I/O')):
            layout = PathLayout(self.root, PathMode.LIVE)
            for name in ('database_dir', 'products_db', 'operations_db', 'inputs_dir', 'outputs_dir', 'logs_dir'):
                getattr(layout, name)
            layout.raw_dir('naver', 'NV01-20261130-Q02-E01')
            layout.backup_dir('sync')
        self.assertFalse(self.root.exists())

    def test_require_directory(self):
        self.layout.inputs_dir.mkdir(parents=True)
        self.assertEqual(self.layout.require_directory(self.layout.inputs_dir), self.layout.inputs_dir.resolve())

    def test_require_file(self):
        self.layout.database_dir.mkdir(parents=True)
        self.layout.products_db.write_bytes(b'synthetic not a database')
        self.assertEqual(self.layout.require_file(self.layout.products_db), self.layout.products_db.resolve())

    def test_missing(self):
        self.error('PATH_NOT_FOUND', self.layout.require_directory, self.layout.outputs_dir)
        self.assertFalse(self.root.exists())
        self.root.mkdir()
        self.error('PATH_NOT_FOUND', self.layout.require_file, self.layout.operations_db)
        self.assertFalse(self.layout.database_dir.exists())

    def test_wrong_type(self):
        self.root.mkdir()
        child = self.root / 'file'
        child.touch()
        self.error('PATH_WRONG_TYPE', self.layout.require_directory, child)
        self.error('PATH_WRONG_TYPE', self.layout.require_file, self.root)

    def test_outside(self):
        outside = self.base / 'other'
        outside.mkdir()
        self.error('PATH_OUTSIDE_ROOT', self.layout.require_directory, outside)
        self.error('PATH_OUTSIDE_ROOT', self.layout.require_directory, self.base / 'synthetic_other')

    def test_external_symlink(self):
        self.root.mkdir()
        outside = self.base / 'outside'
        outside.mkdir()
        link = self.root / 'link'
        try:
            link.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest('directory symlink creation unavailable: ' + type(exc).__name__)
        self.error('PATH_OUTSIDE_ROOT', self.layout.require_directory, link)

    def test_permission_error(self):
        with patch.object(Path, 'resolve', side_effect=PermissionError('synthetic private path')):
            self.error('PATH_ACCESS_ERROR', self.layout.require_directory, self.layout.inputs_dir)

    def test_isolation(self):
        other = PathLayout(self.base / 'other', PathMode.TEST)
        self.layout.inputs_dir.mkdir(parents=True)
        self.error('PATH_NOT_FOUND', other.require_directory, other.inputs_dir)
        self.assertFalse(other.root.exists())

    def test_live_check_blocked_before_io(self):
        live = PathLayout(self.root, PathMode.LIVE)
        with patch.object(Path, 'resolve', side_effect=AssertionError('unexpected I/O')):
            self.error('LIVE_ACCESS_NOT_ENABLED', live.require_directory, live.inputs_dir)
            self.error('LIVE_ACCESS_NOT_ENABLED', live.require_file, live.products_db)

    def test_root_wrong_type(self):
        self.root.touch()
        self.error('ROOT_NOT_DIRECTORY', self.layout.require_file, self.root)

    def test_relative_target_rejected(self):
        self.error('INVALID_ABSOLUTE_PATH', self.layout.require_file, 'relative')

    def test_traversal_rejected(self):
        self.error('INVALID_PATH_COMPONENT', self.layout.require_directory, self.root / '..' / 'outside')

    def test_channel_mapping_not_inferred(self):
        # Registry validation belongs to the caller; formatting does not imply ownership.
        self.assertEqual(self.layout.raw_dir('other', 'NV01-20261130-Q02-E01'),
                         self.root / 'data/other/raw/logistics_core/NV01/20261130/Q02/E01')


if __name__ == '__main__':
    unittest.main()
