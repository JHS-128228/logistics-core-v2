"""I5 through the real managed owner: external observation is not dispatch."""
import json
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import DeliveryComposition
from test_order_resolution import obs, newer
import test_data04_b3_schema6_managed_cross_day as base

DAY,NEXT=base.DAY,base.NEXT

class ExternalReconcileTests(unittest.TestCase):
    setUp=base.ManagedCrossDayTests.setUp
    good=base.ManagedCrossDayTests.good
    lines=base.ManagedCrossDayTests.lines
    capture=base.ManagedCrossDayTests.capture
    day_start=base.ManagedCrossDayTests.day_start
    query=base.ManagedCrossDayTests.query

    def freeze(self,r,lines,groups):
        self.day_start(r,DAY,self.capture(lines),groups,())
        v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
        e=v['history'][-1]
        targets=tuple(sorted(flow._target('CP01',g.external_delivery_key) for g in groups))
        start=self.good(r.execute('start_close','CMD_F','CP01',DAY,WorkKind.F,targets,e,'EVIDENCE_SYN'))
        self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
        return start['work']

    def test_full_group_external_observation_retires_old_run_no_mock(self):
        a,b,g,h=self.lines()
        b=obs('B',account='CP01',order_key=a.order_key,initial_quantity=2,remaining_quantity=2)
        g=DeliveryComposition('CP01',a.order_key,'D',('A','B'),True,'HANJIN')
        a2,b2=(newer(o,status='SHIPPED',confirmation='YES') for o in (a,b))
        c=self.capture((a2,b2),('A','B'),NEXT)
        with pr._open_workflow(self.ref) as r:
            w=self.freeze(r,(a,b),(g,))
            result=self.day_start(r,NEXT,c,(g,),('A','B'))
            self.assertNotIn(w,result.pending_works,result)
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            domain=v['domain']; sh=domain['shipments'][0]
            self.assertEqual(tuple(sh[4:]),('RECONCILE','EXTERNAL_SHIPMENT_RECONCILED',None,None,None,None))
            self.assertEqual([x[3] for x in v['sessions']],['CLOSED','OPEN'])
            self.assertEqual([x[3] for x in domain['shipment_items']],[2,2]);self.assertFalse(domain['mock_box_tracking'])
            self.assertEqual(sum(json.loads(x[4])['status']=='SHIPPED' for x in domain['order_observations']),2)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),domain)
            third=NEXT+timedelta(days=1)
            c3=self.capture((),(),third)
            self.assertEqual(self.day_start(r,third,c3,(),()).pending_works,())
            self.assertFalse(self.good(r.order_view('CP01'))['mock_box_tracking'])

    def test_mixed_group_missing_member_and_independent_cancel(self):
        a,b,g,h=self.lines()
        x=obs('X',account='CP01',order_key=a.order_key,initial_quantity=2,remaining_quantity=2)
        g=DeliveryComposition('CP01',a.order_key,'D',('A','X'),True,'HANJIN')
        a2=newer(a,status='SHIPPED',confirmation='YES')
        b2=newer(b,status='CANCELLED',remaining_quantity=0)
        c=self.capture((a2,b2),('A','B','X'),NEXT)
        with pr._open_workflow(self.ref) as r:
            w=self.freeze(r,(a,b,x),(g,h))
            result=self.day_start(r,NEXT,c,(g,h),('A','B','X'))
            self.assertIn(w,result.pending_works)
            ships={s[3]:s for s in self.good(r.order_view('CP01'))['shipments']}
            self.assertEqual(ships['D'][4],'FROZEN_HELD');self.assertEqual(ships['D'][7],w)
            self.assertEqual(ships['E'][4],'EXCLUDED')

    def test_partial_reconcile_and_unknown_residual_ownership(self):
        a,b,g,h=self.lines(); a2=newer(a,status='SHIPPED',confirmation='YES')
        c=self.capture((a2,),('A','B'),NEXT)
        with pr._open_workflow(self.ref) as r:
            w=self.freeze(r,(a,b),(g,h))
            result=self.day_start(r,NEXT,c,(g,),('A','B'))
            self.assertIn(w,result.pending_works)
            domain=self.good(r.order_view('CP01'));ships={s[3]:s for s in domain['shipments']}
            self.assertEqual(ships['D'][5],'EXTERNAL_SHIPMENT_RECONCILED');self.assertIsNone(ships['D'][7]);self.assertEqual(ships['E'][7],w)
            self.assertFalse(domain['mock_box_tracking'])

    def test_known_unowned_delivery_external_observation_closes_prior_session(self):
        a,b,g,h=self.lines()
        with pr._open_workflow(self.ref) as r:
            self.day_start(r,DAY,self.capture((a,)),(g,),())
            result=self.day_start(r,NEXT,self.capture((newer(a,status='SHIPPED',confirmation='YES'),b),('A',),NEXT),(g,h),('A',))
            self.assertEqual(result.pending_works,())
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True));domain=v['domain']
            ships={s[3]:s for s in domain['shipments']}
            self.assertEqual(ships['D'][5],'EXTERNAL_SHIPMENT_RECONCILED');self.assertIsNone(ships['D'][7]);self.assertFalse(domain['mock_box_tracking'])
            self.assertEqual([x[3] for x in v['sessions']],['CLOSED','OPEN'])
            t=flow._target('CP01','E');e=v['history'][-1]
            start=self.good(r.execute('start_close','CMD_F_NEW','CP01',NEXT,WorkKind.F,(t,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_F_NEW_END',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('CP01',start['work'],1,t,1,'000000000009'),),resolutions={t:{'disposition':'MOCK_COMPLETED','occurrences':[list(b.occurrence)]}},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(len(self.good(r.order_view('CP01'))['mock_box_tracking']),1)
