"""§131: workload metadata codec and backup copy only; synthetic files/DBs."""
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from logistics_core import _persistent_boundary as pb, _persistent_backup as pbackup, _persistent_runtime as pr
from logistics_core.order_resolution import PlanningLimits
from logistics_core import backup
from logistics_core._db_boundary import BoundaryError
from logistics_core.operation_store import OperationStore, SyntheticPlan
from logistics_core.database import DisposableDatabase


class LimitBackupCodecTests(unittest.TestCase):
    def test_large_manifest_publication_exact_bytes(self):
        # Metadata-only boundary test, not a complete valid backup manifest.
        inv = pbackup._CaptureInventory()
        self.addCleanup(shutil.rmtree, inv.path)
        value = {'synthetic': '가' * 1500000}
        raw = pb._canonical(value, limit=None)
        self.assertGreater(len(raw), 4 * 1024 * 1024)
        with self.assertRaisesRegex(BoundaryError, 'METADATA_LIMIT'):
            pb._canonical(value)
        inv.publish(pbackup._MANIFEST, value)
        path = inv.path / pbackup._MANIFEST
        observed = pb._read_bytes(path, limit=None, expected=inv.files[pbackup._MANIFEST])
        self.assertEqual(raw, observed)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), hashlib.sha256(observed).hexdigest())
        self.assertEqual(pb._parse(observed, limit=None), value)
        with self.assertRaisesRegex(BoundaryError, 'METADATA_LIMIT'):
            pb._read_file(path)
        self.assertFalse((inv.path / pbackup._COMPLETE).exists())
        print('metadata-only bytes', len(raw))

    def test_fixed_metadata_and_canonical_checks(self):
        for raw in (b'{"a":1,"a":1}', b'{ "a":1}', b'{"a":NaN}', b'[]'):
            with self.subTest(raw=raw), self.assertRaises(BoundaryError):
                pb._parse(raw, limit=None)
        inv = pbackup._CaptureInventory()
        self.addCleanup(shutil.rmtree, inv.path)
        with self.assertRaisesRegex(BoundaryError, 'METADATA_LIMIT'):
            inv.publish(pbackup._COMPLETE, {'synthetic': 'x' * (pb._MAX_BYTES + 1)})
        self.assertFalse((inv.path / pbackup._COMPLETE).exists())

    def test_exact_identity_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.json'
            raw = pb._canonical({'test': 'x' * 100000}, limit=None)
            identity = pb._new_file(path, raw)
            self.assertEqual(pb._read_bytes(path, limit=None, expected=identity), raw)
            other = Path(tmp) / 'replacement'
            pb._new_file(other, raw)
            os.replace(other, path)
            with self.assertRaises(BoundaryError):
                pb._read_bytes(path, limit=None, expected=identity)
            if os.name == 'posix':
                path.chmod(0o644)
                with self.assertRaises(BoundaryError):
                    pb._read_bytes(path, limit=None)

    def test_short_read_and_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'synthetic.json'
            raw = pb._canonical({'test': 'x' * 100000}, limit=None)
            identity = pb._new_file(path, raw)
            original = pb.os.fdopen
            for change in ('short','growth'):
                path.write_bytes(raw)
                def mutate(fd, *args, **kwargs):
                    stream = original(fd, *args, **kwargs)
                    if change == 'short':
                        path.write_bytes(raw[:1])
                    else:
                        with path.open('ab') as target:
                            target.write(b' ')
                    return stream
                with self.subTest(change=change), patch.object(pb.os, 'fdopen', side_effect=mutate):
                    with self.assertRaisesRegex(BoundaryError, 'METADATA_CHANGED'):
                        pb._read_bytes(path, limit=None, expected=identity)

    def test_backup_clock_not_a_failure_condition(self):
        store = OperationStore()
        self.addCleanup(store.cleanup)
        self.assertTrue(store.initialize().ok)
        self.assertTrue(store.submit(SyntheticPlan('NV01-20261130-Q01','STEP_A','ITEM_A',0,42)).ok)
        before = store.path.read_bytes()
        target = DisposableDatabase()
        self.addCleanup(target._root.cleanup)
        # Same simulated elapsed clock as the R2 independent negative case.
        # This is not an actual 61-second copy.
        clock = iter([0, 61])
        with patch.object(backup, 'time', SimpleNamespace(monotonic=clock.__next__), create=True):
            snap = backup._copy(store._db,target,(store._identity,1))
        self.assertEqual(snap[-1], (1,1,1))
        self.assertEqual(store.path.read_bytes(), before)
        self.assertFalse(store.cleanup_blocked)

    def test_large_manifest_envelope_digest_readback(self):
        # Real V2 backup envelope, deliberately invalid artifact body for codec
        # testing only. Full verification must still reject it.
        ref = pr._create_pair_v2(('NV01',), contract_id=1, limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree, ref.path)
        handle = pbackup._capture_pair(ref)
        self.addCleanup(shutil.rmtree, handle.path)
        manifest = pbackup._verify_capture(handle)
        manifest['artifacts'] = [{'synthetic': '가' * 1500000}]
        raw = pb._canonical(manifest, limit=None)
        digest = hashlib.sha256(raw).hexdigest()
        self.assertGreater(len(raw), 4 * 1024 * 1024)
        (handle.path / pbackup._MANIFEST).write_bytes(raw)
        (handle.path / pbackup._COMPLETE).write_bytes(pb._canonical(dict(
            version=handle.version,kind=handle.kind,manifest_sha256=digest)))
        modified = replace(handle, manifest_sha256=digest)
        inv = pbackup._inventory(modified)
        self.assertEqual(pbackup._read_manifest(modified, inv, pbackup._NAMES), manifest)
        with self.assertRaises(BoundaryError):
            pbackup._verify_capture(modified)
        # Same-length modification cannot be accepted on the original hash.
        manifest['artifacts'][0]['synthetic'] = '나' * 1500000
        altered = pb._canonical(manifest, limit=None)
        self.assertEqual(len(raw),len(altered))
        (handle.path / pbackup._MANIFEST).write_bytes(altered)
        with self.assertRaisesRegex(BoundaryError,'MANIFEST_MISMATCH'):
            pbackup._read_manifest(modified,inv,pbackup._NAMES)
        print('large envelope bytes',len(raw),'not valid full backup')

    def test_before_complete_readback_mismatch(self):
        inv = pbackup._CaptureInventory()
        self.addCleanup(shutil.rmtree, inv.path)
        original = inv.publish
        def publish(name, value):
            original(name, value)
            if name == pbackup._MANIFEST:
                (inv.path / name).write_bytes(pb._canonical({'changed':True}, limit=None))
        with patch.object(inv, 'publish', side_effect=publish):
            with self.assertRaisesRegex(BoundaryError, 'MANIFEST_MISMATCH'):
                pbackup._finish(inv, {'version':2,'kind':'BACKUP'})
        self.assertFalse((inv.path / pbackup._COMPLETE).exists())
