"""Managed I5 pre-coverage obligations and external observation protection."""
import json
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.database import _Sql
from logistics_core._day_start_capture import _query_scope_v2
from logistics_core.identifiers import WorkKind
from test_order_resolution import newer
import test_data04_b3_capture_v2 as cap
import test_data04_b3_schema6_managed_cross_day as base

DAY,NEXT=base.DAY,base.NEXT

class PrecoverageTests(unittest.TestCase):
    setUp=base.ManagedCrossDayTests.setUp
    good=base.ManagedCrossDayTests.good
    lines=base.ManagedCrossDayTests.lines
    capture=base.ManagedCrossDayTests.capture
    day_start=base.ManagedCrossDayTests.day_start
    query=base.ManagedCrossDayTests.query

    def fail_initial(self,r,c,groups):
        original=_Sql._execute_cursor; hits=[]
        def fail(driver,statement,parameters,*,on_executed=None):
            if statement=='INSERT INTO order_coverage VALUES(?,?,?,?,?,?,?,?)' and not hits:
                try: return original(driver,statement.replace('order_coverage','synthetic_missing_table'),parameters,on_executed=on_executed)
                except sqlite3.DatabaseError as exc: hits.append(exc.sqlite_errorcode); raise
            return original(driver,statement,parameters,on_executed=on_executed)
        with patch.object(_Sql,'_execute_cursor',fail):
            result=self.day_start(r,DAY,c,groups,())
        self.assertEqual(hits,[sqlite3.SQLITE_ERROR]); self.assertEqual(result.status,'DEFERRED')
        v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
        self.assertEqual(v['domain']['order_coverage'],[]); self.assertEqual(v['domain']['shipments'],[])
        self.assertEqual(v['unapplied_query_items'],c.expected_items)
        self.assertEqual(len(v['not_applied']),1)
        return v['pending_works'][0][0]

    def test_actual_i5_rollback_next_day_full_scope_handoff(self):
        a,b,g,h=self.lines(); first=self.capture((a,))
        with pr._open_workflow(self.ref) as r:
            old=self.fail_initial(r,first,(g,))
        with pr._open_workflow(self.ref) as r:
            result=self.day_start(r,NEXT,self.capture((newer(a),b),('A',),NEXT),(g,h),('A',))
            self.assertEqual(result.status,'OPENED');self.assertNotIn(old,result.pending_works)
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(v['unapplied_query_items'],())
            self.assertEqual(len(v['domain']['shipments']),2);self.assertEqual(len(v['domain']['order_coverage']),1)
            self.assertEqual(len(v['not_applied']),1);domain=v['domain']
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),domain)

    def test_successful_narrower_scope_cannot_retire_failed_q(self):
        a,b,g,h=self.lines(); p=cap.partition('p1',cap.scope(0,4))
        first=self.capture((a,),parts=(p,),results=(cap.result(p,(cap.page(a),)),))
        with pr._open_workflow(self.ref) as r:
            old=self.fail_initial(r,first,(g,))
            result=self.day_start(r,NEXT,self.capture((newer(a),b),('A',),NEXT),(g,h),('A',))
            self.assertIn(old,result.pending_works)
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));self.assertEqual(v['domain']['order_coverage'][-1][4:6],(0,'PARTIAL'));self.assertTrue(json.loads(v['domain']['order_coverage'][-1][7])['outstanding_ranges'])
            t=flow._target('CP01','E');e=v['history'][-1]
            start=self.good(r.execute('start_close','CMD_P','CP01',NEXT,WorkKind.P,(t,),e,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_PE',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',start['work'],1,t,1,'000000000003'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrences':[list(b.occurrence)]}},coverage_execution=e))

    def test_recorded_begin_scope_cannot_be_dropped_at_finish(self):
        a,b,g,h=self.lines();p=cap.partition('p1',cap.scope(0,4));c=self.capture((a,),parts=(p,),results=(cap.result(p,(cap.page(a),)),))
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_Q','CP01',DAY,WorkKind.Q,query_scope_v2=_query_scope_v2(c)))
            e=q['after']['attempts'][0][0];narrow=self.capture((a,))
            result=r.execute('finish_query_cycle','CMD_BAD',e,'EVIDENCE_SYN',1,batch=narrow.batch_for(('p1',),0),capture_v2=json.loads(narrow.canonical),capture_sha256=narrow.sha256,groups=(g,))
            self.assertFalse(result.ok,result);self.assertTrue(result.nonapply_confirmed,result);self.assertEqual(result.error,'QUERY_START_SCOPE_UNCONFIRMED')
            self.assertEqual(self.good(r.order_view('CP01'))['order_coverage'],[])
            self.query(r,'CMD_OK',e,c,(g,))

    def test_external_shipped_observation_does_not_create_mock_tracking(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,b)),(g,h),())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));e=v['history'][-1]
            t,u=(flow._target('CP01',k) for k in ('D','E'))
            start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,(t,u),e,'EVIDENCE_SYN'))
            w=start['work'];self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            result=self.day_start(r,NEXT,self.capture((newer(a,status='SHIPPED'),newer(b)),('A','B'),NEXT),(g,h),('A','B'))
            self.assertIn(w,result.pending_works)
            domain=self.good(r.order_view('CP01'));ships={s[1]:s for s in domain['shipments']}
            self.assertEqual(ships[t][7],w);self.assertEqual(ships[t][4],'FROZEN_HELD');self.assertEqual(ships[u][4],'OPEN')
            self.assertFalse(domain['mock_box_tracking']);self.assertTrue(any(json.loads(o[4])['status']=='SHIPPED' for o in domain['order_observations']))
