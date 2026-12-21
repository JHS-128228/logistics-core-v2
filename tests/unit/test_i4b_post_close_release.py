"""I4b-A acceptance extension from independent baseline; synthetic only. Run after implementation. Baseline expected failure at final CLOSED assertions."""
import unittest, shutil, sqlite3
from dataclasses import replace
from datetime import timedelta
from contextlib import closing
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import MockBox
from test_data04_ds_s02_retirement_f01 import create, obs, apply, detail, DAY
class PostCloseAcceptance(unittest.TestCase):
    def val(self,x):
        self.assertTrue(x.ok,str(x.error)); return x.value
    def pair(self):
        ref=create(); self.addCleanup(shutil.rmtree,ref.path); return ref
    def query(self,r,key,offset,source,observed,expected,pos):
        q=self.val(r.execute('begin','CMD_BEGIN_'+key,'NV01',DAY+timedelta(days=offset),WorkKind.Q))['after']['attempts'][-1][0]
        v=self.val(apply(r,key,q,source,observed,expected,pos,offset)); return q,v
    def target(self,r,item):
        return next(s for s in self.val(r.order_view('NV01'))['shipments'] if s[2]==item)
    def start(self,r,key,day,kind,targets,q):
        return self.val(r.execute('start_close','CMD_START_'+key,'NV01',DAY+timedelta(days=day),kind,tuple(targets),q,'EVIDENCE_START'))
    def complete(self,r,key,run,o,target,q,base):
        boxes=tuple(MockBox('NV01',run['work'],1,target,i,f'{base+i:010d}') for i in range(1,(o.remaining_quantity+4)//5+1))
        return self.val(r.execute('finish_close_cycle','CMD_FIN_'+key,run['after']['attempts'][-1][0],'EVIDENCE_FINISH',mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(o.occurrence)}},coverage_execution=q))
    def test_release_then_next_day_same_target(self):
        ref=self.pair(); a=obs('PRIOR_11',11); b=obs('TODAY_6',6)
        a2=replace(a,version=2,response_ref='FRESH_A2'); a3=replace(a,version=3,response_ref='FRESH_A3')
        with pr._open_workflow(ref) as r:
            q1,_=self.query(r,'A',0,[a.item_key],[a],[a.item_key],0); t=self.target(r,a.item_key)[1]
            old=self.start(r,'A',0,WorkKind.F,[t],q1); paused=self.val(r.execute('pause','CMD_PAUSE_A',old['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            q2,new=self.query(r,'B',1,[a.item_key,b.item_key],[a2,b],[a.item_key,b.item_key],1)
            self.assertEqual(detail(new)[2],'SUCCESS'); frozen=self.target(r,a.item_key)
            self.assertEqual((frozen[3],frozen[6]),('FROZEN',old['work']))
            f=self.complete(r,'B',self.start(r,'B',1,WorkKind.F,[self.target(r,b.item_key)[1]],q2),b,self.target(r,b.item_key)[1],q2,100)
            # Save the result; exercise release and next-day processing even on the baseline.
            today_state=f['after']['session'][0][3]
            self.assertEqual(self.target(r,a.item_key),frozen)
            rr=self.val(r.execute('resume','CMD_RELEASE_RESUME',old['work'],rollover_day=DAY+timedelta(days=1)))
            released=self.val(r.execute('finish_close_cycle','CMD_RELEASE',rr['after']['attempts'][-1][0],'EVIDENCE_RELEASE',mock_boxes=(),resolutions={t:{'disposition':'SAFE_UNSHIPPED','occurrence':list(a2.occurrence)}},coverage_execution=q2,rollover_day=DAY+timedelta(days=1)))
            self.assertEqual(released['after']['work'][0][6],'ROLLED_OVER'); self.assertEqual(self.target(r,a.item_key)[1],t); self.assertEqual(self.target(r,a.item_key)[3],'OPEN'); self.assertIsNone(self.target(r,a.item_key)[6])
            self.assertEqual(len(self.val(r.order_view('NV01'))['mock_box_tracking']),2)
            q3,v=self.query(r,'C',2,[a.item_key],[a3],[a.item_key],2); self.assertEqual(detail(v)[2],'SUCCESS')
            self.assertEqual(self.target(r,a.item_key)[1],t)
            f3=self.complete(r,'C',self.start(r,'C',2,WorkKind.F,[t],q3),a3,t,q3,200)
            self.assertEqual(f3['after']['session'][0][3],'CLOSED'); self.assertEqual(len(self.val(r.order_view('NV01'))['mock_box_tracking']),5)
            self.assertEqual(self.val(r.history('CMD_PAUSE_A')),paused)
        with pr._open_workflow(ref) as r: self.assertEqual(self.val(r.history('CMD_FIN_C')),f3)
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            sessions=dict(c.execute('SELECT day,state FROM work_sessions WHERE account=?',('NV01',)))
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual(sessions[DAY.isoformat()],'OPEN') # I4b-B not invoked
        self.assertEqual(sessions[(DAY+timedelta(days=2)).isoformat()],'CLOSED')
        print('release completed, same target, 5 boxes total; day2 at F:',today_state,'day2 after release/day3:',sessions[(DAY+timedelta(days=1)).isoformat()],flush=True)
        self.assertEqual((today_state,sessions[(DAY+timedelta(days=1)).isoformat()]),('CLOSED','CLOSED'))
if __name__=='__main__': unittest.main(verbosity=2)
