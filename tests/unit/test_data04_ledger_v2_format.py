"""R4-A: approved format vectors, not logical replay or runtime authority."""
import json
from pathlib import Path
import sqlite3
import unittest

from logistics_core import _ledger_v2 as ledger
from logistics_core._db_boundary import BoundaryError
from logistics_core._persistent_schema import _Binding, _OpsBindingV2, _verify_binding
from logistics_core.database import _Sql, DisposableDatabase
from logistics_core.backup import _snapshot

VECTORS=json.loads((Path(__file__).resolve().parents[2]/'docs/qa/ledger_v0_2/GOLDEN_VECTORS.json').read_text(encoding='utf-8'))
# Only physical SHA-256 and anchor row change under the approved overlay.
# The historical v0.2 vectors remain the independent source for all logical bytes.
ANCHORS=json.loads((Path(__file__).resolve().parents[2]/'docs/qa/ledger_terminal_anchor_proposal/TERMINAL_ANCHOR_VECTORS.json').read_text(encoding='utf-8'))['vectors']
for stage in ('initial','reserved','applied'):
    VECTORS[stage]['content_sha256']=ANCHORS[stage]['content_sha256']
for stage in ('reserve','apply'):
    VECTORS['begin']['expected_'+stage]['content_sha256']=ANCHORS[{'reserve':'reserved','apply':'applied'}[stage]]['content_sha256']
BINDING=_OpsBindingV2('1'*32,'3'*64,'2'*32)


class LedgerFormatTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:')
        self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON')
        self.con.execute('BEGIN')
        self.sql=_Sql(self.con,[])
        self.initial=ledger._initialize_empty(self.sql,BINDING)

    def compare(self,stage):
        v=VECTORS[stage]
        self.assertEqual(ledger._physical_snapshot(self.sql,BINDING),
                         (BINDING.logical_identity,1,v['content_sha256'],tuple(v['counts'])))

    def add_rows(self,stage):
        # Approved fixture rows, not reconstructed from the product digest.
        old={tuple((r[1],tuple(r[2]))) for r in VECTORS['initial']['records'] if r[0]=='ROW'}
        records=[r for r in VECTORS[stage]['records'] if r[0]=='ROW' and (r[1],tuple(r[2])) not in old]
        # FK dependency order, independent of physical hash ordering.
        order=['seller_accounts','business_days','work_executions','execution_attempts',
               'workflow_dispatches','operation_registry','audit_trail']
        for name in order:
            for _,table,_,row in records:
                if table==name:
                    self.con.execute('INSERT INTO '+name+' VALUES('+','.join('?' for _ in row)+')',row)
        if stage=='applied':
            from logistics_core.operation_store import _canonical
            self.con.execute('UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=1',(_canonical(ANCHORS[stage]['anchor']),))

    def test_initial_schema_and_digest(self):
        self.assertEqual(len(ledger.TABLES),23)
        self.assertEqual(len(ledger.SCHEMA_OBJECTS),73)
        self.compare('initial')
        self.assertEqual(ledger._genesis(BINDING),VECTORS['genesis']['sha256'])

    def test_reserved_digest(self):
        self.add_rows('reserved'); self.compare('reserved')

    def test_applied_digest(self):
        self.add_rows('applied'); self.compare('applied')
        self.assertEqual(ledger._event(bytes.fromhex(VECTORS['begin']['event_bytes_hex']).decode()),VECTORS['begin']['event'])

    def test_canonical_bytes(self):
        v=VECTORS['canonical']; self.assertEqual(ledger._bytes(v['value']).hex(),v['business_utf8_hex'])
        self.assertEqual(ledger._frame(v['value']).hex(),v['frame_hex'])
        self.assertEqual(ledger._hash(v['value']),v['business_sha256'])
        self.assertEqual(ledger._parse(ledger._bytes(v['value'])),v['value'])
        keys=VECTORS['binary_keys']; self.assertEqual(sorted(keys['input'],key=lambda x:ledger._sort_key((x,))),keys['expected'])

    def test_invalid_json(self):
        for raw in (b'{"a":1,"a":1}',b'{"a":{"b":1,"b":2}}',b'{"a": 1}',b'"\\ud800"',b'NaN',b'1e999',b'9223372036854775808',b'\xff',b'\xef\xbb\xbf{}'):
            with self.subTest(raw=raw),self.assertRaises(BoundaryError): ledger._parse(raw)

    def test_invalid_event_fields(self):
        event=VECTORS['begin']['event']
        for changes in ({'format':True},{'ordinal':1.0},{'ordinal':0},{'ordinal':2**63},{'extra':None},{'prev_event_sha256':'X'*64},{'lifecycle_before':{}},{'account':'\ud800'}):
            with self.subTest(changes=changes),self.assertRaises(BoundaryError): ledger._event(ledger._bytes(dict(event,**changes)).decode())

    def test_changes(self):
        valid=dict(table='orders',key=['NV01','O1'],before=None,after=['NV01','O1'])
        ledger._changes([valid],'NV01')
        for bad in ([dict(valid,after=None)],[dict(valid,after=['NV02','O1'])],[dict(valid,before=valid['after'])],[valid,valid],
                    [dict(valid,key=['NV01',1])],[dict(valid,table='unknown')],[dict(valid,after=['NV01','O1',1])],
                    [dict(table='mock_box_tracking',key=['NV01','T1',True],before=None,after=['NV01','T1','W',1,1,'T','N','E'])]):
            with self.subTest(bad=bad),self.assertRaises(BoundaryError): ledger._changes(bad,'NV01')

    def test_chain_gaps_and_wrong_head(self):
        self.add_rows('applied')
        row=list(self.con.execute('SELECT * FROM operation_registry').fetchone())
        for change in ({'ordinal':2},{'prev_event_sha256':'0'*64}):
            event=dict(VECTORS['begin']['event'],**change); row[11]=ledger._bytes(event).decode(); row[12]=ledger._hash(event)
            with self.subTest(change=change),self.assertRaises(BoundaryError): ledger._chain([row],BINDING)

    def test_immutable(self):
        self.add_rows('applied')
        for sql in ('UPDATE operation_registry SET state=state','DELETE FROM operation_registry','INSERT OR REPLACE INTO operation_registry SELECT * FROM operation_registry','UPDATE audit_trail SET reason=reason','DELETE FROM audit_trail','INSERT OR REPLACE INTO audit_trail SELECT * FROM audit_trail','UPDATE persistent_binding SET pair_id=pair_id','DELETE FROM persistent_binding','INSERT OR REPLACE INTO persistent_binding SELECT * FROM persistent_binding'):
            with self.subTest(sql=sql),self.assertRaises(sqlite3.IntegrityError): self.con.execute(sql)
        self.compare('applied')

    def test_schema_and_temp_tamper(self):
        self.con.execute('CREATE TEMP TABLE extra(x)')
        with self.assertRaisesRegex(BoundaryError,'TEMP_SCHEMA'): ledger._physical_snapshot(self.sql,BINDING)
        self.con.execute('DROP TABLE extra'); self.con.execute('DROP TRIGGER audit_trail_v2_no_update')
        with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): ledger._physical_snapshot(self.sql,BINDING)

    def test_foreign_key_corruption(self):
        self.con.commit(); self.con.execute('PRAGMA foreign_keys=OFF')
        self.con.execute("INSERT INTO orders VALUES('NV01','O1')")
        with self.assertRaisesRegex(BoundaryError,'FOREIGN_KEY'): ledger._physical_snapshot(self.sql,BINDING)

    def test_binding_and_no_upgrade(self):
        old=_Binding('OPERATIONS','1'*32,'3'*64,'2'*32,2)
        for binding in (old,_OpsBindingV2('4'*32,'3'*64,'2'*32)):
            with self.assertRaises(BoundaryError): ledger._physical_snapshot(self.sql,binding)
        with self.assertRaises(BoundaryError): _verify_binding(self.sql,BINDING,'OPERATIONS')
        with self.assertRaises(BoundaryError): _snapshot(self.sql,persistent_binding=BINDING,allow_unresolved_refs=False)
        with self.assertRaises(BoundaryError): _Binding('OPERATIONS','1'*32,'3'*64,'2'*32,4)
        with self.assertRaisesRegex(BoundaryError,'NOT_EMPTY'): ledger._initialize_empty(self.sql,BINDING)
        self.compare('initial')

    def test_typed_rows(self):
        for row in (['NV01','T1','I1',True],['NV01','T1','I1',1.0],['NV01','T1','I1',2**63],['NV01','T1','I1','1'],[None,'T1','I1',1],['NV01','T1','\ud800',1]):
            with self.subTest(row=row),self.assertRaises(BoundaryError): ledger._row_key('shipment_items',row)
        self.assertEqual(ledger._row_key('shipment_items',['NV01','T1','I1',None]),('NV01','T1'))

    def test_physical_row_change_affects_digest(self):
        self.con.execute("INSERT INTO seller_accounts VALUES('NV01')")
        self.con.execute("INSERT INTO orders VALUES('NV01','O1')")
        self.assertNotEqual(ledger._physical_snapshot(self.sql,BINDING)[2],self.initial[2])

class LedgerExecutorTests(unittest.TestCase):
    def test_existing_executor_initializes_and_reads_private_schema(self):
        db=DisposableDatabase()
        self.addCleanup(db.cleanup)
        result=db._run(lambda sql:ledger._initialize_empty(sql,BINDING))
        self.assertTrue(result.ok,result)
        observed=db._run(lambda sql:ledger._physical_snapshot(sql,BINDING),read_only=True)
        self.assertTrue(observed.ok,observed)
        self.assertEqual(result.value,observed.value)
        self.assertEqual(observed.value[2],VECTORS['initial']['content_sha256'])

if __name__=='__main__': unittest.main()
