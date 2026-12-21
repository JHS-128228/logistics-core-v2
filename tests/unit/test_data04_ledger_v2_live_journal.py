"""Actual SQLite transaction tests; no V2 managed pair or authority yet."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import unittest
from unittest.mock import patch
from logistics_core import _ledger_live_journal as live, _ledger_v2 as fmt
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_transaction as tx
from logistics_core._ledger_mutation import _inventory
from logistics_core.database import DisposableDatabase, DbState, _Sql
from logistics_core._db_boundary import BoundaryError
from test_data04_ledger_v2_format import BINDING, VECTORS


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.db=DisposableDatabase()
        self.addCleanup(self.clean)
        self.assertTrue(self.db._run(lambda s:fmt._initialize_empty(s,BINDING)).ok)
        self.path=self.db.path.with_name(self.db.path.name+'-journal')
        self.prior=self.db._run(_inventory,read_only=True).value

    def clean(self):
        # Test-owned disposable envelope only; injected debris is not removed by product.
        root=self.db._root
        shutil.rmtree(root._envelope or root.path)

    def test_actual_reserve_golden_commit_and_revocation(self):
        saved=[]; v=VECTORS['begin']
        def action(s):
            w=live._JournalWitness(self.db,s,BINDING); saved.append(w)
            self.assertIsNone(w.observe())
            stamp=next(r[3][3] for r in VECTORS['reserved']['records'] if r[:2]==['ROW','workflow_dispatches'])
            rows,e=tx._reserve(w,BINDING,('NV01',),self.prior,key=v['event']['command_key'],account=v['event']['account'],plan_text=fmt._bytes(v['plan']).decode(),stamp=stamp)
            self.assertIsNotNone(w.observe()); self.assertEqual(e[2],VECTORS['reserved']['content_sha256'])
            w.seal(); return e
        r=self.db._run(action); self.assertTrue(r.ok,r); self.assertFalse(self.path.exists())
        with self.assertRaises(BoundaryError): saved[0].observe()

    def test_actual_rollback_revokes_and_keeps_prior(self):
        saved=[]
        def action(s):
            w=live._JournalWitness(self.db,s,BINDING); saved.append(w)
            w.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
            self.assertIsNotNone(w.observe()); raise BoundaryError('INJECTED')
        r=self.db._run(action); self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed)
        self.assertFalse(self.path.exists()); self.assertEqual(self.db._run(_inventory,read_only=True).value,self.prior)
        with self.assertRaises(BoundaryError): saved[0].observe()

    def test_noop_and_no_journal(self):
        def action(s):
            w=live._JournalWitness(self.db,s,BINDING); self.assertIsNone(w.observe())
            w.execute('SELECT * FROM seller_accounts'); self.assertIsNone(w.observe()); w.seal()
        self.assertTrue(self.db._run(action).ok)

    def test_readonly_rejected(self):
        r=self.db._run(lambda s:live._JournalWitness(self.db,s,BINDING),read_only=True)
        self.assertEqual(r.error,'PERSISTENT_JOURNAL_CONTEXT_BLOCKED')

    def test_unregistered_sql_and_raw_bypass_rejected(self):
        for raw in (False,True):
            def action(s):
                w=live._JournalWitness(self.db,s,BINDING)
                try:
                    (s if raw else w).execute('DELETE FROM seller_accounts')
                except BoundaryError: pass
                # Catching an error must not enable subsequent commit.
                w.seal()
            r=self.db._run(action); self.assertFalse(r.ok,r)
            self.assertEqual(self.db._run(_inventory,read_only=True).value,self.prior)

    def test_seal_required(self):
        r=self.db._run(lambda s:live._JournalWitness(self.db,s,BINDING))
        self.assertEqual(r.error,'PERSISTENT_JOURNAL_SQL_UNSEALED')

    def test_unexpected_journal_in_read_gap(self):
        def action(s):
            w=live._JournalWitness(self.db,s,BINDING)
            fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
            w.execute('SELECT * FROM seller_accounts')
        r=self.db._run(action); self.assertEqual(r.error,'PERSISTENT_JOURNAL_CHANGED')

    def test_native_hardlink_rejected(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'journal'; p.touch(mode=0o600); os.link(p,p.with_name('link'))
            with self.assertRaises(BoundaryError): live._native_journal_id(p)

    def test_observation_replacement_and_disappearance(self):
        for change in ('replace','missing'):
            def action(s):
                w=live._JournalWitness(self.db,s,BINDING)
                w.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
                real=w.observe()
                with patch.object(live,'_native_journal_id',return_value=(real[0],real[1]+1)) if change=='replace' else patch.object(w,'_present',return_value=False):
                    w.observe()
            r=self.db._run(action); self.assertEqual(r.error,'PERSISTENT_JOURNAL_CHANGED')
            self.assertFalse(self.path.exists())

    def test_preexisting_journal_rejected_before_connect(self):
        fd=os.open(self.path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600); os.close(fd)
        with patch('logistics_core.database._connect') as connect:
            result=self.db._run(lambda s:None)
        self.assertFalse(result.ok); connect.assert_not_called(); self.assertTrue(self.path.exists())

    def test_native_symlink_rejected(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'journal'; target=Path(d)/'other'; target.touch(mode=0o600)
            try: p.symlink_to(target)
            except (OSError,NotImplementedError): self.skipTest('symlink creation unavailable')
            with self.assertRaises(BoundaryError): live._native_journal_id(p)

    def test_actual_reserve_with_live_fence_publication(self):
        from logistics_core import _ledger_fence as lf
        v=VECTORS['begin']
        initial=lf._initial_record(BINDING,VECTORS['initial']['content_sha256'])
        opened=lf._candidate_open(initial,BINDING,'4'*32)
        old=lf._candidate_intent(opened,BINDING,key=v['event']['command_key'],action='BEGIN',scope='NV01',canonical_intent=fmt._bytes(v['plan']).decode())
        stamp=next(r[3][3] for r in VECTORS['reserved']['records'] if r[:2]==['ROW','workflow_dispatches'])
        # Separate private test directory: not a V2 pair inventory or permit.
        for fail in (True,False):
            with TemporaryDirectory() as d:
                p=Path(d)/'operations.fence.json'; root_id=pb._check(p.parent,True,private=True)
                old_id=pf._publish(p,old,root_id=root_id,check=lambda:None)
                phase_seen=[]
                def action(s):
                    w=live._JournalWitness(self.db,s,BINDING)
                    rows,_=tx._reserve(w,BINDING,('NV01',),self.prior,key=v['event']['command_key'],account='NV01',plan_text=fmt._bytes(v['plan']).decode(),stamp=stamp)
                    e=lf._work_commitment(old,BINDING,'RESERVE',rows)
                    self.assertEqual(e,v['expected_reserve']); new=lf._candidate_work_stage(old,BINDING,'RESERVE',e)
                    w.seal(); observed=w.observe(); self.assertIsNotNone(observed)
                    def phase(name,previous,created):
                        self.assertEqual(w.observe(),observed); self.assertEqual(previous,old_id); phase_seen.append(name)
                        if fail and name=='AFTER_STAGE_CREATE': raise BoundaryError('INJECTED_PUBLICATION_FAILURE')
                    pf._publish(p,new,root_id=root_id,check=lambda:w.observe(),previous=old,_phase_check=phase)
                r=self.db._run(action); self.assertFalse(self.path.exists())
                if fail:
                    self.assertEqual(r.error,'INJECTED_PUBLICATION_FAILURE'); self.assertEqual(pb._read_file(p),old)
                    self.assertTrue(p.with_name('.'+p.name+'.stage').exists())
                    self.assertEqual(self.db._run(_inventory,read_only=True).value,self.prior)
                    self.assertEqual(len(phase_seen),2)
                else:
                    self.assertTrue(r.ok,r); self.assertEqual(pb._read_file(p)['pending_intent']['expected'],v['expected_reserve']); self.assertEqual(len(phase_seen),4)

    def test_wrong_handle_and_duplicate_witness_rejected(self):
        def action(s):
            with self.assertRaises(BoundaryError): live._JournalWitness(self.db,_Sql(s._conn,[]),BINDING)
            w=live._JournalWitness(self.db,s,BINDING)
            with self.assertRaises(BoundaryError): live._JournalWitness(self.db,s,BINDING)
            w.seal()
        self.assertTrue(self.db._run(action).ok)


class PublicationPhaseTests(unittest.TestCase):
    def test_shared_publication_phase_order_and_ids(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'operations.fence.json'; root_id=pb._check(p.parent,True,private=True)
            old={'old':1}; new={'new':2}; check=lambda:None
            old_id=pf._publish(p,old,root_id=root_id,check=check)
            stage=p.with_name('.'+p.name+'.stage'); phases=[]
            def phase(name,previous,created):
                phases.append(name); self.assertEqual(previous,old_id)
                if name=='BEFORE_STAGE': self.assertFalse(stage.exists()); self.assertIsNone(created)
                elif name=='AFTER_REPLACE_AND_DIR_FLUSH': self.assertFalse(stage.exists()); self.assertEqual(pb._read_file(p),new); self.assertEqual(pb._check(p,False,private=True),created)
                else: self.assertEqual(pb._read_file(stage),new); self.assertEqual(pb._check(stage,False,private=True),created); self.assertEqual(pb._read_file(p),old)
            new_id=pf._publish(p,new,root_id=root_id,check=check,previous=old,_phase_check=phase)
            self.assertEqual(phases,['BEFORE_STAGE','AFTER_STAGE_CREATE','BEFORE_REPLACE','AFTER_REPLACE_AND_DIR_FLUSH']); self.assertEqual(pb._check(p,False,private=True),new_id)

    def test_phase_failure_preserves_stage_and_old(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'operations.fence.json'; root_id=pb._check(p.parent,True,private=True); check=lambda:None
            pf._publish(p,{'old':1},root_id=root_id,check=check)
            def phase(name,*args):
                if name=='AFTER_STAGE_CREATE': raise BoundaryError('INJECTED')
            with self.assertRaisesRegex(BoundaryError,'INJECTED'):
                pf._publish(p,{'new':2},root_id=root_id,check=check,previous={'old':1},_phase_check=phase)
            self.assertEqual(pb._read_file(p),{'old':1}); self.assertEqual(pb._read_file(p.with_name('.'+p.name+'.stage')),{'new':2})
