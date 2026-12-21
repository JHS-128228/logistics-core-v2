"""Actual default-path counterparts; expected outcomes copied from version-specific cases.
Only historical seed policies are explicitly selected. No current policy override.
"""
from contextlib import nullcontext
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as acquisition, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35d3_managed_channel_reads import DAY
from logistics_core._claim_stage_context import _derive
from logistics_core._channel_capture_v3 import decode_capture_v3
from logistics_core.operation_store import _canonical, _digest
import test_b35_claim_stage_r2_evidence as foundation
import test_b35_nv_confirmed_cancel as prior
from test_b35d5_naver_ordinary import normal
POLICY=acquisition._NV_CLAIM_CONTEXT_POLICY

import test_b35_claim_stage_r2_context as original_module

class DefaultManagedContext(unittest.TestCase):
    setUp=prior.ManagedCancel.setUp
    good=prior.ManagedCancel.good
    domain=prior.ManagedCancel.domain
    acquire=prior.ManagedCancel.acquire

    def test_same_facts_new_receipt_protects_and_independent_partial(self):
        with pr._open_workflow(self.ref) as r:
            with nullcontext():
                first,calls=self.acquire(r,[foundation.row(),normal('3102')],conditional=True)
                before=self.domain(r);o0=flow._observation(next(row[4] for row in before['order_items'] if row[1]=='3101'))
                self.assertEqual({s[3]:s[4] for s in before['shipments']},{'3101':'OPEN','3102':'OPEN'})
                row=foundation.row(receipt='88002',requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
                q,calls=self.acquire(r,[row,normal('3102')],10)
            d=self.domain(r);item=next(v for v in d['order_items'] if v[1]=='3101');o1=flow._observation(item[3])
            self.assertEqual((o1.facts,o1.version),(o0.facts,o0.version));self.assertNotEqual(o1.occurrence,o0.occurrence)
            self.assertEqual(flow._observation(item[4]),o0)
            self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'HELD','3102':'OPEN'})
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            execution=q['after']['attempts'][-1][0];coverage=next(c for c in d['order_coverage'] if c[1]==execution)
            self.assertEqual(coverage[2],coverage[4]);detail=json.loads(coverage[7])
            e=next(v for v in detail['claim_stage_context'] if v['evidence']['item_key']=='3101')
            self.assertEqual(e['stage'],'UNRESOLVED')
            targets={s[3]:s[1] for s in d['shipments']}
            denied=r.execute('start_close','CMD_R2_NEW_CLAIM_DENIED','NV01',DAY,WorkKind.P,(targets['3101'],),execution,'EVIDENCE_SYN')
            self.assertFalse(denied.ok,denied)
            target=targets['3102'];o=flow._observation(next(v[4] for v in d['order_items'] if v[1]=='3102'))
            start=self.good(r.execute('start_close','CMD_R2_NEW_CLAIM_P','NV01',DAY,WorkKind.P,(target,),execution,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_R2_NEW_CLAIM_PEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i:012d}') for i in range(1,5)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=execution))
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)


def load_tests(loader, tests, pattern):
    suite=unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(DefaultManagedContext))
    return suite
