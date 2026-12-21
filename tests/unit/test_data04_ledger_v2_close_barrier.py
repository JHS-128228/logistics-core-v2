"""Actual V2 close barrier in the approved synthetic pair."""
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._ledger_managed import _LedgerWorkOwner
from logistics_core._db_boundary import BoundaryError, _identity
from logistics_core.database import DisposableDatabase
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, DAY
import test_data04_ledger_v2_order_path as order_fixture

@unittest.skipUnless(sys.platform=='linux','Linux close barrier candidate')
class CloseBarrierTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.lock=self.ref.path/pp._OPS_LOCK
        self.master=self.ref.path/pp._MASTER_LOCK
        self.path=self.ref.path/pf._NAMES['OPERATIONS']
        self.raw=pr._open_config(self.ref)
        self.lock_id=pb._check(self.lock,False,private=True)

    def fence(self): return pb._read_file(self.path)
    def snapshot(self):
        return {str(p.relative_to(self.ref.path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.ref.path.rglob('*') if p.is_file()}
    def child(self,script):
        return subprocess.run([sys.executable,'-c',script],input=self.raw,capture_output=True,timeout=60)
    def reject_without_sql(self):
        before=self.snapshot()
        result=self.child('''import sys
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
ref=pr._load_open_config(sys.stdin.buffer.read())
with patch('logistics_core.database.DisposableDatabase._run',side_effect=AssertionError('SQL forbidden')):
    try:
        with pr._open_workflow(ref): raise AssertionError('authority returned')
    except BoundaryError: print('BLOCKED_WITHOUT_SQL')
    else: raise AssertionError('expected rejection')
''')
        self.assertEqual(result.returncode,0,result.stderr.decode())
        self.assertEqual(result.stdout.strip(),b'BLOCKED_WITHOUT_SQL')
        self.assertEqual(self.snapshot(),before)

    def test_normal_work_close_and_reopen_preserve_anchor(self):
        self.assertEqual(self.lock.read_bytes(),b'\x00')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.lock.read_bytes(),b'\x01')
            begin(r,WorkKind.Q,'CMD_BEGIN')
            terminal=self.fence()['last_terminal']; db=(self.ref.path/pp._OPS).read_bytes()
        self.assertEqual(self.lock.read_bytes(),b'\x00')
        self.assertEqual(self.fence()['last_terminal'],terminal)
        self.assertEqual((self.ref.path/pp._OPS).read_bytes(),db)
        with pr._open_workflow(self.ref) as r:
            result=r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)
            self.assertTrue(result.ok and result.existing)
        self.assertEqual(self.lock.read_bytes(),b'\x00')
        self.assertEqual(pb._check(self.lock,False,private=True),self.lock_id)

    def test_ta_i03_repeated_publication_failure(self):
        fsync=pb._fsync_dir; new=pb._new_file; hits=[]
        def fail_sync(path,identity):
            if path==self.ref.path and self.fence()['reason']=='NORMAL_CLOSE':
                hits.append('CLEAN_FLUSH'); raise OSError('CLEAN flush')
            return fsync(path,identity)
        def fail_hold(path,raw):
            if path.name=='.'+self.path.name+'.stage' and b'"state":"HOLD"' in raw:
                hits.append('HOLD_WRITE'); raise OSError('HOLD write')
            return new(path,raw)
        with patch.object(pb,'_fsync_dir',side_effect=fail_sync),patch.object(pb,'_new_file',side_effect=fail_hold):
            with self.assertRaisesRegex(OSError,'CLEAN flush'):
                with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        self.assertEqual(hits,['CLEAN_FLUSH','HOLD_WRITE'])
        self.assertEqual(self.fence()['state'],'CLEAN')
        self.assertEqual(self.lock.read_bytes(),b'\x01')
        self.reject_without_sql()

    def test_invalid_marker_blocks_before_sql(self):
        for value in (b'\x01',b'',b'\x02',b'\x00\x00'):
            with self.subTest(value=value):
                self.lock.write_bytes(value); self.reject_without_sql()

    def test_fresh_marker_flush_failure_blocks_before_sql(self):
        original=os.fsync
        def fail(fd):
            if _identity(os.fstat(fd))==self.lock_id: raise OSError('fresh flush')
            return original(fd)
        before=self.snapshot()
        with patch.object(os,'fsync',side_effect=fail),patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaisesRegex(OSError,'fresh flush'):
                with pr._open_workflow(self.ref): self.fail('opened')
        self.assertEqual(self.snapshot(),before)

    def test_activate_short_write_no_dirty_or_work(self):
        original=os.write; before=self.snapshot(); hits=[]
        def short(fd,value):
            if _identity(os.fstat(fd))==self.lock_id and value==b'\x01': hits.append(True); return 0
            return original(fd,value)
        with patch.object(os,'write',side_effect=short),self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): self.fail('opened')
        self.assertEqual(hits,[True]); self.assertEqual(self.snapshot(),before)
        with pr._open_workflow(self.ref): pass

    def test_activate_flush_failure_leaves_barrier(self):
        original=os.fsync
        def fail(fd):
            if _identity(os.fstat(fd))==self.lock_id and self.lock.read_bytes()==b'\x01': raise OSError('activate flush')
            return original(fd)
        with patch.object(os,'fsync',side_effect=fail),self.assertRaisesRegex(OSError,'activate flush'):
            with pr._open_workflow(self.ref): self.fail('opened')
        self.assertEqual(self.fence()['state'],'CLEAN'); self.reject_without_sql()

    def test_clear_short_write_keeps_barrier(self):
        original=os.write
        def short(fd,value):
            if _identity(os.fstat(fd))==self.lock_id and value==b'\x00': return 0
            return original(fd,value)
        with patch.object(os,'write',side_effect=short),self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(self.fence()['state'],'CLEAN'); self.reject_without_sql()

    def test_last_clear_flush_error_new_process_independently_reopens(self):
        original=os.fsync; hits=[]
        def fail(fd):
            if _identity(os.fstat(fd))==self.lock_id and self.lock.read_bytes()==b'\x00':
                hits.append(True); raise OSError('clear flush')
            return original(fd)
        with self.assertRaisesRegex(OSError,'clear flush'):
            with pr._open_workflow(self.ref) as r:
                begin(r,WorkKind.Q,'CMD_BEGIN'); terminal=self.fence()['last_terminal']
                p=patch.object(os,'fsync',side_effect=fail); p.start(); self.addCleanup(p.stop)
        p.stop()
        self.assertEqual(hits,[True]); self.assertEqual(self.lock.read_bytes(),b'\x00')
        self.assertEqual(self.fence()['state'],'CLEAN'); self.assertEqual(self.fence()['last_terminal'],terminal)
        result=self.child('''import sys
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import DAY
with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())) as r:
    outcome=r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)
    assert outcome.ok and outcome.existing
print('FRESH_VERIFIED')
''')
        self.assertEqual(result.returncode,0,result.stderr.decode()); self.assertEqual(result.stdout.strip(),b'FRESH_VERIFIED')
        self.assertEqual(self.fence()['last_terminal'],terminal)

    def test_actual_process_killed_after_activate_before_dirty(self):
        result=self.child('''import os,signal,sys
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr
original=pr._AttachedInventory._activate_marker
def crash(inv):
    original(inv)
    if inv.role=='OPERATIONS': os.kill(os.getpid(),signal.SIGKILL)
with patch.object(pr._AttachedInventory,'_activate_marker',crash):
    with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())): pass
''')
        self.assertEqual(result.returncode,-signal.SIGKILL,result.stderr.decode()); self.assertEqual(self.fence()['state'],'CLEAN')
        self.reject_without_sql()

    def test_actual_process_killed_after_clean_before_clear(self):
        result=self.child('''import os,signal,sys
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr
from logistics_core._ledger_managed import _LedgerWorkOwner
original=_LedgerWorkOwner._publish_close
def crash(owner,*args):
    original(owner,*args)
    os.kill(os.getpid(),signal.SIGKILL)
with patch.object(_LedgerWorkOwner,'_publish_close',crash):
    with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())): pass
''')
        self.assertEqual(result.returncode,-signal.SIGKILL,result.stderr.decode()); self.assertEqual(self.fence()['state'],'CLEAN')
        self.assertEqual(self.lock.read_bytes(),b'\x01'); self.reject_without_sql()

    def test_master_clean_plus_active_barrier_blocks_cross_sql(self):
        self.master.write_bytes(b'\x01'); before=self.snapshot(); original=DisposableDatabase._run; roles=[]
        def observe(db,*a,**kw):
            roles.append(db._root.inventory.role); self.assertNotEqual(roles[-1],'MASTER')
            return original(db,*a,**kw)
        with patch.object(DisposableDatabase,'_run',observe),self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): self.fail('opened')
        self.assertTrue(roles); self.assertEqual(self.snapshot(),before)

    def test_existing_master_guard_barrier_and_no_cross_write(self):
        order_fixture.LedgerOrderPathTests.seed(self)
        self.assertEqual(self.master.read_bytes(),b'\x00')
        with pr._open_workflow(self.ref): pass
        self.assertEqual(self.master.read_bytes(),b'\x00')

    def test_observed_active_marker_mismatch_cannot_be_reset(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                self.lock.write_bytes(b'\x00')
                with self.assertRaises(BoundaryError): r.order_view('NV01')
                self.lock.write_bytes(b'\x01')
                with self.assertRaises(BoundaryError): r.order_view('NV01')
        self.assertEqual(self.fence()['state'],'DIRTY'); self.reject_without_sql()

    def test_existing_master_guard_close_error_blocks_ops_cross(self):
        original=pb._fsync_dir; master_path=self.ref.path/pf._NAMES['MASTER']
        def fail(path,identity):
            if path==self.ref.path and pb._read_file(master_path)['reason']=='NORMAL_CLOSE':
                raise OSError('MASTER CLEAN flush')
            return original(path,identity)
        with patch.object(pb,'_fsync_dir',side_effect=fail),self.assertRaisesRegex(OSError,'MASTER CLEAN flush'):
            order_fixture.LedgerOrderPathTests.seed(self)
        self.assertEqual(pb._read_file(master_path)['state'],'CLEAN')
        self.assertEqual(self.master.read_bytes(),b'\x01')
        before=self.snapshot(); original_run=DisposableDatabase._run
        def observe(db,*args,**kwargs):
            self.assertNotEqual(db._root.inventory.role,'MASTER')
            return original_run(db,*args,**kwargs)
        with patch.object(DisposableDatabase,'_run',observe),self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): self.fail('opened')
        self.assertEqual(self.snapshot(),before)

    def test_held_role_lease_cannot_be_reopened_by_child(self):
        with pr._open_workflow(self.ref):
            before=self.snapshot()
            result=self.child('''import sys
from logistics_core import _persistent_runtime as pr
from logistics_core.account_gate import AccountBusy
try:
    with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())): raise AssertionError('opened')
except AccountBusy: print('LEASE_BUSY')
''')
            self.assertEqual(result.returncode,0,result.stderr.decode())
            self.assertEqual(result.stdout.strip(),b'LEASE_BUSY'); self.assertEqual(self.snapshot(),before)

    def test_fresh_short_read_before_sql(self):
        original=os.read; before=self.snapshot()
        def short(fd,n):
            if _identity(os.fstat(fd))==self.lock_id: return b''
            return original(fd,n)
        with patch.object(os,'read',side_effect=short),patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(self.ref): self.fail('opened')
        self.assertEqual(self.snapshot(),before)
