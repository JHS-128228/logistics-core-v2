"""Actual default-path counterparts; expected outcomes copied from version-specific cases.
Only historical seed policies are explicitly selected. No current policy override.
"""
from contextlib import nullcontext
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.identifiers import WorkKind
from test_b35_claim_stage_r2_raw_history import POLICY
from test_b35_claim_stage_r2_evidence import row
from test_b35_nv_confirmed_cancel import ManagedCancel
from test_b35d5_naver_ordinary import normal
from test_b35_ordinary_external import nv_shipped
from test_b35d3_managed_channel_reads import DAY

import test_b35_claim_stage_r2_protection as original_module

class DefaultManagedProtection(unittest.TestCase):
    setUp=ManagedCancel.setUp
    good=ManagedCancel.good
    domain=ManagedCancel.domain
    acquire=ManagedCancel.acquire
    def shipment(self,r,item):
        return next(s for s in self.domain(r)['shipments'] if s[3]==item)
    def start(self,r,q,item,tag,kind=WorkKind.P):
        target=self.shipment(r,item)[1]
        return r.execute('start_close','CMD_PROTECT_'+tag,'NV01',DAY,kind,(target,),q['after']['attempts'][-1][0],'EVIDENCE_SYN')
    def complete(self,r,q,item,tag,kind=WorkKind.P):
        target=self.shipment(r,item)[1]
        start=self.good(self.start(r,q,item,tag,kind))
        d=self.domain(r)
        o=flow._observation(next(i[4] for i in d['order_items'] if i[1]==item))
        n=json.loads(self.shipment(r,item)[6])['plan']['box_count']
        base=100 if item=='3101' else 200
        return self.good(r.execute('finish_close_cycle','CMD_PROTECT_END_'+tag,start['after']['attempts'][0][0],'EVIDENCE_SYN',mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{base+i:012d}') for i in range(1,n+1)),resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=q['after']['attempts'][-1][0]))

    def test_completed_partial_is_history_only_no_duplicate_boxes(self):
        with pr._open_workflow(self.ref) as r:
            q,_=self.acquire(r,[row(),normal('3102')]);self.assertEqual(self.shipment(r,'3101')[4],'OPEN')
            end=self.complete(r,q,'3101','FIRST');self.assertEqual(end['after']['session'][0][3],'OPEN')
            before=self.domain(r);done=self.shipment(r,'3101');self.assertEqual(done[4],'MOCK_COMPLETED');self.assertEqual(len(before['mock_box_tracking']),3)
            q,_=self.acquire(r,[row(),normal('3102')],10)
            self.assertEqual(self.shipment(r,'3101'),done)
            self.assertEqual(self.domain(r)['mock_box_tracking'],before['mock_box_tracking'])
            self.assertFalse(self.start(r,q,'3101','DUP').ok)
            end=self.complete(r,q,'3102','INDEPENDENT',WorkKind.F);self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),7);self.assertEqual(self.shipment(r,'3101'),done)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_selected_unconfirmed_external_effect_stays_nonterminal(self):
        with pr._open_workflow(self.ref) as r:
            uncertain=row();uncertain['productOrder']['productOrderStatus']='DELIVERING';uncertain['delivery']=nv_shipped('3101')['delivery'];uncertain['delivery']['isWrongTrackingNumber']=True
            q,_=self.acquire(r,[uncertain,normal('3102')]);protected=self.shipment(r,'3101')
            self.assertEqual(protected[4:6],('RECONCILE','EXTERNAL_SHIPMENT_OBSERVED'))
            d=self.domain(r);self.assertTrue(any(flow._observation(x[4]).status=='SHIPPED' for x in d['order_observations'] if x[3]=='3101'))
            self.assertFalse(d['mock_box_tracking']);self.assertFalse(self.start(r,q,'3101','UNCONFIRMED').ok)
            q,_=self.acquire(r,[row(),normal('3102')],10)
            self.assertEqual(self.shipment(r,'3101'),protected)
            self.assertFalse(self.start(r,q,'3101','UNCONFIRMED_RETRY').ok)
            # Existing Schema6/7 F admission is per selected target. The
            # unresolved sibling prevents Session closure, not independent F.
            end=self.complete(r,q,'3102','INDEPENDENT_F',WorkKind.F);self.assertEqual(end['after']['session'][0][3],'OPEN')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),4);self.assertEqual(self.shipment(r,'3101'),protected)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)


def load_tests(loader, tests, pattern):
    suite=unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(DefaultManagedProtection))
    return suite
