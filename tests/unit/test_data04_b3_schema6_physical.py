"""B3-2 physical format tests. No semantic replay or live authority for schema6."""
from copy import deepcopy
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unittest

from logistics_core import _ledger_v2 as fmt, _ledger_replay as replay, _persistent_pair as pp, _ledger_fence as fence
from logistics_core._persistent_schema import _OpsBindingV2, _OpsBindingSchema6Candidate, _verify_ops_v2_binding
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from test_data04_ledger_v2_format import VECTORS

ROOT = Path(__file__).resolve().parents[2]
B = _OpsBindingSchema6Candidate('1'*32,'3'*64,'2'*32)
OLD = _OpsBindingV2('1'*32,'3'*64,'2'*32,2,5)


def canonical(v):
    return json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def independent_initial():
    """Historical independent vector + approved R5 DDL, not runtime inventory."""
    records = deepcopy(VECTORS['initial']['records'])
    records[0][3]=6; records[0][-1]=74
    proposal=(ROOT/'docs/qa/phase_b2_r5/ORDER_DDL_SCHEMA6_PROPOSAL.sql').read_text()
    changes={n:re.search(r'CREATE TABLE '+n+r'\(.*?\) STRICT;',proposal,re.S).group()[:-1] for n in ('order_items','shipments','shipment_items')}
    schema=[]; tail=[]
    for r in records[1:]:
        if r[0]=='SCHEMA':
            if r[2]=='workflow_runtime_scope': r[4]='CREATE TABLE workflow_runtime_scope(singleton INTEGER PRIMARY KEY CHECK(singleton=1), receipt_sha256 TEXT NOT NULL, last_effect_json TEXT) STRICT'
            elif r[2]=='one_active_run': r[2]='active_runs_by_session'; r[4]="CREATE INDEX active_runs_by_session ON close_runs(session) WHERE state='IN_PROGRESS'"
            elif r[2]=='one_open_session': r[2]='open_sessions_by_account'; r[4]="CREATE INDEX open_sessions_by_account ON work_sessions(account) WHERE state='OPEN'"
            elif r[2]=='persistent_binding': r[4]=r[4].replace('business_schema_version=4','business_schema_version=6')
            elif r[2] in changes: r[4]=changes[r[2]]
            schema.append(r); continue
        if r[:2]==['TABLE','workflow_runtime_scope']: r[2].append(['last_effect_json','TEXT',True])
        elif r[:2]==['TABLE','shipments']: r[2][2:3]=[['order_key','TEXT',False],['external_delivery_key','TEXT',False]]
        elif r[:2]==['TABLE','shipment_items']: r[2].append(['order_key','TEXT',False]); r[3].append('item_key')
        elif r[:2]==['ROW','workflow_runtime_scope']: r[3].append(None)
        elif r[:2]==['ROW','persistent_binding']: r[3][-1]=6
        elif r[0]=='END': r[2]=hashlib.sha256(canonical(['GENESIS','OPS_DELTA_V2','1'*32,'3'*64,'2'*32,1,6])).hexdigest()
        tail.append(r)
    schema.append(['SCHEMA','index','sqlite_autoindex_order_items_2','order_items',None])
    return [records[0],*sorted(schema,key=lambda r:(r[1],r[2])),*tail]


class Schema6PhysicalTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:'); self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON'); self.con.execute('BEGIN'); self.sql=_Sql(self.con,[])
        self.initial=fmt._initialize_empty(self.sql,B)

    def test_independent_initial_vector(self):
        records=independent_initial()
        frames=[canonical(r) for r in records]
        digest=hashlib.sha256(b''.join(len(r).to_bytes(8,'big')+r for r in frames)).hexdigest()
        self.assertEqual(self.initial,(B.logical_identity,1,digest,tuple(VECTORS['initial']['counts'])))
        self.assertEqual(fmt._empty_snapshot(B),self.initial)
        self.assertEqual(fmt._genesis(B),records[-1][2])
        self.assertEqual(tuple(self.con.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name')),tuple(tuple(r[1:]) for r in records if r[0]=='SCHEMA'))

    def test_multirow_digest_and_rollback(self):
        self.con.execute("INSERT INTO seller_accounts VALUES ('CP01')")
        self.con.execute("INSERT INTO orders VALUES ('CP01','O1')")
        for item in ('B','A'):
            self.con.execute('INSERT INTO order_items VALUES (?,?,?,?,NULL)',('CP01',item,'O1','{}'))
        self.con.execute("INSERT INTO shipments(account,target,order_key,external_delivery_key,state,reason) VALUES ('CP01','D1','O1','001','OPEN','SYN')")
        for item,qty in (('B',0),('A',2)):
            self.con.execute('INSERT INTO shipment_items VALUES (?,?,?,?,?)',('CP01','D1',item,qty,'O1'))
        a=fmt._physical_snapshot(self.sql,B)
        self.assertNotEqual(a,self.initial)
        self.con.execute('SAVEPOINT qty'); self.con.execute("UPDATE shipment_items SET quantity=NULL WHERE item_key='B'")
        self.assertNotEqual(fmt._physical_snapshot(self.sql,B),a)
        self.con.execute('ROLLBACK TO qty'); self.con.execute('RELEASE qty')
        self.assertEqual(fmt._physical_snapshot(self.sql,B),a)
        self.con.execute('DELETE FROM shipment_items')
        self.con.executemany('INSERT INTO shipment_items VALUES (?,?,?,?,?)',[('CP01','D1','A',2,'O1'),('CP01','D1','B',0,'O1')])
        self.assertEqual(fmt._physical_snapshot(self.sql,B),a)

    def test_cross_schema_and_reinit_rejected(self):
        with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): fmt._physical_snapshot(self.sql,OLD)
        with self.assertRaisesRegex(BoundaryError,'NOT_EMPTY'): fmt._initialize_empty(self.sql,B)
        with self.assertRaises(BoundaryError): replace(OLD,business_schema_version=6)
        with self.assertRaises(BoundaryError): replace(B,business_schema_version=5)
        with self.assertRaises(BoundaryError): replace(B,input_limit_version=1)
        self.assertEqual(fmt._physical_snapshot(self.sql,B),self.initial)

    def test_inventory_tamper(self):
        self.con.execute('DROP INDEX active_runs_by_session')
        with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): fmt._physical_snapshot(self.sql,B)

    def test_foreign_keys_detected(self):
        # In a separate connection, deliberately corrupt by disabling FK checks.
        self.con.commit(); self.con.execute('PRAGMA foreign_keys=OFF')
        self.con.execute("INSERT INTO shipment_items VALUES ('CP01','D1','A',2,'O1')")
        with self.assertRaisesRegex(BoundaryError,'FOREIGN_KEY'): fmt._physical_snapshot(self.sql,B)

    def test_binding_is_immutable(self):
        for sql in ('UPDATE persistent_binding SET business_schema_version=5','DELETE FROM persistent_binding'):
            with self.subTest(sql=sql),self.assertRaises(sqlite3.IntegrityError): self.con.execute(sql)
        with self.assertRaisesRegex(BoundaryError,'BINDING_MISMATCH'): fmt._physical_snapshot(self.sql,replace(B,descriptor_sha256='4'*64))

    def test_delta_key_and_order(self):
        def ch(item,qty): return dict(table='shipment_items',key=['CP01','D1',item],before=None,after=['CP01','D1',item,qty,'O1'])
        a,b=ch('A',2),ch('B',0)
        fmt._changes([a,b],'CP01',schema_version=6)
        for bad in ([b,a],[a,a],[dict(a,key=['CP01','D1'])],[dict(a,after=['CP01','D1','A',True,'O1'])]):
            with self.subTest(bad=bad),self.assertRaises(BoundaryError): fmt._changes(bad,'CP01',schema_version=6)
        with self.assertRaises(BoundaryError): fmt._changes([a,b],'CP01',schema_version=5)

    def test_event_chain_schema_binding(self):
        event=deepcopy(VECTORS['begin']['event']); event['account']='CP01'
        event['changes']=[dict(table='shipment_items',key=['CP01','D1','A'],before=None,after=['CP01','D1','A',2,'O1'])]
        event['prev_event_sha256']=fmt._genesis(B)
        raw=canonical(event); digest=hashlib.sha256(raw).hexdigest()
        row=[event['operation_id'],event['work'],event['command_key'],None,'WORKFLOW_TRANSITION',1,None,event['plan_sha256'],'APPLIED',None,None,raw.decode(),digest]
        self.assertEqual(fmt._chain([row],B),(1,digest))
        with self.assertRaises(BoundaryError): fmt._chain([row],OLD)
        row[-1]='0'*64
        with self.assertRaises(BoundaryError): fmt._chain([row],B)

    def test_semantic_and_runtime_admission_not_enabled(self):
        with self.assertRaisesRegex(BoundaryError,'REPLAY_BINDING_UNSUPPORTED'):
            replay._full_replay(self.sql,B,('NV01',),allow_unresolved_workflow=True,allow_unresolved_refs=True)
        with self.assertRaises(BoundaryError): _verify_ops_v2_binding(self.sql,B)
        with self.assertRaises(BoundaryError): fence._initial_record(B,self.initial[2])
        with self.assertRaises(BoundaryError): pp._initialize_pair(('NV01',),contract_id=1,limits=None,_finish=None,_schema=6,input_limit_version=2)

if __name__=='__main__': unittest.main()
