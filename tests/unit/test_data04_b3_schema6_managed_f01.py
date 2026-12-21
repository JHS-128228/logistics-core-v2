import json,unittest,sqlite3
from unittest.mock import patch
from contextlib import nullcontext, ExitStack
from dataclasses import replace
from logistics_core.database import _Sql
from datetime import timedelta
from contextlib import closing
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import DeliveryComposition
from logistics_core.product_master import ManagementEdit
from test_order_resolution import obs,newer
import test_data04_b3_schema6_managed_cross_day as cross
import test_data04_b3_schema6_managed_integration as fixture
import test_data04_b3_capture_v2 as captures

class F01ManagedTests(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    capture=cross.ManagedCrossDayTests.capture
    day_start=cross.ManagedCrossDayTests.day_start
    query=fixture.ManagedSchema6Tests.query
    def test_master_changed_after_q(self):
        self._case(lose_ack=False)
    def test_master_changed_after_q_finish_ack_loss(self):
        self._case(lose_ack=True)
    def test_master_changed_after_resume_before_new_finish(self):
        self._case(lose_ack=False,change_at='RESUME')
    def test_master_changed_after_finish_selection_reentry(self):
        self._case(lose_ack=False,change_at='FINISH')
    def _case(self, *, lose_ack, change_at='AFTER_Q'):
        m=pr._PersistentMasterManager(self.ref)
        self.good(m.execute('register_product',change_id='AUDIT-EXTRA',actor_ref='TEST',reason='SYNTHETIC',product_name='AUDIT SECOND',components=((1,1),),code='SYN-TWO'))
        a,b,c,d=(obs(k,account='CP01',order_key=o,initial_quantity=n,remaining_quantity=n,code=code) for k,o,n,code in [('AUD-A','SYN01',9,'SYN-TWO'),('AUD-B','SYN02',5,'SYN-ONE'),('AUD-C','SYN03',7,'SYN-ONE'),('AUD-D','SYN04',6,'SYN-ONE')])
        groups=tuple(DeliveryComposition('CP01',o.order_key,k,(o.item_key,),True,'HANJIN') for o,k in zip((a,b,c,d),('AUD1','AUD2','AUD3','AUD4')))
        targets=tuple(flow._target('CP01',k) for k in ('AUD1','AUD2','AUD3','AUD4'))
        ta,tb,tc,td=targets
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.day_start(r,cross.DAY,self.capture((a,b,c)),groups[:3],()).status,'OPENED')
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True)); e=v['history'][-1]
            run=self.good(r.execute('start_close','CMD_AUD_F','CP01',cross.DAY,WorkKind.F,tuple(sorted(targets[:3])),e,'EVIDENCE_SYN')); work=run['work']
            self.good(r.execute('pause','CMD_AUD_PAUSE',run['after']['attempts'][0][0],'EVIDENCE_SYN'))
            a2,b2,c2=newer(a),newer(b,status='CANCELLED',remaining_quantity=0),newer(c)
            cap=self.capture((a2,b2,c2,d),('AUD-A','AUD-B','AUD-C'),cross.NEXT)
            q=self.good(r.execute('begin','CMD_AUD_Q2','CP01',cross.NEXT,WorkKind.Q)); e2=q['after']['attempts'][0][0]
            self.query(r,'CMD_AUD_Q2E',e2,cap,groups,position=1)
            view=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(set(view['rollover_preflight']['ready_targets']),{ta,tc})
            print('Q historical eligible',view['rollover_preflight'],flush=True)
        edits=[]
        def disable():
            mv=self.good(m.read_management((('product_codes',('SYN-TWO',)),)))
            edit=ManagementEdit('product_codes',('SYN-TWO',),mv.rows[0].row_version,(('is_active',False),))
            change=self.good(m.execute('edit',origin=mv.origin,edits=(edit,),change_id='AUDIT-DISABLE',actor_ref='TEST',reason='SYNTHETIC'))
            self.assertEqual(change.outcome,'CHANGED'); edits.append(change.revision_id)
        if change_at=='AFTER_Q': disable()
        with pr._open_workflow(self.ref) as r:
            def never(*args): self.fail('already applied Q; no new capture expected')
            before=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(set(before['rollover_preflight']['ready_targets']),{ta,tc})
            self.assertEqual(set(before['rollover_preflight']['current_ready_targets']),{tc} if change_at=='AFTER_Q' else {ta,tc})
            owner=r._guard; original=_Sql.execute; hits=[]
            def execute(sql,stmt,*args,**kwargs):
                ctx=owner.fence._context; pending=owner.fence.record['pending_intent']
                if (stmt=='COMMIT' and ctx is not None and sql is ctx.witness._sql and
                        pending['stage']=='APPLY' and pending['action']=='FINISH_CLOSE_CYCLE' and not hits):
                    hits.append(True);original(sql,stmt,*args,**kwargs)
                    raise sqlite3.OperationalError('synthetic F01 ACK loss')
                return original(sql,stmt,*args,**kwargs)
            real_execute=r.execute
            def interleaved(name,*args,**kwargs):
                # Separate verified MASTER operation between managed commands.
                # Never patch the business transition or authority validator.
                if change_at=='FINISH' and name=='finish_close_cycle' and not edits: disable()
                result=real_execute(name,*args,**kwargs)
                if change_at=='RESUME' and name=='resume' and not edits: disable()
                return result
            with ExitStack() as stack:
                if lose_ack: stack.enter_context(patch.object(_Sql,'execute',execute))
                if change_at!='AFTER_Q': stack.enter_context(patch.object(r,'execute',interleaved))
                result=r.day_start('CP01',cross.NEXT,never,as_of=cap.acquired_at+timedelta(minutes=2))
            self.assertEqual(len(edits),1)
            if change_at=='FINISH':
                # An already selected stale intent may fail atomically. The
                # old key/hash cannot be changed; normal bounded reentry must
                # use the current subset in a distinct attempt, without Q.
                failed=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
                held={s[1]:s for s in failed['domain']['shipments']}
                self.assertTrue(all(held[t][7]==work for t in (ta,tb,tc)))
                terminal={k:v for k,v in failed['housekeeping_dispatches'].items() if v[1]=='NOT_APPLIED'}
                self.assertTrue(terminal)
                self.assertFalse(any(w[6]=='RUNNING' for w in failed['pending_works']))
                result=r.day_start('CP01',cross.NEXT,never,as_of=cap.acquired_at+timedelta(minutes=2))
                after=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
                self.assertTrue(all(after['housekeeping_dispatches'][k]==v for k,v in terminal.items()))
            self.assertEqual(hits,[True] if lose_ack else [])
            self.assertEqual(result.status,'OPENED')
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True)); ships={s[1]:s for s in v['domain']['shipments']}
            print('status',result.status,result.reason if hasattr(result,'reason') else result,'ship states',[(s[3],s[4],s[5],s[7]) for s in ships.values()],flush=True)
            self.assertEqual(ships[ta][7],work)
            self.assertFalse(v['domain']['mock_box_tracking'])
            self.assertEqual((ships[tb][4],ships[tb][7]),('EXCLUDED',None))
            self.assertEqual((ships[tc][4],ships[tc][7]),('OPEN',None))
            self.assertFalse(any(w[6]=='RUNNING' for w in v['pending_works']))
            p=self.good(r.execute('start_close','CMD_AUD_NEW','CP01',cross.NEXT,WorkKind.P,(td,),e2,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_AUD_NEWE',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(flow.MockBox('CP01',p['work'],1,td,i,f'{501+i:012d}') for i in (1,2)),resolutions={td:{'disposition':'MOCK_COMPLETED','occurrences':[list(d.occurrence)]}},coverage_execution=e2))
            final=self.good(r.order_view('CP01'));self.assertEqual(len(final['mock_box_tracking']),2)
            # Already applied cleanup is not repeated, and the released C can
            # close from the same Q without another acquisition.
            prev=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            again=r.day_start('CP01',cross.NEXT,never,as_of=cap.acquired_at+timedelta(minutes=3))
            self.assertEqual(again.applied_commands,())
            now=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(now['attempts'],prev['attempts'])
            self.assertEqual(now['domain'],prev['domain'])
            p=self.good(r.execute('start_close','CMD_AUD_C','CP01',cross.NEXT,WorkKind.P,(tc,),e2,'EVIDENCE_SYN'))
            self.good(r.execute('finish_close_cycle','CMD_AUD_CE',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(flow.MockBox('CP01',p['work'],1,tc,i,f'{601+i:012d}') for i in (1,2)),resolutions={tc:{'disposition':'MOCK_COMPLETED','occurrences':[list(c2.occurrence)]}},coverage_execution=e2))
            final=self.good(r.order_view('CP01')); self.assertEqual(len(final['mock_box_tracking']),4)
            self.assertEqual(next(s for s in final['shipments'] if s[1]==ta)[7],work)
            # Account isolation: another channel on the same managed Pair
            # can actually query and close its own independent delivery.
            if change_at=='AFTER_Q' and not lose_ack:
                nv=obs('NV-SYN',account='NV01',order_key='NV-SYN-O',initial_quantity=2,remaining_quantity=2)
                part=captures.partition('p1',captures.scope(account='NV01',endpoint='NV_LIST'))
                nc=captures.Capture('NV01','SYN-NV-CAP',captures.BASE+timedelta(days=10),(),(nv,),(part,),(captures.result(part,(captures.page(nv),)),))
                group=DeliveryComposition('NV01',nv.order_key,nv.item_key,(nv.item_key,),True,'HANJIN')
                q=self.good(r.execute('begin','CMD_AUD_NVQ','NV01',cross.DAY,WorkKind.Q));ne=q['after']['attempts'][0][0]
                self.query(r,'CMD_AUD_NVQE',ne,nc,(group,))
                nt=flow._target('NV01',nv.item_key)
                p=self.good(r.execute('start_close','CMD_AUD_NVF','NV01',cross.DAY,WorkKind.F,(nt,),ne,'EVIDENCE_SYN'))
                nend=self.good(r.execute('finish_close_cycle','CMD_AUD_NVFE',p['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=(flow.MockBox('NV01',p['work'],1,nt,1,'000000000701'),),resolutions={nt:{'disposition':'MOCK_COMPLETED','occurrences':[list(nv.occurrence)]}},coverage_execution=ne))
                self.assertEqual(nend['after']['session'][0][3],'CLOSED')
                self.assertEqual(self.good(r.order_view('CP01')),final)

        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('CP01')),final)
        with closing(sqlite3.connect((self.ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)]);self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])
        print('F01: A protected, B excluded, C and D completed, no duplicate acquisition; integrity PASS',flush=True)
    def test_all_selected_plans_lost_after_resume_then_reactivated(self):
        """No new FINISH intent for an empty current subset; later recovery uses the same Q."""
        m=pr._PersistentMasterManager(self.ref)
        a=obs('SYN-ONLY',account='CP01',order_key='SYN-ONLY-O',initial_quantity=2,remaining_quantity=2)
        g=DeliveryComposition('CP01',a.order_key,'SYN-ONLY-D',(a.item_key,),True,'HANJIN')
        t=flow._target('CP01',g.external_delivery_key)
        def active(value,change_id):
            mv=self.good(m.read_management((('product_codes',('SYN-ONE',)),)))
            edit=ManagementEdit('product_codes',('SYN-ONE',),mv.rows[0].row_version,(('is_active',value),))
            self.assertEqual(self.good(m.execute('edit',origin=mv.origin,edits=(edit,),change_id=change_id,actor_ref='TEST',reason='SYNTHETIC')).outcome,'CHANGED')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.day_start(r,cross.DAY,self.capture((a,)),(g,),()).status,'OPENED')
            view=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            run=self.good(r.execute('start_close','CMD_ONLY_F','CP01',cross.DAY,WorkKind.F,(t,),view['history'][-1],'EVIDENCE_SYN'))
            work=run['work']; self.good(r.execute('pause','CMD_ONLY_PAUSE',run['after']['attempts'][0][0],'EVIDENCE_SYN'))
            a2=newer(a); c=self.capture((a2,),(a.item_key,),cross.NEXT)
            q=self.good(r.execute('begin','CMD_ONLY_Q2','CP01',cross.NEXT,WorkKind.Q)); e=q['after']['attempts'][0][0]
            self.query(r,'CMD_ONLY_Q2E',e,c,(g,),position=1)
            def never(*args): self.fail('Q must be reused')
            real_execute=r.execute; hits=[]; finish=[]
            def interleave(name,*args,**kwargs):
                if name=='finish_close_cycle': finish.append(name)
                result=real_execute(name,*args,**kwargs)
                if name=='resume' and not hits:
                    active(False,'ONLY-DISABLED'); hits.append(True)
                return result
            with patch.object(r,'execute',interleave):
                result=r.day_start('CP01',cross.NEXT,never,as_of=c.acquired_at+timedelta(minutes=1))
            self.assertEqual(hits,[True]); self.assertEqual(finish,[])
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            self.assertEqual(v['domain']['shipments'][0][7],work)
            self.assertFalse(any(w[6]=='RUNNING' for w in v['pending_works']))
            before=v['attempts']
            r.day_start('CP01',cross.NEXT,never,as_of=c.acquired_at+timedelta(minutes=2))
            self.assertEqual(self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))['attempts'],before)
            active(True,'ONLY-ENABLED')
            result=r.day_start('CP01',cross.NEXT,never,as_of=c.acquired_at+timedelta(minutes=3))
            self.assertEqual(result.status,'OPENED')
            v=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True)); sh=v['domain']['shipments'][0]
            self.assertEqual((sh[4],sh[7]),('OPEN',None))
            self.assertNotIn(work,result.pending_works)
            self.assertEqual(v['history'][-1],e)
            final=v['domain']
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('CP01')),final)

if __name__=='__main__':unittest.main(verbosity=2)
