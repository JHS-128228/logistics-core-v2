"""D2 acceptance: real owner -> edit -> receipt -> existing read/packing path.
All fixtures are generated locally; no production database or retry path.
"""
import json
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState
from logistics_core.operation_store import _canonical, _digest
from logistics_core.product_master import SyntheticProductMaster, ManagementEdit, CodeChange
from logistics_core.product_packing import plan_delivery


class ManagementTests(unittest.TestCase):
    def setUp(self):
        self.n=0
        self.m=self.owner()
        self.repo=self.m.repository()

    def owner(self):
        m=SyntheticProductMaster(); self.addCleanup(self.dispose,m)
        self.good(m.initialize()); return m

    def dispose(self,m):
        if m._db._removed: return
        if m._integrity_hold or m._db.cleanup_blocked:
            # Only test-owned deliberate fault fixtures. Production has no bypass.
            with self.assertRaises(BoundaryError): m.cleanup()
            m._db._root.validate(); m._db._root.cleanup(); m._db._removed=True
        else: m.cleanup()

    def args(self,key=None):
        self.n+=1
        return dict(change_id=key or 'M-'+str(self.n),actor_ref='SYNTHETIC',reason='TEST')

    def good(self,r):
        self.assertTrue(r.ok,r); return r.value

    def item(self,m=None,**kw):
        return self.good((m or self.m).register_item(**(dict(item_name='ITEM',base_unit='unit')|self.args()|kw))).entity_id

    def sale(self,item,code='X',**kw):
        return self.good(self.m.register_product(**(dict(product_name='SALE',components=((item,1),),code=code)|self.args()|kw))).entity_id

    def snapshot(self,*targets):
        return self.good(self.repo.read_management(tuple(targets)))

    def edit(self,snap,*edits,key=None,aliases=(),m=None,**kw):
        return (m or self.m).edit(origin=snap.origin,edits=tuple(edits),code_changes=aliases,**(self.args(key)|kw))

    def cmd(self,i,v,**fields): return ManagementEdit('physical_items',(i,),v,tuple(fields.items()))
    def sql(self,q,args=()): return self.good(self.m._db._run(lambda s:s.execute(q,args)[0]))
    def state(self): return self.sql('SELECT (SELECT COUNT(*) FROM master_revisions),(SELECT COUNT(*) FROM operation_registry)')[0]

    def test_stale_noop_aba_history_and_independent_rows(self):
        a,b=self.item(),self.item(); s=self.snapshot(('physical_items',(a,)),('physical_items',(b,)))
        changed=self.good(self.edit(s,self.cmd(a,1,item_name='A'),key='A')); self.assertEqual(changed.outcome,'CHANGED')
        rejected=self.good(self.edit(s,self.cmd(a,1,item_name='B'),key='STALE'));self.assertEqual((rejected.outcome,rejected.message),('REJECTED','STALE_VERSION'))
        self.assertEqual(self.good(self.edit(s,self.cmd(b,1,item_name='B'))).outcome,'CHANGED')
        self.assertEqual(self.good(self.edit(s,self.cmd(a,2,item_name='ITEM'))).outcome,'CHANGED')
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,item_name='A'),key='A')),changed)
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,item_name='B'),key='STALE')),rejected)
        self.assertEqual(self.edit(s,self.cmd(a,1,item_name='OTHER'),key='A').error,'PLAN_CONFLICT')
        self.assertEqual(self.good(self.edit(s,self.cmd(a,3,item_name='ITEM'),key='NOOP')).outcome,'NOOP')
        self.assertEqual(self.state(),(5,7))
        self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,3)

    def test_origin_mismatch_no_receipt_even_same_pk_and_version(self):
        a=self.item(); other=self.owner(); self.assertEqual(self.item(other),a)
        s=self.snapshot(('physical_items',(a,)))
        r=self.edit(s,self.cmd(a,1,item_name='WRONG'),m=other);self.assertEqual(r.error,'MASTER_EXPECTED_IDENTITY_MISMATCH')
        for origin in ((s.origin[0],2,3),(s.origin[0],1,2)):
            r=self.m.edit(origin=origin,edits=(self.cmd(a,1,item_name='WRONG'),),**self.args());self.assertEqual(r.error,'MASTER_EXPECTED_IDENTITY_MISMATCH')
        self.assertEqual(self.state(),(1,1)); self.assertEqual(self.good(other.repository().read_management((('physical_items',(a,)),))).rows[0].row_version,1)

    def test_multirow_preflight_all_or_none(self):
        a,b=self.item(),self.item();s=self.snapshot(('physical_items',(a,)),('physical_items',(b,)))
        self.good(self.edit(s,self.cmd(b,1,item_name='NEW')))
        before=self.state(); r=self.good(self.edit(s,self.cmd(a,1,item_name='FIRST'),self.cmd(b,1,item_name='SECOND')))
        self.assertEqual((r.outcome,r.message),('REJECTED','STALE_VERSION'));self.assertEqual(self.state(),(before[0],before[1]+1))
        self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,1)
        s=self.snapshot(('physical_items',(a,)),('physical_items',(b,)))
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,item_name='FIRST'),self.cmd(b,2,item_name='SECOND'))).outcome,'CHANGED')
        self.assertEqual(self.state(),(before[0]+1,before[1]+2))

    def test_bad_types_duplicate_targets_forbidden_fields(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        for e in (self.cmd(a,True,item_name='X'),self.cmd(a,1,base_unit='BOX'),self.cmd(a,1,max_pack_qty=True),self.cmd(a,1,is_active=1),self.cmd(a,1,item_id=9),self.cmd(a,1,item_name=''),self.cmd(a,1,max_pack_qty=0)):
            with self.subTest(e=e),self.assertRaises(ValueError): self.edit(s,e)
        with self.assertRaises(ValueError): self.edit(s,self.cmd(a,1,item_name='A'),self.cmd(a,1,item_name='B'))
        self.assertEqual(self.state(),(1,1))

    def test_explicit_null_and_reference_rejection(self):
        a=self.item(category='OLD',max_pack_qty=4);s=self.snapshot(('physical_items',(a,)))
        denied=self.good(self.edit(s,self.cmd(a,1,packing_group_id=999),key='BADREF'));self.assertEqual(denied.message,'REFERENCE_NOT_FOUND')
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,category=None))).outcome,'CHANGED')
        fields=dict(self.snapshot(('physical_items',(a,))).rows[0].fields);self.assertIsNone(fields['category']);self.assertEqual(fields['max_pack_qty'],4)
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,packing_group_id=999),key='BADREF')),denied)

    def test_code_replace_reservation_and_alias(self):
        a=self.item();p=self.sale(a);s=self.snapshot(('product_codes',('X',)))
        r=self.good(self.edit(s,aliases=(CodeChange('X',1,'NEW'),),key='REPLACE'));self.assertEqual(r.outcome,'CHANGED')
        self.assertEqual([r.status for r in self.good(self.repo.read_codes(('X','NEW'))).results],['INACTIVE_CODE','FOUND'])
        self.assertEqual(self.good(self.edit(s,aliases=(CodeChange('X',1,'NEW'),),key='REPLACE')),r)
        s=self.snapshot(('product_codes',('NEW',)))
        self.assertEqual(self.good(self.edit(s,aliases=(CodeChange('NEW',1,'X'),))).message,'CODE_RESERVED')
        self.assertEqual(self.good(self.edit(s,aliases=(CodeChange('NEW',1,'ALIAS',True),))).outcome,'CHANGED')
        self.assertEqual([r.sales_product_id for r in self.good(self.repo.read_codes(('NEW','ALIAS'))).results],[p,p])
        self.assertEqual(self.snapshot(('product_codes',('NEW',))).rows[0].row_version,1)

    def test_registration_noop_key_and_shared_namespace(self):
        a=self.item();self.sale(a)
        r=self.m.register_product(product_name='SALE',components=((a,1),),code='X',**self.args('NOOPREG'));self.assertFalse(self.good(r).changed)
        self.assertEqual(self.m.register_product(product_name='SALE',components=((a,1),),code='X',**self.args('NOOPREG')).error,'CHANGE_ID_ALREADY_USED')
        s=self.snapshot(('physical_items',(a,)))
        self.assertEqual(self.edit(s,self.cmd(a,1,item_name='A'),key='NOOPREG').error,'PLAN_CONFLICT')
        self.good(self.edit(s,self.cmd(a,1,item_name='A'),key='EDITKEY'))
        self.assertEqual(self.m.register_item(item_name='NEW',base_unit='unit',**self.args('EDITKEY')).error,'CHANGE_ID_ALREADY_USED')
        self.assertEqual(self.state(),(3,4))

    def test_existing_calculation_reflects_all_editable_domains(self):
        g=self.good(self.m.register_packing_group(group_name='G',**self.args())).entity_id
        material=self.good(self.m.register_material(material_name='BOX',material_type='BOX',**self.args())).entity_id
        a=self.item(packing_group_id=g,max_pack_qty=4);p=self.sale(a)
        c=self.good(self.m.register_contract(carrier_code='SYN',size_deduction_mm=100,max_size_mm=1700,default_band_code='C',bands=(('C',1200),('E',1600)),**self.args())).entity_id
        self.good(self.m.register_pack_spec(item_id=a,pack_qty=2,is_packable=True,recommended_material_id=material,**self.args()))
        self.good(self.m.register_freight_rule(item_id=a,contract_id=c,pack_qty=2,calculation_mode='MANUAL',manual_band_code='C',**self.args()))
        old=self.good(self.repo.read_codes(('X',),contract_id=c))
        targets=(('physical_items',(a,)),('sales_products',(p,)),('packing_groups',(g,)),('packaging_materials',(material,)),('packing_specs',(a,2)),('freight_rules',(c,a,2)))
        s=self.snapshot(*targets)
        edits=(self.cmd(a,1,max_pack_qty=2),ManagementEdit('sales_products',(p,),1,(('product_name','RENAMED'),)),ManagementEdit('packing_groups',(g,),1,(('group_name','G2'),)),ManagementEdit('packaging_materials',(material,),1,(('is_active',False),)),ManagementEdit('packing_specs',(a,2),1,(('invoice_name','NEW'),)),ManagementEdit('freight_rules',(c,a,2),1,(('manual_band_code','E'),)))
        self.assertEqual(self.good(self.edit(s,*edits)).outcome,'CHANGED')
        new=self.good(self.repo.read_codes(('X',),contract_id=c))
        before=plan_delivery(old,(('X',4),),max_boxes=10); after=plan_delivery(new,(('X',4),),max_boxes=10)
        self.assertEqual((before.box_count,after.box_count),(1,2));self.assertEqual(after.runs[0].invoice_name,'NEW');self.assertEqual(after.runs[0].freight.band_code,'E')
        self.assertEqual(new.results[0].product_name,'RENAMED');self.assertTrue(all(row.row_version==2 for row in self.snapshot(*targets).rows))
        self.assertEqual(old.packing.items[0].specs[0].recommended_material_name,'BOX')
        self.assertIsNone(new.packing.items[0].specs[0].recommended_material_name)

    def test_activation_independent(self):
        a=self.item();p=self.sale(a);s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,is_active=False)))
        self.assertEqual(self.good(self.repo.read_codes(('X',))).results[0].status,'INACTIVE_ITEM')
        self.assertEqual(dict(self.snapshot(('sales_products',(p,))).rows[0].fields)['is_active'],1)
        self.good(self.edit(s,self.cmd(a,2,is_active=True)))
        self.assertEqual(self.good(self.repo.read_codes(('X',))).results[0].status,'FOUND')

    def test_version_exhaustion_and_direct_mutation_guards(self):
        a=self.item();p=self.sale(a)
        cases=("UPDATE physical_items SET item_name='X'", "UPDATE physical_items SET row_version=2", "UPDATE physical_items SET row_version=2,base_unit='BOX'", "UPDATE physical_items SET row_version=3,item_name='X'", "UPDATE product_codes SET row_version=2,code='Y'", "UPDATE sales_products SET row_version=2,is_sealed=0", "UPDATE sales_product_components SET quantity=2", "INSERT OR REPLACE INTO product_codes(code,sales_product_id,is_active) VALUES('X',1,1)")
        for q in cases:
            with self.subTest(q=q): self.assertFalse(self.m._db._run(lambda s:s.execute(q)).ok)
        # Deliberate test fixture to put version at the exact storage boundary.
        def seed(s):
            s.execute('DROP TRIGGER physical_items_edit_guard');s.execute('UPDATE physical_items SET row_version=?',(2**63-1,))
        self.good(self.m._db._run(seed))
        snap=self.snapshot(('physical_items',(a,)))
        # The fabricated version has no corresponding history. Exercise the
        # integer boundary in the deterministic evaluator, then prove that the
        # public path refuses this impossible evidence instead of recording it.
        from logistics_core.product_master import _edit_intent, _edit_snapshot, _evaluate_edit
        for name,expected in (('NEXT',('REJECTED','VERSION_EXHAUSTED')),('ITEM',('NOOP',None))):
            intent=_edit_intent((self.cmd(a,2**63-1,item_name=name),),())
            evaluated=self.good(self.m._db._run(lambda sql:_evaluate_edit(intent,_edit_snapshot(sql,intent)),read_only=True))
            self.assertEqual(evaluated[:2],expected)
        self.assertEqual(self.edit(snap,self.cmd(a,2**63-1,item_name='NEXT')).error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
        self.assertTrue(self.m._integrity_hold)

    def test_atomic_faults_receipt_and_history(self):
        a,b=self.item(),self.item();s=self.snapshot(('physical_items',(a,)),('physical_items',(b,)));before=self.state()
        execute=dbm._Sql.execute
        for prefix in ('UPDATE physical_items','INSERT INTO master_revisions','INSERT INTO operation_registry'):
            def fail(sql,statement,*args,**kw):
                value=execute(sql,statement,*args,**kw)
                if statement.startswith(prefix): raise sqlite3.OperationalError('SYNTHETIC')
                return value
            with patch.object(dbm._Sql,'execute',fail): r=self.edit(s,self.cmd(a,1,item_name='X'),self.cmd(b,1,item_name='Y'))
            self.assertTrue(r.nonapply_confirmed,r); self.assertEqual(self.state(),before)
            self.assertEqual([r.row_version for r in self.snapshot(('physical_items',(a,)),('physical_items',(b,))).rows],[1,1])
        self.assertEqual(self.good(self.edit(s,self.cmd(a,1,item_name='X'),self.cmd(b,1,item_name='Y'))).outcome,'CHANGED')

    def lose_commit(self,fn,after):
        execute=dbm._Sql.execute
        def lose(sql,statement,*args,**kw):
            if statement=='COMMIT':
                if after: execute(sql,statement,*args)
                raise sqlite3.OperationalError('SYNTHETIC_ACK_LOSS')
            return execute(sql,statement,*args,**kw)
        with patch.object(dbm._Sql,'execute',lose): return fn()

    def test_fresh_commit_ack_loss_exact_observation(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        r=self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='ACK'),True)
        self.assertIs(r.state,DbState.UNKNOWN)
        with self.assertRaises(BoundaryError): self.repo.read_management((('physical_items',(a,)),))
        with self.assertRaises(BoundaryError): self.m.reconcile_request('WRONG')
        result=self.m.reconcile_request('ACK'); self.assertIs(result.state,DbState.APPLIED);self.assertEqual(result.value.outcome,'CHANGED')
        self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,2)
        with self.assertRaises(BoundaryError): self.m.reconcile_request('ACK')
        self.assertEqual(self.state(),(2,2))

    def test_positive_rollback_before_commit_observation(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        r=self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='ROLL'),False)
        self.assertIs(r.state,DbState.UNKNOWN)
        result=self.m.reconcile_request('ROLL');self.assertIs(result.state,DbState.NOT_APPLIED)
        self.assertEqual(self.state(),(1,1));self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,1)

    def test_historical_ack_loss_after_later_edit(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        historical=self.good(self.edit(s,self.cmd(a,1,item_name='NEW'),key='OLD'))
        self.good(self.edit(s,self.cmd(a,2,item_name='LATER')))
        r=self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='OLD'),False);self.assertIs(r.state,DbState.UNKNOWN)
        result=self.m.reconcile_request('OLD');self.assertIs(result.state,DbState.APPLIED);self.assertEqual(result.value,historical)
        self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,3)

    def test_noop_and_rejected_commit_ack_loss(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        for key,version,expected in (('N',1,'NOOP'),('R',2,'REJECTED')):
            r=self.lose_commit(lambda:self.edit(s,self.cmd(a,version,item_name='ITEM'),key=key),True)
            self.assertIs(r.state,DbState.UNKNOWN); result=self.m.reconcile_request(key)
            self.assertIs(result.state,DbState.APPLIED);self.assertEqual(result.value.outcome,expected)
        self.assertEqual(self.state(),(1,3))

    def test_observation_failure_stays_blocked(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='BADOBS'),True)
        with patch.object(dbm,'_connect',side_effect=sqlite3.OperationalError('SYNTHETIC')):
            self.assertIs(self.m.reconcile_request('BADOBS').state,DbState.UNKNOWN)
        with self.assertRaises(BoundaryError): self.m.reconcile_request('BADOBS')
        with self.assertRaises(BoundaryError): self.repo.read_codes(())

    def test_reconciliation_accept_failure_stays_held(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='BADACCEPT'),True)
        with patch.object(self.m._db,'_accept_reconciliation',side_effect=BoundaryError('SYNTHETIC')):
            self.assertIs(self.m.reconcile_request('BADACCEPT').state,DbState.UNKNOWN)
        self.assertTrue(self.m._integrity_hold)
        with self.assertRaises(BoundaryError): self.repo.read_codes(())

    def test_registration_commit_observation_and_noop(self):
        r=self.lose_commit(lambda:self.m.register_item(item_name='ITEM',base_unit='unit',**self.args('REG')),True)
        self.assertIs(r.state,DbState.UNKNOWN)
        applied=self.m.reconcile_request('REG');self.assertIs(applied.state,DbState.APPLIED);a=applied.value.entity_id
        r=self.lose_commit(lambda:self.m.register_product(product_name='SALE',components=((a,1),),code='X',**self.args('ROLLREG')),False)
        self.assertIs(r.state,DbState.UNKNOWN);self.assertIs(self.m.reconcile_request('ROLLREG').state,DbState.NOT_APPLIED)
        self.assertEqual(self.good(self.repo.read_codes(('X',))).results[0].status,'UNREGISTERED_CODE')
        self.sale(a)
        r=self.lose_commit(lambda:self.m.register_product(product_name='SALE',components=((a,1),),code='X',**self.args('NOOPREG')),True)
        self.assertIs(r.state,DbState.UNKNOWN);applied=self.m.reconcile_request('NOOPREG');self.assertIs(applied.state,DbState.APPLIED);self.assertFalse(applied.value.changed)
        self.assertEqual(self.state(),(2,3))

    def test_revision_without_receipt_latches_all_paths(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,item_name='NEW'),key='LOST'))
        def corrupt(sql):
            sql.execute('DROP TRIGGER operation_registry_no_delete');sql.execute("DELETE FROM operation_registry WHERE request_key='LOST'")
        self.good(self.m._db._run(corrupt))
        self.assertEqual(self.edit(s,self.cmd(a,1,item_name='NEW'),key='LOST').error,'REVISION_WITHOUT_RECEIPT')
        self.assertTrue(self.m._integrity_hold)
        for action in (lambda:self.repo.read_codes(()),lambda:self.repo.read_management((('physical_items',(a,)),)),lambda:self.item(),lambda:self.edit(s,self.cmd(a,2,item_name='X')),self.m.cleanup):
            with self.assertRaises(BoundaryError): action()

    def test_receipt_semantic_tamper_even_recomputed_digest(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,item_name='ITEM'),key='TAMPER'))
        def corrupt(sql):
            text=sql.execute("SELECT result_json FROM operation_registry WHERE request_key='TAMPER'")[0][0][0]
            body=json.loads(text);body['before'][0]['row']['row_version']=True;body['after'][0]['row']['row_version']=True
            text=_canonical(body);sql.execute('DROP TRIGGER operation_registry_no_update');sql.execute("UPDATE operation_registry SET result_json=?,result_sha256=? WHERE request_key='TAMPER'",(text,_digest(text)))
        self.good(self.m._db._run(corrupt))
        self.assertEqual(self.edit(s,self.cmd(a,1,item_name='ITEM'),key='TAMPER').error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
        self.assertTrue(self.m._integrity_hold)

    def test_fresh_observation_never_accepts_changed_post_state(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='ACK'),True)
        # Simulate a competing trusted writer after the original connection closed.
        conn=dbm._connect(self.m._db.path,False)
        try: conn.execute("UPDATE physical_items SET item_name='LATER',row_version=3 WHERE item_id=?",(a,)).close()
        finally: conn.close()
        self.assertIs(self.m.reconcile_request('ACK').state,DbState.UNKNOWN)
        self.assertTrue(self.m._integrity_hold)

    def test_rollback_observation_requires_original_before_state(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.lose_commit(lambda:self.edit(s,self.cmd(a,1,item_name='NEW'),key='ROLL'),False)
        conn=dbm._connect(self.m._db.path,False)
        try: conn.execute("UPDATE physical_items SET item_name='LATER',row_version=2 WHERE item_id=?",(a,)).close()
        finally: conn.close()
        self.assertIs(self.m.reconcile_request('ROLL').state,DbState.UNKNOWN)
        self.assertTrue(self.m._integrity_hold)

    def test_receipt_revision_actor_mismatch(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,item_name='NEW'),key='CHANGED'))
        def corrupt(sql):
            sql.execute('DROP TRIGGER master_revisions_no_update');sql.execute("UPDATE master_revisions SET actor_ref='WRONG' WHERE change_id='CHANGED'")
        self.good(self.m._db._run(corrupt))
        self.assertEqual(self.edit(s,self.cmd(a,1,item_name='NEW'),key='CHANGED').error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
        self.assertTrue(self.m._integrity_hold)

    def test_receipt_sql_collision_and_delete_guards(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,item_name='ITEM'),key='NOOP'))
        before=self.state()
        for recursive in (0,1):
            for stmt in ("DELETE FROM operation_registry WHERE request_key='NOOP'", "UPDATE operation_registry SET outcome='REJECTED' WHERE request_key='NOOP'", "INSERT OR REPLACE INTO operation_registry SELECT * FROM operation_registry WHERE request_key='NOOP'", "SELECT rowid FROM operation_registry"):
                def work(sql):
                    sql.execute('PRAGMA recursive_triggers='+str(recursive));sql.execute(stmt)
                self.assertFalse(self.m._db._run(work).ok)
        self.assertEqual(self.state(),before)

    def test_cleanup_detects_unvisited_receipt_corruption(self):
        a=self.item();s=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(s,self.cmd(a,1,item_name='ITEM'),key='TAMPER'))
        def corrupt(sql):
            sql.execute('DROP TRIGGER operation_registry_no_update');sql.execute("UPDATE operation_registry SET result_sha256='bad' WHERE request_key='TAMPER'")
        self.good(self.m._db._run(corrupt))
        with self.assertRaises(BoundaryError): self.m.cleanup()
        self.assertTrue(self.m._integrity_hold);self.assertTrue(self.m._db.path.exists())

    def corrupt_receipt_revision(self,key,revision):
        def corrupt(sql):
            body=json.loads(sql.execute('SELECT result_json FROM operation_registry WHERE request_key=?',(key,))[0][0][0])
            body['revision_before']=body['revision_id']=revision
            text=_canonical(body)
            sql.execute('DROP TRIGGER operation_registry_no_update')
            sql.execute('UPDATE operation_registry SET result_json=?,result_sha256=? WHERE request_key=?',(text,_digest(text),key))
        self.good(self.m._db._run(corrupt))

    def test_historical_revision_cleanup_without_prior_replay(self):
        self.item(); a=self.item(); snap=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(snap,self.cmd(a,1,item_name='ITEM'),key='EARLY'))
        self.corrupt_receipt_revision('EARLY',1)
        with self.assertRaises(BoundaryError): self.m.cleanup()
        self.assertTrue(self.m._integrity_hold); self.assertTrue(self.m._db.path.exists())
        with self.assertRaises(BoundaryError): self.repo.read_codes(())

    def test_historical_version_cannot_predate_edit(self):
        a=self.item(); snap=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(snap,self.cmd(a,1,item_name='NEW')))
        self.good(self.edit(snap,self.cmd(a,2,item_name='NEW'),key='EARLY_VERSION'))
        self.corrupt_receipt_revision('EARLY_VERSION',1)
        self.assertEqual(self.edit(snap,self.cmd(a,2,item_name='NEW'),key='EARLY_VERSION').error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
        self.assertTrue(self.m._integrity_hold)

    def test_historical_missing_target_remains_valid_until_registration(self):
        snap=self.snapshot(('physical_items',(1,)))
        first=self.good(self.edit(snap,self.cmd(1,1,item_name='X'),key='MISSING'))
        self.assertEqual((first.outcome,first.message,first.revision_id),('REJECTED','TARGET_NOT_FOUND',0))
        self.assertEqual(self.item(),1)
        self.assertEqual(self.good(self.edit(snap,self.cmd(1,1,item_name='X'),key='MISSING')),first)
        self.corrupt_receipt_revision('MISSING',1)
        self.assertEqual(self.edit(snap,self.cmd(1,1,item_name='X'),key='MISSING').error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
        self.assertTrue(self.m._integrity_hold)

    def test_registration_noop_revision_cannot_predate_code(self):
        a=self.item(); self.sale(a,code='X'); self.sale(a,code='Y')
        self.good(self.m.register_product(product_name='SALE',components=((a,1),),code='Y',**self.args('REG_NOOP')))
        self.corrupt_receipt_revision('REG_NOOP',2)
        with self.assertRaises(BoundaryError): self.m.cleanup()
        self.assertTrue(self.m._integrity_hold); self.assertTrue(self.m._db.path.exists())

    def test_history_structural_errors_latch_without_reparsing(self):
        # Every value is valid JSON; none is a valid revision change array.
        variants=(
            lambda c: ['invalid-change'], lambda c: [_canonical(c)],
            lambda c: [None], lambda c: [1], lambda c: [[]],
            lambda c: c, lambda c: [], lambda c: [dict(c,after='{}')],
            lambda c: [dict(c,after=None)], lambda c: [dict(c,after=[])],
            lambda c: [dict(c,after={})], lambda c: [dict(c,before='{}')],
            lambda c: [dict(c,table='unknown')],
            lambda c: [dict(c,after=dict(c['after'],item_id=True))],
            lambda c: [c,c],
        )
        for index,variant in enumerate(variants):
            with self.subTest(variant=index):
                m=self.owner(); repo=m.repository(); a=self.item(m)
                snap=self.good(repo.read_management((('physical_items',(a,)),)))
                cmd=self.cmd(a,1,item_name='ITEM')
                args=self.args('HISTORY')
                self.good(m.edit(origin=snap.origin,edits=(cmd,),**args))
                def corrupt(sql):
                    change=json.loads(sql.execute('SELECT changes_json FROM master_revisions WHERE revision_id=1')[0][0][0])[0]
                    sql.execute('DROP TRIGGER master_revisions_no_update')
                    sql.execute('UPDATE master_revisions SET changes_json=? WHERE revision_id=1',(_canonical(variant(change)),))
                self.good(m._db._run(corrupt))
                result=m.edit(origin=snap.origin,edits=(cmd,),**args)
                self.assertEqual(result.error,'MASTER_RECEIPT_EVIDENCE_MISMATCH')
                self.assertIsNone(result.value); self.assertTrue(m._integrity_hold)
                for action in (lambda:repo.read_management((('physical_items',(a,)),)),lambda:repo.read_codes(()),lambda:self.item(m),m.cleanup):
                    with self.assertRaises(BoundaryError): action()
                self.assertTrue(m._db.path.exists())

    def test_history_structural_error_cleanup_without_replay(self):
        a=self.item(); snap=self.snapshot(('physical_items',(a,)))
        self.good(self.edit(snap,self.cmd(a,1,item_name='ITEM'),key='A-HISTORY'))
        self.sql('DROP TRIGGER master_revisions_no_update')
        self.sql('UPDATE master_revisions SET changes_json=? WHERE revision_id=1',('[{"table":"physical_items","before":null,"after":"{}"}]',))
        with self.assertRaisesRegex(BoundaryError,'MASTER_RECEIPT_EVIDENCE_MISMATCH'): self.m.cleanup()
        self.assertTrue(self.m._integrity_hold); self.assertTrue(self.m._db.path.exists())

    def test_history_sql_failure_does_not_latch_integrity(self):
        a=self.item(); snap=self.snapshot(('physical_items',(a,)))
        cmd=self.cmd(a,1,item_name='ITEM'); prior=self.good(self.edit(snap,cmd,key='HISTORY'))
        before=self.state(); execute=dbm._Sql.execute
        def fail(sql,statement,*args,**kwargs):
            if statement.startswith('SELECT changes_json FROM master_revisions WHERE revision_id<=?'):
                raise sqlite3.OperationalError('SYNTHETIC_TRANSIENT_HISTORY_QUERY_FAILURE')
            return execute(sql,statement,*args,**kwargs)
        with patch.object(dbm._Sql,'execute',fail):
            result=self.edit(snap,cmd,key='HISTORY')
            self.assertEqual(result.error,'OperationalError'); self.assertTrue(result.nonapply_confirmed)
            self.assertFalse(self.m._integrity_hold)
            with self.assertRaisesRegex(BoundaryError,'OperationalError'): self.m.cleanup()
            self.assertFalse(self.m._integrity_hold); self.assertTrue(self.m._db.path.exists())
        self.assertEqual(self.state(),before)
        self.assertEqual(self.good(self.edit(snap,cmd,key='HISTORY')),prior)
        self.assertEqual(self.snapshot(('physical_items',(a,))).rows[0].row_version,1)

if __name__=='__main__': unittest.main()
