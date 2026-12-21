"""Private real SQLite stage/observation tests, no managed owner authority."""
from contextlib import closing
from datetime import date
import sqlite3
import time
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _ledger_v2 as fmt
from logistics_core._ledger_publication import _LiveFence
from logistics_core._ledger_outcome import _run_work_stage
from logistics_core._ledger_mutation import _inventory
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql, DbState
from logistics_core.workflow_store import WorkflowStore
from logistics_core.identifiers import WorkKind
from test_data04_ledger_v2_format import VECTORS
import test_data04_ledger_v2_publication as fixture


class _Capture(WorkflowStore):
    def _command(self,*args,**kwargs): return args[3]


class OutcomeTests(unittest.TestCase):
    def setUp(self): fixture.LivePublicationTests.setUp(self)

    def _run(self,*,apply=False,inject=None,expect_reserve='RESERVE_OBSERVED'):
        inv=pr._AttachedInventory(self.ref,'OPERATIONS')
        with pr._hold_inventory(inv):
            db=pp._database(inv,pp._OPS); prior=pp._good(db._run(_inventory,read_only=True))
            f=_LiveFence(inv,self.old,self.old_id); deadline=time.monotonic()+59
            if apply:
                reserve=_run_work_stage(f,db,prior,stage='RESERVE',deadline=deadline,stamp=self.stamp)
                self.assertEqual(reserve.outcome,'RESERVE_OBSERVED',reserve)
                # Fixture ONLY: test the next isolated stage without granting a
                # product reservation proof, owner advancement or authority.
                prior=pp._good(db._run(_inventory,read_only=True)); inv._live_fence=None
                f=_LiveFence(inv,f.record,f.file_id)
                a=VECTORS['begin']['plan']['args']; capture=_Capture.__new__(_Capture)
                transition=capture.begin(self.key,a['account'],date.fromisoformat(a['day']),WorkKind(a['kind']))
                stamp=next(r[3][10] for r in VECTORS['applied']['records'] if r[:2]==['ROW','operation_registry'])
                kwargs=dict(stage='APPLY',deadline=deadline,stamp=stamp,transition=transition)
            else:
                kwargs=dict(stage='RESERVE',deadline=deadline,stamp=self.stamp)
            original=_Sql.execute; hits=[]
            def execute(sql,statement,*args,**kw):
                if inject and statement=='COMMIT' and not hits and f._context is not None and sql is f._context.witness._sql:
                    hits.append(True); return inject(original,sql,statement,args,kw,db,f)
                return original(sql,statement,*args,**kw)
            with patch.object(_Sql,'execute',execute):
                result=_run_work_stage(f,db,prior,**kwargs)
            if inject: self.assertEqual(hits,[True])
            self.assertIsNotNone(f.record['pending_intent'])
            self.assertIsNotNone(f._context)
            self.assertFalse(f._context.active)
            if result.observation is not None:
                self.assertIs(db.last_result,result.observation)
            self.assertEqual(pb._read_file(self.path),f.record)
            return result,f,db

    def test_reserve_normal_observed(self):
        r,f,db=self._run(); self.assertEqual(r.outcome,'RESERVE_OBSERVED'); self.assertTrue(r.write_result.ok)
        self.assertTrue(r.observation.ok); self.assertFalse(f.failed); self.assertFalse(db.cleanup_blocked)

    def test_apply_normal_real_transition(self):
        r,f,db=self._run(apply=True); self.assertEqual(r.outcome,'APPLY_OBSERVED'); self.assertEqual(r.write_result.value,VECTORS['begin']['body'])
        self.assertTrue(r.observation.ok); self.assertEqual(f.record['pending_intent']['stage'],'APPLY')

    @staticmethod
    def _ack_loss(original,sql,statement,args,kw,db,f):
        original(sql,statement,*args) # commit succeeds, original confirmation callback not delivered
        raise sqlite3.OperationalError('synthetic COMMIT ACK loss')

    def test_reserve_ack_loss_no_observation(self):
        r,f,db=self._run(inject=self._ack_loss); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertIsNone(r.observation)
        self.assertIs(r.write_result.state,DbState.UNKNOWN); self.assertTrue(db.cleanup_blocked); self.assertTrue(f.failed)

    def test_apply_ack_loss_single_use_observation_no_accept(self):
        r,f,db=self._run(apply=True,inject=self._ack_loss); self.assertEqual(r.outcome,'APPLY_OBSERVED')
        self.assertIs(r.write_result.state,DbState.UNKNOWN); self.assertTrue(r.observation.ok)
        self.assertIsNone(db._commit_ticket); self.assertTrue(db.cleanup_blocked)
        self.assertEqual(f.record['pending_intent']['stage'],'APPLY')

    def test_real_busy_commit_positive_rollback(self):
        def busy(original,sql,statement,args,kw,db,f):
            reader=sqlite3.connect(db.path.as_uri()+'?mode=ro',uri=True,isolation_level=None,timeout=0)
            try:
                reader.execute('BEGIN'); reader.execute('SELECT * FROM workflow_dispatches').fetchall()
                return original(sql,statement,*args,**kw)
            finally: reader.close()
        r,f,db=self._run(apply=True,inject=busy); self.assertEqual(r.outcome,'ROLLBACK_OBSERVED',r)
        self.assertEqual(r.write_result.sqlite_code,sqlite3.SQLITE_BUSY); self.assertIs(r.write_result.state,DbState.UNKNOWN)
        self.assertTrue(r.observation.ok); self.assertTrue(db.cleanup_blocked); self.assertIsNone(db._commit_ticket)
        self.assertIsNotNone(f.record['pending_intent']['reserve_expected']); self.assertIsNotNone(f.record['pending_intent']['apply_expected'])

    def test_after_commit_actual_tamper_blocks(self):
        def changed(original,sql,statement,args,kw,db,f):
            result=original(sql,statement,*args,**kw)
            with closing(sqlite3.connect(db.path)) as con, con:
                con.execute("INSERT INTO seller_accounts VALUES('NV02')")
            return result
        r,f,db=self._run(apply=True,inject=changed); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertTrue(r.write_result.ok)
        self.assertFalse(r.observation.ok); self.assertTrue(f.failed)

    def test_confirmed_commit_error_not_treated_as_ack_loss(self):
        def after_confirm(original,sql,statement,args,kw,db,f):
            original(sql,statement,*args,**kw); raise OSError('synthetic post confirmation error')
        r,f,db=self._run(apply=True,inject=after_confirm); self.assertEqual(r.outcome,'UNCONFIRMED')
        self.assertIs(r.write_result.state,DbState.APPLIED); self.assertIsNone(r.observation); self.assertTrue(f.failed)

    def test_ticket_consumed_on_observation_mismatch(self):
        def changed(original,sql,statement,args,kw,db,f):
            original(sql,statement,*args)
            with closing(sqlite3.connect(db.path)) as con, con:
                con.execute("INSERT INTO seller_accounts VALUES('NV02')")
            raise OSError('synthetic ACK loss with tamper')
        r,f,db=self._run(apply=True,inject=changed); self.assertEqual(r.outcome,'UNCONFIRMED')
        self.assertFalse(r.observation.ok); self.assertTrue(db.cleanup_blocked); self.assertIsNone(db._commit_ticket); self.assertTrue(f.failed)

    def test_no_second_stage_or_ticket_acceptance_from_local_proof(self):
        r,f,db=self._run(apply=True,inject=self._ack_loss)
        self.assertEqual(r.outcome,'APPLY_OBSERVED')
        self.assertTrue(db.cleanup_blocked)
        self.assertIsNone(db._commit_ticket)
        self.assertIsNotNone(f._context)
        with self.assertRaises(BoundaryError):
            _run_work_stage(f,db,{},stage='APPLY',deadline=time.monotonic()+1,stamp=self.stamp,transition=lambda s:None)

    def test_no_authority_after_failed_precommit_publication(self):
        # Original fixture uses real role lock and actual reserve SQL.
        inv=pr._AttachedInventory(self.ref,'OPERATIONS')
        with pr._hold_inventory(inv):
            db=pp._database(inv,pp._OPS); prior=pp._good(db._run(_inventory,read_only=True))
            f=_LiveFence(inv,self.old,self.old_id)
            with patch('logistics_core._persistent_fence._publish',side_effect=BoundaryError('SYNTHETIC_PUBLICATION_FAIL')):
                r=_run_work_stage(f,db,prior,stage='RESERVE',deadline=time.monotonic()+59,stamp=self.stamp)
            self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertIsNone(r.observation); self.assertTrue(f.failed)
            self.assertEqual(pp._good(db._run(_inventory,read_only=True)),prior)
            self.assertEqual(pb._read_file(self.path),self.old)
