"""Mixed real managed schema7 legacy cancel roots and active default, synthetic only."""
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr
from logistics_core.identifiers import WorkKind
from test_b35_claim_stage_r2_evidence import row
from test_b35d5_naver_ordinary import normal
import test_b35_claim_stage_r2_protection as fixtures


class DefaultLegacyCancel(unittest.TestCase):
    setUp=fixtures.ManagedProtection.setUp
    good=fixtures.ManagedProtection.good
    domain=fixtures.ManagedProtection.domain
    acquire=fixtures.ManagedProtection.acquire
    shipment=fixtures.ManagedProtection.shipment
    start=fixtures.ManagedProtection.start
    complete=fixtures.ManagedProtection.complete

    def test_actual_r1_r2_cancel_roots_receipts_and_active_default(self):
        receipts={};policies=[]
        with pr._open_workflow(self.ref) as r:
            original=r.execute
            def observe(action,key,*args,**kwargs):
                result=original(action,key,*args,**kwargs)
                if result.ok and action in ('finish_query_cycle','finish_close_cycle'):
                    receipts[key]=copy.deepcopy(result.value)
                    if action=='finish_query_cycle': policies.append(kwargs['capture_v3']['raw']['normalization_policy'])
                return result
            with patch.object(r,'execute',side_effect=observe):
                with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',ac._NV_CANCEL_POLICY):
                    q,_=self.acquire(r,[normal('3102')])
                    self.assertEqual(self.complete(r,q,'3102','LEGACY_R1')['after']['session'][0][3],'OPEN')
                old=row(receipt='88000',qty=5,confirmed=False);old['productOrder']['remainQuantity']=14
                with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',ac._NV_POST_CONFIRM_POLICY):
                    self.acquire(r,[old,normal('3102')],10)
                before=self.domain(r);old_receipts=copy.deepcopy(receipts);self.assertEqual(len(old_receipts),3)
                self.assertTrue(all('claim_stage_context' not in json.loads(c[7]) for c in before['order_coverage']))
                q,calls=self.acquire(r,[row(qty=3),normal('3102')],20)
                self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))]);self.assertEqual(self.shipment(r,'3101')[4],'OPEN')
                self.assertEqual(self.shipment(r,'3102')[4],'MOCK_COMPLETED')
                self.assertEqual(self.complete(r,q,'3101','LEGACY_R2_ACTIVE',WorkKind.F)['after']['session'][0][3],'CLOSED')
                d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),7)
                self.assertTrue(all(c in d['order_coverage'] for c in before['order_coverage']))
                self.assertEqual(len(receipts),5)
                self.assertEqual(policies,[ac._NV_CANCEL_POLICY,ac._NV_POST_CONFIRM_POLICY,ac._NV_DISPATCH_POLICY])
            for key,expected in old_receipts.items(): self.assertEqual(self.good(r.history(key)),expected)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.domain(r),d)
            for key,expected in receipts.items(): self.assertEqual(self.good(r.history(key)),expected)
