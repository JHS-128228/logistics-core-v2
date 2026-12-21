"""Actual isolated profile2 workflows; monotonic clock jumps are fault injection."""
from datetime import date
from unittest.mock import patch
import shutil
import time
import unittest
from logistics_core import _persistent_runtime as pr, _ledger_fence as lf
from logistics_core import _ledger_managed as managed
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from logistics_core import _persistent_boundary as pb

class InvocationTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(None,None,None),input_limit_version=2)
        self.addCleanup(shutil.rmtree,self.ref.path)

    def begin(self,r,key='CMD_NEW'):
        return r.execute('begin',key,'NV01',date(2026,12,8),WorkKind.Q)

    def test_clock_jump_after_actual_apply_commit(self):
        clock=time.monotonic; offset=[0]; hits=[]
        with pr._open_workflow(self.ref) as r:
            owner=r._guard; original=_Sql.execute
            def execute(sql,stmt,*args,**kwargs):
                result=original(sql,stmt,*args,**kwargs)
                c=owner.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and owner.fence.record['pending_intent']['stage']=='APPLY':
                    hits.append(True); offset[0]+=120
                return result
            with patch.object(time,'monotonic',side_effect=lambda:clock()+offset[0]),patch.object(_Sql,'execute',execute):
                outcome=self.begin(r)
                self.assertTrue(outcome.ok)
                self.assertTrue(r.history('CMD_NEW').ok)
            self.assertEqual(hits,[True]); self.assertFalse(owner.failed)
        with pr._open_workflow(self.ref) as r:
            self.assertTrue(r.history('CMD_NEW').ok)

    def test_candidate_memory_failure_no_effect_and_retry(self):
        with pr._open_workflow(self.ref) as r:
            owner=r._guard; before=pb._read_file(owner.fence.path); fid=owner.fence.file_id
            with patch.object(lf,'_candidate_intent',side_effect=MemoryError):
                with self.assertRaisesRegex(BoundaryError,'PERSISTENT_COMMAND_RESOURCE_UNAVAILABLE'):
                    self.begin(r)
            self.assertEqual(pb._read_file(owner.fence.path),before)
            self.assertEqual(owner.fence.file_id,fid)
            self.assertFalse(owner.failed); self.assertFalse(owner.store.cleanup_blocked)
            self.assertEqual(owner.rows['workflow_dispatches'],{})
            self.assertTrue(self.begin(r).ok)

    def test_read_scope_revoked_foreign_thread_and_no_publication(self):
        import threading
        from logistics_core._ledger_publication import _call_valid
        from logistics_core._ledger_terminal import _ClosedPublication
        from logistics_core.account_gate import AccountBusy
        with pr._open_workflow(self.ref) as r:
            f=r._guard.fence
            before=pb._read_file(f.path); other=[]
            with f.invocation('READ',key='CMD_NEW') as call:
                self.assertTrue(_call_valid(f,call)); self.assertFalse(_call_valid(f,time.monotonic()+59))
                t=threading.Thread(target=lambda:other.append(_call_valid(f,call))); t.start(); t.join()
                self.assertEqual(other,[False])
                with self.assertRaises(AccountBusy):
                    with f.invocation('READ'): self.fail('reentrant')
                with self.assertRaises(BoundaryError):
                    _ClosedPublication(f,lf._candidate_close(f.record,f.binding),call)
            self.assertFalse(_call_valid(f,call))
            with f.invocation('READ',key='CMD_NEW') as new:
                self.assertIsNot(call,new); self.assertFalse(_call_valid(f,call)); self.assertTrue(_call_valid(f,new))
            self.assertEqual(pb._read_file(f.path),before)
            self.assertTrue(self.begin(r).ok)

    def test_open_read_close_clock_jump(self):
        from logistics_core import _ledger_replay as replay
        clock=time.monotonic; offset=[0]; original=replay._full_replay
        def full(*args,**kwargs):
            value=original(*args,**kwargs); offset[0]+=121; return value
        with patch.object(time,'monotonic',side_effect=lambda:clock()+offset[0]),patch.object(replay,'_full_replay',full):
            with pr._open_workflow(self.ref) as r:
                self.assertTrue(self.begin(r).ok)
                self.assertTrue(r.history('CMD_NEW').ok)
                self.assertTrue(r.order_view('NV01').ok)
            with pr._open_workflow(self.ref) as r:
                self.assertTrue(r.history('CMD_NEW').ok)
        self.assertGreaterEqual(offset[0],121*5)

    def test_existing_receipt_does_not_enter_candidate(self):
        with pr._open_workflow(self.ref) as r:
            result=self.begin(r); self.assertTrue(result.ok)
            with patch.object(lf,'_candidate_intent',side_effect=MemoryError) as candidate:
                duplicate=self.begin(r)
            candidate.assert_not_called()
            self.assertTrue(duplicate.ok); self.assertTrue(duplicate.existing)
            self.assertEqual(duplicate.value,result.value)

    def test_resource_failure_reobservation_failure_blocks(self):
        from logistics_core import _ledger_managed as m
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                o=r._guard; original=o._inspect; hits=[]
                def inspect(*args,**kwargs):
                    hits.append(True)
                    if len(hits)==2: raise MemoryError('synthetic re-observation failure')
                    return original(*args,**kwargs)
                with patch.object(o,'_inspect',inspect),patch.object(lf,'_candidate_intent',side_effect=MemoryError):
                    with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
                        self.begin(r)
                self.assertEqual(len(hits),2); self.assertTrue(o.failed)
                self.assertTrue(o.store.cleanup_blocked)
                self.assertEqual(o.rows['workflow_dispatches'],{})
                with self.assertRaises(BoundaryError): self.begin(r)
                raise BoundaryError('synthetic held test exits without close')

    def test_artifact_commit_clock_jump(self):
        from datetime import datetime,timezone
        from logistics_core.raw_store import ContentDisposition,ResponsePurpose
        from test_data04_persistent_runtime import begin
        clock=time.monotonic; offset=[0]; hits=[]
        with pr._open_workflow(self.ref) as r:
            _,execution=begin(r,WorkKind.Q,'CMD_ART')
            owner=r._guard; original=_Sql.execute
            def execute(sql,stmt,*args,**kwargs):
                result=original(sql,stmt,*args,**kwargs); c=owner.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and owner.fence.record['pending_intent']['stage']=='RAW_STORED':
                    hits.append(True); offset[0]+=121
                return result
            with patch.object(time,'monotonic',side_effect=lambda:clock()+offset[0]),patch.object(_Sql,'execute',execute):
                r.record_synthetic_response(execution,'REQ_TEST','TRY_ONE',datetime(2026,12,8,tzinfo=timezone.utc),b'{"synthetic":true}',ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            self.assertEqual(hits,[True]); self.assertFalse(owner.failed)
            self.assertIsNone(owner.fence._invocation)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(len(r._guard.rows['request_attempts']),1)

    def test_stale_work_invocation_cannot_consume_new_reservation(self):
        original=managed._consume_reservation; calls=[]
        with self.assertRaisesRegex(BoundaryError,'synthetic held test'):
            with pr._open_workflow(self.ref) as r:
                owner=r._guard
                def consume(fence,db,outcome,*,deadline,prior_artifacts):
                    calls.append(deadline)
                    return original(fence,db,outcome,deadline=calls[0],prior_artifacts=prior_artifacts)
                with patch.object(managed,'_consume_reservation',consume):
                    self.assertTrue(self.begin(r).ok)
                    with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
                        self.begin(r,'CMD_SECOND')
                self.assertEqual(len(calls),2); self.assertIsNot(calls[0],calls[1])
                self.assertTrue(owner.failed)
                record=pb._read_file(owner.fence.path)
                self.assertEqual(record['pending_intent']['stage'],'RESERVE')
                self.assertEqual(record['pending_intent']['key'],'CMD_SECOND')
                self.assertEqual(len(owner.rows['operation_registry']),1)
                raise BoundaryError('synthetic held test')
