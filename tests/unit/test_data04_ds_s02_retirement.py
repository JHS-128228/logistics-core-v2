"""I4a1: capture-bound terminal retirement; synthetic pair only."""
import json, shutil, unittest
from dataclasses import replace
from datetime import timedelta
from copy import deepcopy
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture, _validate_binding
from logistics_core._ledger_replay import _validate_plan_fields
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import validate_transition
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_ds_s02_same_day as same
import test_data04_ds_s02_schema5 as foundation
import test_data04_day_start_i1b as fixture

class RetirementTests(unittest.TestCase):
    create=foundation.Schema5FoundationTests.create
    start=same.SameDayRunTests.start
    finish=same.SameDayRunTests.finish
    acquired=fixture.CaptureBindingTests.acquired

    def capture(self,tag,items,scope,offset=0):
        return _make_capture('NV01','SYN-RET-'+tag,self.acquired+timedelta(days=offset),scope,items)

    def apply(self,r,tag,c,e,scope,*,retire=False,pos=0):
        b=c.batch_for(scope,pos)
        return r.execute('finish_day_start_query','CMD_Q_'+tag,e,'EVIDENCE_'+tag,len(b.observations),batch=b,
            capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),expand_scope=True,retire_scope=retire)

    def prepare(self,r,*,extra=()):
        a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        c=obs('C',status='CANCELLED',remaining_quantity=0)
        ex=good(r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
        root=self.capture('FIRST',(b,c,*extra),('A','B','C',*(o.item_key for o in extra)))
        first=good(self.apply(r,'FIRST',root,ex,root.expected_items))
        self.assertEqual(first['after']['work'][0][6],'PARTIAL')
        run=self.start(r,'B',WorkKind.P,(b,),ex)
        self.finish(r,'B',run,(b,),ex,0)
        return a,b,c,first,root

    def resume(self,r,tag,work):
        return good(r.execute('resume','CMD_RES_'+tag,work))['after']['attempts'][-1][0]

    def detail(self,q):
        ex=q['after']['attempts'][-1][0]
        row=next(r for r in q['after']['order_domain']['order_coverage'] if r[1]==ex)
        return json.loads(row[7]),row[4:6]

    def test_terminal_retirement_after_partial_dispatch_and_cancel(self):
        ref=self.create()
        with pr._open_workflow(ref) as r:
            a,b,c,first,root=self.prepare(r)
            ex=self.resume(r,'NEXT',first['work']); source=self.capture('NEXT',(a,),('A',),1)
            bad=self.apply(r,'LEGACY',source,ex,('A',))
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'CAPTURE_SCOPE_CONFLICT')
            bad=self.apply(r,'SHRINK',source,ex,(),retire=True)
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'CAPTURE_SCOPE_CONFLICT')
            done=good(self.apply(r,'NEXT',source,ex,('A',),retire=True))
            self.assertEqual(self.detail(done),({'expected':['A'],'occurrences':[list(a.occurrence)],'outcomes':{'A':'PLANNED'},'master':self.detail(done)[0]['master'],'delivery_digest':self.detail(done)[0]['delivery_digest'],'acquisition_day':(DAY+timedelta(days=1)).isoformat()},[1,'SUCCESS']))
            self.assertEqual(done['work'],first['work'])
            self.assertEqual(self.detail(first)[0]['expected'],['A','B','C'])
            self.assertEqual(good(r.history('CMD_Q_FIRST')),first)
            self.assertEqual(len(done['after']['order_domain']['mock_box_tracking']),1)
            self.assertEqual({s[2]:s[3] for s in done['after']['order_domain']['shipments']},{'A':'OPEN','B':'MOCK_COMPLETED','C':'EXCLUDED'})
            repeat=self.apply(r,'NEXT',source,ex,('A',),retire=True)
            self.assertTrue(repeat.existing); self.assertEqual(good(repeat),done)
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
                plan=json.loads(con.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_Q_NEXT'").fetchone()[0])
            validate_transition(plan,done['before'],done['after'],done['work'])
            _validate_binding(plan['args'],{'CMD_Q_FIRST':(root,first['after']['attempts'][-1][0])},done['before']['order_domain'],[first['after']['attempts'][-1][0]])
            unmarked=deepcopy(plan); del unmarked['args']['retirement_contract']
            with self.assertRaises(ValueError): validate_transition(unmarked,done['before'],done['after'],done['work'])
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_NEXT')),done)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_current_source_and_unpaid_and_conflict_remain_required(self):
        ref=self.create(); d=obs('D',status='UNPAID')
        with pr._open_workflow(ref) as r:
            a,b,c,first,_=self.prepare(r,extra=(d,))
            ex=self.resume(r,'NEXT',first['work']); source=self.capture('NEXT',(a,),('A','B'),1)
            for tag,scope in [('SOURCE',('A','D')),('UNPAID',('A','B'))]:
                bad=self.apply(r,tag,source,ex,scope,retire=True)
                self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'CAPTURE_SCOPE_CONFLICT')
            part=good(self.apply(r,'NEXT',source,ex,('A','B','D'),retire=True))
            self.assertEqual(self.detail(part)[0]['outcomes'],{'A':'PLANNED','B':'MISSING','D':'MISSING'})
            ex=self.resume(r,'THIRD',first['work']); b2=replace(b,response_ref='CONFLICT',order_key='OTHER',version=2)
            a2=replace(a,response_ref='FRESH_A',version=2)
            source=self.capture('THIRD',(a2,b2,d),('A','B','D'),1)
            third=good(self.apply(r,'THIRD',source,ex,('A','B','D'),retire=True))
            self.assertEqual(self.detail(third)[0]['outcomes']['B'],'HOLD')
            ex=self.resume(r,'FOURTH',first['work']); source=self.capture('FOURTH',(a2,d),('A','D'),2)
            bad=self.apply(r,'DROP_CONFLICT',source,ex,('A','D'),retire=True)
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'CAPTURE_SCOPE_CONFLICT')
            fourth=good(self.apply(r,'FOURTH',source,ex,('A','B','D'),retire=True))
            self.assertEqual(self.detail(fourth)[0]['outcomes']['B'],'MISSING')
            self.assertEqual(fourth['after']['work'][0][6],'PARTIAL')
            self.assertEqual(good(r.history('CMD_Q_FIRST')),first)
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_Q_FOURTH')),fourth)

    def test_source_only_obligations_and_ack_loss(self):
        from unittest.mock import patch
        from logistics_core.database import _Sql, DbState
        import sqlite3
        ref=self.create(); a,c,d=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'ACD')
        with pr._open_workflow(ref) as r:
            ex=good(r.execute('begin','CMD_BEGIN','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            first=good(self.apply(r,'FIRST',self.capture('FIRST',(),('A',)),ex,('A',)))
            ex=self.resume(r,'SECOND',first['work']); root=self.capture('DEFERRED',(c,),('C','D'),1)
            b=root.batch_for(('A',),0)
            part=good(r.execute('finish_day_start_query','CMD_Q_DEFERRED',ex,'EVIDENCE_DEFERRED',0,batch=b,
                capture=json.loads(root.canonical),capture_sha256=root.sha256,as_of=root.acquired_at.isoformat(),expand_scope=True,prior_scope=True))
            self.assertEqual(self.detail(part)[0]['expected'],['A'])
            ex=self.resume(r,'THIRD',first['work']); source=self.capture('THIRD',(a,),('A',),2)
            bad=self.apply(r,'DROP_SOURCE',source,ex,('A',),retire=True)
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'CAPTURE_SCOPE_CONFLICT')
            third=good(self.apply(r,'THIRD',source,ex,('A','C','D'),retire=True))
            self.assertEqual(self.detail(third)[0]['outcomes'],{'A':'PLANNED','C':'MISSING','D':'MISSING'})
            ex=self.resume(r,'FINAL',first['work']); final=self.capture('FINAL',(a,c,d),('A','C','D'),3)
            fence=r._guard.fence; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kw):
                pending=fence.record['pending_intent']; ctx=fence._context
                if stmt=='COMMIT' and pending and pending['action']=='FINISH_DAY_START_QUERY' and pending['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    original(sql,stmt,*args); hits.append(pending['key']); raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            with patch.object(_Sql,'execute',execute):
                result=self.apply(r,'FINAL',final,ex,('A','C','D'),retire=True)
            done=good(result); self.assertEqual(hits,['CMD_Q_FINAL']); self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(self.detail(done)[1],[1,'SUCCESS'])
            self.assertEqual(good(r.history('CMD_Q_DEFERRED')),part)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_Q_FINAL')),done)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_native_sql_rollback_preserves_prior_scope_and_completed_rows(self):
        from contextlib import closing
        from unittest.mock import patch
        from logistics_core.database import _Sql
        import sqlite3
        ref=self.create(); original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=='INSERT INTO order_coverage VALUES(?,?,?,?,?,?,?,?)':
                try: return original(driver,statement.replace('order_coverage','no_such_coverage'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: hits.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                a,b,c,first,_=self.prepare(r)
                ex=self.resume(r,'NEXT',first['work']); source=self.capture('NEXT',(a,),('A',),1)
                with patch.object(_Sql,'_execute_cursor',fail):
                    self.apply(r,'FAIL',source,ex,('A',),retire=True)
        self.assertTrue(hits)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            rows=con.execute('SELECT execution,detail_json,state FROM order_coverage').fetchall()
            self.assertEqual(len(rows),1); self.assertEqual(rows[0][2],'PARTIAL')
            self.assertEqual(json.loads(rows[0][1])['expected'],['A','B','C'])
            self.assertEqual(con.execute('SELECT item_key,state FROM shipments ORDER BY item_key').fetchall(),[('B','MOCK_COMPLETED'),('C','EXCLUDED')])
            self.assertEqual(con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(1,))
            self.assertEqual(con.execute('SELECT state FROM work_executions WHERE work=?',(first['work'],)).fetchone(),('RUNNING',))
            self.assertEqual(con.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_Q_FAIL'").fetchone(),(0,))
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_marker_schema_and_shape(self):
        base={'execution':'','evidence':'','observed_count':0,'batch':{},'config':{},'capture':{},'capture_sha256':'','capture_command':None,'scope_union_contract':1,'retirement_contract':1}
        _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base},2,business_schema_version=5)
        _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|{'retirement_contract':2}},2,business_schema_version=5,new=True)
        with self.assertRaises((ValueError,BoundaryError)):
            _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base},2,business_schema_version=5,new=True)
        for v in (True,0,3,'1',None):
            with self.subTest(v=v),self.assertRaises((ValueError,BoundaryError)):
                _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|{'retirement_contract':v}},2,business_schema_version=5)
        with self.assertRaises((ValueError,BoundaryError)):
            _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base},2,business_schema_version=4)
        for changes in ({'capture_command':'CMD_OLD'},{'prior_scope_contract':1,'acquisition_day':'2026-01-01'},{'scope_union_contract':0}):
            with self.subTest(changes=changes),self.assertRaises((ValueError,BoundaryError)):
                _validate_plan_fields({'action':'FINISH_DAY_START_QUERY','args':base|changes},2,business_schema_version=5)
