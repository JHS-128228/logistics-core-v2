"""Private managed V2 same-snapshot reads; no public OPEN or migration."""
import os
import sqlite3
import unittest
from contextlib import closing, contextmanager
from unittest.mock import patch

from logistics_core import _persistent_boundary as pb, _persistent_runtime as pr
from logistics_core import _ledger_replay as replay, order_workflow
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState, _Sql
from logistics_core.workflow_runtime import WorkflowRuntime
from logistics_core.order_resolution import PlanningLimits
import test_data04_ledger_v2_managed_work as fixture


class AuthorityReadTests(unittest.TestCase):
    setUp = fixture.ManagedWorkTests.setUp
    owner = fixture.ManagedWorkTests.owner
    begin = fixture.ManagedWorkTests.begin

    @contextmanager
    def runtime(self):
        with self.owner() as (o,s):
            # Attach only the existing private synthetic runtime; general OPEN
            # remains blocked. OrderConfig is not used for MASTER reads here.
            repo=pr._PersistentReadRepository(self.ref,_ledger_owner=o)
            s._order_config=order_workflow.OrderConfig(repo,repo._contract_id,PlanningLimits(**o.inv.descriptor['limits']))
            r=object.__new__(WorkflowRuntime)
            r._store=s; r._gate=s._gate; r._closed=r._cleaned=r._quarantine=False
            r._owner_pid=os.getpid()
            yield o,s,r

    def test_history_and_missing_and_duplicate_unchanged_fence(self):
        with self.runtime() as (o,s,r):
            applied=self.begin(s); self.assertTrue(applied.ok,applied)
            fence=pb._read_file(self.path); prior=o.rows
            actual=r.history(self.key)
            self.assertTrue(actual.ok,actual); self.assertTrue(actual.existing); self.assertTrue(actual.observation_only)
            self.assertEqual(actual.value,applied.value)
            self.assertEqual(s.history(self.key).value,applied.value)
            missing=r.history('CMD_MISSING')
            self.assertEqual(missing.state,DbState.UNKNOWN); self.assertEqual(missing.error,'COMMAND_EVIDENCE_NOT_FOUND')
            self.assertTrue(missing.observation_only); self.assertFalse(missing.existing)
            self.assertIsNone(missing.value); self.assertIs(o.rows,prior)
            self.assertEqual(pb._read_file(self.path),fence)
            self.assertTrue(self.begin(s).existing)
            self.assertTrue(self.begin(s,'CMD_SECOND',account='NV02').ok)

    def test_order_view_materialized_in_same_transaction(self):
        with self.runtime() as (o,s,r):
            self.assertTrue(self.begin(s).ok)
            handles=[]; original_replay=replay._full_replay; original_projection=order_workflow.projection
            def full(sql,*a,**kw):
                self.assertTrue(sql._conn.in_transaction); handles.append(sql)
                return original_replay(sql,*a,**kw)
            def view(sql,account,*,schema_version=4):
                self.assertTrue(sql._conn.in_transaction); self.assertIs(sql,handles[-1])
                self.assertEqual(schema_version,o.inv.binding.business_schema_version)
                return original_projection(sql,account,schema_version=schema_version)
            before=pb._read_file(self.path)
            with patch.object(replay,'_full_replay',full),patch.object(order_workflow,'projection',view):
                result=r.order_view('NV01')
            self.assertTrue(result.ok,result); self.assertEqual(result.value,{name:[] for name,_ in order_workflow.ORDER_TABLES})
            self.assertTrue(handles); self.assertTrue(all(h is handles[0] for h in handles)); self.assertEqual(pb._read_file(self.path),before)
            with self.assertRaises(ValueError): r.order_view('NV99')
            self.assertFalse(o.failed)

    def test_history_rejects_changed_physical_rows(self):
        with self.runtime() as (o,s,r):
            self.assertTrue(self.begin(s).ok)
            with closing(sqlite3.connect(s.path)) as con,con:
                con.execute("UPDATE workflow_dispatches SET reserved_at='tampered' WHERE command_key=?",(self.key,))
            with self.assertRaises(BoundaryError): r.history(self.key)
            self.assertTrue(o.failed); self.assertTrue(s.cleanup_blocked)
            with self.assertRaises(BoundaryError): r.order_view('NV01')

    def test_post_close_fence_mutation_blocks_return(self):
        with self.runtime() as (o,s,r):
            self.assertTrue(self.begin(s).ok)
            original=o.db._run
            def run(action,**kw):
                result=original(action,**kw)
                self.assertTrue(result.ok,result)
                self.path.write_bytes(b'{}')
                return result
            with patch.object(o.db,'_run',run):
                with self.assertRaises(BoundaryError): r.history(self.key)
            self.assertTrue(o.failed); self.assertEqual(self.path.read_bytes(),b'{}')

    def test_read_commit_ack_loss_does_not_return_or_promote(self):
        with self.runtime() as (o,s,r):
            self.assertTrue(self.begin(s).ok); before=pb._read_file(self.path); prior=o.rows
            original=_Sql.execute; hit=[]
            def execute(sql,stmt,*a,**kw):
                if stmt=='COMMIT' and sql._conn.execute('PRAGMA query_only').fetchone()==(1,) and not hit and sql._conn.execute("SELECT name FROM sqlite_master WHERE name='workflow_dispatches'").fetchone():
                    hit.append(True); original(sql,stmt,*a); raise sqlite3.OperationalError('synthetic read ACK loss')
                return original(sql,stmt,*a,**kw)
            with patch.object(_Sql,'execute',execute):
                with self.assertRaises(BoundaryError): r.history(self.key)
            self.assertEqual(hit,[True]); self.assertTrue(o.failed); self.assertIs(o.rows,prior)
            self.assertEqual(pb._read_file(self.path),before)

    def test_missing_owner_cannot_fall_back_to_v1(self):
        with self.runtime() as (o,s,r):
            del s._ledger_command_guard
            with patch.object(s._db,'_run',side_effect=AssertionError('unexpected SQL')):
                with self.assertRaises(BoundaryError): r.history(self.key)
                with self.assertRaises(BoundaryError): r.order_view('NV01')
                with self.assertRaises(BoundaryError): self.begin(s)

    def test_artifact_extra_blocks_view(self):
        with self.runtime() as (o,s,r):
            from logistics_core import _persistent_pair as pp
            (o.inv.path/pp._ARTIFACTS/pp._DATA/'extra').write_bytes(b'synthetic')
            with self.assertRaises(BoundaryError): r.order_view('NV01')
            self.assertTrue(o.failed)
