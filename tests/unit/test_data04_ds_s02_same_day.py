"""I2 same-day disjoint paused Runs, real isolated synthetic pairs."""
from contextlib import closing
from datetime import timedelta
from dataclasses import replace
from unittest.mock import patch
from logistics_core.database import _Sql, DbState
import sqlite3
import json
from logistics_core.backup import _WORKFLOW_TABLES, _validate_workflow_recovery
from logistics_core._ledger_replay import _logical_records
from logistics_core.operation_store import _canonical, _digest
import unittest
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._ledger_replay import _validate_plan_fields
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import QueryBatch, MockBox
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_ds_s02_schema5 as foundation
import test_data04_common_close_continuity as old


class SameDayRunTests(unittest.TestCase):
    create=foundation.Schema5FoundationTests.create
    query=foundation.Schema5FoundationTests.query

    def start(self,r,label,kind,items,q):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        return good(r.execute('start_close','CMD_START_'+label,'NV01',DAY,kind,tuple(targets[o.item_key] for o in items),q,'EVIDENCE_START'))

    def finish(self,r,label,run,items,q,start_number):
        targets={s[2]:s[1] for s in good(r.order_view('NV01'))['shipments']}
        boxes=[]; res={}
        for o in items:
            target=targets[o.item_key]; res[target]={'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)}
            for ordinal in range(1,(o.remaining_quantity+3)//4+1):
                start_number+=1; boxes.append(MockBox('NV01',run['work'],1,target,ordinal,f'{start_number:010d}'))
        return good(r.execute('finish_close_cycle','CMD_END_'+label,run['after']['attempts'][-1][0],'EVIDENCE_END',mock_boxes=tuple(boxes),resolutions=res,coverage_execution=q))

    def pause(self,r,label,run):
        return good(r.execute('pause','CMD_PAUSE_'+label,run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))

    def test_multiple_paused_runs_and_final_then_resume(self):
        ref=self.create(); a,b,c=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'ABC')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'ONE',(a,),0)
            ra=self.start(r,'A',WorkKind.P,(a,),q); pa=self.pause(r,'A',ra)
            frozen=good(r.order_view('NV01'))['shipments'][0]
            q=self.query(r,'TWO',(a,b),1)
            rb=self.start(r,'B',WorkKind.P,(b,),q); pb=self.pause(r,'B',rb)
            q=self.query(r,'THREE',(a,b,c),2)
            rc=self.start(r,'C',WorkKind.F,(c,),q)
            busy=r.execute('begin','CMD_BUSY','NV01',DAY,WorkKind.Q)
            self.assertTrue(busy.nonapply_confirmed,busy); self.assertEqual(busy.error,'ACCOUNT_WORK_RUNNING')
            fc=self.finish(r,'C',rc,(c,),q,0)
            self.assertEqual(fc['after']['session'][0][3],'OPEN'); self.assertEqual(fc['after']['run'][0][3],'COMPLETED')
            self.assertEqual(next(s for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A'),frozen)
            self.assertEqual(good(r.history('CMD_PAUSE_A')),pa); self.assertEqual(good(r.history('CMD_PAUSE_B')),pb)
            duplicate=r.execute('start_close','CMD_DUP','NV01',DAY,WorkKind.P,(frozen[1],),q,'EVIDENCE_DUP')
            self.assertTrue(duplicate.nonapply_confirmed,duplicate); self.assertEqual(duplicate.error,'ORDER_SCOPE_CONFLICT')
            # Cross-day success now has its own I3 test; this same-day
            # fixture remains on the original day for the existing resumes.
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_END_C')),fc)
            for label,run,item,n in [('B',rb,b,1),('A',ra,a,2)]:
                resume=good(r.execute('resume','CMD_RESUME_'+label,run['work']))
                f=self.finish(r,label,resume,(item,),q,n)
                self.assertEqual(f['after']['session'][0][3],'OPEN')
            final=good(r.execute('start_close','CMD_FINAL','NV01',DAY,WorkKind.F,(),q,'EVIDENCE_FINAL'))
            self.assertEqual(final['after']['session'][0][3],'CLOSED')
            binding=r._guard.fence.binding
            self.assertEqual({x[5] for x in good(r.order_view('NV01'))['mock_box_tracking']},{'0000000001','0000000002','0000000003'})
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(c.execute('SELECT state FROM close_runs ORDER BY seq').fetchall(),[('COMPLETED',)]*3)
            self.assertEqual(c.execute("SELECT count(*) FROM workflow_dispatches WHERE command_key IN ('CMD_BUSY','CMD_DUP')").fetchone(),(0,))
            reg=c.execute('SELECT * FROM operation_registry ORDER BY operation_id').fetchall()
            aud=c.execute('SELECT * FROM audit_trail ORDER BY audit_id').fetchall()
            wf=[c.execute('SELECT * FROM '+n+' ORDER BY '+o).fetchall() for n,o in _WORKFLOW_TABLES]
        records=list(_logical_records(reg,aud,binding,('NV01','NV02')))
        kw=dict(allow_unresolved=True,order_domain=final['after']['order_domain'],business_schema_version=5)
        _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(records),**kw)
        # Old receipts are legal, but stripping a marker cannot justify a new
        # admission that old rules would have refused. Only logical copies.
        for key in ('CMD_Q_THREE','CMD_START_B'):
            altered=list(records); i=next(i for i,(row,_) in enumerate(records) if row[2]==key)
            row,audit=records[i]; plan=json.loads(row[6]); plan['args'].pop('continuity_contract')
            text=_canonical(plan); altered[i]=((*row[:6],text,_digest(text),*row[8:]),audit)
            with self.assertRaisesRegex(BoundaryError,'BACKUP_WORKFLOW_EVIDENCE_MISMATCH'):
                _validate_workflow_recovery([[],reg,aud],wf,logical_records=iter(altered),**kw)
        cap=backup._capture_pair(ref); self.addCleanup(__import__('shutil').rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)

    def test_partial_query_coexists_and_unrelated_close(self):
        ref=self.create(); a,b,c=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'ABC')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'ONE',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); self.pause(r,'A',ra)
            begin=good(r.execute('begin','CMD_Q_PART','NV01',DAY,WorkKind.Q)); e=begin['after']['attempts'][-1][0]
            partial=good(r.execute('finish_query_cycle','CMD_QE_PART',e,'EVIDENCE_QUERY',2,batch=QueryBatch(1,2,('A','B','C'),(a,b))))
            self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
            duplicate=r.execute('begin','CMD_DUP_Q','NV01',DAY,WorkKind.Q); self.assertTrue(duplicate.nonapply_confirmed,duplicate)
            rb=self.start(r,'B',WorkKind.F,(b,),e); fb=self.finish(r,'B',rb,(b,),e,0)
            self.assertEqual(fb['after']['session'][0][3],'OPEN')
            self.assertEqual(good(r.history('CMD_QE_PART')),partial)
            resumed=good(r.execute('resume','CMD_RESUME_A',ra['work']))
            self.finish(r,'A',resumed,(a,),e,1)
            resume_q=good(r.execute('resume','CMD_RESUME_Q',partial['work'])); qe=resume_q['after']['attempts'][-1][0]
            good(r.execute('finish_query_cycle','CMD_QE_DONE',qe,'EVIDENCE_QUERY',3,batch=QueryBatch(1,2,('A','B','C'),(a,b,c))))
            rc=self.start(r,'C',WorkKind.F,(c,),qe); fc=self.finish(r,'C',rc,(c,),qe,2)
            self.assertEqual(fc['after']['session'][0][3],'CLOSED')

    def test_schema4_unchanged(self):
        ref=old.CommonCloseContinuityTests.create(self); a,b=(obs(k) for k in 'AB')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'ONE',(a,b),0); ra=self.start(r,'A',WorkKind.P,(a,),q); self.pause(r,'A',ra)
            t=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='B')
            blocked=r.execute('start_close','CMD_BLOCK','NV01',DAY,WorkKind.P,(t,),q,'EVIDENCE_START')
            self.assertTrue(blocked.nonapply_confirmed,blocked); self.assertFalse(blocked.ok)

    def test_held_run_and_independent_final_ack_loss(self):
        ref=self.create(); a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        external=replace(a,response_ref='NEXT_SHIPPED',version=2,status='SHIPPED',confirmation='YES')
        with pr._open_workflow(ref) as r:
            q=self.query(r,'ONE',(a,),0); ra=self.start(r,'A',WorkKind.P,(a,),q); pa=self.pause(r,'A',ra)
            # External-effect uncertainty in A must not confer completion or release.
            begin=good(r.execute('begin','CMD_Q_HOLD','NV01',DAY,WorkKind.Q)); q=begin['after']['attempts'][-1][0]
            good(r.execute('finish_query_cycle','CMD_QE_HOLD',q,'EVIDENCE_QUERY',2,batch=QueryBatch(1,2,('A','B'),(external,b))))
            frozen=next(s for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A')
            self.assertEqual(frozen[3],'FROZEN_HELD'); self.assertEqual(frozen[6],ra['work'])
            t=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='B')
            fence=r._guard.fence; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kw):
                pending=fence.record['pending_intent']; ctx=fence._context
                if stmt=='COMMIT' and pending and pending['action']=='START_CLOSE' and pending['stage']=='APPLY' and ctx is not None and sql is ctx.witness._sql and not hits:
                    original(sql,stmt,*args); hits.append(pending['key']); raise sqlite3.OperationalError('SYNTHETIC COMMIT ACK LOSS')
                return original(sql,stmt,*args,**kw)
            with patch.object(_Sql,'execute',execute):
                result=r.execute('start_close','CMD_START_B','NV01',DAY,WorkKind.F,(t,),q,'EVIDENCE_START')
            rb=good(result); self.assertEqual(hits,['CMD_START_B']); self.assertTrue(result.observation_only)
            self.assertEqual(result.reconciliation.state,DbState.APPLIED)
            fb=self.finish(r,'B',rb,(b,),q,0); self.assertEqual(fb['after']['session'][0][3],'OPEN')
            self.assertEqual(next(s for s in good(r.order_view('NV01'))['shipments'] if s[2]=='A'),frozen)
            self.assertEqual(good(r.history('CMD_PAUSE_A')),pa)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_END_B')),fb)
            self.assertEqual(len(good(r.order_view('NV01'))['mock_box_tracking']),1)

    def test_independent_start_native_sql_error_preserves_prior_run(self):
        ref=self.create(); a,b=(obs(k,initial_quantity=4,remaining_quantity=4) for k in 'AB')
        original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="UPDATE shipments SET state='FROZEN',reason='MOCK_FROZEN',plan_json=?,run_work=?,scope_revision=1 WHERE account=? AND target=? AND state='OPEN' AND run_work IS NULL":
                try:
                    return original(driver,statement.replace('plan_json=?','no_such_column=?'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc:
                    hits.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                q=self.query(r,'ONE',(a,b),0)
                ra=self.start(r,'A',WorkKind.P,(a,),q); self.pause(r,'A',ra)
                target=next(s[1] for s in good(r.order_view('NV01'))['shipments'] if s[2]=='B')
                with patch.object(_Sql,'_execute_cursor',fail):
                    r.execute('start_close','CMD_START_B','NV01',DAY,WorkKind.F,(target,),q,'EVIDENCE_START')
        self.assertTrue(hits)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT state FROM work_sessions').fetchall(),[('OPEN',)])
            self.assertEqual(c.execute('SELECT work,state FROM close_runs').fetchall(),[(ra['work'],'IN_PROGRESS')])
            self.assertEqual(c.execute('SELECT item_key,state,run_work FROM shipments ORDER BY item_key').fetchall(),[('A','FROZEN',ra['work']),('B','OPEN',None)])
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_START_B'").fetchone(),(0,))
            self.assertEqual(c.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(0,))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_marker_required_and_schema_bound(self):
        base={'action':'BEGIN','args':{'account':'NV01','day':DAY.isoformat(),'kind':'Q'}}
        _validate_plan_fields(base,2,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(base,2,new=True,business_schema_version=5)
        for marker in (True,1.0,'1',4,None):
            with self.assertRaises(BoundaryError): _validate_plan_fields(dict(base,args=dict(base['args'],continuity_contract=marker)),2,business_schema_version=5)
        marked=dict(base,args=dict(base['args'],continuity_contract=1))
        _validate_plan_fields(marked,2,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(marked,2,new=True,business_schema_version=5)
        historical=dict(base,args=dict(base['args'],continuity_contract=2))
        _validate_plan_fields(historical,2,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(historical,2,new=True,business_schema_version=5)
        _validate_plan_fields(dict(base,args=dict(base['args'],continuity_contract=3)),2,new=True,business_schema_version=5)
        with self.assertRaises(BoundaryError): _validate_plan_fields(marked,2,business_schema_version=4)
