"""Real same-pair MASTER/artifact validation within post-COMMIT SQL snapshots."""
import sqlite3
import time
import unittest
from contextlib import closing
from datetime import date
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_fence as lf
from logistics_core._ledger_cross_evidence import _cross_evidence
from logistics_core._ledger_outcome import _run_work_stage, _consume_reservation
from logistics_core._ledger_publication import _LiveFence
from logistics_core._ledger_mutation import _inventory
from logistics_core.database import _Sql
from logistics_core.identifiers import WorkKind
from test_data04_ledger_v2_outcome import _Capture
from test_data04_ledger_v2_format import VECTORS
import test_data04_ledger_v2_publication as fixture


class CrossEvidenceTests(unittest.TestCase):
    def setUp(self): fixture.LivePublicationTests.setUp(self)

    def run_case(self, *, apply=False, inject=None, ack_loss=False, bad_prior=False, busy=False):
        inv=pr._AttachedInventory(self.ref,'OPERATIONS')
        with pr._hold_inventory(inv):
            db=pp._database(inv,pp._OPS); deadline=time.monotonic()+59
            prior=pp._good(db._run(_inventory,read_only=True))
            evidence=pp._good(db._run(lambda s:_cross_evidence(inv,s,expected_artifact=lf._EMPTY_ARTIFACT,deadline=deadline),read_only=True))
            self.assertEqual(evidence.files,()); self.assertEqual(evidence.digest,lf._EMPTY_ARTIFACT)
            f=_LiveFence(inv,self.old,self.old_id)
            if apply:
                reserve=_run_work_stage(f,db,prior,stage='RESERVE',deadline=deadline,stamp=self.stamp,prior_artifacts=evidence)
                self.assertEqual(reserve.outcome,'RESERVE_OBSERVED',reserve)
                # Actual same-owner, same-fence one-use proof; no re-read/rebase.
                prior=_consume_reservation(f,db,reserve,deadline=deadline,prior_artifacts=evidence)
                a=VECTORS['begin']['plan']['args']; capture=_Capture.__new__(_Capture)
                transition=capture.begin(self.key,a['account'],date.fromisoformat(a['day']),WorkKind(a['kind']))
                stamp=next(r[3][10] for r in VECTORS['applied']['records'] if r[:2]==['ROW','operation_registry'])
                kwargs=dict(stage='APPLY',transition=transition,stamp=stamp)
            else: kwargs=dict(stage='RESERVE',stamp=self.stamp)
            if bad_prior:
                from dataclasses import replace
                evidence=replace(evidence,directories=())
            original=_Sql.execute; hits=[]
            def execute(sql,statement,*args,**kw):
                target=statement=='COMMIT' and not hits and f._context is not None and sql is f._context.witness._sql
                if target and busy:
                    hits.append(True)
                    with closing(sqlite3.connect(db.path.as_uri()+'?mode=ro',uri=True,isolation_level=None,timeout=0)) as reader:
                        reader.execute('BEGIN'); reader.execute('SELECT * FROM workflow_dispatches').fetchall()
                        return original(sql,statement,*args,**kw)
                result=original(sql,statement,*args,**({} if target and ack_loss else kw))
                if target:
                    hits.append(True)
                    if inject: inject(inv)
                    if ack_loss: raise sqlite3.OperationalError('synthetic commit ACK loss')
                return result
            with patch.object(_Sql,'execute',execute):
                result=_run_work_stage(f,db,prior,deadline=deadline,prior_artifacts=evidence,**kwargs)
            self.assertEqual(hits,[] if bad_prior else [True]); self.assertIsNotNone(f.record['pending_intent'])
            return result,f,db

    def test_reserve_actual_cross_snapshot(self):
        r,f,db=self.run_case(); self.assertEqual(r.outcome,'RESERVE_OBSERVED',r); self.assertFalse(f.failed)

    def test_apply_actual_cross_snapshot(self):
        r,f,db=self.run_case(apply=True); self.assertEqual(r.outcome,'APPLY_OBSERVED',r); self.assertFalse(f.failed)

    def test_apply_ack_loss_cross_snapshot(self):
        r,f,db=self.run_case(apply=True,ack_loss=True); self.assertEqual(r.outcome,'APPLY_OBSERVED',r)
        self.assertTrue(db.cleanup_blocked); self.assertIsNone(db._commit_ticket)

    def test_artifact_extra_file_after_commit(self):
        def inject(inv): (inv.path/pp._ARTIFACTS/pp._DATA/'unexpected').write_bytes(b'synthetic')
        r,f,db=self.run_case(apply=True,inject=inject); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertTrue(f.failed)
        self.assertTrue(r.write_result.ok); self.assertFalse(r.observation.ok)

    def test_master_fence_tamper_after_commit(self):
        def inject(inv):
            p=inv.path/pf._NAMES['MASTER']; value=pb._read_file(p); value['last_terminal']['content_sha256']='1'*64; p.write_bytes(pb._canonical(value))
        r,f,db=self.run_case(apply=True,inject=inject); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertTrue(f.failed)

    def test_master_schema_tamper_after_commit(self):
        def inject(inv):
            with closing(sqlite3.connect(inv.path/pp._MASTER)) as con,con: con.execute('CREATE TABLE synthetic_extra(a)')
        r,f,db=self.run_case(apply=True,inject=inject); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertTrue(f.failed)

    def test_wrong_prior_directory_evidence_rejected(self):
        r,f,db=self.run_case(bad_prior=True); self.assertEqual(r.outcome,'UNCONFIRMED'); self.assertTrue(f.failed)

    def test_cross_snapshot_is_original_observation(self):
        from logistics_core import _ledger_outcome as outcome
        observed=[]; cross=[]; original=outcome._observe_sql
        def sql_observation(sql,*a,**kw): observed.append(sql); return original(sql,*a,**kw)
        def cross_observation(inv,sql,**kw): cross.append(sql); return _cross_evidence(inv,sql,**kw)
        with patch.object(outcome,'_observe_sql',sql_observation),patch('logistics_core._ledger_cross_evidence._cross_evidence',cross_observation):
            r,f,db=self.run_case(apply=True)
        self.assertEqual(r.outcome,'APPLY_OBSERVED',r); self.assertEqual(len(observed),2)
        # Each observation has a cross check on the exact SQL handle, in
        # addition to the pre-stage cross checks on the separate write handles.
        self.assertEqual(len(cross),4)
        self.assertIs(observed[0],cross[1]); self.assertIs(observed[1],cross[3])

    def _reservation(self, inv, *, cross=True):
        db=pp._database(inv,pp._OPS); deadline=time.monotonic()+59
        prior=pp._good(db._run(_inventory,read_only=True))
        evidence=pp._good(db._run(lambda s:_cross_evidence(inv,s,expected_artifact=lf._EMPTY_ARTIFACT,deadline=deadline),read_only=True))
        f=_LiveFence(inv,self.old,self.old_id)
        r=_run_work_stage(f,db,prior,stage='RESERVE',deadline=deadline,stamp=self.stamp,
                          prior_artifacts=evidence if cross else None)
        self.assertEqual(r.outcome,'RESERVE_OBSERVED',r)
        return f,db,r,deadline,evidence

    def test_reservation_proof_single_use(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv)
            rows=_consume_reservation(f,db,r,deadline=d,prior_artifacts=e)
            self.assertEqual(rows['workflow_dispatches'][(self.key,)][4:],('RESERVED',None))
            with self.assertRaises(BoundaryError): _consume_reservation(f,db,r,deadline=d,prior_artifacts=e)
            self.assertTrue(f.failed)

    def test_local_only_reservation_cannot_advance(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv,cross=False)
            with self.assertRaises(BoundaryError): _consume_reservation(f,db,r,deadline=d,prior_artifacts=e)
            self.assertTrue(f.failed)

    def test_intervening_sql_invalidates_proof(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv)
            pp._good(db._run(_inventory,read_only=True))
            with self.assertRaises(BoundaryError): _consume_reservation(f,db,r,deadline=d,prior_artifacts=e)
            self.assertTrue(f.failed)

    def test_new_deadline_not_accepted(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv)
            with self.assertRaises(BoundaryError): _consume_reservation(f,db,r,deadline=d+1,prior_artifacts=e)
            self.assertTrue(f.failed)

    def test_artifact_change_between_stages_blocks_apply_before_write(self):
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv)
            prior=_consume_reservation(f,db,r,deadline=d,prior_artifacts=e)
            (inv.path/pp._ARTIFACTS/pp._DATA/'unexpected').write_bytes(b'synthetic')
            result=_run_work_stage(f,db,prior,stage='APPLY',deadline=d,stamp=self.stamp,transition=lambda sql: self.fail('must not execute transition'),prior_artifacts=e)
            self.assertEqual(result.outcome,'UNCONFIRMED'); self.assertTrue(f.failed)
            self.assertEqual(f.record['pending_intent']['stage'],'RESERVE')
            self.assertEqual(pp._good(db._run(_inventory,read_only=True)),prior)

    def test_busy_commit_rollback_with_cross_evidence(self):
        r,f,db=self.run_case(apply=True,busy=True)
        self.assertEqual(r.outcome,'ROLLBACK_OBSERVED',r)
        self.assertEqual(r.write_result.sqlite_code,sqlite3.SQLITE_BUSY)
        self.assertTrue(db.cleanup_blocked)

    def test_new_fence_cannot_rebase_reservation_for_cross_apply(self):
        from logistics_core._db_boundary import BoundaryError
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            f,db,r,d,e=self._reservation(inv)
            prior=pp._good(db._run(_inventory,read_only=True))
            inv._live_fence=None
            other=_LiveFence(inv,f.record,f.file_id)
            with self.assertRaises(BoundaryError):
                _run_work_stage(other,db,prior,stage='APPLY',deadline=d,stamp=self.stamp,
                                transition=lambda sql: self.fail('unexpected write'),prior_artifacts=e)
            self.assertTrue(other.failed)
