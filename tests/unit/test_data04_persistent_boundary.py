"""D2 bootstrap foundation tests. No operational DB; no READY authority.

Fixture teardown deliberately removes only the test-created private roots, not
an application recovery or cleanup operation. Spawn tests exercise native locks.
"""
from dataclasses import replace
import hashlib
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch

from logistics_core import _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy


def _worker(ref, pipe, wait):
    try:
        with pb._hold_bootstrap(ref) as lease:
            pipe.send(lease._inspect())
            if wait:
                # Parent terminates this actual process, not a simulated release.
                pipe.recv()
    except AccountBusy:
        pipe.send('BUSY')
    finally:
        pipe.close()


class PlatformTests(unittest.TestCase):
    def test_unsupported_publication_does_not_touch_filesystem(self):
        with patch.object(pb.sys, 'platform', 'win32'), patch.object(pb.tempfile, 'mkdtemp') as create:
            with self.assertRaisesRegex(BoundaryError, 'PLATFORM_UNSUPPORTED'):
                pb._create_bootstrap()
            create.assert_not_called()


@unittest.skipUnless(sys.platform == 'linux', 'Linux publication foundation only; Windows not implemented')
class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.roots = []
        self.addCleanup(self._remove_fixtures)
        self.ctx = mp.get_context('spawn')

    def _remove_fixtures(self):
        for root in self.roots:
            if root.exists():
                shutil.rmtree(root)

    def create(self):
        ref = pb._create_bootstrap()
        self.roots.append(ref.path)
        return ref

    def failed_create(self, invoke):
        original = pb.tempfile.mkdtemp
        def track(*a, **kw):
            path = original(*a, **kw)
            self.roots.append(Path(path))
            return path
        with patch.object(pb.tempfile, 'mkdtemp', side_effect=track):
            with self.assertRaises(OSError):
                invoke()
        return self.roots[-1]

    def launch(self, ref, *, wait=False):
        recv, send = self.ctx.Pipe()
        p = self.ctx.Process(target=_worker, args=(ref, send, wait))
        p.start(); send.close()
        self.addCleanup(recv.close)
        self.addCleanup(self.stop, p)
        self.assertTrue(recv.poll(15), 'worker did not respond')
        return p, recv.recv()

    @staticmethod
    def stop(p):
        if p.is_alive():
            p.kill()
        p.join(10)
        if p.is_alive():
            raise RuntimeError('worker not stopped')
        p.close()

    def test_create_and_restart_diagnosis(self):
        ref = self.create()
        raw = (ref.path / pb._INITIAL).read_bytes()
        self.assertEqual({p.name for p in ref.path.iterdir()}, {pb._LOCK, pb._INITIAL})
        self.assertEqual(pb._parse(raw), ref._initial_record())
        self.assertEqual(pb._parse(raw)['state'], 'INITIALIZING')
        p, result = self.launch(ref)
        self.assertEqual(result, ('PARTIAL_INIT', hashlib.sha256(raw).hexdigest()))
        p.join(10)
        self.assertEqual(p.exitcode, 0)
        self.assertEqual((ref.path / pb._INITIAL).read_bytes(), raw)

    def test_fixed_anchor_process_competition_and_kill(self):
        ref = self.create()
        p, result = self.launch(ref, wait=True)
        self.assertEqual(result[0], 'PARTIAL_INIT')
        with self.assertRaises(AccountBusy):
            with pb._hold_bootstrap(ref):
                self.fail('second lease granted')
        p.kill(); p.join(10)
        self.assertNotEqual(p.exitcode, 0)
        with pb._hold_bootstrap(ref) as lease:
            self.assertEqual(lease._inspect(), result)
            self.assertRaisesRegex(BoundaryError, 'CREATION_LEASE_REQUIRED', lease._publish_initial)
        self.assertFalse((ref.path / 'READY').exists())

    def test_anchor_replacement_refused(self):
        ref = self.create()
        lock = ref.path / pb._LOCK
        lock.rename(ref.path / 'old.lock')
        pb._new_file(lock, b'\x00')
        with self.assertRaisesRegex(BoundaryError, 'ANCHOR_CHANGED'):
            with pb._hold_bootstrap(ref): pass

    def test_hardlink_and_symlink_refused(self):
        ref = self.create()
        lock = ref.path / pb._LOCK
        extra = ref.path / 'extra.lock'
        os.link(lock, extra)
        with self.assertRaisesRegex(BoundaryError, 'UNTRUSTED_FILE_TYPE'):
            with pb._hold_bootstrap(ref): pass
        extra.unlink()
        lock.rename(extra)
        lock.symlink_to(extra)
        with self.assertRaisesRegex(BoundaryError, 'UNTRUSTED_FILE_TYPE'):
            with pb._hold_bootstrap(ref): pass

    def test_private_permissions_required(self):
        ref = self.create()
        ref.path.chmod(0o755)
        with self.assertRaisesRegex(BoundaryError, 'PRIVATE_PERMISSIONS_REQUIRED'):
            with pb._hold_bootstrap(ref): pass
        ref.path.chmod(0o700)

    def test_other_root_or_operating_path_refused(self):
        ref, other = self.create(), self.create()
        for bad in (replace(ref, path=Path('/tmp/CompanyData/database')),
                    replace(ref, path=other.path)):
            with self.assertRaises(BoundaryError):
                with pb._hold_bootstrap(bad): pass

    def test_copied_record_or_changed_binding_refused(self):
        ref, other = self.create(), self.create()
        raw = (other.path / pb._INITIAL).read_bytes()
        (ref.path / pb._INITIAL).write_bytes(raw)
        with pb._hold_bootstrap(ref) as lease:
            with self.assertRaisesRegex(BoundaryError, 'BOOTSTRAP_BINDING_MISMATCH'):
                lease._inspect()
        self.assertEqual((ref.path / pb._INITIAL).read_bytes(), raw)

    def test_missing_record_not_recreated(self):
        ref = self.create()
        (ref.path / pb._INITIAL).unlink()
        with pb._hold_bootstrap(ref) as lease:
            with self.assertRaisesRegex(BoundaryError, 'PARTIAL_OR_UNEXPECTED'):
                lease._inspect()
            with self.assertRaisesRegex(BoundaryError, 'CREATION_LEASE_REQUIRED'):
                lease._publish_initial()
        self.assertEqual({p.name for p in ref.path.iterdir()}, {pb._LOCK})

    def test_stage_not_promoted_or_removed(self):
        ref = self.create()
        final = ref.path / pb._INITIAL
        stage = ref.path / pb._STAGE
        final.rename(stage)
        raw = stage.read_bytes()
        with pb._hold_bootstrap(ref) as lease:
            with self.assertRaisesRegex(BoundaryError, 'PARTIAL_OR_UNEXPECTED'):
                lease._inspect()
        self.assertEqual(stage.read_bytes(), raw)
        self.assertFalse(final.exists())

    def test_failed_no_clobber_publication_preserves_stage(self):
        def invoke():
            with patch.object(pb.os, 'link', side_effect=OSError('injected link failure')):
                pb._create_bootstrap()
        root = self.failed_create(invoke)
        self.assertEqual({p.name for p in root.iterdir()}, {pb._LOCK, pb._STAGE})
        self.assertEqual(pb._parse((root / pb._STAGE).read_bytes())['state'], 'INITIALIZING')

    def test_failed_parent_sync_preserves_new_root(self):
        def invoke():
            with patch.object(pb, '_fsync_dir', side_effect=OSError('injected parent sync failure')):
                pb._create_bootstrap()
        root = self.failed_create(invoke)
        self.assertEqual(list(root.iterdir()), [])

    def test_failed_final_sync_does_not_return_creation_receipt(self):
        original = pb._fsync_dir
        def fail_final(path, expected):
            if (path / pb._INITIAL).exists():
                raise OSError('injected final sync failure')
            original(path, expected)
        def invoke():
            with patch.object(pb, '_fsync_dir', side_effect=fail_final):
                pb._create_bootstrap()
        root = self.failed_create(invoke)
        self.assertEqual({p.name for p in root.iterdir()}, {pb._LOCK, pb._INITIAL})
        self.assertEqual(pb._parse((root / pb._INITIAL).read_bytes())['state'], 'INITIALIZING')

    def test_failed_close_after_link_retains_both_names(self):
        original = Path.unlink
        def fail_stage(path, *a, **kw):
            if path.name == pb._STAGE:
                raise OSError('injected stage unlink failure')
            return original(path, *a, **kw)
        def invoke():
            with patch.object(Path, 'unlink', fail_stage):
                pb._create_bootstrap()
        root = self.failed_create(invoke)
        self.assertEqual({p.name for p in root.iterdir()}, {pb._LOCK, pb._INITIAL, pb._STAGE})
        self.assertEqual((root / pb._INITIAL).stat().st_nlink, 2)

    def test_unknown_extra_refused(self):
        ref = self.create()
        (ref.path / 'ProductMaster.db-journal').write_bytes(b'synthetic sidecar')
        with pb._hold_bootstrap(ref) as lease:
            with self.assertRaisesRegex(BoundaryError, 'PARTIAL_OR_UNEXPECTED'):
                lease._inspect()
        self.assertEqual((ref.path / 'ProductMaster.db-journal').read_bytes(), b'synthetic sidecar')

    def test_strict_bounded_canonical_metadata(self):
        for raw in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{ "x":1}', b'[]', b'\xff', b' '*(pb._MAX_BYTES+1)):
            with self.subTest(raw=raw[:40]), self.assertRaises(BoundaryError):
                pb._parse(raw)
        self.assertEqual(pb._parse(b'{"a":1,"b":2}'), {'a':1,'b':2})

    def test_lease_cannot_be_used_after_release(self):
        ref = self.create()
        with pb._hold_bootstrap(ref) as lease:
            self.assertEqual(lease._inspect()[0], 'PARTIAL_INIT')
        with self.assertRaisesRegex(BoundaryError, 'LEASE_BLOCKED'):
            lease._inspect()


if __name__ == '__main__':
    unittest.main()
