"""DATA-03-IMP-01 acceptance tests; disposable fixture only, no operating I/O."""
import json
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import database as dbm
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DbState
from logistics_core.product_master import SyntheticProductMaster, ProductMasterRepository
from test_core_database_a import inject


class ProductMasterTests(unittest.TestCase):
    def setUp(self):
        self.master = SyntheticProductMaster()
        self.addCleanup(self.cleanup_master)
        self.assertTrue(self.master.initialize().ok)
        self.serial = 0

    def cleanup_master(self):
        if not self.master._db._removed:
            self.master.cleanup()

    def args(self):
        self.serial += 1
        return dict(change_id=f'SYNTHETIC-{self.serial}', actor_ref='TEST', reason='SYNTHETIC_TEST')

    def item(self, **kwargs):
        return self.master.register_item(**(dict(item_name='TEST ITEM',base_unit='팩') | self.args() | kwargs))

    def product(self, composition, code='X-01', **kwargs):
        return self.master.register_product(**(dict(product_name='TEST PRODUCT',components=composition,code=code) | self.args() | kwargs))

    def good(self,result):
        self.assertTrue(result.ok,result)
        return result.value

    def query(self, codes):
        return self.good(self.master.repository().read_codes(codes))

    def sql(self, command, args=(), *, recursive=False):
        # Test-only trusted executor, not a public product API.
        def work(sql):
            sql.execute('PRAGMA recursive_triggers='+('ON' if recursive else 'OFF'))
            self.assertEqual(sql.execute('PRAGMA recursive_triggers')[0],[(int(recursive),)])
            return sql.execute(command,args)[0]
        return self.master._db._run(work)

    def counts(self):
        return tuple(self.good(self.sql('SELECT count(*) FROM '+t))[0][0] for t in (
            'physical_items','sales_products','sales_product_components','product_codes','master_revisions'))

    def fixture(self):
        a=self.good(self.item()).entity_id
        b=self.good(self.item(item_name='OTHER')).entity_id
        p=self.good(self.product(((a,2),(b,3)))).entity_id
        return a,b,p

    def test_register_and_lookup_atomic_snapshot(self):
        a,b,p=self.fixture()
        snap=self.query(('X-01','X-01','missing'))
        self.assertEqual(snap.revision_id,3)
        self.assertEqual(snap.generation,1)
        self.assertEqual(snap.schema_version,3)
        self.assertEqual(snap.results[0],snap.results[1])
        found=snap.results[0]
        self.assertEqual((found.status,found.sales_product_id),('FOUND',p))
        self.assertEqual([(c.item_id,c.quantity,c.base_unit) for c in found.components],[(a,2,'팩'),(b,3,'팩')])
        self.assertEqual(snap.results[2].status,'UNREGISTERED_CODE')
        self.assertEqual(self.counts(),(2,1,2,1,3))
        rows=self.good(self.sql('SELECT changes_json FROM master_revisions ORDER BY revision_id'))
        self.assertEqual(json.loads(rows[-1][0])[0]['after']['components'],[[a,2],[b,3]])

    def test_alias_reuse_and_noop_no_false_revision(self):
        a,b,p=self.fixture()
        reused=self.good(self.product(((b,3),(a,2)),code='ALIAS'))
        self.assertEqual((reused.entity_id,reused.changed,reused.revision_id),(p,True,4))
        noop=self.good(self.product(((a,2),(b,3)),code='ALIAS'))
        self.assertEqual((noop.entity_id,noop.changed,noop.revision_id),(p,False,4))
        self.assertEqual(self.counts(),(2,1,2,2,4))

    def test_code_reserved_different_composition(self):
        a,b,p=self.fixture()
        denied=self.product(((a,4),))
        self.assertEqual(denied.error,'CODE_RESERVED')
        self.assertTrue(denied.nonapply_confirmed)
        self.assertEqual(self.counts(),(2,1,2,1,3))
        self.assertEqual(self.query(('X-01',)).results[0].sales_product_id,p)

    def test_exact_string_and_invalid_input(self):
        a=self.good(self.item()).entity_id
        keys=('0012','12','Ab','ab',' Ab ','é','e\u0301')
        for i,key in enumerate(keys,1):
            self.good(self.product(((a,i),),code=key))
        snap=self.query(keys+(None,'','\t',12,True,'AB','Ab ','\x00'))
        self.assertEqual([r.components[0].quantity for r in snap.results[:7]],list(range(1,8)))
        self.assertEqual([r.status for r in snap.results[7:]],['MISSING_CODE']*3+['INVALID_CODE']*2+['UNREGISTERED_CODE']*2+['INVALID_CODE'])
        self.assertIn('정확히',snap.results[-1].guidance)
        for code in (12,True,'','\t','\x00','\ud800'):
            with self.subTest(code=repr(code)), self.assertRaises(ValueError):
                self.product(((a,1),),code=code)

    def test_quantity_and_type_checks(self):
        a=self.good(self.item()).entity_id
        for qty in (0,-1,True,1.0,'1',2**63):
            with self.subTest(qty=qty),self.assertRaises(ValueError): self.product(((a,qty),))
        for bad in ((),((a,1),(a,2)),((True,1),),[(a,1)]):
            with self.subTest(bad=bad),self.assertRaises(ValueError): self.product(bad)
        self.good(self.product(((a,2**63-1),)))
        self.assertEqual(self.query(('X-01',)).results[0].components[0].quantity,2**63-1)

    def test_missing_item_rollback(self):
        a=self.good(self.item()).entity_id
        r=self.product(((a,1),(999,2)))
        self.assertEqual(r.error,'ITEM_NOT_FOUND')
        self.assertTrue(r.nonapply_confirmed)
        self.assertEqual(self.counts(),(1,0,0,0,1))

    def test_inactive_code_product_item_distinguished(self):
        a=self.good(self.item()).entity_id
        b=self.good(self.item(is_active=False)).entity_id
        self.good(self.product(((a,1),),code='OFF-CODE',code_active=False))
        self.good(self.product(((a,2),),code='OFF-PRODUCT',is_active=False))
        self.good(self.product(((b,1),),code='OFF-ITEM'))
        self.assertEqual([r.status for r in self.query(('OFF-CODE','OFF-PRODUCT','OFF-ITEM')).results],['INACTIVE_CODE','INACTIVE_PRODUCT','INACTIVE_ITEM'])
        self.assertEqual(self.product(((a,2),),code='NEW').error,'EXISTING_PRODUCT_STATE_CONFLICT')
        self.assertEqual(self.product(((a,1),),code='OFF-CODE').error,'CODE_RESERVED_OR_STATE_CONFLICT')
        self.assertEqual(self.counts(),(2,3,3,3,5))

    def test_all_sealed_mutations_and_replacements_blocked(self):
        a,b,p=self.fixture()
        c=self.good(self.item()).entity_id
        q=self.good(self.product(((c,1),),code='OTHER')).entity_id
        cases=[
            ('INSERT INTO sales_product_components VALUES(?,?,?)',(p,c,1)),
            ('UPDATE sales_product_components SET quantity=9 WHERE sales_product_id=?',(p,)),
            ('UPDATE OR REPLACE sales_product_components SET sales_product_id=? WHERE sales_product_id=?',(q,p)),
            ('DELETE FROM sales_product_components WHERE sales_product_id=?',(p,)),
            ('UPDATE sales_products SET is_sealed=0 WHERE sales_product_id=?',(p,)),
            ('UPDATE sales_products SET sales_product_id=999 WHERE sales_product_id=?',(p,)),
            ('DELETE FROM sales_products WHERE sales_product_id=?',(p,)),
            ('INSERT OR REPLACE INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(?,?,0,0)',(p,'CHANGED')),
            ('UPDATE physical_items SET base_unit=? WHERE item_id=?',('박스',a)),
            ('UPDATE physical_items SET item_id=999 WHERE item_id=?',(a,)),
            ('DELETE FROM physical_items WHERE item_id=?',(a,)),
            ('INSERT OR REPLACE INTO physical_items(item_id,item_name,base_unit,display_order,is_active) VALUES(?,?,?,?,?)',(a,'CHANGED','박스',0,1)),
            ('UPDATE product_codes SET sales_product_id=? WHERE code=?',(q,'X-01')),
            ('UPDATE OR REPLACE product_codes SET code=? WHERE code=?',('OTHER','X-01')),
            ('DELETE FROM product_codes WHERE code=?',('X-01',)),
            ('INSERT OR REPLACE INTO product_codes(code,sales_product_id,is_active) VALUES(?,?,?)',('X-01',q,1)),
            ('INSERT OR REPLACE INTO sales_product_components VALUES(?,?,?)',(p,a,99)),
            ('UPDATE master_revisions SET reason=\'X\' WHERE revision_id=1',()),
            ('DELETE FROM master_revisions WHERE revision_id=1',()),
            ("INSERT OR REPLACE INTO master_revisions VALUES(1,'NEW','a','b','c','[]',1)",()),
            ("INSERT OR REPLACE INTO master_revisions(change_id,recorded_at,actor_ref,reason,changes_json,format_version) VALUES('SYNTHETIC-1','a','b','c','[]',1)",()),
        ]
        for recursive in (False,True):
            for statement,args in cases:
                with self.subTest(statement=statement,recursive=recursive):
                    r=self.sql(statement,args,recursive=recursive)
                    self.assertIs(r.state,DbState.NOT_APPLIED,r)
                    self.assertTrue(r.nonapply_confirmed,r)
        self.assertEqual(self.counts(),(3,2,3,2,5))
        self.assertEqual(self.query(('X-01',)).results[0].components[0].quantity,2)

    def test_rowid_replace_cannot_bypass_logical_key_reservation(self):
        a,b,p=self.fixture()
        for recursive in (False,True):
            # Non-integer primary keys must have no hidden rowid collision route.
            for table in ('product_codes','sales_product_components'):
                r=self.sql('SELECT rowid FROM '+table,recursive=recursive)
                self.assertTrue(r.nonapply_confirmed,r)
            self.assertTrue(self.sql("INSERT OR REPLACE INTO product_codes(rowid,code,sales_product_id,is_active) VALUES(1,'ATTACK',?,1)",(p,),recursive=recursive).nonapply_confirmed)
            self.assertTrue(self.sql('INSERT OR REPLACE INTO sales_product_components(rowid,sales_product_id,item_id,quantity) VALUES(1,?,?,999)',(p,a),recursive=recursive).nonapply_confirmed)
        self.assertEqual(self.counts(),(2,1,2,1,3))

    def test_unsealed_and_empty_seal_guard(self):
        def work(sql):
            sql.execute("INSERT INTO sales_products(product_name,is_active,is_sealed) VALUES('OPEN',1,0)")
            p=sql.execute('SELECT last_insert_rowid()')[0][0][0]
            return p,[]
        r=self.master._write('TEST-OPEN','TEST','TEST',work)
        self.assertEqual(r.error,'UNSEALED_PRODUCT')
        self.assertEqual(self.counts(),(0,0,0,0,0))
        for stmt in ('UPDATE sales_products SET is_sealed=1 WHERE sales_product_id=1',"INSERT INTO product_codes(code,sales_product_id,is_active) VALUES('X',1,1)"):
            def invalid(sql):
                sql.execute("INSERT INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(1,'OPEN',1,0)")
                sql.execute(stmt)
            r=self.master._db._run(invalid)
            self.assertTrue(r.nonapply_confirmed)
        self.assertEqual(self.counts(),(0,0,0,0,0))

    def test_ambiguous_composition_fails_closed(self):
        a,b,p=self.fixture()
        # Deliberately construct impossible service state through private fixture SQL.
        def corrupt(sql):
            sql.execute("INSERT INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(99,'DUP',1,0)")
            sql.execute('INSERT INTO sales_product_components VALUES(99,?,2)',(a,))
            sql.execute('INSERT INTO sales_product_components VALUES(99,?,3)',(b,))
            sql.execute('UPDATE sales_products SET is_sealed=1 WHERE sales_product_id=99')
        self.good(self.master._db._run(corrupt))
        self.assertEqual(self.product(((a,2),(b,3)),code='NEW').error,'AMBIGUOUS_EXISTING_COMPOSITION')
        self.assertEqual(self.counts(),(2,2,4,1,3))
        self.assertTrue(self.master._integrity_hold)
        with self.assertRaises(BoundaryError): self.master.cleanup()
        self.master._db._root.cleanup(); self.master._db._removed=True

    def test_revision_write_failure_rolls_back_everything(self):
        a=self.good(self.item()).entity_id
        original=dbm._Sql.execute
        def fail(sql,statement,*args,**kwargs):
            if statement.startswith('INSERT INTO master_revisions('): raise sqlite3.OperationalError('TEST')
            return original(sql,statement,*args,**kwargs)
        with patch.object(dbm._Sql,'execute',fail):
            r=self.product(((a,2),))
        self.assertTrue(r.nonapply_confirmed,r)
        self.assertEqual(self.counts(),(1,0,0,0,1))

    def test_change_id_duplicate_is_not_automatic_retry(self):
        self.good(self.item(change_id='ONE'))
        r=self.item(change_id='ONE')
        self.assertEqual(r.error,'CHANGE_ID_ALREADY_USED')
        self.assertEqual(self.counts(),(1,0,0,0,1))

    def test_read_only_actual_connection_and_no_public_path(self):
        self.fixture()
        repo=self.master.repository()
        connections=[]
        with inject(connections):
            self.assertTrue(repo.read_codes(('X-01',)).ok)
        self.assertEqual(len(connections),1)
        with self.assertRaises(sqlite3.ProgrammingError): connections[0].cursor()
        r=self.master._db._run(lambda sql:sql.execute('INSERT INTO product_codes(code,sales_product_id,is_active) VALUES(\'NO\',1,1)'),read_only=True)
        self.assertTrue(r.nonapply_confirmed)
        with self.assertRaises(TypeError): SyntheticProductMaster('/tmp/no')
        with self.assertRaises(TypeError): ProductMasterRepository('/tmp/no')
        self.assertFalse(hasattr(repo,'register_product'))

    def test_repository_read_uses_actual_ro_and_query_only(self):
        self.fixture()
        repo=self.master.repository()
        connect=dbm._connect
        execute=dbm._Sql.execute
        calls=[]
        def observe_connect(path, read_only):
            calls.append(read_only)
            return connect(path,read_only)
        def observe_sql(sql,statement,*args,**kwargs):
            if statement.startswith('SELECT singleton,identity'):
                self.assertEqual(execute(sql,'PRAGMA query_only')[0],[(1,)])
                self.assertEqual(execute(sql,'PRAGMA foreign_keys')[0],[(1,)])
                with self.assertRaises(sqlite3.OperationalError):
                    execute(sql,"INSERT INTO physical_items(item_name,base_unit,display_order,is_active) VALUES('X','X',0,1)")
            return execute(sql,statement,*args,**kwargs)
        with patch.object(dbm,'_connect',side_effect=observe_connect), patch.object(dbm._Sql,'execute',observe_sql):
            snap=self.good(repo.read_codes(('X-01','X-01','missing')))
        self.assertEqual(calls,[True])
        self.assertEqual(snap.revision_id,3)
        self.assertEqual(self.counts(),(2,1,2,1,3))

    def test_unsealed_corruption_read_fails_without_partial_results(self):
        self.fixture()
        self.good(self.sql("INSERT INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(99,'OPEN',1,0)"))
        r=self.master.repository().read_codes(('X-01',))
        self.assertFalse(r.ok)
        self.assertEqual(r.error,'UNSEALED_PRODUCT')
        self.assertIsNone(r.value)
        with self.assertRaises(BoundaryError): self.item()
        with self.assertRaises(BoundaryError): self.master.cleanup()
        # Deliberate corruption fixture only; no product-level bypass.
        self.master._db._root.cleanup(); self.master._db._removed=True

    def test_missing_component_reference_fails_closed(self):
        # Create a deliberately broken trusted fixture with FK enforcement off
        # on a separate connection; this is not a supported registration path.
        self.fixture()
        conn=dbm._connect(self.master._db.path,False)
        try:
            conn.execute('PRAGMA foreign_keys=OFF').close()
            conn.execute("INSERT INTO sales_products(sales_product_id,product_name,is_active,is_sealed) VALUES(99,'BROKEN',1,0)").close()
            conn.execute('INSERT INTO sales_product_components VALUES(99,999,1)').close()
            conn.execute('UPDATE sales_products SET is_sealed=1 WHERE sales_product_id=99').close()
            conn.execute("INSERT INTO product_codes(code,sales_product_id,is_active) VALUES('BROKEN',99,1)").close()
        finally: conn.close()
        results=self.query(('X-01','BROKEN')).results
        self.assertEqual([r.status for r in results],['FOUND','INVALID_COMPOSITION'])
        self.assertEqual(results[1].components,())
        with self.assertRaises(BoundaryError): self.master.cleanup()
        self.assertTrue(self.master._integrity_hold)
        self.master._db._root.cleanup(); self.master._db._removed=True

    def test_write_lock_no_auto_retry(self):
        a=self.good(self.item()).entity_id
        # Competing SQLite writer, test-only; same owner API is thread-bound.
        conn=dbm._connect(self.master._db.path,False)
        try:
            conn.execute('BEGIN IMMEDIATE').close()
            r=self.product(((a,2),))
            self.assertEqual(r.failure_stage,'BEGIN')
            self.assertTrue(r.nonapply_confirmed,r)
        finally:
            conn.rollback(); conn.close()
        p=self.good(self.product(((a,2),))).entity_id
        self.assertEqual(self.good(self.product(((a,2),),code='ALIAS')).entity_id,p)
        self.assertEqual(self.counts(),(1,1,1,2,3))

    def test_unknown_commit_blocks_read_write_and_cleanup(self):
        a=self.good(self.item()).entity_id
        with inject([],fail_after='COMMIT'):
            r=self.product(((a,2),))
        self.assertIs(r.state,DbState.UNKNOWN)
        self.assertTrue(self.master._db.cleanup_blocked)
        with self.assertRaises(BoundaryError): self.product(((a,2),))
        with self.assertRaises(BoundaryError): self.master.repository()
        with self.assertRaises(BoundaryError): self.master.cleanup()
        # Test-only inspection of owned fixture, no product recovery implementation.
        self.master._db._root.validate()
        conn=dbm._connect(self.master._db.path,True)
        try:
            self.assertEqual(conn.execute('SELECT code FROM product_codes').fetchall(),[('X-01',)])
            self.assertEqual(conn.execute('SELECT count(*) FROM master_revisions').fetchone(),(2,))
        finally: conn.close()
        self.master._db._root.cleanup(); self.master._db._removed=True

    def test_read_cleanup_failure_not_usable(self):
        self.fixture()
        repo=self.master.repository()
        conns=[]
        with inject(conns,fail_close=True): r=repo.read_codes(('X-01',))
        self.assertFalse(r.ok)
        self.assertIsNone(r.value)
        self.assertTrue(self.master._db.cleanup_blocked)
        for conn in conns:
            conn.fail_close=False; conn.close()
        with self.assertRaises(BoundaryError): self.master.cleanup()
        self.master._db._root.cleanup(); self.master._db._removed=True

if __name__=='__main__': unittest.main()
