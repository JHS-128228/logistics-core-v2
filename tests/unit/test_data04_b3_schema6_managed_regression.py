"""Independent expected workflow facts, synthetic managed Pair; no real API."""
import unittest
import sqlite3
from contextlib import nullcontext
from unittest.mock import patch
from datetime import timedelta
from logistics_core.database import _Sql
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import DeliveryComposition
from test_order_resolution import obs, newer
import test_data04_b3_schema6_managed_cross_day as cross
import test_data04_b3_schema6_managed_integration as fixture


class ManagedResidualTests(unittest.TestCase):
    setUp = fixture.ManagedSchema6Tests.setUp
    good = fixture.ManagedSchema6Tests.good
    capture = cross.ManagedCrossDayTests.capture
    day_start = cross.ManagedCrossDayTests.day_start

    def test_mixed_rollover_mapping_failure_does_not_block_independent_releases(self):
        """One unmapped replan must not hold two positively resolved siblings."""
        self._mixed_case(lose_ack=False)

    def test_mixed_rollover_finish_ack_loss_reenters_without_duplicate_processing(self):
        self._mixed_case(lose_ack=True)

    def _mixed_case(self, *, lose_ack):
        account = 'CP01'
        a,b,c,d = (obs(k,account=account,order_key=o,initial_quantity=2,remaining_quantity=2)
                   for k,o in [('A','01'),('B','02'),('C','03'),('D','04')])
        groups = tuple(DeliveryComposition(account,o.order_key,k,(o.item_key,),True,'HANJIN')
                       for o,k in zip((a,b,c,d),('D','E','G','H'),strict=True))
        ta,tb,tc,td = (flow._target(account,k) for k in ('D','E','G','H'))
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.day_start(r,cross.DAY,self.capture((a,b,c)),groups[:3],()).status,'OPENED')
            view = self.good(r._day_start_view(account,capture_context=True,i5_context=True))
            start = self.good(r.execute('start_close','CMD_F',account,cross.DAY,WorkKind.F,tuple(sorted((ta,tb,tc))),view['history'][-1],'EVIDENCE_SYN'))
            old_work = start['work']
            self.good(r.execute('pause','CMD_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            a2 = newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1,code='SYN-MISSING')
            b2 = newer(b,status='CANCELLED',remaining_quantity=0)
            c2 = newer(c)
            capture=self.capture((a2,b2,c2,d),('A','B','C'),cross.NEXT)
            owner=r._guard; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kwargs):
                ctx=owner.fence._context; pending=owner.fence.record['pending_intent']
                if (stmt=='COMMIT' and ctx is not None and sql is ctx.witness._sql and
                        pending['stage']=='APPLY' and pending['action']=='FINISH_CLOSE_CYCLE' and not hits):
                    hits.append(True);original(sql,stmt,*args,**kwargs)
                    raise sqlite3.OperationalError('synthetic mixed rollover ACK loss')
                return original(sql,stmt,*args,**kwargs)
            with patch.object(_Sql,'execute',execute) if lose_ack else nullcontext():
                result = self.day_start(r,cross.NEXT,capture,groups,('A','B','C'))
            self.assertEqual(hits,[True] if lose_ack else [])
            self.assertIn(old_work,result.pending_works)
            view = self.good(r._day_start_view(account,capture_context=True,i5_context=True))
            self.assertFalse(any(w[6]=='RUNNING' for w in view['pending_works']))
            # An independent, normal new shipment remains usable even if old work is pending.
            coverage=view['history'][-1]
            p=self.good(r.execute('start_close','CMD_P2',account,cross.NEXT,WorkKind.P,(td,),coverage,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_P2_END',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox(account,p['work'],1,td,1,'000000000099'),),resolutions={td:{'disposition':'MOCK_COMPLETED','occurrences':[list(d.occurrence)]}},coverage_execution=coverage))
            final=self.good(r.order_view(account))
            ships={s[1]:s for s in final['shipments']}
            self.assertEqual(ships[ta][7],old_work)
            self.assertEqual(ships[td][4],'MOCK_COMPLETED')
            self.assertEqual(len(final['mock_box_tracking']),1)
        # Reopen and verify the actual durable business state; no fixture state mutation.
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view(account)),final)
        with self.subTest(delivery='confirmed cancellation'):
            self.assertEqual((ships[tb][4],ships[tb][7]),('EXCLUDED',None))
        with self.subTest(delivery='unchanged unshipped'):
            self.assertEqual((ships[tc][4],ships[tc][7]),('OPEN',None))

        # Reentry does not re-fetch or repeatedly resume the unresolved A.
        with pr._open_workflow(self.ref) as r:
            before=self.good(r._day_start_view(account,capture_context=True,i5_context=True))
            def never(*args): self.fail('no additional capture needed')
            result=r.day_start(account,cross.NEXT,never,as_of=capture.acquired_at+timedelta(minutes=2))
            self.assertEqual(result.status,'ALREADY_OPEN')
            self.assertEqual(result.applied_commands,())
            after=self.good(r._day_start_view(account,capture_context=True,i5_context=True))
            self.assertEqual(after['domain'],before['domain'])
            self.assertEqual(after['attempts'],before['attempts'])
            # The released C can actually be processed with the same day's Q.
            p=self.good(r.execute('start_close','CMD_P3',account,cross.NEXT,WorkKind.P,(tc,),coverage,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_P3_END',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox(account,p['work'],1,tc,1,'000000000098'),),resolutions={tc:{'disposition':'MOCK_COMPLETED','occurrences':[list(c2.occurrence)]}},coverage_execution=coverage))
            final=self.good(r.order_view(account))
            ships={s[1]:s for s in final['shipments']}
            self.assertEqual(ships[ta][7],old_work)
            self.assertEqual(ships[tc][4],'MOCK_COMPLETED')
            self.assertEqual(len(final['mock_box_tracking']),2)
