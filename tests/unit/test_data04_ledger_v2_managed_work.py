"""Actual _ManagedStore command entry on a fresh private synthetic V2 pair."""
import os
import sqlite3
import unittest
from contextlib import contextmanager, closing
from datetime import date
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_fence as lf
from logistics_core._ledger_managed import _LedgerWorkOwner
from logistics_core._ledger_mutation import _inventory
from logistics_core.workflow_runtime import _ManagedStore
from logistics_core.account_gate import AccountGate
from logistics_core.database import _Sql, DbState
from logistics_core.identifiers import WorkKind
from logistics_core._db_boundary import BoundaryError
import test_data04_ledger_v2_publication as fixture


class ManagedWorkTests(unittest.TestCase):
    def setUp(self):
        fixture.LivePublicationTests.setUp(self)
        initial=lf._initial_record(self.binding,self.ref.prepared.operations_digest)
        # Fixture construction only, no product conversion or recovery.
        self.old_id=pf._publish(self.path,initial,root_id=self.ref.prepared.bootstrap.root_id,
                                check=self.ref.prepared.bootstrap._validate,previous=self.old)
        self.old=initial

    @contextmanager
    def owner(self):
        with pr._hold_inventory(pr._AttachedInventory(self.ref,'OPERATIONS')) as inv:
            s=object.__new__(_ManagedStore)
            s._db=pp._database(inv,pp._OPS); s._identity=inv.binding.logical_identity
            s._ready=s._init_attempted=True; s._integrity_hold=False; s._pending_command=None
            s._persistent_binding=inv.binding; s._receipt_digest=inv.binding.descriptor_sha256
            gate=object.__new__(AccountGate); gate._owner=os.getpid(); gate._local_init()
            gate._roots={a:pr._FixedAnchor(inv,pp._account_name(a)) for a in inv.descriptor['accounts']}
            s._gate=gate
            owner=_LedgerWorkOwner(s,inv)
            yield owner,s

    def begin(self,s,key=None,account='NV01'):
        return s.begin(key or self.key,account,date(2026,12,4),WorkKind.Q)

    def test_actual_managed_begin_duplicate_and_second_account(self):
        with self.owner() as (o,s):
            r=self.begin(s); self.assertTrue(r.ok,r)
            terminal=pb._read_file(self.path); self.assertEqual(terminal['last_terminal']['terminal'],'APPLIED')
            self.assertIsNone(terminal['pending_intent'])
            self.assertEqual(terminal['last_terminal']['terminal_reference']['operation_id'],r.value['operation_id'])
            d=self.begin(s); self.assertTrue(d.ok,d); self.assertTrue(d.existing); self.assertTrue(d.observation_only)
            self.assertEqual(d.value,r.value); self.assertEqual(pb._read_file(self.path),terminal)
            c=self.begin(s,account='NV02'); self.assertEqual(c.error,'WORKFLOW_COMMAND_CONFLICT')
            r2=self.begin(s,'CMD_SECOND',account='NV02'); self.assertTrue(r2.ok,r2)
            self.assertEqual(len(o.rows['operation_registry']),2)

    def test_actual_ack_loss_terminal(self):
        with self.owner() as (o,s):
            original=_Sql.execute; hits=[]
            def execute(sql,stmt,*a,**kw):
                c=o.fence._context
                target=stmt=='COMMIT' and c is not None and sql is c.witness._sql and o.fence.record['pending_intent']['stage']=='APPLY' and not hits
                if target:
                    hits.append(True); original(sql,stmt,*a); raise sqlite3.OperationalError('synthetic ACK loss')
                return original(sql,stmt,*a,**kw)
            with patch.object(_Sql,'execute',execute): r=self.begin(s)
            self.assertEqual(hits,[True]); self.assertTrue(r.ok,r); self.assertTrue(r.observation_only)
            self.assertIsNotNone(r.reconciliation); self.assertEqual(r.reconciliation.state,DbState.APPLIED)
            self.assertFalse(s.cleanup_blocked); self.assertIsNone(s._pending_command)
            self.assertEqual(pb._read_file(self.path)['last_terminal']['terminal'],'APPLIED')
            self.assertTrue(self.begin(s,'CMD_SECOND',account='NV02').ok)

    def test_precommit_cross_mismatch_rolls_back_apply(self):
        with self.owner() as (o,s):
            from logistics_core import _ledger_cross_evidence as ce
            original=ce._cross_live_evidence
            def cross(context,**kw):
                if context.old['pending_intent']['stage']=='RESERVE':
                    (o.inv.path/pp._ARTIFACTS/pp._DATA/'extra').write_bytes(b'synthetic')
                return original(context,**kw)
            with patch.object(ce,'_cross_live_evidence',cross): r=self.begin(s)
            self.assertEqual(r.state,DbState.UNKNOWN); self.assertTrue(o.failed)
            self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE')
            with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True)) as con:
                self.assertEqual(con.execute('SELECT count(*) FROM operation_registry').fetchone(),(0,))

    def test_terminal_flush_failure_blocks_authority(self):
        with self.owner() as (o,s):
            original=pb._fsync_dir; hits=[]
            def sync(path,identity):
                value=pb._read_file(self.path)
                if value['reason']=='COMMAND_TERMINAL' and not hits:
                    hits.append(True); raise OSError('synthetic terminal flush')
                return original(path,identity)
            with patch.object(pb,'_fsync_dir',sync): r=self.begin(s)
            self.assertEqual(hits,[True]); self.assertEqual(r.state,DbState.UNKNOWN); self.assertTrue(o.failed)
            with self.assertRaises(BoundaryError): self.begin(s,'CMD_SECOND',account='NV02')
            with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True)) as con:
                self.assertEqual(con.execute('SELECT count(*) FROM operation_registry').fetchone(),(1,))

    def test_intent_flush_failure_has_zero_sql_writes(self):
        with self.owner() as (o,s):
            original=pb._fsync_dir
            def sync(path,identity):
                if pb._read_file(self.path)['reason']=='COMMAND_PENDING': raise OSError('synthetic intent flush')
                return original(path,identity)
            with patch.object(pb,'_fsync_dir',sync): r=self.begin(s)
            self.assertEqual(r.state,DbState.UNKNOWN); self.assertTrue(o.failed)
            with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True)) as con:
                self.assertEqual(con.execute('SELECT count(*) FROM workflow_dispatches').fetchone(),(0,))

    def test_actual_rollback_nonapply_and_next_command(self):
        with self.owner() as (o,s):
            original=_Sql.execute; hits=[]
            def execute(sql,stmt,*a,**kw):
                c=o.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and o.fence.record['pending_intent']['stage']=='APPLY' and not hits:
                    hits.append(True)
                    with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True,isolation_level=None)) as con:
                        con.execute('BEGIN'); con.execute('SELECT * FROM workflow_dispatches').fetchall()
                        return original(sql,stmt,*a,**kw)
                return original(sql,stmt,*a,**kw)
            with patch.object(_Sql,'execute',execute): r=self.begin(s)
            self.assertEqual(hits,[True]); self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed,r)
            self.assertFalse(o.failed); self.assertEqual(r.error,'COMMIT_NOT_APPLIED_VERIFIED')
            self.assertEqual(pb._read_file(self.path)['last_terminal']['terminal'],'NOT_APPLIED')
            self.assertEqual(o.rows['workflow_dispatches'][(self.key,)][4],'NOT_APPLIED')
            self.assertEqual(len(o.rows['operation_registry']),0)
            self.assertTrue(self.begin(s,'CMD_SECOND').ok)

    def test_business_failure_nonapply_and_next_command(self):
        with self.owner() as (o,s):
            r=s.begin(self.key,'NV01',date(2026,12,4),WorkKind.P)
            self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed,r)
            self.assertEqual(r.error,'INITIAL_QUERY_REQUIRED'); self.assertFalse(o.failed)
            self.assertEqual(pb._read_file(self.path)['last_terminal']['terminal'],'NOT_APPLIED')
            self.assertEqual(len(o.rows['operation_registry']),0)
            self.assertEqual(self.begin(s).error,'WORKFLOW_COMMAND_CONFLICT')
            self.assertTrue(self.begin(s,'CMD_SECOND').ok)

    def test_nonapply_ack_loss_does_not_return_confirmed_failure(self):
        with self.owner() as (o,s):
            original=_Sql.execute; hits=[]
            def execute(sql,stmt,*a,**kw):
                c=o.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and o.fence.record['pending_intent']['stage']=='NONAPPLY' and not hits:
                    hits.append(True); original(sql,stmt,*a); raise sqlite3.OperationalError('synthetic nonapply ACK loss')
                return original(sql,stmt,*a,**kw)
            with patch.object(_Sql,'execute',execute):
                r=s.begin(self.key,'NV01',date(2026,12,4),WorkKind.P)
            self.assertEqual(hits,[True]); self.assertEqual(r.state,DbState.UNKNOWN); self.assertFalse(r.nonapply_confirmed)
            self.assertTrue(o.failed); self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'NONAPPLY')

    def test_tampered_prior_blocks_new_command_and_duplicate(self):
        with self.owner() as (o,s):
            self.assertTrue(self.begin(s).ok)
            before=pb._read_file(self.path)
            with closing(sqlite3.connect(s.path)) as con,con:
                con.execute("UPDATE workflow_dispatches SET reserved_at='tampered' WHERE command_key=?",(self.key,))
            r=self.begin(s); self.assertEqual(r.state,DbState.UNKNOWN); self.assertTrue(o.failed)
            self.assertEqual(pb._read_file(self.path),before)

    def test_business_pause_and_resume(self):
        with self.owner() as (o,s):
            r=self.begin(s); self.assertTrue(r.ok,r)
            work=r.value['work']; execution=r.value['after']['attempts'][0][0]
            pause=s.pause('CMD_PAUSE',execution,'EVIDENCE_TEST',failed=True)
            self.assertTrue(pause.ok,pause)
            resume=s.resume('CMD_RESUME',work); self.assertTrue(resume.ok,resume)
            self.assertEqual(len(o.rows['operation_registry']),3)

    def test_rollback_nonapply_preserves_both_commitments(self):
        with self.owner() as (o,s):
            original=_Sql.execute; hits=[]; records=[]
            def execute(sql,stmt,*a,**kw):
                c=o.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and o.fence.record['pending_intent']['stage']=='APPLY' and not hits:
                    hits.append(True); records.append(lf._clone(o.fence.record['pending_intent']))
                    with closing(sqlite3.connect(s.path.as_uri()+'?mode=ro',uri=True,isolation_level=None)) as con:
                        con.execute('BEGIN'); con.execute('SELECT * FROM workflow_dispatches').fetchall()
                        return original(sql,stmt,*a,**kw)
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and o.fence.record['pending_intent']['stage']=='NONAPPLY':
                    records.append(lf._clone(o.fence.record['pending_intent']))
                return original(sql,stmt,*a,**kw)
            with patch.object(_Sql,'execute',execute): r=self.begin(s)
            self.assertTrue(r.nonapply_confirmed,r); self.assertEqual(len(records),2)
            self.assertEqual(records[0]['reserve_expected'],records[1]['reserve_expected'])
            self.assertEqual(records[0]['apply_expected'],records[1]['apply_expected'])
            self.assertEqual(records[1]['nonapply_basis'],'COMMIT_ROLLBACK_CONFIRMED')

    def test_owner_open_rejects_dirty(self):
        with self.owner() as (o,s): self.assertTrue(self.begin(s).ok)
        with self.assertRaises(BoundaryError):
            with self.owner(): pass
