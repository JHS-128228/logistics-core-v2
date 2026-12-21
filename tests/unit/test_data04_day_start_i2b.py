"""Actual Profile2 normal Day Start switch, not independent audit."""
from dataclasses import replace
from datetime import timedelta
import json, shutil, unittest
from copy import deepcopy
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind, make_session_code
from logistics_core.order_workflow import validate_transition, MockBox
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_i2a as prior

class SessionSwitchTests(unittest.TestCase):
    create=prior.PriorRunRolloverTests.create
    acquired=prior.PriorRunRolloverTests.acquired
    today=prior.PriorRunRolloverTests.today
    query=prior.PriorRunRolloverTests.query
    prepare=prior.PriorRunRolloverTests.prepare
    finish=prior.PriorRunRolloverTests.finish
    def switch(self,r,items,pos,*,key='CMD_SWITCH',root='CMD_Q_NEXT',tag='NEXT'):
        c=_make_capture('NV01','SYN-'+tag,self.acquired+timedelta(days=1),tuple(o.item_key for o in items),items)
        return r.execute('day_start_switch',key,'NV01',self.today,make_session_code('NV01',DAY),'EVIDENCE_SWITCH',batch=c.full_batch((),pos),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),capture_command=root)
    def test_normal_switch_reopen_and_backup(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_DAY')
        with pr._open_workflow(ref) as r:
            q,e=self.query(r,'FIRST',(a,),0)
            bad=self.switch(r,(fresh,),1)
            self.assertTrue(bad.nonapply_confirmed); self.assertIn('CAPTURE_ROOT_NOT_APPLIED',bad.error)
            old,q2=self.query(r,'NEXT',(fresh,),1,offset=1)
            sw=good(self.switch(r,(fresh,),2,key='CMD_SWITCH_VALID'))
            self.assertEqual(sw['before']['previous_session'],old['after']['session'])
            self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
            self.assertEqual(sw['after']['session'][0][3],'OPEN')
            self.assertEqual(sw['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(sw['before']['order_domain']['order_observations'],sw['after']['order_domain']['order_observations'])
            self.assertEqual(sw['before']['order_domain']['shipments'],sw['after']['order_domain']['shipments'])
            self.assertEqual(sw['after']['order_domain']['mock_box_tracking'],[])
            # A forged prior close or today lifecycle is not accepted even
            # if the order domain is otherwise the expected query result.
            import sqlite3
            from contextlib import closing
            with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as conn:
                plan=json.loads(conn.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_SWITCH_VALID'").fetchone()[0])
                event=json.loads(conn.execute("SELECT result_json FROM operation_registry WHERE step_key='CMD_SWITCH_VALID'").fetchone()[0])
                self.assertEqual(event['format'],3)
            for field,index,value in [('previous_session',3,'OPEN'),('session',3,'CLOSED'),('work',6,'FAILED')]:
                forged=deepcopy(sw['after']); forged[field][0][index]=value
                with self.assertRaises(ValueError): validate_transition(plan,sw['before'],forged,sw['work'])
            repeat=self.switch(r,(fresh,),2,key='CMD_SWITCH_VALID'); self.assertTrue(repeat.existing); self.assertEqual(good(repeat),sw)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_SWITCH_VALID')),sw)
            self.assertEqual(good(r.history('CMD_Q_NEXT')),old)
        cap=backup._capture_pair(ref); self.addCleanup(shutil.rmtree,cap.path)
        self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_after_frozen_rollover(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_DAY')
        with pr._open_workflow(ref) as r:
            f,p,targets,oldq=self.prepare(r,(a,),WorkKind.P)
            q,eq=self.query(r,'NEXT',(fresh,),1,offset=1)
            denied=self.switch(r,(fresh,),2,key='CMD_SWITCH_PENDING'); self.assertTrue(denied.nonapply_confirmed)
            e=good(r.execute('resume','CMD_RESUME',f['work']))['after']['attempts'][-1][0]
            roll=good(self.finish(r,'VALID',e,eq,targets,(fresh,)))
            sw=good(self.switch(r,(fresh,),2)); self.assertEqual(sw['after']['session'][0][3],'OPEN')
            self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
            self.assertEqual(sw['after']['order_domain']['shipments'],roll['after']['order_domain']['shipments'])
            self.assertEqual(good(r.history('CMD_ROLL_VALID')),roll)
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_SWITCH')),sw)
    def test_new_hold_today_does_not_rollback_prior_switch(self):
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_A',version=2); b=obs('B',status='SHIPPED',confirmation='YES')
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            # Prior partial has fixed A; today's independent capture adds B.
            c=_make_capture('NV01','SYN-MISSING',self.acquired,('A',),())
            e=good(r.execute('begin','CMD_BEGIN_MISSING','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            partial=good(r.execute('finish_day_start_query','CMD_Q_MISSING',e,'EVIDENCE_MISSING',0,batch=c.full_batch((),1),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat()))
            self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
            e=good(r.execute('resume','CMD_RESUME_MISSING',partial['work']))['after']['attempts'][-1][0]
            c=_make_capture('NV01','SYN-NEXT',self.acquired+timedelta(days=1),('A','B'),(fresh,b))
            prior_done=good(r.execute('finish_day_start_query','CMD_Q_NEXT',e,'EVIDENCE_NEXT',1,batch=c.batch_for(('A',),1),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat()))
            self.assertEqual(prior_done['after']['work'][0][6],'SUCCEEDED')
            sw=good(self.switch(r,(fresh,b),2)); self.assertEqual(sw['after']['work'][0][6],'PARTIAL')
            self.assertEqual(sw['after']['previous_session'][0][3],'CLOSED')
            self.assertEqual(sw['after']['session'][0][3],'OPEN')
            detail=json.loads(sw['after']['order_domain']['order_coverage'][-1][7])
            self.assertEqual(detail['outcomes'],{'A':'PLANNED','B':'HOLD'})
            t=next(s[1] for s in sw['after']['order_domain']['shipments'] if s[2]=='A')
            started=good(r.execute('start_close','CMD_TODAY_P','NV01',self.today,WorkKind.P,(t,),sw['after']['attempts'][0][0],'EVIDENCE_TODAY_P'))
            self.assertEqual(started['after']['run'][0][3],'IN_PROGRESS')
            work=started['work']; ex=started['after']['attempts'][0][0]
            boxes=tuple(MockBox('NV01',work,1,t,i,f'{i:010d}') for i in range(1,(fresh.remaining_quantity+3)//4+1))
            closed=good(r.execute('finish_close_cycle','CMD_TODAY_FINISH',ex,'EVIDENCE_TODAY_FINISH',mock_boxes=boxes,resolutions={t:{'disposition':'MOCK_COMPLETED','occurrence':list(fresh.occurrence)}},coverage_execution=sw['after']['attempts'][0][0]))
            self.assertEqual(closed['after']['run'][0][3],'COMPLETED')
            self.assertEqual(closed['after']['session'][0][3],'OPEN')
            self.assertEqual(len(closed['after']['order_domain']['mock_box_tracking']),len(boxes))
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_SWITCH')),sw)
            self.assertEqual(good(r.history('CMD_TODAY_FINISH')),closed)
    def test_native_sql_error_rolls_back_both_sessions(self):
        import sqlite3
        from contextlib import closing
        from unittest.mock import patch
        from logistics_core.database import _Sql
        from logistics_core._db_boundary import BoundaryError
        ref=self.create(); a=obs('A'); fresh=replace(a,response_ref='NEXT_DAY')
        original=_Sql._execute_cursor; seen=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=="INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)":
                try: return original(driver,"INSERT INTO no_such_table VALUES(?,?,?,?)",parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: seen.append(type(exc).__name__); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(ref) as r:
                self.query(r,'FIRST',(a,),0)
                before,_=self.query(r,'NEXT',(fresh,),1,offset=1)
                with patch.object(_Sql,'_execute_cursor',fail): self.switch(r,(fresh,),2)
        self.assertTrue(seen)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as conn:
            self.assertEqual(conn.execute('SELECT * FROM work_sessions').fetchall(),[tuple(before['after']['session'][0])])
            self.assertEqual(conn.execute('SELECT count(*) FROM work_executions WHERE day=?',(self.today.isoformat(),)).fetchone(),(0,))
            self.assertEqual(conn.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_SWITCH'").fetchone(),(0,))
            self.assertEqual(conn.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(conn.execute('PRAGMA foreign_key_check').fetchall(),[])
    def test_completed_prior_receipt_and_today_final_close(self):
        import test_data04_common_close_continuity as cc
        ref=self.create(); a=obs('A',initial_quantity=4,remaining_quantity=4); b=obs('B',initial_quantity=4,remaining_quantity=4)
        fresh=replace(a,response_ref='NEXT_A')
        with pr._open_workflow(ref) as r:
            _,q=self.query(r,'FIRST',(a,b),0)
            previous,number=cc.CommonCloseContinuityTests.close(self,r,'PRIOR',WorkKind.P,(b,),q,0)
            self.query(r,'NEXT',(fresh,),1,offset=1)
            sw=good(self.switch(r,(fresh,),2))
            self.assertEqual(sw['after']['order_domain']['mock_box_tracking'],previous['after']['order_domain']['mock_box_tracking'])
            t=next(s[1] for s in sw['after']['order_domain']['shipments'] if s[2]=='A')
            q=sw['after']['attempts'][0][0]
            started=good(r.execute('start_close','CMD_TODAY_F','NV01',self.today,WorkKind.F,(t,),q,'EVIDENCE_TODAY_F'))
            ex=started['after']['attempts'][0][0]
            end=good(r.execute('finish_close_cycle','CMD_TODAY_END',ex,'EVIDENCE_TODAY_END',mock_boxes=(MockBox('NV01',started['work'],1,t,1,f'{number+1:010d}'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrence':list(fresh.occurrence)}},coverage_execution=q))
            self.assertEqual(end['after']['session'][0][3],'CLOSED')
            self.assertEqual(len(end['after']['order_domain']['mock_box_tracking']),2)
            self.assertEqual(good(r.history('CMD_END_PRIOR')),previous)
        with pr._open_workflow(ref) as r:
            self.assertEqual(good(r.history('CMD_SWITCH')),sw)
            self.assertEqual(good(r.history('CMD_TODAY_END')),end)
            self.assertEqual(good(r.history('CMD_END_PRIOR')),previous)
