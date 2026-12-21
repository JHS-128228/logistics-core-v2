"""I3: real synthetic pair; no network or real external effect assertions."""
from contextlib import closing
from datetime import timedelta
from dataclasses import replace
import json, sqlite3, unittest
from logistics_core import _persistent_runtime as pr
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core._ledger_replay import _logical_records
from logistics_core.operation_store import _canonical, _digest
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import QueryBatch, MockBox
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_ds_s02_same_day as same
import test_data04_ds_s02_schema5 as foundation

NEXT=DAY+timedelta(days=1)
class CrossDayTests(unittest.TestCase):
    create=foundation.Schema5FoundationTests.create
    query=foundation.Schema5FoundationTests.query
    start=same.SameDayRunTests.start
    finish=same.SameDayRunTests.finish
    pause=same.SameDayRunTests.pause

    def query_day(self,r,label,day,items,pos,expected=None):
        b=good(r.execute('begin','CMD_Q_'+label,'NV01',day,WorkKind.Q)); ex=b['after']['attempts'][-1][0]
        f=good(r.execute('finish_query_cycle','CMD_QE_'+label,ex,'EVIDENCE_QUERY',len(items),batch=QueryBatch(pos,pos+1,tuple(o.item_key for o in items) if expected is None else expected,items)))
        return ex,f

    def start_day(self,r,label,day,kind,items,q):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        return good(r.execute('start_close','CMD_START_'+label,'NV01',day,kind,tuple(targets[o.item_key] for o in items),q,'EVIDENCE_START'))

    def test_multi_day_normal_run_and_safe_prior_rollover(self):
        ref=self.create(); a,b,c=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'ABC')
        a2=replace(a,response_ref='SECOND_A',version=2)
        a3=replace(a,response_ref='THIRD_A',version=3)
        with pr._open_workflow(ref) as r:
            q=self.query(r,'OLD',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); pa=self.pause(r,'A',ra)
            q2,f2=self.query_day(r,'TODAY',NEXT,(a2,b),1)
            self.assertEqual(f2['after']['session'][0][2:4],[NEXT.isoformat(),'OPEN'])
            rb=self.start_day(r,'B',NEXT,WorkKind.P,(b,),q2); self.pause(r,'B',rb)
            q3,f3=self.query_day(r,'THIRD',NEXT+timedelta(days=1),(a3,c),2)
            rc=self.start_day(r,'C',NEXT+timedelta(days=1),WorkKind.F,(c,),q3)
            fc=self.finish(r,'C',rc,(c,),q3,0)
            self.assertEqual(fc['after']['session'][0][3],'OPEN')
            self.assertEqual(good(r.history('CMD_PAUSE_A')),pa)
            dup=r.execute('start_close','CMD_DUP_OLD','NV01',NEXT+timedelta(days=1),WorkKind.P,(next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A'),),q3,'EVIDENCE_DUP')
            self.assertTrue(dup.nonapply_confirmed,dup)
            old=r.execute('begin','CMD_OLD_DAY','NV01',DAY,WorkKind.Q)
            self.assertTrue(old.nonapply_confirmed,old)
            self.assertEqual(old.error,'WORK_DATE_REGRESSION')
            stale=r.execute('resume','CMD_RESUME_STALE',ra['work'],rollover_day=NEXT)
            self.assertTrue(stale.nonapply_confirmed,stale)
        with pr._open_workflow(ref) as r:
            # Latest fresh A observation proves whole old frozen scope may be released.
            resumed=good(r.execute('resume','CMD_RESUME_A',ra['work'],rollover_day=NEXT+timedelta(days=1)))
            target=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')
            fa=good(r.execute('finish_close_cycle','CMD_ROLL_A',resumed['after']['attempts'][-1][0],'EVIDENCE_ROLL',mock_boxes=(),resolutions={target:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a3.occurrence)}},coverage_execution=q3,rollover_day=NEXT+timedelta(days=1)))
            self.assertEqual(fa['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(fa['after']['session'][0][2:4],[DAY.isoformat(),'OPEN'])
            self.assertEqual(next(s[3:9] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')[0],'OPEN')
            # I5 §4: safe release may be frozen directly using current coverage.
            fresh=good(r.execute('start_close','CMD_A_DIRECT','NV01',NEXT+timedelta(days=1),WorkKind.P,(target,),q3,'EVIDENCE_START'))
            self.finish(r,'A_TODAY',fresh,(a3,),q3,1)
            self.assertEqual({x[5] for x in good(r.order_view('NV01'))['mock_box_tracking']},{'0000000001','0000000002'})
            binding=r._guard.fence.binding
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('SELECT day,state FROM work_sessions ORDER BY day').fetchall(),[(DAY.isoformat(),'OPEN'),(NEXT.isoformat(),'OPEN'),((NEXT+timedelta(days=1)).isoformat(),'OPEN')])
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])
            reg=con.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall(); aud=con.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall(); wf=[con.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        # Use exact projected rows from final receipt (order_view shape is not the replay API).
        with pr._open_workflow(ref) as r: domain=good(r.history('CMD_END_A_TODAY'))['after']['order_domain']
        kw=dict(allow_unresolved=True,order_domain=domain,business_schema_version=5)
        _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(records),**kw)
        for key,field,value in [('CMD_Q_TODAY','continuity_contract',1),('CMD_START_C','continuity_contract',1),('CMD_RESUME_A','cross_day_contract',None),('CMD_ROLL_A','cross_day_contract',None)]:
            altered=list(records); i=next(i for i,(row,_) in enumerate(records) if row[2]==key)
            row,audit=records[i]; plan=json.loads(row[6]);
            if value is None: plan['args'].pop(field)
            else: plan['args'][field]=value
            text=_canonical(plan); altered[i]=((*row[:6],text,_digest(text),*row[8:]),audit)
            with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(altered),**kw)

    def test_prior_partial_query_requires_current_full_root(self):
        ref=self.create(); a=obs('A')
        with pr._open_workflow(ref) as r:
            q,f=self.query_day(r,'OLD_PART',DAY,(a,),0,('A','B'))
            self.assertEqual(f['after']['work'][0][6],'PARTIAL')
            started=good(r.execute('begin','CMD_NEXT_ALLOWED','NV01',NEXT,WorkKind.Q))
            execution=started['after']['attempts'][-1][0]
            blocked=r.execute('finish_query_cycle','CMD_NEXT_BLOCKED',execution,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A','B'),(a,)))
            self.assertTrue(blocked.nonapply_confirmed,blocked)
            self.assertEqual(blocked.error,'QUERY_HANDOFF_ROOT_REQUIRED')
            self.assertEqual(good(r.history('CMD_QE_OLD_PART')),f)

    def test_held_prior_and_first_query_ack_loss(self):
        from unittest.mock import patch
        from logistics_core.database import _Sql,DbState
        ref=self.create(); a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        external=replace(a,response_ref='EXTERNAL_A',version=2,status='SHIPPED',confirmation='YES')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'OLD',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); pa=self.pause(r,'A',ra)
            today=good(r.execute('begin','CMD_Q_TODAY','NV01',NEXT,WorkKind.Q)); ex=today['after']['attempts'][-1][0]
            fence=r._guard.fence; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kw):
                pending=fence.record['pending_intent']; ctx=fence._context
                if stmt=='COMMIT' and pending and pending['action']=='FINISH_QUERY_CYCLE' and pending['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    original(sql,stmt,*args); hits.append(pending['key']); raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            batch=QueryBatch(1,2,('A','B'),(external,b))
            with patch.object(_Sql,'execute',execute):
                result=r.execute('finish_query_cycle','CMD_QE_TODAY',ex,'EVIDENCE_QUERY',2,batch=batch)
            f=good(result); self.assertEqual(hits,['CMD_QE_TODAY']); self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            self.assertEqual(f['after']['work'][0][6],'PARTIAL')
            held=next(s for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')
            self.assertEqual((held[3],held[6]),('FROZEN_HELD',ra['work']))
            blocked=r.execute('resume','CMD_UNSAFE_ROLL',ra['work'],rollover_day=NEXT)
            self.assertTrue(blocked.nonapply_confirmed,blocked)
            self.assertEqual(blocked.error,'QUERY_REQUIRES_RESUME')
            rb=self.start_day(r,'B',NEXT,WorkKind.F,(b,),ex); fb=self.finish(r,'B',rb,(b,),ex,0)
            self.assertEqual(fb['after']['session'][0][3],'OPEN')
            self.assertEqual(good(r.history('CMD_PAUSE_A')),pa)
            self.assertEqual(next(s for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A'),held)
        with pr._open_workflow(ref) as r:
            repeat=r.execute('finish_query_cycle','CMD_QE_TODAY',ex,'EVIDENCE_QUERY',2,batch=batch)
            self.assertTrue(repeat.existing); self.assertEqual(good(repeat),f)
            self.assertEqual(good(r.history('CMD_END_B')),fb)
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),1)

    def test_deferred_source_scope_preserved_on_new_initial_query(self):
        from logistics_core._day_start_capture import _make_capture
        import test_data04_day_start_i4 as fixture
        ref=self.create(); a,b=obs('A'),obs('B'); a2=replace(a,response_ref='A_LATER',version=2)
        capture=_make_capture('NV01','SYN_I3_ROOT',fixture.DayStartControlTests.acquired+timedelta(days=1),('A','B'),(a2,b))
        with pr._open_workflow(ref) as r:
            self.query(r,'OLD',(a,),0)
            ex=good(r.execute('begin','CMD_Q_ROOT','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            root=good(r.execute('finish_day_start_query','CMD_ROOT',ex,'EVIDENCE_ROOT',1,batch=capture.batch_for(('A',),1),capture=json.loads(capture.canonical),capture_sha256=capture.sha256,as_of=capture.acquired_at.isoformat(),expand_scope=True,prior_scope=True))
            self.assertEqual(root['after']['work'][0][6],'SUCCEEDED')
            today=good(r.execute('begin','CMD_Q_TODAY','NV01',NEXT,WorkKind.Q)); qe=today['after']['attempts'][-1][0]
            bad=r.execute('finish_query_cycle','CMD_OMIT',qe,'EVIDENCE_QUERY',1,batch=QueryBatch(2,3,('A',),(a2,)))
            self.assertTrue(bad.nonapply_confirmed,bad); self.assertEqual(bad.error,'DAY_START_CAPTURE_INCOMPLETE')
            full=good(r.execute('finish_query_cycle','CMD_QE_TODAY',qe,'EVIDENCE_QUERY',1,batch=QueryBatch(2,3,('B',),(b,))))
            self.assertEqual(full['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({s[2] for s in good(r.order_view('NV01'))['shipments']},{'A','B'})
            self.assertEqual(good(r.history('CMD_ROOT')),root)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM workflow_dispatches WHERE command_key='CMD_OMIT'").fetchone(),(0,))
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_QE_TODAY')),full)

    def test_initial_session_native_sql_rollback_preserves_prior(self):
        from unittest.mock import patch
        from logistics_core.database import _Sql
        ref=self.create(); a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=='UPDATE work_executions SET session=? WHERE work=?':
                try: return original(driver,statement.replace('SET session','SET no_such_column'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: hits.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        # DS151-T2-R01 C03: a proven native SQL rollback is terminal
        # NOT_APPLIED, not an unresolved exception. Preserve the old SQL
        # injection and domain checks; also verify the failed dispatch.
        from logistics_core.database import DbState
        with pr._open_workflow(ref) as r:
            q=self.query(r,'OLD',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); self.pause(r,'A',ra)
            today=good(r.execute('begin','CMD_Q_TODAY','NV01',NEXT,WorkKind.Q)); qe=today['after']['attempts'][-1][0]
            with patch.object(_Sql,'_execute_cursor',fail):
                failed=r.execute('finish_query_cycle','CMD_FAIL_TODAY',qe,'EVIDENCE_QUERY',1,batch=QueryBatch(1,2,('B',),(b,)))
            self.assertFalse(failed.ok)
            self.assertTrue(failed.nonapply_confirmed,failed)
            self.assertIs(failed.state,DbState.NOT_APPLIED)
            self.assertEqual(failed.failure_stage,'WORK')
            self.assertEqual(failed.sqlite_code,sqlite3.SQLITE_ERROR)
            self.assertIsNone(failed.rollback_error)
            self.assertEqual(failed.cleanup_errors,())
            repeated=r.execute('finish_query_cycle','CMD_FAIL_TODAY',qe,'EVIDENCE_QUERY',1,batch=QueryBatch(1,2,('B',),(b,)))
            self.assertTrue(repeated.nonapply_confirmed,repeated)
            self.assertEqual(repeated.error,'DISPATCH_NOT_APPLIED_TERMINAL')
        self.assertTrue(hits)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT day,state FROM work_sessions').fetchall(),[(DAY.isoformat(),'OPEN')])
            self.assertEqual(c.execute('SELECT work,state FROM close_runs').fetchall(),[(ra['work'],'IN_PROGRESS')])
            self.assertEqual(c.execute('SELECT item_key,state,run_work FROM shipments').fetchall(),[('A','FROZEN',ra['work'])])
            self.assertEqual(c.execute('SELECT state,session FROM work_executions WHERE work=?',(today['work'],)).fetchall(),[('RUNNING',None)])
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_FAIL_TODAY'").fetchone(),(0,))
            state,reason=c.execute("SELECT state,failure_code FROM workflow_dispatches WHERE command_key='CMD_FAIL_TODAY'").fetchone()
            self.assertEqual(state,'NOT_APPLIED')
            evidence=json.loads(reason)
            self.assertTrue(evidence['nonapply_confirmed'])
            self.assertEqual(evidence['failure_stage'],'WORK')
            self.assertEqual(evidence['sqlite_code'],sqlite3.SQLITE_ERROR)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_stale_occurrence_cannot_authorize_prior_release(self):
        ref=self.create(); a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'OLD',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); self.pause(r,'A',ra)
            q2,f=self.query_day(r,'STALE',NEXT,(a,b),1)
            self.assertEqual(f['after']['work'][0][6],'SUCCEEDED')
            blocked=r.execute('resume','CMD_STALE_A',ra['work'],rollover_day=NEXT)
            self.assertTrue(blocked.nonapply_confirmed,blocked); self.assertEqual(blocked.error,'QUERY_REQUIRES_RESUME')
            # A later real synthetic occurrence in the same day can establish a cancellation.
            cancel=replace(a,response_ref='FRESH_CANCEL_A',version=2,status='CANCELLED',remaining_quantity=0)
            q3,f3=self.query_day(r,'FRESH',NEXT,(cancel,b),2)
            target=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')
            resumed=good(r.execute('resume','CMD_RESUME_A',ra['work'],rollover_day=NEXT))
            rolled=good(r.execute('finish_close_cycle','CMD_ROLL_A',resumed['after']['attempts'][-1][0],'EVIDENCE_ROLL',mock_boxes=(),resolutions={target:{'disposition':'EXCLUDED','occurrence':list(cancel.occurrence)}},coverage_execution=q3,rollover_day=NEXT))
            self.assertEqual(rolled['after']['work'][0][6],'ROLLED_OVER')
            self.assertEqual(next(s[3] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A'),'EXCLUDED')
            # B's previous occurrence is already current-day; this is the
            # existing current facts proof, not an authorization to use old A.
            rb=self.start_day(r,'B',NEXT,WorkKind.F,(b,),q3); fb=self.finish(r,'B',rb,(b,),q3,0)
            self.assertEqual(fb['after']['session'][0][3],'CLOSED')
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_ROLL_A')),rolled)
        from logistics_core import _persistent_backup as backup
        import shutil
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
        candidate=backup._inactive_candidate(cap);self.addCleanup(shutil.rmtree,candidate.path)
        self.assertEqual(backup._verify_capture(candidate)['version'],2)

    def test_legacy_atomic_switch_rejects_multiple_open_before_reserve(self):
        from logistics_core._day_start_capture import _make_capture
        from logistics_core.identifiers import make_session_code
        import test_data04_day_start_i4 as fixture
        ref=self.create(); a,b=obs('A'),obs('B')
        a2=replace(a,response_ref='A_NEXT',version=2); b2=replace(b,response_ref='B_NEXT',version=2)
        third=NEXT+timedelta(days=1)
        a3=replace(a2,response_ref='A_THIRD',version=3); b3=replace(b2,response_ref='B_THIRD',version=3)
        cap=_make_capture('NV01','SYN_I3_THIRD',fixture.DayStartControlTests.acquired+timedelta(days=2),('A','B'),(a3,b3))
        with pr._open_workflow(ref) as r:
            self.query(r,'OLD',(a,),0)
            self.query_day(r,'TODAY',NEXT,(a2,b),1)
            ex=good(r.execute('begin','CMD_Q_ROOT','NV01',NEXT,WorkKind.Q))['after']['attempts'][-1][0]
            root=good(r.execute('finish_day_start_query','CMD_ROOT',ex,'EVIDENCE_ROOT',2,batch=cap.full_batch((),2),capture=json.loads(cap.canonical),capture_sha256=cap.sha256,as_of=cap.acquired_at.isoformat(),expand_scope=True,prior_scope=True))
            self.assertEqual(root['after']['work'][0][6],'SUCCEEDED')
            previous=make_session_code('NV01',NEXT)
            before=good(r._day_start_view('NV01',capture_context=True))
            blocked=r.execute('day_start_switch','CMD_BAD_SWITCH','NV01',third,previous,'EVIDENCE_SWITCH',batch=cap.full_batch((),3),capture=json.loads(cap.canonical),capture_sha256=cap.sha256,as_of=cap.acquired_at.isoformat(),capture_command='CMD_ROOT')
            self.assertTrue(blocked.nonapply_confirmed,blocked); self.assertEqual(blocked.error,'DAY_START_PRIOR_UNRESOLVED')
            self.assertEqual(good(r._day_start_view('NV01',capture_context=True)),before)
            _,f=self.query_day(r,'THIRD',third,(a3,b3),3)
            self.assertEqual(f['after']['session'][0][2:4],[third.isoformat(),'OPEN'])
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM workflow_dispatches WHERE command_key='CMD_BAD_SWITCH'").fetchone(),(0,))
            self.assertEqual(con.execute("SELECT count(*) FROM work_sessions WHERE state='OPEN'").fetchone(),(3,))
