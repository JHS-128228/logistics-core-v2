"""Default Schema 7 selector test, no policy monkeypatch."""
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35_claim_stage_r2_completion import ManagedR07
from test_b35_claim_stage_r2_evidence import row
from test_b35d5_naver_ordinary import normal
from test_b35d3_managed_channel_reads import DAY

class DefaultPilot(unittest.TestCase):
    setUp=ManagedR07.setUp
    good=ManagedR07.good
    domain=ManagedR07.domain
    discovery=ManagedR07.discovery
    acquire=ManagedR07.acquire
    def test_default_current_and_history_final(self):
        self.assertEqual(ac._NV_EXTERNAL_POLICY,'NV_ORDINARY_EXTERNAL_R1')
        seen=[]
        with pr._open_workflow(self.ref) as r:
            original=r.execute
            def observe(action,key,*args,**kwargs):
                if action=='finish_query_cycle':seen.append(kwargs['capture_v3']['raw']['normalization_policy'])
                return original(action,key,*args,**kwargs)
            with patch.object(r,'execute',side_effect=observe):
                previous=row(receipt='88000',qty=5,confirmed=False);previous['productOrder']['remainQuantity']=14
                x=row('3102',qty=6);x['productOrder'].update(quantity=13,initialQuantity=13,remainQuantity=7)
                self.acquire(r,[previous,x]);q,calls=self.discovery(r,[row(qty=3),x],[],30)
            self.assertEqual(seen,['NV_CLAIM_STAGE_R2_CONTEXT_RAW_HISTORY']*2)
            self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())]);d=self.domain(r)
            self.assertEqual({s[3]:(s[4],json.loads(s[6])['plan']['box_count']) for s in d['shipments']},{'3101':('OPEN',3),'3102':('OPEN',2)})
            target=tuple(sorted(s[1] for s in d['shipments']));e=q['after']['attempts'][-1][0]
            start=self.good(r.execute('start_close','CMD_PILOT_F','NV01',DAY,WorkKind.F,target,e,'EVIDENCE_SYN'))
            boxes=[];res={}
            for s in d['shipments']:
                o=flow._observation(next(i[4] for i in d['order_items'] if i[1]==s[3]));res[s[1]]=dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])
                for i in range(1,json.loads(s[6])['plan']['box_count']+1):boxes.append(flow.MockBox('NV01',start['work'],1,s[1],i,f'{len(boxes)+1:012d}'))
            end=self.good(r.execute('finish_close_cycle','CMD_PILOT_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(boxes),resolutions=res,coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),5)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(DefaultPilot)
