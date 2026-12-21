"""AQ-F01/F03: real synthetic owner, native contention and terminal rejection."""
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import unittest
from contextlib import contextmanager, ExitStack
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_managed as lm
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core.database import DbState, _Sql
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import MockBox
from logistics_core.product_master import ManagementEdit
import test_data04_persistent_runtime as fixture
from test_data04_persistent_runtime import begin, query, good, DAY
from test_order_resolution import obs


@contextmanager
def native_lock(path):
    child = subprocess.Popen([sys.executable, '-c',
        'import fcntl,os,sys; fd=os.open(sys.argv[1],os.O_RDWR); '
        'fcntl.flock(fd,fcntl.LOCK_EX); print("HELD",flush=True); sys.stdin.read()',
        str(path)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        if child.stdout.readline().strip() != 'HELD':
            raise AssertionError('native lock not acquired')
        yield
    finally:
        child.stdin.close()
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill(); child.wait()
        child.stdout.close()


@unittest.skipUnless(sys.platform == 'linux', 'native Linux contention fixture')
class AdequacyTests(unittest.TestCase):
    def setUp(self):
        self.ref = pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
        self.master_lock=self.ref.path/pp._MASTER_LOCK
        self.fence_path=self.ref.path/pf._NAMES['OPERATIONS']

    args=fixture.PersistentRuntimeTests.args
    seed=fixture.PersistentRuntimeTests.seed

    def snapshot(self):
        return {str(p.relative_to(self.ref.path)):
                (hashlib.sha256(p.read_bytes()).hexdigest(), pb._check(p,False,private=False))
                for p in self.ref.path.rglob('*') if p.is_file()}

    def assert_available(self,r):
        self.assertFalse(r._guard.failed)
        self.assertFalse(r._guard.fence.failed)
        self.assertFalse(r._guard.store.cleanup_blocked)
        self.assertFalse(r._guard.store._gate._blocked)
        self.assertIsNone(r._guard.fence.record['pending_intent'])

    def assert_busy_command(self,r,key,account):
        with self.assertRaises(AccountBusy):
            r.execute('begin',key,account,DAY,WorkKind.Q)
        self.assert_available(r)

    def test_master_busy_read_and_preintent_command_then_resume(self):
        with pr._open_workflow(self.ref) as r:
            before=self.snapshot()
            with native_lock(self.master_lock):
                with self.assertRaises(AccountBusy): r.order_view('NV01')
                self.assert_available(r)
                self.assert_busy_command(r,'CMD_WAIT','NV01')
                self.assertEqual(self.snapshot(),before)
            good(r.order_view('NV01')); good(r.order_view('NV02'))
            applied=good(r.execute('begin','CMD_WAIT','NV01',DAY,WorkKind.Q))
            good(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q))
            # A busy preflight must not claim NOT_APPLIED for a key which
            # might have been applied before this invocation.
            before=self.snapshot()
            with native_lock(self.master_lock):
                self.assert_busy_command(r,'CMD_WAIT','NV01')
                self.assertEqual(self.snapshot(),before)
            duplicate=r.execute('begin','CMD_WAIT','NV01',DAY,WorkKind.Q)
            self.assertTrue(duplicate.existing)
            self.assertEqual(good(duplicate),applied)
            self.assertEqual(self.snapshot(),before)
        self.assertEqual(pb._read_file(self.fence_path)['state'],'CLEAN')
        with pr._open_workflow(self.ref) as r:
            self.assertTrue(r.history('CMD_WAIT').ok)

    def test_account_busy_other_account_and_same_key_after_release(self):
        with pr._open_workflow(self.ref) as r:
            before=self.snapshot()
            with native_lock(self.ref.path/pp._account_name('NV01')):
                with self.assertRaises(AccountBusy): r.order_view('NV01')
                self.assert_busy_command(r,'CMD_WAIT','NV01')
                self.assertEqual(self.snapshot(),before)
                good(r.order_view('NV02'))
                good(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q))
            good(r.execute('begin','CMD_WAIT','NV01',DAY,WorkKind.Q))
        with pr._open_workflow(self.ref) as r:
            self.assertTrue(r.history('CMD_OTHER').ok)
            self.assertTrue(r.history('CMD_WAIT').ok)

    def test_busy_with_rollback_failure_still_holds(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                original=_Sql.execute
                def execute(sql,stmt,*a,**kw):
                    if stmt=='ROLLBACK': raise sqlite3.OperationalError('synthetic rollback failure')
                    return original(sql,stmt,*a,**kw)
                with native_lock(self.master_lock),patch.object(_Sql,'execute',execute):
                    with self.assertRaises(BoundaryError): r.order_view('NV01')
                self.assertTrue(r._guard.failed)
                self.assertTrue(r._guard.db.last_result.rollback_error)
                with self.assertRaises(BoundaryError): r.order_view('NV02')

    def test_error_text_is_not_typed_busy(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                with patch.object(lm,'_cross_evidence',side_effect=BoundaryError('ACCOUNT_BUSY')):
                    with self.assertRaises(BoundaryError): r.order_view('NV01')
                self.assertTrue(r._guard.failed)
                with self.assertRaises(BoundaryError): r.order_view('NV02')

    def test_busy_does_not_hide_fence_replacement(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                with native_lock(self.master_lock):
                    replacement=self.fence_path.with_suffix('.replace')
                    shutil.copyfile(self.fence_path,replacement); replacement.chmod(0o600)
                    os.replace(replacement,self.fence_path)
                    with self.assertRaises(BoundaryError): r.order_view('NV01')
                with self.assertRaises(BoundaryError): r.order_view('NV02')

    def test_contention_after_intent_is_not_preintent_retry(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r, ExitStack() as locks:
                publish=r._guard._publish
                def after_publish(new,deadline):
                    publish(new,deadline)
                    if new['pending_intent'] is not None:
                        locks.enter_context(native_lock(self.master_lock))
                with patch.object(r._guard,'_publish',after_publish):
                    with self.assertRaises(BoundaryError):
                        r.execute('begin','CMD_PENDING','NV01',DAY,WorkKind.Q)
                self.assertTrue(r._guard.failed)
                self.assertEqual(r._guard.fence.record['pending_intent']['stage'],'INTENT')
            # Existing D2 DIRTY recovery prohibition remains in force.
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass

    def frozen(self,r):
        _,e=begin(r,WorkKind.Q,'CMD_Q'); query(r,e,'CMD_QUERY',(obs('A'),),0)
        q=e; t=good(r.order_view('NV01'))['shipments'][0][1]
        started=good(r.execute('start_close','CMD_P','NV01',DAY,WorkKind.P,(t,),q,'EVIDENCE_FREEZE'))
        w=started['work']; e=started['after']['attempts'][-1][0]
        boxes=tuple(MockBox('NV01',w,1,t,i,f'{100+i:010d}') for i in range(1,4))
        return e,boxes,good(r.order_view('NV01'))

    def finish_cycle(self,r,e,boxes,old):
        q=old['order_coverage'][-1][1]; t=old['shipments'][0][1]
        return r.execute('finish_close_cycle','CMD_CLOSE',e,'EVIDENCE_MOCK',mock_boxes=boxes,
                         resolutions={t:{'disposition':'MOCK_COMPLETED','occurrence':list(obs('A').occurrence)}},coverage_execution=q)

    def rejection(self,related):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            e,boxes,old=self.frozen(r)
            if related:
                v=good(self.master.read_management((('physical_items',(1,)),)))
                good(self.master.execute('edit',origin=v.origin,edits=(ManagementEdit('physical_items',(1,),v.rows[0].row_version,(('manufacturer_box_qty',2),)),),**self.args()))
            else:
                good(self.master.execute('register_item',item_name='OTHER SYN',base_unit='팩',manufacturer_box_qty=3,**self.args()))
            result=self.finish_cycle(r,e,boxes,old)
            self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed,result)
            self.assertEqual(result.error,'ORDER_FROZEN_MASTER_CHANGED')
            self.assert_available(r)
            new=good(r.order_view('NV01'))
            self.assertEqual(new,old)
            self.assertEqual(new['mock_box_tracking'],[])
            terminal=pb._read_file(self.fence_path)['last_terminal']
            self.assertEqual(terminal['terminal'],'NOT_APPLIED')
            self.assertEqual(terminal['terminal_reference']['key'],'CMD_CLOSE')
            before=self.snapshot()
            dup=self.finish_cycle(r,e,boxes,old)
            self.assertEqual(dup.error,'DISPATCH_NOT_APPLIED_TERMINAL')
            self.assertEqual(self.snapshot(),before)
            self.assertEqual(self.finish_cycle(r,e,boxes[:2],old).error,'WORKFLOW_COMMAND_CONFLICT')
            self.assertEqual(self.snapshot(),before)
            good(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),old)
            self.assertTrue(r.history('CMD_OTHER').ok)

    def test_related_master_change_is_confirmed_rejection(self):
        self.rejection(True)

    def unrelated_close(self, edit_existing=False):
        self.seed()
        if edit_existing:
            other=good(self.master.execute('register_item',item_name='OTHER SYN',base_unit='팩',manufacturer_box_qty=3,**self.args())).entity_id
        with pr._open_workflow(self.ref) as r:
            e,boxes,old=self.frozen(r)
            if edit_existing:
                v=good(self.master.read_management((('physical_items',(other,)),)))
                good(self.master.execute('edit',origin=v.origin,edits=(ManagementEdit('physical_items',(other,),v.rows[0].row_version,(('manufacturer_box_qty',5),)),),**self.args()))
            else:
                good(self.master.execute('register_item',item_name='OTHER SYN',base_unit='팩',manufacturer_box_qty=3,**self.args()))
            result=self.finish_cycle(r,e,boxes,old)
            applied=good(result)
            new=good(r.order_view('NV01'))
            self.assert_available(r)
            self.assertEqual(new['shipments'][0][3],'MOCK_COMPLETED')
            self.assertEqual(new['shipments'][0][5],old['shipments'][0][5])
            self.assertEqual(new['shipment_items'],old['shipment_items'])
            self.assertEqual(len(new['mock_box_tracking']),3)
            self.assertEqual({b[5] for b in new['mock_box_tracking']},{b.tracking_number for b in boxes})
            before=self.snapshot()
            dup=self.finish_cycle(r,e,boxes,old)
            self.assertTrue(dup.existing)
            self.assertEqual(good(dup),applied)
            self.assertEqual(self.snapshot(),before)
            good(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),new)
            self.assertEqual(good(r.history('CMD_CLOSE')),applied)

    def test_unrelated_master_registration_allows_close(self):
        self.unrelated_close()

    def test_unrelated_master_edit_allows_close(self):
        self.unrelated_close(edit_existing=True)

    def test_related_freight_rule_change_blocks_only_affected_close(self):
        self.seed()
        good(self.master.execute('register_freight_rule',contract_id=1,item_id=1,pack_qty=4,calculation_mode='MANUAL',manual_band_code='C',**self.args()))
        with pr._open_workflow(self.ref) as r:
            e,boxes,old=self.frozen(r)
            v=good(self.master.read_management((('freight_rules',(1,1,4)),)))
            good(self.master.execute('edit',origin=v.origin,edits=(ManagementEdit('freight_rules',(1,1,4),v.rows[0].row_version,(('manual_band_code','S'),)),),**self.args()))
            result=self.finish_cycle(r,e,boxes,old)
            self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed)
            self.assertEqual(result.error,'ORDER_FROZEN_MASTER_CHANGED')
            self.assert_available(r)
            self.assertEqual(good(r.order_view('NV01')),old)
            good(r.execute('begin','CMD_OTHER','NV02',DAY,WorkKind.Q))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.order_view('NV01')),old)
            self.assertTrue(r.history('CMD_OTHER').ok)
