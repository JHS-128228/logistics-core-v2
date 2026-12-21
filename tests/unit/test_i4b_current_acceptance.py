"""I4b target expectations (baseline failures expected). Synthetic CORE pairs."""
import json, sqlite3, unittest
from datetime import timedelta
from dataclasses import replace
from contextlib import closing
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
import test_i4a2_acceptance_candidate as helper
from test_data04_ds_s02_retirement_f01 import obs, apply, detail, DAY, BASE

class Current(unittest.TestCase):
    pair=helper.Acceptance.pair; applied=helper.Acceptance.applied; begin=helper.Acceptance.begin; close=helper.Acceptance.close
    def check_db(self,ref,day,want,old=None):
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
            if old: self.assertEqual(c.execute('SELECT state FROM work_executions WHERE work=?',(old['work'],)).fetchone(),(old['after']['work'][0][6],))
            self.assertEqual(c.execute('SELECT state FROM work_sessions WHERE account=? AND day=?',('NV01',day.isoformat())).fetchone(),(want,))
    def scenario_old_q(self,empty=False,raw=False):
        ref=self.pair(); day=DAY+timedelta(days=1)
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'OLD',0)
            if raw:
                r.record_synthetic_response(q,'REQ_TEST','TRY_TEST',BASE,json.dumps({'synthetic_item':'A','quantity':5}).encode(),ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)
            old=self.applied(r.execute('pause','CMD_OLD_FAIL',q,'EVIDENCE_FAIL',failed=True))
            q=self.begin(r,'NEW',1); a=obs('A',5)
            keys=[] if empty else ['A']; observations=[] if empty else [a]
            current=self.applied(apply(r,'NEW',q,keys,observations,keys,0,1))
            self.assertEqual(detail(current)[2],'SUCCESS')
            if empty:
                f=self.applied(r.execute('start_close','CMD_FINAL_EMPTY','NV01',day,WorkKind.F,(),q,'EVIDENCE_START')); key='CMD_FINAL_EMPTY'
            else:
                f=self.close(r,'F',1,WorkKind.F,a,q,'0000000041'); key='CMD_END_F'
            self.assertEqual(f['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual(self.applied(r.history('CMD_OLD_FAIL')),old)
        with pr._open_workflow(ref) as r:
            self.assertEqual(self.applied(r.history(key)),f)
            self.assertEqual(len(self.applied(r.order_view('NV01'))['mock_box_tracking']),0 if empty else 1)
        self.check_db(ref,day,'OPEN' if raw else 'CLOSED',old)
    def test_01_nonempty_old_sessionless_failed(self): self.scenario_old_q()
    def test_02_empty_old_sessionless_failed(self): self.scenario_old_q(empty=True)
    def test_03_common_partial_then_final(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'NEW',0); b=obs('B',5)
            self.applied(apply(r,'NEW',q,['B'],[b],['B'],0))
            p=self.close(r,'P',0,WorkKind.P,b,q,'0000000042')
            self.assertEqual(p['after']['session'][0][3],'OPEN')
            f=self.applied(r.execute('start_close','CMD_FINAL_EMPTY','NV01',DAY,WorkKind.F,(),q,'EVIDENCE_START'))
            self.assertEqual(f['after']['order_domain'],p['after']['order_domain'])
        self.check_db(ref,DAY,'CLOSED')
    def test_04_current_partial_keeps_open(self):
        ref=self.pair()
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'NEW',0); b=obs('B',5)
            old=self.applied(apply(r,'NEW',q,['A','B'],[b],['A','B'],0))
            self.assertEqual(detail(old),({'A':'MISSING','B':'PLANNED'},0,'PARTIAL'))
            self.close(r,'F',0,WorkKind.F,b,q,'0000000043')
        self.check_db(ref,DAY,'OPEN',old)
    def scenario_frozen(self,prior):
        ref=self.pair(); day=DAY+timedelta(days=int(prior))
        with pr._open_workflow(ref) as r:
            q=self.begin(r,'OLD',0); a,b=obs('A',5),obs('B',5)
            keys=['A'] if prior else ['A','B']; items=[a] if prior else [a,b]
            self.applied(apply(r,'OLD',q,keys,items,keys,0))
            t=next(s[1] for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A')
            run=self.applied(r.execute('start_close','CMD_FREEZE_A','NV01',DAY,WorkKind.P,(t,),q,'EVIDENCE_START'))
            old=self.applied(r.execute('pause','CMD_PAUSE_A',run['after']['attempts'][-1][0],'EVIDENCE_PAUSE'))
            if prior:
                q=self.begin(r,'NEW',1); a2=replace(a,response_ref='RESPONSE_A2',version=2)
                current=self.applied(apply(r,'NEW',q,['A','B'],[a2,b],['A','B'],1,1))
                self.assertEqual(detail(current)[2],'SUCCESS')
            frozen=next(s for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A')
            self.assertEqual((frozen[3],frozen[6]),('FROZEN',old['work']))
            self.close(r,'F',int(prior),WorkKind.F,b,q,'0000000045')
            self.assertEqual(next(s for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]=='A'),frozen)
            if not prior:
                duplicate=r.execute('start_close','CMD_DUP','NV01',day,WorkKind.P,(frozen[1],),q,'EVIDENCE_DUP')
                self.assertTrue(duplicate.nonapply_confirmed,duplicate)
        self.check_db(ref,DAY,'OPEN',old)
        self.check_db(ref,day,'CLOSED' if prior else 'OPEN',old)
    def test_05_current_paused_run_keeps_open(self): self.scenario_frozen(False)
    def test_06_prior_disjoint_frozen_run(self): self.scenario_frozen(True)
    def test_08_old_raw_scope_unconfirmed_keeps_open(self): self.scenario_old_q(raw=True)

if __name__=='__main__': unittest.main(verbosity=2)
