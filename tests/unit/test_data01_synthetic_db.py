import hashlib
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts' / 'generate_synthetic_db.py'
spec = importlib.util.spec_from_file_location('data01_tool', SCRIPT)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class Data01ToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name).resolve()
        self.project = root/'logistics_core_project'
        self.project.mkdir()
        self.source = root/'CompanyData'/'database'/'ProductsDB.db'
        self.source.parent.mkdir(parents=True)
        with closing(sqlite3.connect(self.source)) as c:
            with c:
                c.executescript("""CREATE TABLE products(item_code TEXT PRIMARY KEY, item_name TEXT, packing_group TEXT, full_box_packs INTEGER, product_packs INTEGER, shipping_type TEXT, is_active INTEGER, secret TEXT DEFAULT 'CONFIDENTIAL_DEFAULT');
                CREATE TABLE related(id INTEGER PRIMARY KEY, product_code TEXT REFERENCES products(item_code));
                CREATE UNIQUE INDEX unique_secret ON products(secret) WHERE secret='HIDDEN_PREDICATE';
                CREATE VIEW ignored_view AS SELECT 'HIDDEN_VIEW';""")
                c.executemany('INSERT INTO products VALUES (?,?,?,?,?,?,?,?)', [
                    ('PRIVATE_A','PRIVATE_NAME_A','PRIVATE_G',12,3,'PRIVATE_RATE',1,'PRIVATE_OTHER_A'),
                    ('PRIVATE_B','PRIVATE_NAME_B','PRIVATE_G',12,12,'PRIVATE_RATE',1,'PRIVATE_OTHER_B'),
                    ('PRIVATE_C','PRIVATE_NAME_C','PRIVATE_G2',8,2,None,0,'PRIVATE_OTHER_C')])
                c.execute('INSERT INTO related VALUES(1,?)', ('PRIVATE_A',))

    def digest(self):
        return hashlib.sha256(self.source.read_bytes()).hexdigest()

    def test_structure_only_no_values_or_ddl(self):
        original = self.digest()
        r = tool.run(self.project, include_sample=False)
        d = self.project/r['output']
        self.assertEqual([x.name for x in d.iterdir()], ['ProductsDB_schema.json'])
        text = (d/'ProductsDB_schema.json').read_text(encoding='utf8')
        for x in ('PRIVATE_', 'CONFIDENTIAL_DEFAULT', 'HIDDEN_PREDICATE', 'HIDDEN_VIEW'):
            self.assertNotIn(x,text)
        report=json.loads(text)
        related=next(t for t in report['tables'] if t['name']=='related')
        self.assertEqual(related['foreign_keys'][0]['to'],'item_code')
        self.assertEqual(self.digest(),original)

    def test_sample_preserves_group_order_rate_and_status(self):
        original = self.digest()
        r=tool.run(self.project,include_sample=True)
        d=self.project/r['output']
        self.assertTrue(r['synthetic_fixture'])
        with closing(sqlite3.connect(d/'ProductsDB_synthetic.db')) as c:
            rows=c.execute('SELECT * FROM products ORDER BY is_active DESC, product_packs').fetchall()
            self.assertEqual(len(rows),3)
            a,b,z=rows
            self.assertEqual(a[2],b[2]); self.assertNotEqual(b[2],z[2])
            self.assertEqual(a[3],b[3]); self.assertLess(a[4],b[4]); self.assertEqual(b[3],b[4]); self.assertEqual(a[5],b[5]); self.assertIsNone(z[5]); self.assertEqual(z[6],0)
            self.assertEqual(len({v[0] for v in rows}),3)
            self.assertTrue(all(v[0].startswith('TEST_SKU_') for v in rows))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone(),('ok',))
        self.assertNotIn(b'PRIVATE_', (d/'ProductsDB_synthetic.db').read_bytes())
        self.assertEqual(self.digest(),original)
        self.assertFalse(Path(str(self.source)+'-journal').exists())

    def test_unknown_profile_schema_only(self):
        with closing(sqlite3.connect(self.source)) as c:
            with c: c.execute('ALTER TABLE products RENAME TO something_else')
        r=tool.run(self.project,include_sample=True)
        self.assertEqual(r['sample_status'],'PRODUCT_PROFILE_NOT_MATCHED')
        self.assertFalse(r['synthetic_fixture'])

    def test_inconsistent_group_no_fixture(self):
        with closing(sqlite3.connect(self.source)) as c:
            with c: c.execute("UPDATE products SET full_box_packs=99 WHERE item_code='PRIVATE_B'")
        r=tool.run(self.project,include_sample=True)
        self.assertEqual(r['sample_status'],'INCONSISTENT_SAMPLE_FULL_BOX')
        self.assertFalse(r['synthetic_fixture'])

    def test_source_sidecar_blocks(self):
        Path(str(self.source)+'-journal').write_bytes(b'placeholder')
        with self.assertRaisesRegex(tool.Refusal,'SOURCE_SIDECAR_PRESENT'):
            tool.run(self.project,include_sample=True)
        self.assertFalse((self.project/'data').exists())

    def test_wal_mode_blocks(self):
        with closing(sqlite3.connect(self.source)) as c:
            self.assertEqual(c.execute('PRAGMA journal_mode=WAL').fetchone()[0],'wal')
        with self.assertRaisesRegex(tool.Refusal,'SOURCE_NOT_OFFLINE_ROLLBACK_SQLITE|SOURCE_SIDECAR_PRESENT'):
            tool.run(self.project,include_sample=True)

    def test_no_overwrite(self):
        a=tool.run(self.project,include_sample=True)
        p=self.project/a['output']/'ProductsDB_synthetic.db'
        digest=hashlib.sha256(p.read_bytes()).hexdigest()
        b=tool.run(self.project,include_sample=True)
        self.assertNotEqual(a['output'],b['output'])
        self.assertEqual(digest,hashlib.sha256(p.read_bytes()).hexdigest())

    def test_missing_source_never_creates(self):
        self.source.unlink()
        with self.assertRaises(FileNotFoundError): tool.run(self.project,include_sample=True)
        self.assertFalse(self.source.exists())

    def test_no_approval_no_io(self):
        with patch.object(tool.sys,'argv',['script']), patch.object(tool,'run') as run, patch('builtins.print'):
            self.assertEqual(tool.main(),2)
            run.assert_not_called()

    def test_read_only_source_connection(self):
        original=self.digest()
        def attempted_write(c):
            c.execute('DELETE FROM products')
        with patch.object(tool,'schema_report',side_effect=attempted_write):
            with self.assertRaises(sqlite3.OperationalError): tool.collect(self.source,include_sample=True)
        self.assertEqual(original,self.digest())

if __name__=='__main__': unittest.main()
