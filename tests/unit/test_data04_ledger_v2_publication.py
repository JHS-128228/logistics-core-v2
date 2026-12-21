"""Real private V2 pair-shaped fixture; no product CREATE/OPEN authority."""
import os
import shutil
import sqlite3
import time
import unittest
import uuid
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_v2 as fmt, _ledger_fence as lf, _ledger_transaction as tx
from logistics_core._ledger_publication import _LiveFence
from logistics_core._ledger_mutation import _inventory
from logistics_core._persistent_schema import _Binding, _OpsBindingV2, _install_binding
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.product_master import _full_authority
from test_data04_ledger_v2_format import VECTORS


class LivePublicationTests(unittest.TestCase):
    def setUp(self):
        b=pb._create_bootstrap(); self.addCleanup(shutil.rmtree,b.path)
        accounts=('NV01','NV02'); limits=PlanningLimits(20,100,100)
        # Test constructs fresh V2 pair under real bootstrap lease. Not an upgrade.
        with pb._hold_bootstrap(b) as lease:
            lease._inspect(); inv=pp._Inventory(lease)
            inv.add_file(pp._MASTER,b''); inv.add_file(pp._OPS,b'')
            master=pp._master(inv,uuid.uuid4().hex,ready=False); pp._good(master.initialize())
            for name in (pp._MASTER_LOCK,pp._OPS_LOCK,*map(pp._account_name,accounts)): inv.add_file(name,b'\0')
            inv.add_artifacts()
            d=pp._descriptor(inv,accounts,1,limits,master._identity,uuid.uuid4().hex)
            d['descriptor_version']=2; d['master']['digest_format']='MASTER_SCHEMA3_V1'
            d['operations'].update(business_schema_version=4,digest_format='OPS_DELTA_V2')
            digest=pp._digest(pb._canonical(d)); mb=_Binding('MASTER',b.pair_id,digest,master._identity,3)
            ob=_OpsBindingV2(b.pair_id,digest,d['operations']['identity']); self.binding=ob
            pp._good(master._db._run(lambda s:_install_binding(s,mb)))
            ma=pp._good(master._db._run(lambda s:_full_authority(master,s,binding=mb),read_only=True))
            db=pp._database(inv,pp._OPS); oa=pp._good(db._run(lambda s:fmt._initialize_empty(s,ob)))
            inv.publish_descriptor(d)
            prepared=pp._PreparedPairV2(b,digest,ma.digest,oa[2],2,4,'OPS_DELTA_V2',lf._EMPTY_ARTIFACT)
            v=VECTORS['begin']; self.key=v['event']['command_key']; self.text=fmt._bytes(v['plan']).decode()
            self.stamp=next(r[3][3] for r in VECTORS['reserved']['records'] if r[:2]==['ROW','workflow_dispatches'])
            self.old=lf._candidate_intent(lf._candidate_open(lf._initial_record(ob,oa[2]),ob,'4'*32),ob,key=self.key,action='BEGIN',scope='NV01',canonical_intent=self.text)
            for role,record in [('MASTER',pf._initial_record(mb,pr._evidence(ma.digest,ma.revision))),('OPERATIONS',self.old)]:
                name=pf._NAMES[role]; inv.validate(); inv.files[name]=pf._publish(inv.path/name,record,root_id=b.root_id,check=lease._check)
            inv.validate(); inv.files[pr._READY]=pf._publish(inv.path/pr._READY,pr._ready_record(prepared),root_id=b.root_id,check=lease._check)
            inv.validate(); self.ref=pr._ReadyPair(prepared,inv.files[pp._DESCRIPTOR],inv.files[pr._READY]); self.old_id=inv.files[pf._NAMES['OPERATIONS']]
        self.path=b.path/pf._NAMES['OPERATIONS']; self.stage=self.path.with_name('.'+self.path.name+'.stage'); self.journal=b.path/(pp._OPS+'-journal')

    def run_case(self, action):
        inv=pr._AttachedInventory(self.ref,'OPERATIONS')
        with pr._hold_inventory(inv):
            db=pp._database(inv,pp._OPS); prior=pp._good(db._run(_inventory,read_only=True)); f=_LiveFence(inv,self.old,self.old_id)
            saved=[]
            def work(sql):
                c=f.begin(db,sql,deadline=time.monotonic()+59); saved.append(c)
                rows,_=tx._reserve(c.witness,self.binding,('NV01','NV02'),prior,key=self.key,account='NV01',plan_text=self.text,stamp=self.stamp)
                self.assertTrue(self.journal.exists()); return action(c,rows)
            r=db._run(work)
            if saved:
                self.assertFalse(saved[0].active)
                with self.assertRaises(BoundaryError): saved[0].check()
            return r, f

    def test_real_pair_publication_strict_before_after(self):
        def action(c,rows):
            with self.assertRaises(BoundaryError): c.inventory.validate()
            c.check(); return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action)
        self.assertTrue(r.ok,r); self.assertFalse(f.failed); self.assertFalse(self.journal.exists()); self.assertFalse(self.stage.exists())
        self.assertEqual(pb._read_file(self.path)['pending_intent']['expected'],r.value)
        # Reference serialization is now supported; general V2 authority remains blocked.
        with self.assertRaises(BoundaryError):
            with pr._hold_role(self.ref,'OPERATIONS'): pass
        self.assertEqual(pr._load_open_config(pr._open_config(self.ref)),self.ref)

    def test_unexpected_extra_file_blocks(self):
        def action(c,rows):
            (self.ref.path/'extra').touch(mode=0o600); return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path),self.old)

    def test_preexisting_stage_blocks_without_removal(self):
        def action(c,rows):
            self.stage.touch(mode=0o600); return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertTrue(self.stage.exists()); self.assertEqual(pb._read_file(self.path),self.old)

    def test_tampered_stage_preserved_and_rollback(self):
        original=pb._new_file
        def create(path,raw):
            ident=original(path,raw)
            if path==self.stage: path.write_bytes(b'{}')
            return ident
        def action(c,rows):
            with patch.object(pb,'_new_file',side_effect=create): return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(self.stage.read_bytes(),b'{}'); self.assertEqual(pb._read_file(self.path),self.old); self.assertFalse(self.journal.exists())

    def test_expired_deadline_blocks(self):
        def action(c,rows):
            with patch('logistics_core._ledger_publication.time.monotonic',return_value=c.deadline+1): return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertEqual(pb._read_file(self.path),self.old)

    def test_reuse_blocks_commit(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows)
            try: c.publish_work('RESERVE',rows)
            except BoundaryError: pass
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertFalse(self.journal.exists())
        self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE')

    def test_sql_after_publication_blocks_commit(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows)
            try: c.witness.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV02',))
            except BoundaryError: pass
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertFalse(self.journal.exists())

    def test_wrong_expected_map_rejected(self):
        def action(c,rows):
            rows['workflow_dispatches'].clear(); return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertEqual(pb._read_file(self.path),self.old)

    def test_old_fence_tampering_rejected(self):
        def action(c,rows):
            self.path.write_bytes(b'{}'); return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed); self.assertEqual(self.path.read_bytes(),b'{}')

    def test_cross_inventory_context_rejected(self):
        def action(c,rows):
            other=pr._AttachedInventory(self.ref,'OPERATIONS')
            with self.assertRaises(BoundaryError): other._validate_live(c)
            return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertTrue(r.ok,r)

    def assert_unapplied_sql(self):
        # Read-only inspection of the test-owned fixture, never product recovery.
        self.assertFalse(self.journal.exists())
        con=sqlite3.connect((self.ref.path/pp._OPS).as_uri()+'?mode=ro',uri=True)
        try: self.assertEqual(con.execute('SELECT count(*) FROM workflow_dispatches').fetchone(),(0,))
        finally: con.close()

    def test_rename_then_directory_flush_failure_preserves_new_record(self):
        def action(c,rows):
            with patch.object(pb,'_fsync_dir',side_effect=BoundaryError('INJECTED_FLUSH')):
                return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE')
        self.assertFalse(self.stage.exists()); self.assert_unapplied_sql()

    def test_seal_without_publication_cannot_commit(self):
        def action(c,rows): c.witness.seal()
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path),self.old); self.assert_unapplied_sql()

    def test_after_publication_callback_failure_poisoned(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows); raise BoundaryError('INJECTED_POST_PUBLICATION')
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE'); self.assert_unapplied_sql()

    def test_lease_identity_mismatch_blocks_publication(self):
        def action(c,rows):
            old=c.inventory.fd; c.inventory.fd=None
            try: return c.publish_work('RESERVE',rows)
            finally: c.inventory.fd=old
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path),self.old); self.assert_unapplied_sql()

    def test_own_journal_exception_not_available_for_master(self):
        def action(c,rows):
            master=pr._AttachedInventory(self.ref,'MASTER')
            with self.assertRaises(BoundaryError): master._validate_live(c)
            return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertTrue(r.ok,r); self.assertFalse(f.failed)

    def test_same_bytes_stage_identity_replacement_rejected(self):
        original=pb._new_file
        def create(path,raw):
            ident=original(path,raw)
            if path==self.stage:
                other=path.with_name('.injected-stage'); new=original(other,raw)
                self.assertNotEqual(new,ident); os.replace(other,path)
            return ident
        def action(c,rows):
            with patch.object(pb,'_new_file',side_effect=create): return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertTrue(self.stage.exists()); self.assertEqual(pb._read_file(self.path),self.old); self.assert_unapplied_sql()

    def test_deadline_after_publication_prevents_commit(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows)
            original=c.before_commit
            def late():
                with patch('logistics_core._ledger_publication.time.monotonic',return_value=c.deadline+1): original()
            c.before_commit=late
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path)['pending_intent']['stage'],'RESERVE'); self.assert_unapplied_sql()

    def test_ready_changed_rejected_in_live_inventory(self):
        def action(c,rows):
            path=self.ref.path/pr._READY; ready=pb._read_file(path)
            ready['initial_artifact_sha256']='0'*64; path.write_bytes(pb._canonical(ready))
            return c.publish_work('RESERVE',rows)
        r,f=self.run_case(action); self.assertFalse(r.ok); self.assertTrue(f.failed)
        self.assertEqual(pb._read_file(self.path),self.old); self.assert_unapplied_sql()
