"""§153-I1: explicit schema5 foundation; existing single-work admission stays.
No production DB, external API, migration or multi-Run business admission.
"""
from copy import deepcopy
from dataclasses import replace
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

from logistics_core import _ledger_v2 as fmt, _ledger_fence as lf
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core import _persistent_boundary as pb, _persistent_pair as pp
from logistics_core import _persistent_diagnosis as diag, _persistent_fence as pf
from logistics_core._persistent_schema import _OpsBindingV2
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql, DisposableDatabase
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_common_close_continuity as cc
import test_data04_day_start_i4 as i4
import test_data04_day_start_t2 as t2

ROOT=Path(__file__).resolve().parents[2]
BINDING=_OpsBindingV2('1'*32,'3'*64,'2'*32,2,5)


def canonical(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',', ':'),allow_nan=False).encode('utf8')


def expected_vector(version):
    # Independent transformation of approved historical initial records,
    # including already approved terminal-anchor overlay. No product DDL,
    # inventory or digest helpers are called to obtain the expected digest.
    v=json.loads((ROOT/'docs/qa/ledger_v0_2/GOLDEN_VECTORS.json').read_text(encoding='utf8'))
    records=deepcopy(v['initial']['records']); records[0][3]=version
    genesis=hashlib.sha256(canonical(['GENESIS','OPS_DELTA_V2','1'*32,'3'*64,'2'*32,1,version])).hexdigest()
    for r in records:
        if r[0]=='SCHEMA':
            if r[2]=='workflow_runtime_scope':
                r[4]='CREATE TABLE workflow_runtime_scope(singleton INTEGER PRIMARY KEY CHECK(singleton=1), receipt_sha256 TEXT NOT NULL, last_effect_json TEXT) STRICT'
            elif version==5 and r[2]=='one_active_run':
                r[2]='active_runs_by_session'; r[4]="CREATE INDEX active_runs_by_session ON close_runs(session) WHERE state='IN_PROGRESS'"
            elif version==5 and r[2]=='one_open_session':
                r[2]='open_sessions_by_account'; r[4]="CREATE INDEX open_sessions_by_account ON work_sessions(account) WHERE state='OPEN'"
            elif version==5 and r[2]=='persistent_binding': r[4]=r[4].replace('business_schema_version=4','business_schema_version=5')
        elif r[0]=='TABLE' and r[1]=='workflow_runtime_scope': r[2].append(['last_effect_json','TEXT',True])
        elif r[0]=='ROW' and r[1]=='workflow_runtime_scope': r[3].append(None)
        elif r[0]=='ROW' and r[1]=='persistent_binding': r[3][-1]=version
        elif r[0]=='END': r[2]=genesis
    records[1:74]=sorted(records[1:74],key=lambda r:(r[1],r[2]))
    chunks=[canonical(r) for r in records]
    digest=hashlib.sha256(b''.join(len(r).to_bytes(8,'big')+r for r in chunks)).hexdigest()
    return digest,genesis,tuple(v['initial']['counts']),tuple(tuple(r[1:]) for r in records[1:74])


class Schema5FormatTests(unittest.TestCase):
    def test_independent_initial_vectors_and_exact_inventory(self):
        old=json.loads((ROOT/'docs/qa/ledger_terminal_anchor_proposal/TERMINAL_ANCHOR_VECTORS.json').read_text(encoding='utf8'))['vectors']['initial']['content_sha256']
        self.assertEqual(expected_vector(4)[0],old)
        for version in (4,5):
            with self.subTest(version=version), closing(sqlite3.connect(':memory:')) as con:
                con.execute('PRAGMA foreign_keys=ON'); con.execute('BEGIN')
                sql=_Sql(con,[]); binding=replace(BINDING,business_schema_version=version)
                digest,genesis,counts,objects=expected_vector(version)
                self.assertEqual(fmt._initialize_empty(sql,binding),(binding.logical_identity,1,digest,counts))
                self.assertEqual(fmt._genesis(binding),genesis)
                self.assertEqual(tuple(con.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name')),objects)
                self.assertEqual(con.execute('SELECT business_schema_version FROM persistent_binding').fetchall(),[(version,)])
                with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'):
                    fmt._physical_snapshot(sql,replace(binding,business_schema_version=9-version))
                self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
                self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_schema5_wrong_index_and_nonempty_reinit_rejected(self):
        with closing(sqlite3.connect(':memory:')) as con:
            con.execute('PRAGMA foreign_keys=ON'); con.execute('BEGIN'); sql=_Sql(con,[])
            fmt._initialize_empty(sql,BINDING)
            with self.assertRaisesRegex(BoundaryError,'NOT_EMPTY'): fmt._initialize_empty(sql,BINDING)
            con.execute('DROP INDEX active_runs_by_session')
            with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): fmt._physical_snapshot(sql,BINDING)
            con.execute("CREATE UNIQUE INDEX active_runs_by_session ON close_runs(session) WHERE state='IN_PROGRESS'")
            with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): fmt._physical_snapshot(sql,BINDING)
        with self.assertRaises(BoundaryError): replace(BINDING,input_limit_version=1)
        for bad in (True,4.0,5.0,6,'5',None):
            with self.subTest(bad=bad),self.assertRaises(BoundaryError): replace(BINDING,business_schema_version=bad)


class Schema5FoundationTests(unittest.TestCase):
    def create(self):
        ref=pr._create_pair_schema5(('NV01','NV02'),contract_id=1,limits=PlanningLimits(None,None,None))
        self.addCleanup(shutil.rmtree,ref.path)
        m=pr._PersistentMasterManager(ref)
        def write(action,n,**kw):
            return good(m.execute(action,change_id=f'CC-{n}',actor_ref='TEST',reason='SYNTHETIC',**kw))
        i=write('register_item',1,item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=4).entity_id
        write('register_product',2,product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))
        return ref

    query=cc.CommonCloseContinuityTests.query
    close=cc.CommonCloseContinuityTests.close

    def test_existing_q_two_p_f_reopen(self):
        # Exercise original actual workflow fixture with only factory replaced.
        cc.CommonCloseContinuityTests.test_two_partial_then_final_new_orders_and_reopen(self)

    def test_explicit_factory_config_fence_backup_and_diagnosis(self):
        ref=self.create(); desc=pb._read_file(ref.path/pp._DESCRIPTOR)
        self.assertEqual((desc['descriptor_version'],desc['master']['business_schema_version'],desc['operations']['business_schema_version']),(2,3,5))
        self.assertEqual(ref.prepared.operations_schema_version,5)
        raw=pr._open_config(ref); self.assertEqual(pr._load_open_config(raw),ref)
        before={str(p.relative_to(ref.path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ref.path.rglob('*') if p.is_file()}
        with patch.object(DisposableDatabase,'_run',side_effect=AssertionError('SQL forbidden')):
            for bad in (4,5.0,True,6):
                with self.subTest(bad=bad),self.assertRaises(BoundaryError):
                    pr._load_open_config(pb._canonical(dict(json.loads(raw),operations_schema_version=bad)))
        self.assertEqual(pb._read_file(ref.path/pf._NAMES['OPERATIONS'])['business_schema_version'],5)
        for role in ('MASTER','OPERATIONS'):
            d=diag._diagnose_pending(ref,role);self.assertFalse(d.authority); self.assertEqual(d.outcome,'NO_PENDING_METADATA')
        cap=backup._capture_pair(ref);self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        cand=backup._inactive_candidate(cap);self.addCleanup(shutil.rmtree,cand.path)
        self.assertEqual(backup._verify_capture(cand)['version'],2)
        self.assertEqual({str(p.relative_to(ref.path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in ref.path.rglob('*') if p.is_file()},before)
        old=pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(None,None,None),input_limit_version=2); self.addCleanup(shutil.rmtree,old.path)
        with self.assertRaises(BoundaryError): pr._load_open_config(pb._canonical(dict(json.loads(pr._open_config(old)),operations_schema_version=5)))

    def test_schema5_same_day_admission_and_account_isolation(self):
        ref=self.create(); a,b=obs('A'),obs('B')
        with pr._open_workflow(ref) as r:
            e=self.query(r,'FIRST',(a,b),0)
            targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
            first=good(r.execute('start_close','CMD_FIRST','NV01',DAY,WorkKind.P,(targets['A'],),e,'EVIDENCE_FIRST'))
            blocked=r.execute('begin','CMD_BLOCK','NV01',DAY,WorkKind.Q)
            self.assertFalse(blocked.ok)
            paused=good(r.execute('pause','CMD_PAUSE',first['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
            second=good(r.execute('start_close','CMD_OTHER_RUN','NV01',DAY,WorkKind.P,(targets['B'],),e,'EVIDENCE_OTHER'))
            self.assertNotEqual(second['work'],first['work'])
            self.assertEqual(second['after']['run'][0][3],'IN_PROGRESS')
            good(r.execute('pause','CMD_PAUSE_OTHER',second['after']['attempts'][0][0],'EVIDENCE_PAUSE'))
            # I3 tests exercise cross-day admission separately; the
            # foundation fixture keeps its original day and owners.
            self.assertEqual(good(r.history('CMD_PAUSE')),paused)
            self.assertEqual(good(r.history('CMD_FIRST')),first)
            good(r.execute('begin','CMD_ACCOUNT2','NV02',DAY,WorkKind.Q))
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_FIRST')),first)
            self.assertFalse(good(r.order_view('NV01'))['mock_box_tracking'])

    def test_schema5_i5_query_and_housekeeping_actual_commit_ack_loss(self):
        # S153-B3-4H-T01: the original schema4 SWITCH scenario remains
        # unchanged in t2. I5 uses two distinct applied commands instead.
        from logistics_core.database import DbState
        ref=self._setup_prior(); original=_Sql.execute; hits={}; results={}; calls=[]
        capture=t2.capture('ACK')
        actions={'FINISH_DAY_START_QUERY':'finish_day_start_query','CLOSE_PRIOR_SESSION':'close_prior_session'}
        with pr._open_workflow(ref) as r:
            fence=r._guard.fence
            def execute(sql,stmt,*a,**kw):
                pending=fence.record['pending_intent'];ctx=fence._context
                if (stmt=='COMMIT' and pending and pending['stage']=='APPLY' and pending['action'] in actions
                        and ctx is not None and sql is ctx.witness._sql and pending['action'] not in hits):
                    result=original(sql,stmt,*a,**kw)
                    hits[pending['action']]=pending['key']
                    raise sqlite3.OperationalError('SYNTHETIC I5 COMMIT ACK LOSS')
                return original(sql,stmt,*a,**kw)
            command=r.execute
            def record(name,*a,**kw):
                result=command(name,*a,**kw)
                if name in actions.values(): results.setdefault(name,[]).append(result)
                return result
            def provider(*args): calls.append(args);return capture
            with patch.object(_Sql,'execute',execute),patch.object(r,'execute',record):
                opened=t2.day(r,provider)
            self.assertEqual(opened.status,'OPENED',opened);self.assertEqual(len(calls),1)
            self.assertEqual(set(hits),set(actions));self.assertEqual(set(results),set(actions.values()))
            self.assertEqual(len(set(hits.values())),2)
            receipts={}
            for action,name in actions.items():
                self.assertEqual(len(results[name]),1)
                result=results[name][0]
                self.assertTrue(result.ok and result.observation_only,result)
                self.assertEqual(result.reconciliation.state,DbState.APPLIED)
                receipts[action]=good(r.history(hits[action]))
                self.assertEqual(receipts[action],result.value)
            self.assertEqual(receipts['FINISH_DAY_START_QUERY']['after']['session'][0][3],'OPEN')
            self.assertEqual(receipts['CLOSE_PRIOR_SESSION']['after']['session'][0][3],'CLOSED')
            view=good(r._day_start_view('NV01'))
            self.assertEqual([x[3] for x in view['sessions']],['CLOSED','OPEN'])
        with pr._open_workflow(ref) as r:
            for action,key in hits.items():self.assertEqual(good(r.history(key)),receipts[action])
            self.assertEqual(t2.day(r,lambda *a:self.fail('unexpected fetch')).status,'ALREADY_OPEN')
            self.assertEqual(good(r._day_start_view('NV01')),view)
        archive=backup._capture_pair(ref);self.addCleanup(shutil.rmtree,archive.path)
        manifest=backup._verify_capture(archive);self.assertEqual(manifest['version'],2)
        candidate=backup._inactive_candidate(archive);self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['databases'],manifest['databases'])

    def _setup_prior(self):
        ref=self.create()
        with pr._open_workflow(ref) as r:
            i4.DayStartControlTests.query(self,r,'FIRST',(obs('A'),),0)
        return ref

    acquired=i4.DayStartControlTests.acquired
