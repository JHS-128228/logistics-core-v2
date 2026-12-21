"""R4-D2: real synthetic V2 create/open/close/child-process reopen."""
from contextlib import closing
from datetime import date
import hashlib
import json
import shutil
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DisposableDatabase, DbState
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, query, good, DAY
from cycle_helpers import close
from test_data04_ledger_v2_order_path import LedgerOrderPathTests
from test_order_resolution import obs


@unittest.skipUnless(sys.platform=='linux','R4-D2 Linux candidate')
class LedgerLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']
        self.raw=pr._open_config(self.ref)

    def fence(self):
        return pb._read_file(self.path,limit=pf._LIMIT)

    def snapshot(self):
        return {str(p.relative_to(self.ref.path)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.ref.path.rglob('*') if p.is_file()}

    def test_empty_close_reopen_preserves_initial_terminal(self):
        initial=self.fence()
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.fence()['state'],'DIRTY')
            self.assertEqual(good(r.order_view('NV01'))['shipments'],[])
        first=self.fence()
        self.assertEqual(first['state'],'CLEAN'); self.assertEqual(first['reason'],'NORMAL_CLOSE')
        self.assertEqual(first['last_terminal'],initial['last_terminal'])
        with self.assertRaises(BoundaryError): r.history('CMD_MISSING')
        with pr._open_workflow(pr._load_open_config(self.raw)):
            self.assertEqual(self.fence()['epoch'],2)
        self.assertEqual(self.fence()['last_terminal'],initial['last_terminal'])

    def test_full_partial_then_fresh_process_final(self):
        # Existing real MASTER guard in the approved fixture; general V2
        # MASTER management remains a later integration, not bypassed in prod.
        LedgerOrderPathTests.seed(self)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q1')
            first=query(r,e,'CMD_QUERY1',(obs('A'),),0)
            close(r,WorkKind.P,'CMD_PART','A',0)
            before=good(r.order_view('NV01')); terminal=self.fence()['last_terminal']
        self.assertEqual(self.fence()['state'],'CLEAN')
        self.assertEqual(self.fence()['last_terminal'],terminal)
        LedgerOrderPathTests.advance_master(self)
        script='''import sys,json
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin,query,good
from cycle_helpers import close
from test_order_resolution import obs
ref=pr._load_open_config(sys.stdin.buffer.read())
with pr._open_workflow(ref) as r:
    before=good(r.order_view('NV01'))
    first=good(r.history('CMD_QUERY1'))
    _,e=begin(r,WorkKind.Q,'CMD_Q2')
    query(r,e,'CMD_QUERY2',(obs('B'),),1)
    final=close(r,WorkKind.F,'CMD_FINAL','B',10)
    after=good(r.order_view('NV01'))
print(json.dumps([before,first,final,after]))
'''
        child=subprocess.run([sys.executable,'-c',script],input=self.raw,capture_output=True,timeout=90)
        self.assertEqual(child.returncode,0,child.stderr.decode())
        seen,history,final,after=json.loads(child.stdout)
        norm=lambda obj:json.loads(json.dumps(obj))
        self.assertEqual(seen,norm(before)); self.assertEqual(history,norm(first))
        self.assertEqual([x[3] for x in after['shipments']],['MOCK_COMPLETED']*2)
        self.assertEqual(len(after['mock_box_tracking']),6)
        self.assertEqual(final['after']['session'][0][3],'CLOSED')
        self.assertEqual(self.fence()['state'],'CLEAN')
        with pr._open_workflow(pr._load_open_config(self.raw)) as r:
            self.assertEqual(norm(good(r.order_view('NV01'))),after)
            self.assertEqual(norm(good(r.history('CMD_FINAL_FINISH'))),final)

    def test_running_work_reopen_and_duplicate(self):
        with pr._open_workflow(self.ref) as r:
            first=r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)
            self.assertTrue(first.ok,first)
        self.assertEqual(self.fence()['state'],'CLEAN')
        with pr._open_workflow(self.ref) as r:
            prior=self.fence(); result=r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q)
            self.assertTrue(result.ok and result.existing); self.assertEqual(result.value,first.value)
            self.assertEqual(self.fence(),prior)

    def test_nonapply_terminal_reopens(self):
        with pr._open_workflow(self.ref) as r:
            begin(r,WorkKind.Q,'CMD_BEGIN')
            failed=r.execute('begin','CMD_REJECT','NV01',DAY,WorkKind.Q)
            self.assertEqual(failed.state,DbState.NOT_APPLIED)
            self.assertEqual(self.fence()['last_terminal']['terminal'],'NOT_APPLIED')
            terminal=self.fence()['last_terminal']
        self.assertEqual(self.fence()['last_terminal'],terminal)
        with pr._open_workflow(self.ref) as r:
            self.assertTrue(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q).ok)

    def test_dirty_restart_no_sql_no_file_changes(self):
        with self.assertRaisesRegex(RuntimeError,'synthetic stop'):
            with pr._open_workflow(self.ref) as r:
                begin(r,WorkKind.Q,'CMD_BEGIN')
                raise RuntimeError('synthetic stop')
        self.assertEqual(self.fence()['state'],'DIRTY'); before=self.snapshot()
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(pr._load_open_config(self.raw)): pass
        self.assertEqual(self.snapshot(),before)

    def test_wrong_terminal_ref_does_not_open(self):
        with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        record=self.fence(); record['last_terminal']['terminal_reference']['action']='RESUME'
        self.path.write_bytes(pb._canonical(record,limit=pf._LIMIT)); before=self.snapshot()
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(self.snapshot(),before)

    def test_wrong_count_does_not_open(self):
        with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        record=self.fence(); record['last_terminal']['revision_or_count']+=1
        self.path.write_bytes(pb._canonical(record,limit=pf._LIMIT)); before=self.snapshot()
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(self.snapshot(),before)

    def test_clean_db_data_tamper_blocks(self):
        with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        with closing(sqlite3.connect(self.ref.path/pp._OPS)) as db:
            db.execute("UPDATE workflow_dispatches SET reserved_at='synthetic'" ); db.commit()
        before=self.snapshot()
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(self.snapshot(),before)

    def test_close_failure_before_publication_leaves_dirty(self):
        original=pf._publish
        def fail(path,record,*a,**kw):
            if path==self.path and record['reason']=='NORMAL_CLOSE':
                raise OSError('synthetic close failure')
            return original(path,record,*a,**kw)
        with patch.object(pf,'_publish',side_effect=fail),self.assertRaises(OSError):
            with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        self.assertEqual(self.fence()['state'],'DIRTY')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass

    def test_close_flush_failure_after_replace_attempts_hold(self):
        original=pb._fsync_dir; hits=[]
        def fail(path,identity):
            if path==self.ref.path and self.fence()['reason']=='NORMAL_CLOSE' and not hits:
                hits.append(True); raise OSError('synthetic close flush')
            return original(path,identity)
        with patch.object(pb,'_fsync_dir',side_effect=fail),self.assertRaises(OSError):
            with pr._open_workflow(self.ref) as r: begin(r,WorkKind.Q,'CMD_BEGIN')
        self.assertEqual(hits,[True]); self.assertEqual(self.fence()['state'],'HOLD')
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(self.ref): pass

    def test_child_crash_no_clean_or_reopen(self):
        script='''import os,sys
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin
with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())) as r:
    begin(r,WorkKind.Q,'CMD_CRASH')
    os._exit(23)
'''
        child=subprocess.run([sys.executable,'-c',script],input=self.raw,capture_output=True,timeout=45)
        self.assertEqual(child.returncode,23,child.stderr.decode())
        self.assertEqual(self.fence()['state'],'DIRTY'); before=self.snapshot()
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(pr._load_open_config(self.raw)): pass
        self.assertEqual(self.snapshot(),before)

    def test_preexisting_journal_rejected_without_sql(self):
        path=self.ref.path/(pp._OPS+'-journal'); path.write_bytes(b'synthetic'); path.chmod(0o600)
        before=self.snapshot()
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            with self.assertRaises(BoundaryError):
                with pr._open_workflow(self.ref): pass
        self.assertEqual(self.snapshot(),before)

    def test_artifact_writes_still_blocked_without_intent(self):
        from logistics_core.raw_store import ContentDisposition, ResponsePurpose
        from datetime import datetime,timezone
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_BEGIN'); before=self.snapshot()
            with self.assertRaises(BoundaryError):
                r._runtime.reserve_attempt(e,'REQ_A','TRY_A')
            self.assertEqual(self.snapshot(),before)
