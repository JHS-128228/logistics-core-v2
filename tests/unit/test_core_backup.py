"""Real SQLite backups, inactive restores, explicit lifetime and failure gates."""
import hashlib
import json
import sqlite3
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError
from logistics_core.backup import create_backup
from logistics_core.operation_store import OperationStore, SyntheticPlan
import logistics_core.backup as backup

WORK = 'NV01-20261130-Q01'

def plan(step='STEP_A', version=0, value=42):
    return SyntheticPlan(WORK,step,'ITEM_A',version,value)

class BackupTests(unittest.TestCase):
    def setUp(self):
        self.store = OperationStore()
        self.assertTrue(self.store.initialize().ok)
        self.addCleanup(self.dispose_store)

    def dispose_store(self):
        if not self.store._db._removed:
            self.store.cleanup()
        self.assertFalse(self.store.path.parent.exists())

    def dispose_held(self, db):
        # Test-only disposal after assertions and explicit real connection closure.
        # Never a product recovery path.
        db._root.cleanup()
        db._removed = True

    def snapshot(self):
        result = create_backup(self.store)
        self.addCleanup(result.cleanup)
        return result

    def assert_copy(self, handle, *, counts, generation):
        info = handle.verify()
        self.assertEqual(info.counts,counts)
        self.assertEqual(info.generation,generation)
        self.assertEqual(info.sha256,hashlib.sha256(handle.path.read_bytes()).hexdigest())
        self.assertEqual(info.byte_count,handle.path.stat().st_size)
        manifest=json.loads(handle.manifest_path.read_text())
        self.assertEqual(manifest['sha256'],info.sha256)
        self.assertEqual(manifest['counts'],list(counts))
        return info

    def test_empty_initialized_db(self):
        self.assert_copy(self.snapshot(),counts=(0,0,0),generation=1)

    def test_atomic_changes_and_noop(self):
        self.assertTrue(self.store.submit(plan()).ok)
        self.assertTrue(self.store.submit(plan('STEP_B',1)).ok)
        self.assert_copy(self.snapshot(),counts=(1,2,1),generation=1)

    def test_backup_unchanged_after_later_source_commit(self):
        self.assertTrue(self.store.submit(plan()).ok)
        old=self.snapshot(); old_bytes=old.path.read_bytes()
        self.assertTrue(self.store.submit(plan('STEP_B',1,100)).ok)
        new=self.snapshot()
        self.assertNotEqual(old.info.content_sha256,new.info.content_sha256)
        self.assertEqual(old.path.read_bytes(),old_bytes)
        self.assertEqual(old.verify().counts,(1,1,1))
        self.assertEqual(new.verify().counts,(1,2,2))

    def test_restore_candidate_contains_exact_old_rows(self):
        self.assertTrue(self.store.submit(plan()).ok)
        b=self.snapshot()
        self.assertTrue(self.store.submit(plan('STEP_B',1,100)).ok)
        source_bytes=self.store.path.read_bytes(); backup_bytes=b.path.read_bytes()
        r=b.restore();self.addCleanup(r.cleanup)
        i=self.assert_copy(r,counts=(1,1,1),generation=2)
        self.assertEqual(i.content_sha256,b.info.content_sha256)
        self.assertEqual(i.parent_sha256,b.info.sha256)
        self.assertEqual(i.source_identity,b.info.identity)
        self.assertNotEqual(i.identity,b.info.identity)
        self.assertNotEqual(r.path,self.store.path)
        self.assertEqual(self.store.path.read_bytes(),source_bytes)
        self.assertEqual(b.path.read_bytes(),backup_bytes)
        rows=r._db._run(lambda sql: sql.execute('SELECT value,version FROM synthetic_item')[0],read_only=True)
        self.assertEqual(rows.value,[(42,1)])
        self.assertFalse(hasattr(r,'submit'))
        with self.assertRaisesRegex(BoundaryError,'RESTORE_REQUIRES_BACKUP'):
            r.restore()

    def test_repeat_restore_new_identity(self):
        b=self.snapshot()
        r1=b.restore(); self.addCleanup(r1.cleanup)
        r2=b.restore(); self.addCleanup(r2.cleanup)
        self.assertNotEqual(r1.info.identity,r2.info.identity)
        self.assertEqual(r1.info.generation,r2.info.generation)

    def test_manifest_mutation_blocks_restore_and_delete(self):
        b=create_backup(self.store)
        data=b.manifest_path.read_bytes();b.manifest_path.write_bytes(data+b' ')
        with self.assertRaisesRegex(BoundaryError,'BACKUP_MANIFEST_MISMATCH'):
            b.restore()
        self.assertTrue(b.cleanup_blocked)
        with self.assertRaises(BoundaryError):b.cleanup()
        self.assertTrue(b.path.exists())
        self.dispose_held(b._db)

    def test_corrupt_file_blocks_restore_and_delete(self):
        b=create_backup(self.store)
        with b.path.open('r+b') as f:f.write(b'BROKEN')
        with self.assertRaisesRegex(BoundaryError,'BACKUP_HASH_MISMATCH'):
            b.restore()
        self.assertTrue(b.cleanup_blocked)
        with self.assertRaises(BoundaryError):b.cleanup()
        self.dispose_held(b._db)

    def test_unexpected_sidecar_blocks_backup_access(self):
        b=create_backup(self.store)
        p=b.path.with_name(b.path.name+'-wal');p.write_bytes(b'test')
        with self.assertRaisesRegex(BoundaryError,'UNEXPECTED_ROOT_ENTRY'):b.verify()
        self.assertTrue(b.cleanup_blocked)
        self.assertEqual(p.read_bytes(),b'test')
        p.unlink();self.dispose_held(b._db)

    def test_pending_and_unknown_source_refused_before_destination_creation(self):
        self.store._pending.add(('test','test'))
        with patch.object(dbm,'DisposableDatabase',wraps=dbm.DisposableDatabase) as new:
            with self.assertRaisesRegex(BoundaryError,'BACKUP_SOURCE_BLOCKED'):create_backup(self.store)
            new.assert_not_called()
        self.store._pending.clear();self.store._db._blocked=True
        with self.assertRaisesRegex(BoundaryError,'DB_ACCESS_BLOCKED'):create_backup(self.store)
        self.store._db._blocked=False

    def test_wrong_source_type_and_uninitialized(self):
        with self.assertRaisesRegex(BoundaryError,'BACKUP_REQUIRES_OWNED_STORE'):create_backup(Path('other.db'))
        s=OperationStore()
        try:
            with self.assertRaisesRegex(BoundaryError,'OPERATION_STORE_BLOCKED'):create_backup(s)
        finally:s.cleanup()

    def test_other_thread_blocked(self):
        result=[]
        def worker():
            try:create_backup(self.store)
            except BoundaryError as e:result.append(str(e))
        t=threading.Thread(target=worker);t.start();t.join(10)
        self.assertFalse(t.is_alive());self.assertEqual(result,['DB_ACCESS_BLOCKED'])

    def test_concurrent_reader_snapshot(self):
        self.assertTrue(self.store.submit(plan()).ok)
        con=dbm._connect(self.store.path,True)
        try:
            sql=dbm._Sql(con,[]);sql.execute('BEGIN');sql.execute('SELECT * FROM synthetic_item')
            self.assert_copy(self.snapshot(),counts=(1,1,1),generation=1)
            sql.execute('COMMIT')
        finally:con.close()

    def test_writer_lock_safe_failure_no_partial_publication(self):
        con=dbm._connect(self.store.path,False)
        targets=[]; original=dbm.DisposableDatabase
        def factory(**kw):
            d=original(**kw);targets.append(d);return d
        try:
            sql=dbm._Sql(con,[]);sql.execute('BEGIN EXCLUSIVE')
            with patch.object(dbm,'DisposableDatabase',side_effect=factory):
                with self.assertRaises(BoundaryError):create_backup(self.store)
            self.assertTrue(targets[0].cleanup_blocked)
            self.assertTrue(targets[0].path.exists());self.assertEqual(targets[0]._root.manifest.read_bytes(),b'')
            sql.execute('ROLLBACK')
        finally:con.close()
        self.assertTrue(self.store.cleanup_blocked)
        self.dispose_held(targets[0]);self.dispose_held(self.store._db)

    def test_target_close_failure_preserves_both(self):
        targets=[]; held=[]; original_factory=dbm.DisposableDatabase; original_connect=dbm._connect
        def factory(**kw):
            d=original_factory(**kw);targets.append(d);return d
        class CloseFailure(sqlite3.Connection):
            def close(self):
                held.append(self)
                raise sqlite3.OperationalError('synthetic close failure')
        # A sqlite Connection subclass is required by Connection.backup.
        def connect(path,ro):
            if path==self.store.path:return original_connect(path,ro)
            return sqlite3.connect(path.as_uri()+'?mode=rw',uri=True,timeout=0,isolation_level=None,
                                   autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL,factory=CloseFailure)
        with patch.object(dbm,'DisposableDatabase',side_effect=factory),patch.object(dbm,'_connect',side_effect=connect):
            with self.assertRaisesRegex(BoundaryError,'BACKUP_TARGET_CLOSE_FAILED'):create_backup(self.store)
        self.assertTrue(self.store.cleanup_blocked and targets[0].cleanup_blocked)
        with self.assertRaises(BoundaryError):self.store.cleanup()
        with self.assertRaises(BoundaryError):targets[0].cleanup()
        self.assertEqual(targets[0]._root.manifest.read_bytes(),b'')
        for conn in held:sqlite3.Connection.close(conn)
        self.dispose_held(targets[0]);self.dispose_held(self.store._db)

    def test_manifest_write_failure_preserves_copy_source_unchanged(self):
        targets=[]; original=dbm.DisposableDatabase
        def factory(**kw):
            d=original(**kw);targets.append(d);return d
        self.assertTrue(self.store.submit(plan()).ok)
        before=self.store.path.read_bytes()
        with patch.object(dbm,'DisposableDatabase',side_effect=factory),patch.object(backup.os,'fsync',side_effect=OSError('synthetic write failure')):
            with self.assertRaises(OSError):create_backup(self.store)
        self.assertTrue(targets[0].cleanup_blocked)
        self.assertEqual(self.store.path.read_bytes(),before)
        self.assertFalse(self.store.cleanup_blocked)
        self.dispose_held(targets[0])

    def test_destination_open_failure_preserves_copy_only(self):
        targets=[];original_factory=dbm.DisposableDatabase;original_connect=dbm._connect
        def factory(**kw):
            d=original_factory(**kw);targets.append(d);return d
        def connect(path,ro):
            if path==self.store.path:return original_connect(path,ro)
            raise sqlite3.OperationalError('synthetic destination open failure')
        with patch.object(dbm,'DisposableDatabase',side_effect=factory),patch.object(dbm,'_connect',side_effect=connect):
            with self.assertRaises(BoundaryError):create_backup(self.store)
        self.assertTrue(targets[0].cleanup_blocked)
        self.assertFalse(self.store.cleanup_blocked)
        self.assertTrue(self.store.submit(plan()).ok)
        self.dispose_held(targets[0])

    def test_source_close_failure_preserves_both(self):
        targets=[];held=[];original_factory=dbm.DisposableDatabase;original_connect=dbm._connect
        def factory(**kw):
            d=original_factory(**kw);targets.append(d);return d
        class CloseFailure(sqlite3.Connection):
            def close(self):
                held.append(self)
                raise sqlite3.OperationalError('synthetic source close failure')
        def connect(path,ro):
            if path!=self.store.path:return original_connect(path,ro)
            return sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=0,isolation_level=None,
                                   autocommit=sqlite3.LEGACY_TRANSACTION_CONTROL,factory=CloseFailure)
        with patch.object(dbm,'DisposableDatabase',side_effect=factory),patch.object(dbm,'_connect',side_effect=connect):
            with self.assertRaises(BoundaryError):create_backup(self.store)
        self.assertTrue(self.store.cleanup_blocked and targets[0].cleanup_blocked)
        with self.assertRaises(BoundaryError):self.store.cleanup()
        self.assertEqual(targets[0]._root.manifest.read_bytes(),b'')
        for conn in held:sqlite3.Connection.close(conn)
        self.dispose_held(targets[0]);self.dispose_held(self.store._db)

    def test_failed_restore_generation_update_preserves_backup(self):
        b=self.snapshot();before=b.path.read_bytes();targets=[]
        original_factory=dbm.DisposableDatabase;original_execute=dbm._Sql.execute
        def factory(**kw):
            d=original_factory(**kw);targets.append(d);return d
        def execute(sql,statement,parameters=(),**kw):
            if statement.startswith('UPDATE db_identity SET'):
                raise sqlite3.OperationalError('synthetic restore update failure')
            return original_execute(sql,statement,parameters,**kw)
        with patch.object(dbm,'DisposableDatabase',side_effect=factory),patch.object(dbm._Sql,'execute',execute):
            with self.assertRaises(BoundaryError):b.restore()
        self.assertEqual(b.path.read_bytes(),before)
        self.assertFalse(b.cleanup_blocked)
        self.assertTrue(targets[0].cleanup_blocked)
        self.assertEqual(targets[0]._root.manifest.read_bytes(),b'')
        self.dispose_held(targets[0])

    def test_real_snapshot_connections_closed_and_delete(self):
        connections=[];original=dbm._connect
        def connect(*args):
            c=original(*args);connections.append(c);return c
        with patch.object(dbm,'_connect',side_effect=connect):
            b=create_backup(self.store);r=b.restore()
            for h in (r,b):
                root=h.path.parent;h.cleanup();self.assertFalse(root.exists())
        self.assertGreaterEqual(len(connections),6)
        for c in connections:
            with self.assertRaises(sqlite3.ProgrammingError):c.cursor()

if __name__=='__main__':unittest.main()
