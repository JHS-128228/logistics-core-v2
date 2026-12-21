"""R2 candidate tests, to run against implementation only; synthetic isolated pairs.
PYTHONPATH=src:tests/unit python /path/to/test_i4a2_r2_resume_candidate.py
"""
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import MockBox
from test_data04_ds_s02_retirement_f01 import obs, apply, detail
import test_i4a2_acceptance_candidate as r1

class ResumeAcceptance(r1.Acceptance):
    def test_latest_q_resume_and_common_close_before_old_handoff(self):
        ref=self.pair()
        a,d,e=(obs(k,5) for k in ('A','D','E'))
        with pr._open_workflow(ref) as r:
            q1=self.begin(r,'R2_D1',0)
            old=self.applied(apply(r,'R2_D1',q1,['A'],[],['A'],0))
            q2=self.begin(r,'R2_D2',1)
            today=self.applied(apply(r,'R2_D2',q2,['A','D','E'],[d,e],['A','D','E'],0,1))
            self.assertEqual(detail(today),({'A':'MISSING','D':'PLANNED','E':'PLANNED'},0,'PARTIAL'))
            reject=r.execute('resume','CMD_R2_OLD_RESUME',old['work'])
            self.assertTrue(reject.nonapply_confirmed, reject)
            for kind,item,tracking in ((WorkKind.P,d,'0000000011'),(WorkKind.F,e,'0000000012')):
                target=next(s[1] for s in self.applied(r.order_view('NV01'))['shipments'] if s[2]==item.item_key)
                suffix=kind.value
                run=self.applied(r.execute('start_close','CMD_R2_CLOSE_'+suffix,'NV01',r1.DAY+timedelta(days=1),kind,(target,),q2,'EVIDENCE_START'))
                paused=self.applied(r.execute('pause','CMD_R2_PAUSE_'+suffix,run['after']['attempts'][-1][0],'EVIDENCE_PAUSE',failed=True))
                resumed=self.applied(r.execute('resume','CMD_R2_RESUME_'+suffix,run['work']))
                self.assertEqual(resumed['after']['revisions'],paused['after']['revisions'])
                self.assertEqual(resumed['after']['run'],paused['after']['run'])
                done=self.applied(r.execute('finish_close_cycle','CMD_R2_FINISH_'+suffix,resumed['after']['attempts'][-1][0],'EVIDENCE_FINISH',mock_boxes=(MockBox('NV01',run['work'],1,target,1,tracking),),resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(item.occurrence)}},coverage_execution=q2))
                self.assertEqual(done['after']['run'][0][3],'COMPLETED')
            new=self.applied(r.execute('resume','CMD_R2_Q_RESUME',today['work']))
            finished=self.applied(apply(r,'R2_D2_FINISH',new['after']['attempts'][-1][0],['A'],[a],['A'],0,1))
            self.assertEqual(detail(finished),({'A':'PLANNED'},1,'SUCCESS'))
            self.assertEqual(self.applied(r.history('CMD_Q_R2_D1')),old)
            self.handoff(r,'CMD_R2_HANDOFF',old,'CMD_Q_R2_D2_FINISH')
        with pr._open_workflow(ref) as r:
            self.assertEqual(self.applied(r.history('CMD_Q_R2_D2_FINISH')),finished)

if __name__=='__main__':
    suite=unittest.TestSuite([ResumeAcceptance('test_latest_q_resume_and_common_close_before_old_handoff')])
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(not result.wasSuccessful())
