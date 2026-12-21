"""Pre-implementation acceptance scenarios for CONTRACT.md (not executed).
After candidate implementation: PYTHONPATH=src:tests/unit python this_file.py.
Expected business outcomes independent of future implementation results.
Uses only existing synthetic fixtures and proposed handoff_query_scope wire.
"""
import shutil
import unittest
from copy import deepcopy
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import MockBox
from test_data04_ds_s02_retirement_f01 import create, obs, apply, detail, DAY

class Acceptance(unittest.TestCase):
    def pair(self):
        ref=create()
        self.addCleanup(shutil.rmtree,ref.path)
        return ref

    def applied(self,result):
        self.assertTrue(result.ok, str(result.error))
        return result.value

    def begin(self,r,tag,offset,account='NV01'):
        q=self.applied(r.execute('begin','CMD_BEGIN_'+tag,account,DAY+timedelta(days=offset),WorkKind.Q))
        return q['after']['attempts'][-1][0]

    def handoff(self,r,key,old,successor):
        result=self.applied(r.execute('handoff_query_scope',key,old['work'],successor))
        expected=deepcopy(result['before'])
        expected['work'][0][6]='ROLLED_OVER'
        self.assertEqual(result['after'],expected)
        self.assertEqual(result['before']['attempts'],old['after']['attempts'])
        return result

    def close(self,r,tag,offset,kind,item,coverage,tracking):
        target=next(s[1] for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]==item.item_key)
        run=self.applied(r.execute('start_close','CMD_START_'+tag,'NV01',DAY+timedelta(days=offset),kind,(target,),coverage,'EVIDENCE_START'))
        boxes=(MockBox('NV01',run['work'],1,target,1,tracking),)
        result=self.applied(r.execute('finish_close_cycle','CMD_END_'+tag,run['after']['attempts'][-1][0],'EVIDENCE_END',mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(item.occurrence)}},coverage_execution=coverage))
        self.assertEqual(result['after']['run'][0][3],'COMPLETED')
        return result

    def test_partial_terminal_retirement_and_independent_common_close(self):
        ref=self.pair()
        b,d,e=(obs(k,5) for k in ('B','D','E'))
        with pr._open_workflow(ref) as r:
            q1=self.begin(r,'D1',0)
            old=self.applied(apply(r,'D1',q1,['A','B'],[b],['A','B'],0))
            self.assertEqual(detail(old),({'A':'MISSING','B':'PLANNED'},0,'PARTIAL'))
            self.close(r,'B',0,WorkKind.P,b,q1,'0000000001')
            q2=self.begin(r,'D2',1)
            today=self.applied(apply(r,'D2',q2,['D','E'],[d,e],['A','D','E'],0,1))
            self.assertEqual(detail(today),({'A':'MISSING','D':'PLANNED','E':'PLANNED'},0,'PARTIAL'))
            # The prior bookkeeping is deliberately not done yet; independent
            # current normal close must not wait for it (acceptance I4a2-15).
            p=self.close(r,'D',1,WorkKind.P,d,q2,'0000000002')
            f=self.close(r,'E',1,WorkKind.F,e,q2,'0000000003')
            self.assertEqual(p['after']['session'][0][3],'OPEN')
            self.assertEqual(f['after']['session'][0][3],'OPEN') # I4b is later
            h=self.handoff(r,'CMD_HANDOFF_D1',old,'CMD_Q_D2')
            self.assertEqual(self.applied(r.history('CMD_Q_D1')),old)
            self.assertEqual(self.applied(r.history('CMD_Q_D2')),today)
            self.assertEqual(len(h['after']['order_domain']['mock_box_tracking']),3)
        with pr._open_workflow(ref) as r:
            again=r.execute('handoff_query_scope','CMD_HANDOFF_D1',old['work'],'CMD_Q_D2')
            self.assertTrue(again.existing)
            self.assertEqual(self.applied(again),h)
            duplicate=r.execute('handoff_query_scope','CMD_HANDOFF_DUP',old['work'],'CMD_Q_D2')
            self.assertTrue(duplicate.nonapply_confirmed)

    def test_three_day_partial_handoff_then_actual_success(self):
        with pr._open_workflow(self.pair()) as r:
            q1=self.begin(r,'ONE',0)
            first=self.applied(apply(r,'ONE',q1,['A'],[],['A'],0))
            q2=self.begin(r,'TWO',1)
            second=self.applied(apply(r,'TWO',q2,['A'],[],['A'],0,1))
            self.assertEqual(detail(second),({'A':'MISSING'},0,'PARTIAL'))
            self.handoff(r,'CMD_HANDOFF_ONE',first,'CMD_Q_TWO')
            q3=self.begin(r,'THREE',2)
            a=obs('A',5)
            third=self.applied(apply(r,'THREE',q3,['A'],[a],['A'],0,2))
            self.assertEqual(detail(third),({'A':'PLANNED'},1,'SUCCESS'))
            h=self.handoff(r,'CMD_HANDOFF_TWO',second,'CMD_Q_THREE')
            self.assertEqual(h['after']['order_domain'],third['after']['order_domain'])

    def test_sessionless_failed_no_fake_session_and_wrong_account(self):
        with pr._open_workflow(self.pair()) as r:
            q1=self.begin(r,'OLD',0)
            first=self.applied(r.execute('pause','CMD_FAIL_OLD',q1,'EVIDENCE_FAIL',failed=True))
            self.assertEqual(first['after']['session'],[])
            q2=self.begin(r,'OTHER',1,'NV02')
            other=obs('X',5,'NV02')
            self.applied(apply(r,'OTHER',q2,['X'],[other],['X'],0,1,account='NV02'))
            rejected=r.execute('handoff_query_scope','CMD_WRONG_ACCOUNT',first['work'],'CMD_Q_OTHER')
            self.assertTrue(rejected.nonapply_confirmed)
            q3=self.begin(r,'NEW',1)
            a=obs('A',5)
            self.applied(apply(r,'NEW',q3,['A'],[a],['A'],0,1))
            h=self.handoff(r,'CMD_HANDOFF_FAILED',first,'CMD_Q_NEW')
            self.assertEqual(h['after']['session'],[])
            self.assertEqual(h['after']['attempts'][-1][3],'FAILED')

if __name__=='__main__': unittest.main(verbosity=2)
