"""F01 A1: actual SQLite physical storage and original request commitments.

This is not a managed Q or a successful F01 repair. No live authority admission.
"""
from dataclasses import replace
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
import unittest

from logistics_core import _ledger_v2 as fmt, _ledger_mutation as mut, _ledger_replay as replay, _persistent_pair as pp
from logistics_core._persistent_schema import _OpsBindingSchema7Candidate, _OpsBindingSchema6Candidate, _verify_ops_v2_binding
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql
from logistics_core.channel_reads import NaverReads, CoupangReads, Response, TransportError
from logistics_core._channel_acquisition import _request_key,_attempt_key,_declaration,_plan,read_scope
from logistics_core._channel_provenance import encode_provenance,verify_provenance
from logistics_core._day_start_capture import _QueryReadContextV2
from logistics_core.operation_store import _canonical
from logistics_core.identifiers import make_request_code,make_attempt_code
from logistics_core.order_resolution import PlanningLimits
from test_data04_b3_schema6_physical import independent_initial,canonical

B=_OpsBindingSchema7Candidate('1'*32,'3'*64,'2'*32)
OLD=_OpsBindingSchema6Candidate('1'*32,'3'*64,'2'*32)
NOW=datetime(2026,12,11,1,tzinfo=timezone.utc)
EX='NV01-20261211-Q01-E01'
WORK=EX.rsplit('-',1)[0]
CODE=make_attempt_code(make_request_code(EX,1),1)


def sample(status=200,body=b'{"data":{"count":2,"lastChangeStatuses":[{"orderId":"700","productOrderId":"901"},{"orderId":"700","productOrderId":"902"}]}}'):
    scope=read_scope('NV01','NV_CHANGED',lower=NOW-timedelta(hours=1),upper=NOW)
    plan,_=_plan('NV01',(scope,),_QueryReadContextV2('NV01',0,(),(),(),()),NOW)
    declaration=_declaration(plan,(),cutoff=NOW)
    result=NaverReads('NV01',lambda req:Response(status,body,NOW+timedelta(seconds=1))).changed(scope.lower,scope.upper)
    a=result.attempts[0]; rkey=_request_key(a.request); akey=_attempt_key('R00001',0,rkey,a.response)
    text=encode_provenance(declaration,'R00001',0,a.request,a.response)
    return declaration,a,rkey,akey,text


class ProvenanceTests(unittest.TestCase):
    def test_reader_generated_typed_request_and_actual_ids(self):
        decl,a,rkey,akey,text=sample()
        request,response=verify_provenance(text,EX,decl,rkey,akey,a.response.body)
        self.assertEqual((request,response),(a.request,a.response))
        self.assertIs(type(dict(request.params)['limitCount']),int)
        # Existing reader sees the same actual discovery, not manufactured IDs.
        result=NaverReads('NV01',lambda q:response if q==request else self.fail('request mismatch')).changed(NOW-timedelta(hours=1),NOW)
        self.assertEqual([s.id for s in result.sources if s.kind=='NV_PRODUCT_ORDER'],['901','902'])

    def test_status_clock_index_partition_and_request_mutation(self):
        decl,a,rkey,akey,text=sample()
        changes={'status':503,'received_at':(NOW+timedelta(seconds=2)).isoformat(),'index':1,'partition_id':'R00002','declaration_sha256':'f'*64}
        for k,v in changes.items():
            with self.subTest(k=k):
                d=json.loads(text);d[k]=v
                with self.assertRaises(ValueError): verify_provenance(_canonical(d),EX,decl,rkey,akey,a.response.body)
        d=json.loads(text);d['request']['params'].reverse()
        with self.assertRaises(ValueError):verify_provenance(_canonical(d),EX,decl,rkey,akey,a.response.body)
        with self.assertRaises(ValueError):verify_provenance(text,EX,decl,rkey,akey,b'wrong')
        with self.assertRaises(ValueError):verify_provenance(text,EX.replace('NV01','NV02'),decl,rkey,akey,a.response.body)

    def test_http_error_not_success_and_no_response_not_encoded(self):
        decl,a,rkey,akey,text=sample(503,b'{}')
        request,response=verify_provenance(text,EX,decl,rkey,akey,a.response.body)
        self.assertEqual(response.status,503)
        with self.assertRaises(ValueError):encode_provenance(decl,'R00001',0,request,None)
        result=NaverReads('NV01',lambda _:response).changed(NOW-timedelta(hours=1),NOW)
        self.assertFalse(result.collection_complete);self.assertFalse(result.sources)

    def test_unknown_fields_credentials_mutation_noncanonical(self):
        decl,a,_,_,text=sample()
        for request in (replace(a.request,params=a.request.params+(('access_token','SYNTHETIC'),)),
                        replace(a.request,method='PATCH'),replace(a.request,url=a.request.url+'?token=SYNTHETIC')):
            with self.assertRaises(ValueError):encode_provenance(decl,'R00001',0,request,a.response)
        d=json.loads(text);d['headers']={}
        with self.assertRaises(ValueError):verify_provenance(_canonical(d),EX,decl,'','',a.response.body)
        with self.assertRaises(ValueError):verify_provenance(' '+text,EX,decl,'','',a.response.body)

    def test_cp_canonical_vendor_and_cursor(self):
        lower=NOW.astimezone(timezone(timedelta(hours=9))).replace(hour=0,minute=0).astimezone(timezone.utc)
        scope=read_scope('CP01','CP_LIST_ACCEPT',lower=lower,upper=lower+timedelta(days=1))
        plan,_=_plan('CP01',(scope,),_QueryReadContextV2('CP01',0,(),(),(),()),NOW)
        decl=_declaration(plan,(),cutoff=NOW)
        bodies=iter((b'{"code":200,"data":[],"nextToken":"SYN-CURSOR"}',b'{"code":200,"data":[],"nextToken":""}'))
        result=CoupangReads('CP01','SYNTHETIC',lambda req:Response(200,next(bodies),NOW)).orders(NOW.date(),NOW.date(),'ACCEPT')
        for n,a in enumerate(result.attempts):
            text=encode_provenance(decl,'R00001',n,a.request,a.response)
            rkey=_request_key(a.request);akey=_attempt_key('R00001',n,rkey,a.response)
            self.assertEqual(verify_provenance(text,EX.replace('NV01','CP01'),decl,rkey,akey,a.response.body),(a.request,a.response))
        self.assertEqual(dict(result.attempts[1].request.params)['nextToken'],'SYN-CURSOR')


class PhysicalTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:');self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON');self.con.execute('BEGIN');self.sql=_Sql(self.con,[])
        self.initial=fmt._initialize_empty(self.sql,B)

    def seed(self):
        # A minimal physical fixture only; no fabricated semantic receipt.
        self.con.execute("INSERT INTO seller_accounts VALUES ('NV01')")
        self.con.execute("INSERT INTO business_days VALUES ('2026-12-11')")
        self.con.execute("INSERT INTO work_executions VALUES(?,?,?,?,?,NULL,'RUNNING',NULL)",(WORK,'NV01','2026-12-11','Q',1))
        self.con.execute("INSERT INTO execution_attempts VALUES(?,?,1,'RUNNING',NULL)",(EX,WORK))

    def stage(self,stage,statement,params):
        expected=mut._ExpectedSql(self.sql,B,mut._inventory(self.sql,B),artifact_stage=stage)
        self.assertEqual(expected.execute(statement,params)[1],1)
        return expected.seal()

    def reserve(self):
        self.seed();decl,a,rkey,akey,text=sample()
        self.stage('RAW_RESERVE',mut._RAW_RESERVE7,(EX,rkey,akey,1,1,CODE,text))
        return decl,a,rkey,akey,text

    def test_initial_independent_vector_and_old_format_rejected(self):
        records=independent_initial(); records[0][3]=7
        for r in records:
            if r[:3]==['SCHEMA','table','persistent_binding']:r[4]=r[4].replace('business_schema_version=6','business_schema_version=7')
            if r[:3]==['SCHEMA','table','request_attempts']:r[4]=r[4].replace('file_identity TEXT,\n','file_identity TEXT,\n        provenance_json TEXT,\n')
            if r[:2]==['TABLE','request_attempts']:r[2].append(['provenance_json','TEXT',True])
            if r[:2]==['ROW','persistent_binding']:r[3][-1]=7
            if r[0]=='END':r[2]=hashlib.sha256(canonical(['GENESIS','OPS_DELTA_V2','1'*32,'3'*64,'2'*32,1,7])).hexdigest()
        frames=[canonical(r) for r in records]
        self.assertEqual(self.initial[2],hashlib.sha256(b''.join(len(r).to_bytes(8,'big')+r for r in frames)).hexdigest())
        self.assertEqual(self.initial,fmt._empty_snapshot(B))
        self.assertEqual(len(self.con.execute('PRAGMA table_info(request_attempts)').fetchall()),13)
        with self.assertRaises(BoundaryError):fmt._physical_snapshot(self.sql,OLD)

    def test_reserve_pending_stored_metadata_immutable(self):
        decl,a,rkey,akey,text=self.reserve();reserved=fmt._physical_snapshot(self.sql,B)
        digest=hashlib.sha256(a.response.body).hexdigest()
        self.stage('RAW_PENDING',mut._ARTIFACT_STAGES['RAW_PENDING'],(digest,len(a.response.body),'ORIGINAL','SYN_REF',CODE))
        self.stage('RAW_STORED',mut._ARTIFACT_STAGES['RAW_STORED'],('[1,2]',CODE))
        row=self.con.execute('SELECT * FROM request_attempts').fetchone()
        self.assertEqual(row[6],'STORED');self.assertEqual(row[12],text)
        self.assertNotEqual(fmt._physical_snapshot(self.sql,B),reserved)
        self.assertEqual(verify_provenance(row[12],row[0],decl,row[1],row[2],a.response.body),(a.request,a.response))
        # Direct mutation is not admitted by the expected-row stage adapter.
        check=mut._ExpectedSql(self.sql,B,mut._inventory(self.sql,B),artifact_stage='RAW_PENDING')
        with self.assertRaises(BoundaryError):check.execute('UPDATE request_attempts SET provenance_json=NULL')
        self.assertEqual(self.con.execute('SELECT provenance_json FROM request_attempts').fetchone(),(text,))
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_corrupted_status_rejected_in_physical_snapshot(self):
        _,a,_,_,text=self.reserve()
        self.stage('RAW_PENDING',mut._ARTIFACT_STAGES['RAW_PENDING'],(hashlib.sha256(a.response.body).hexdigest(),len(a.response.body),'ORIGINAL','SYN_REF',CODE))
        d=json.loads(text);d['status']=503
        self.con.execute('UPDATE request_attempts SET provenance_json=?',(_canonical(d),))
        with self.assertRaisesRegex(BoundaryError,'PROVENANCE_MISMATCH'):fmt._physical_snapshot(self.sql,B)

    def test_legacy_reserve_sql_not_admitted_in_new_format(self):
        self.seed();_,a,rkey,akey,text=sample()
        adapter=mut._ExpectedSql(self.sql,B,mut._inventory(self.sql,B),artifact_stage='RAW_RESERVE')
        with self.assertRaisesRegex(BoundaryError,'ARTIFACT_MUTATION_SCOPE'):
            adapter.execute(mut._ARTIFACT_STAGES['RAW_RESERVE'],(EX,rkey,akey,1,1,CODE))
        self.assertFalse(self.con.execute('SELECT * FROM request_attempts').fetchall())

    def test_no_live_or_semantic_admission(self):
        with self.assertRaises(BoundaryError):_verify_ops_v2_binding(self.sql,B)
        with self.assertRaises(BoundaryError):replay._full_replay(self.sql,B,('NV01',),allow_unresolved_workflow=True,allow_unresolved_refs=True)
        with self.assertRaises(BoundaryError):pp._initialize_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100),_finish=lambda *a:None,_schema=7,input_limit_version=2)

    def test_file_backed_commit_and_reopen(self):
        decl,a,rkey,akey,text=self.reserve()
        self.stage('RAW_PENDING',mut._ARTIFACT_STAGES['RAW_PENDING'],(hashlib.sha256(a.response.body).hexdigest(),len(a.response.body),'ORIGINAL','SYN_REF',CODE))
        self.stage('RAW_STORED',mut._ARTIFACT_STAGES['RAW_STORED'],('[1,2]',CODE))
        self.con.commit()
        expected=fmt._physical_snapshot(self.sql,B)
        # SQLite copy and subsequent independent connection. This is NOT the
        # application's strict artifact backup/restore or authority replay.
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'physical.db'
            copy=sqlite3.connect(path)
            try: self.con.backup(copy)
            finally: copy.close()
            db=sqlite3.connect(path)
            try:
                db.execute('PRAGMA foreign_keys=ON')
                db.execute('BEGIN')
                self.assertEqual(fmt._physical_snapshot(_Sql(db,[]),B),expected)
                row=db.execute('SELECT * FROM request_attempts').fetchone()
                self.assertEqual(row[12],text)
                self.assertEqual(verify_provenance(row[12],row[0],decl,row[1],row[2],a.response.body),(a.request,a.response))
                # New valid hash does not make a rewrite equal to the original
                # independently fixed expected inventory/physical commitment.
                d=json.loads(text); d['status']=503
                response=replace(a.response,status=503)
                newkey=_attempt_key('R00001',0,rkey,response)
                db.execute('UPDATE request_attempts SET provenance_json=?,attempt_key=?',(_canonical(d),newkey))
                self.assertNotEqual(fmt._physical_snapshot(_Sql(db,[]),B),expected)
                with self.assertRaises(ValueError):verify_provenance(_canonical(d),EX,decl,rkey,akey,a.response.body)
                db.rollback()
                self.assertEqual(fmt._physical_snapshot(_Sql(db,[]),B),expected)
            finally: db.close()
