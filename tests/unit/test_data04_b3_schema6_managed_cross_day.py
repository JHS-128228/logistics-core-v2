"""Existing managed command path, file Pair and synthetic next-day captures."""
from datetime import timedelta
from dataclasses import replace
import unittest
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import DeliveryComposition
from test_order_resolution import obs, newer
import test_data04_b3_capture_v2 as cap
import test_data04_b3_schema6_managed_integration as fixture

DAY=fixture.DAY; NEXT=DAY+timedelta(days=1)
class ManagedCrossDayTests(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    query=fixture.ManagedSchema6Tests.query
    lines=fixture.ManagedSchema6Tests.lines
    def capture(self,lines,known=(),day=DAY,parts=None,results=None):
        parts=parts or (cap.partition('p1',cap.scope()),)
        results=results or (cap.result(parts[0],(cap.page(*lines),)),)
        c=cap.build(parts,results,lines,known)
        return replace(c,acquired_at=c.acquired_at+timedelta(days=(day-DAY).days),capture_id='SYN-CAP-'+day.isoformat())
    def begin(self,r,key,day):
        q=self.good(r.execute('begin',key,'CP01',day,WorkKind.Q));return q['work'],q['after']['attempts'][0][0]
    def test_prior_session_close_and_reopen(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            old,e=self.begin(r,'CMD_Q1',DAY)
            self.query(r,'CMD_QE1',e,self.capture((a,)),(g,))
            _,e2=self.begin(r,'CMD_Q2',NEXT)
            self.query(r,'CMD_QE2',e2,self.capture((newer(a),b),('A',),NEXT),(g,h),position=1)
            result=self.good(r.execute('close_prior_session','CMD_OLD_CLOSE',old,e2,'EVIDENCE_SYN'))
            self.assertEqual(result['after']['session'][0][3],'CLOSED')
            domain=self.good(r.order_view('CP01'))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),domain)
    def test_prior_partial_query_handoff(self):
        a,b,g,h=self.lines();p,t=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        with pr._open_workflow(self.ref) as r:
            old,e=self.begin(r,'CMD_Q1',DAY)
            c=self.capture((a,),('B',),parts=(p,t),results=(cap.result(p,(cap.page(a),)),cap.result(t,(),'TRANSPORT_ERROR')))
            self.query(r,'CMD_QE1',e,c,(g,),('p1','p2'))
            _,e2=self.begin(r,'CMD_Q2',NEXT)
            c=self.capture((newer(a),b),('A','B'),NEXT,parts=(p,t),results=(cap.result(p,(cap.page(newer(a)),)),cap.result(t,(cap.page(b),))))
            self.query(r,'CMD_QE2',e2,c,(g,h),('p1','p2'))
            result=self.good(r.execute('handoff_query_scope','CMD_H',old,'CMD_QE2'))
            self.assertEqual(result['after']['work'][0][6],'ROLLED_OVER')
            self.good(r.execute('close_prior_session','CMD_OLD_CLOSE',old,e2,'EVIDENCE_SYN'))
    def test_prior_run_partial_safe_release(self):
        a,b,g,h=self.lines();c=obs('C',account='CP01',order_key='03',initial_quantity=2,remaining_quantity=2);j=DeliveryComposition('CP01','03','G',('C',),True,'HANJIN')
        with pr._open_workflow(self.ref) as r:
            old,e=self.begin(r,'CMD_Q1',DAY)
            self.query(r,'CMD_QE1',e,self.capture((a,b)),(g,h))
            ts=tuple(sorted(flow._target('CP01',k) for k in ('D','E')))
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,ts,e,'EVIDENCE_SYN'))
            w=start['work']; self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            _,e2=self.begin(r,'CMD_Q2',NEXT)
            a2=newer(a,status='CANCELLED',remaining_quantity=0)
            self.query(r,'CMD_QE2',e2,self.capture((a2,c),('A','B'),NEXT),(g,j),position=1)
            resumed=self.good(r.execute('resume','CMD_RESUME',w,rollover_day=NEXT))
            t=flow._target('CP01','D'); u=flow._target('CP01','E')
            end=self.good(r.execute('finish_close_cycle','CMD_RELEASE',resumed['after']['attempts'][-1][0],'EVIDENCE_SYN',mock_boxes=(),resolutions={t:{'disposition':'EXCLUDED','occurrences':[list(a2.occurrence)]}},coverage_execution=e2,rollover_day=NEXT))
            self.assertEqual(end['after']['work'][0][6],'PARTIAL');self.assertEqual(end['after']['run'][0][3],'IN_PROGRESS')
            view=self.good(r.order_view('CP01')); ships={s[1]:s for s in view['shipments']}; self.assertEqual(ships[t][4],'EXCLUDED');self.assertEqual(ships[u][7],w)
            k=flow._target('CP01','G');p=self.good(r.execute('start_close','CMD_P','CP01',NEXT,WorkKind.P,(k,),e2,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_PE',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',p['work'],1,k,1,'000000000003'),),resolutions={k:{'disposition':'MOCK_COMPLETED','occurrences':[list(c.occurrence)]}},coverage_execution=e2))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.history('CMD_RELEASE')),end)
    def test_failed_query_without_coverage_is_not_silently_retired(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            old,e=self.begin(r,'CMD_Q1',DAY)
            self.good(r.execute('pause','CMD_FAIL',e,'EVIDENCE_SYN',failed=True))
            _,e2=self.begin(r,'CMD_Q2',NEXT)
            self.query(r,'CMD_QE2',e2,self.capture((a,),(),NEXT),(g,))
            rejected=r.execute('handoff_query_scope','CMD_H',old,'CMD_QE2')
            self.assertFalse(rejected.ok,rejected)
            self.assertEqual(rejected.error,'QUERY_HANDOFF_NOT_ELIGIBLE')

    def day_start(self,r,day,capture,groups,expected):
        calls=[]
        def provider(account,work_day,known):
            calls.append((account,work_day,known));return capture,groups
        result=r.day_start('CP01',day,provider,as_of=capture.acquired_at+timedelta(minutes=1))
        self.assertEqual(calls,[('CP01',day,expected)])
        return result

    def test_i5_actual_next_day_one_capture_and_idempotent_reentry(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.day_start(r,DAY,self.capture((a,)),(g,),()).status,'OPENED')
            c=self.capture((newer(a),b),('A',),NEXT)
            result=self.day_start(r,NEXT,c,(g,h),('A',))
            self.assertEqual(result.status,'OPENED');self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            domain=v['domain']
        with pr._open_workflow(self.ref) as r:
            def never(*args):self.fail('no second capture required')
            result=r.day_start('CP01',NEXT,never,as_of=c.acquired_at+timedelta(minutes=2))
            self.assertEqual(result.status,'ALREADY_OPEN');self.assertEqual(self.good(r.order_view('CP01')),domain)

    def test_i5_actual_partial_run_one_safe_target_and_independent_close(self):
        a,b,g,h=self.lines();c=obs('C',account='CP01',order_key='03',initial_quantity=2,remaining_quantity=2);j=DeliveryComposition('CP01','03','G',('C',),True,'HANJIN')
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,b)),(g,h),())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));e=v['history'][-1]
            ts=tuple(sorted(flow._target('CP01',k) for k in ('D','E')))
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,ts,e,'EVIDENCE_SYN'))
            w=start['work']; self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            a2=newer(a,status='CANCELLED',remaining_quantity=0)
            result=self.day_start(r,NEXT,self.capture((a2,c),('A','B'),NEXT),(g,j),('A','B'))
            self.assertEqual(result.status,'OPEN_PARTIAL');self.assertIn(w,result.pending_works)
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));e2=v['history'][-1]
            t,u,k=(flow._target('CP01',x) for x in ('D','E','G'))
            ships={s[1]:s for s in v['domain']['shipments']}; self.assertEqual(ships[t][4],'EXCLUDED');self.assertEqual(ships[u][7],w)
            p=self.good(r.execute('start_close','CMD_P','CP01',NEXT,WorkKind.P,(k,),e2,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_PE',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',p['work'],1,k,1,'000000000003'),),resolutions={k:{'disposition':'MOCK_COMPLETED','occurrences':[list(c.occurrence)]}},coverage_execution=e2))

    def test_i5_actual_previous_partial_query_handoff(self):
        a,b,g,h=self.lines();p,t=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        with pr._open_workflow(self.ref) as r:
            old=self.day_start(r,DAY,self.capture((a,),('B',),parts=(p,t),results=(cap.result(p,(cap.page(a),)),cap.result(t,(),'TRANSPORT_ERROR'))),(g,),())
            self.assertEqual(old.status,'OPEN_PARTIAL'); self.assertEqual(len(old.pending_works),1)
            a2=newer(a)
            current=self.capture((a2,b),('A','B'),NEXT,parts=(p,t),results=(cap.result(p,(cap.page(a2),)),cap.result(t,(cap.page(b),))))
            result=self.day_start(r,NEXT,current,(g,h),('A','B'))
            self.assertEqual(result.status,'OPENED');self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])

    def test_i5_actual_failed_query_unknown_scope_not_retired(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            old,e=self.begin(r,'CMD_Q1',DAY)
            self.good(r.execute('pause','CMD_FAIL',e,'EVIDENCE_SYN',failed=True))
            result=self.day_start(r,NEXT,self.capture((a,),(),NEXT),(g,),())
            self.assertIn(old,result.pending_works);self.assertEqual(result.status,'OPENED')
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));self.assertEqual(len(v['sessions']),1)

    def test_i5_actual_unchanged_rollover_resume_ack_loss(self):
        import sqlite3
        from unittest.mock import patch
        from logistics_core.database import _Sql
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,)),(g,),())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));e=v['history'][-1]
            t=flow._target('CP01','D')
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,(t,),e,'EVIDENCE_SYN'))
            w=start['work']; self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            owner=r._guard; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kwargs):
                ctx=owner.fence._context; pending=owner.fence.record['pending_intent']
                if stmt=='COMMIT' and ctx is not None and sql is ctx.witness._sql and pending['stage']=='APPLY' and pending['action']=='RESUME' and not hits:
                    hits.append(True);original(sql,stmt,*args,**kwargs);raise sqlite3.OperationalError('synthetic I5 resume ACK loss')
                return original(sql,stmt,*args,**kwargs)
            a2=newer(a);c=self.capture((a2,),('A',),NEXT)
            with patch.object(_Sql,'execute',execute): result=self.day_start(r,NEXT,c,(g,),('A',))
            self.assertEqual(hits,[True]);self.assertEqual(result.status,'OPENED');self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            self.assertEqual(v['domain']['shipments'][0][4],'OPEN');e2=v['history'][-1]
            start2=self.good(r.execute('start_close','CMD_F2','CP01',NEXT,WorkKind.F,(t,),e2,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_FE2',start2['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',start2['work'],1,t,1,'000000000007'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrences':[list(a2.occurrence)]}},coverage_execution=e2))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),1)

    def test_i5_actual_failed_retry_with_prior_coverage_handoff(self):
        a,b,g,h=self.lines();p,t=cap.partition('p1',cap.scope(0,2)),cap.partition('p2',cap.scope(2,4))
        with pr._open_workflow(self.ref) as r:
            old=self.day_start(r,DAY,self.capture((a,),('B',),parts=(p,t),results=(cap.result(p,(cap.page(a),)),cap.result(t,(),'TRANSPORT_ERROR'))),(g,),())
            w=old.pending_works[0]
            resumed=self.good(r.execute('resume','CMD_Q_RETRY',w));self.good(r.execute('pause','CMD_Q_FAIL',resumed['after']['attempts'][-1][0],'EVIDENCE_SYN',failed=True))
            a2=newer(a)
            current=self.capture((a2,b),('A','B'),NEXT,parts=(p,t),results=(cap.result(p,(cap.page(a2),)),cap.result(t,(cap.page(b),))))
            result=self.day_start(r,NEXT,current,(g,h),('A','B'))
            self.assertEqual(result.status,'OPENED');self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
            self.assertEqual(self.good(r.history('CMD_Q_FAIL'))['after']['work'][0][6],'FAILED')

    def test_i5_actual_mapping_failure_pause_preserves_run_and_today(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,)),(g,),())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));e=v['history'][-1]
            t=flow._target('CP01','D')
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,(t,),e,'EVIDENCE_SYN'))
            w=start['work'];self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            a2=newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1,code='SYN-MISSING')
            c=self.capture((a2,b),('A',),NEXT)
            result=self.day_start(r,NEXT,c,(g,h),('A',))
            self.assertIn(w,result.pending_works)
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));self.assertFalse(any(x[6]=='RUNNING' for x in v['pending_works']))
            ships={s[1]:s for s in v['domain']['shipments']};self.assertEqual(ships[t][7],w)
            k=flow._target('CP01','E');e2=v['history'][-1]
            start2=self.good(r.execute('start_close','CMD_P2','CP01',NEXT,WorkKind.P,(k,),e2,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_PE2',start2['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',start2['work'],1,k,1,'000000000009'),),resolutions={k:{'disposition':'MOCK_COMPLETED','occurrences':[list(b.occurrence)]}},coverage_execution=e2))
