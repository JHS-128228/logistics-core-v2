"""V2 read-only diagnostics on actual synthetic pairs; no recovered authority."""
import hashlib
import multiprocessing as mp
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_diagnosis as d, _persistent_runtime as pr
from logistics_core import _persistent_pair as pp, _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError, _identity
from logistics_core.database import DisposableDatabase
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from logistics_core._ledger_terminal import _ClosedPublication
from logistics_core.raw_store import ContentDisposition,ResponsePurpose
from logistics_core.event_log import Stage,Outcome
from test_data04_persistent_runtime import begin,DAY,child as legacy_child
from test_data04_persistent_diagnosis import before_master_commit
from test_data04_ledger_v2_artifact_prefile import WHEN,BODY


def pending_child(config,pipe,action):
    ref=pr._load_open_config(config)
    if action in ('crash_master','journal','hold'):
        return legacy_child(ref,pipe,action)
    if action=='before_master_commit':
        return before_master_commit(ref,pipe)
    original=_ClosedPublication.publish
    def stop(pub):
        old=pub.old['pending_intent']
        target={'apply':'APPLY','raw':'RAW_STORED','log':'LOG_STORED','nonapply':'NONAPPLY','apply_nonempty':'APPLY'}.get(action)
        if (target is not None and old is not None and old['stage']==target and pub.new['reason']=='COMMAND_TERMINAL'
                and (action!='log' or old['key'].endswith(':EVT_NEXT'))
                and (action!='apply_nonempty' or old['key']=='CMD_PAUSE')):
            pipe.send(target); pipe.recv()
        result=original(pub)
        if action=='intent' and pub.new['pending_intent'] is not None and pub.new['pending_intent']['stage']=='INTENT':
            pipe.send('INTENT'); pipe.recv()
        return result
    with patch.object(_ClosedPublication,'publish',stop):
        with pr._open_workflow(ref) as r:
            if action=='nonapply':
                begin(r,WorkKind.Q,'CMD_SETUP')
                r.execute('begin','CMD_REJECT','NV01',DAY,WorkKind.Q)
            elif action in ('apply','intent'):begin(r,WorkKind.Q,'CMD_BEGIN')
            else:
                _,e=begin(r,WorkKind.Q,'CMD_BEGIN')
                r.record_synthetic_response(e,'REQ_TEST','TRY_ONE',WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
                r.record_synthetic_log(e,'EVT_TEST','execution',Stage.QUERY,Outcome.SUCCEEDED,count=1)
                if action=='log':r.record_synthetic_log(e,'EVT_NEXT','execution',Stage.QUERY,Outcome.SUCCEEDED,count=2)
                if action=='apply_nonempty':r.execute('pause','CMD_PAUSE',e,'EVIDENCE_TEST',failed=True)
    pipe.send('UNEXPECTED_RETURN')


@unittest.skipUnless(sys.platform=='linux','Linux synthetic V2 candidate')
class LedgerDiagnosisTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.config=pr._open_config(self.ref)
        self.ops=self.ref.path/pf._NAMES['OPERATIONS']
    def kill(self,action,expected):
        ctx=mp.get_context('spawn'); a,b=ctx.Pipe()
        p=ctx.Process(target=pending_child,args=(self.config,b,action));p.start();b.close()
        try:
            self.assertTrue(a.poll(90),action); self.assertEqual(a.recv(),expected)
        finally:
            if p.is_alive(): p.kill()
            p.join(10);a.close()
        self.assertFalse(p.is_alive())
    def hashes(self):
        return {str(p.relative_to(self.ref.path)):(_identity(p.lstat()),hashlib.sha256(p.read_bytes()).hexdigest()) for p in self.ref.path.rglob('*') if p.is_file()}
    def observe(self,role='OPERATIONS'):
        before=self.hashes(); result=d._diagnose_pending(pr._load_open_config(self.config),role)
        self.assertFalse(result.authority);self.assertEqual(self.hashes(),before)
        return result
    def blocked(self):
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): self.fail('opened dirty pair')
    def test_clean_barrier_and_invalid_metadata_both_roles(self):
        for role,name in (('OPERATIONS',pp._OPS_LOCK),('MASTER',pp._MASTER_LOCK)):
            self.assertEqual(self.observe(role).outcome,'NO_PENDING_METADATA')
            for value,label in ((b'\x01','ACTIVE_OR_UNCONFIRMED'),(b'\x02','INVALID'),(b'\x00\x00','INVALID'),(b'','INVALID')):
                (self.ref.path/name).write_bytes(value)
                with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
                    result=self.observe(role)
                self.assertEqual((result.state,result.outcome,result.barrier),('CLEAN','UNKNOWN',label))
            (self.ref.path/name).write_bytes(b'\x00')
    def test_apply_history_after_actual_process_death(self):
        self.kill('apply','APPLY');result=self.observe()
        self.assertEqual((result.key,result.outcome,result.barrier),('CMD_BEGIN','APPLIED_HISTORY','ACTIVE_OR_UNCONFIRMED'))
        self.assertEqual(result.evidence['operation_id'],pb._read_file(self.ops)['pending_intent']['expected']['terminal_reference']['operation_id'])
        self.assertTrue(result.evidence['after']['attempts']); self.blocked()
        # E remains prospective: an altered commitment cannot be accepted.
        record=pb._read_file(self.ops); p=record['pending_intent']
        p['expected']['content_sha256']='f'*64;p['apply_expected']['content_sha256']='f'*64
        self.ops.write_bytes(pb._canonical(record,limit=pf._LIMIT))
        self.assertEqual(self.observe().outcome,'UNKNOWN')
    def test_raw_stored_history_and_tamper(self):
        self.kill('raw','RAW_STORED');result=self.observe()
        self.assertEqual(result.outcome,'APPLIED_HISTORY');self.assertEqual(result.evidence['sha256'],hashlib.sha256(BODY).hexdigest());self.blocked()
        path=self.ref.path/pp._ARTIFACTS/result.evidence['ref'];path.write_bytes(b'changed')
        before=self.hashes()
        with self.assertRaises(BoundaryError):d._diagnose_pending(self.ref,'OPERATIONS')
        self.assertEqual(before,self.hashes())
    def test_log_stored_history_with_existing_raw(self):
        self.kill('log','LOG_STORED');result=self.observe()
        self.assertEqual(result.outcome,'APPLIED_HISTORY');self.assertEqual(result.evidence['event_seq'],2)
        path=self.ref.path/pp._ARTIFACTS/result.evidence['ref']
        self.assertEqual(result.evidence['line_sha256'],hashlib.sha256(path.read_bytes().splitlines(keepends=True)[-1]).hexdigest());self.blocked()
    def test_apply_history_with_nonempty_raw_and_log(self):
        self.kill('apply_nonempty','APPLY');result=self.observe()
        self.assertEqual((result.key,result.outcome),('CMD_PAUSE','APPLIED_HISTORY'));self.blocked()
        (self.ref.path/pp._MASTER_LOCK).write_bytes(b'\x01')
        before=self.hashes()
        with self.assertRaises(BoundaryError):d._diagnose_pending(self.ref,'OPERATIONS')
        self.assertEqual(before,self.hashes())
    def test_intent_never_infers_absence(self):
        self.kill('intent','INTENT')
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):self.assertEqual(self.observe().outcome,'UNKNOWN')
        self.blocked()
    def test_nonapply_persisted_stage_is_not_ack(self):
        self.kill('nonapply','NONAPPLY')
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):self.assertEqual(self.observe().outcome,'UNKNOWN')
        self.blocked()
    def test_master_history_and_marker(self):
        self.kill('crash_master',('COMMITTED',True));result=self.observe('MASTER')
        self.assertEqual((result.outcome,result.barrier),('APPLIED_HISTORY','ACTIVE_OR_UNCONFIRMED'))
        self.assertEqual(result.evidence['outcome'],'CHANGED')
        with self.assertRaises(BoundaryError):pr._PersistentMasterManager(self.ref).read_management((('physical_items',(1,)),))
    def test_master_missing_receipt(self):
        self.kill('before_master_commit','PENDING');self.assertEqual(self.observe('MASTER').outcome,'UNKNOWN')
    def test_real_journal_no_sql_open(self):
        self.kill('journal','JOURNAL');before=self.hashes()
        with patch('logistics_core.database._connect') as connect:
            with self.assertRaisesRegex(BoundaryError,'RECOVERY_REQUIRED'):d._diagnose_pending(self.ref,'OPERATIONS')
            connect.assert_not_called()
        self.assertEqual(before,self.hashes())
    def test_clean_terminal_anchor_tamper(self):
        with pr._open_workflow(self.ref) as r:begin(r,WorkKind.Q,'CMD_BEGIN')
        self.assertEqual(self.observe().outcome,'NO_PENDING_METADATA')
        record=pb._read_file(self.ops);record['last_terminal']['terminal_reference']['key']='CMD_OTHER'
        self.ops.write_bytes(pb._canonical(record,limit=pf._LIMIT));before=self.hashes()
        with self.assertRaises(BoundaryError):d._diagnose_pending(self.ref,'OPERATIONS')
        self.assertEqual(before,self.hashes())
