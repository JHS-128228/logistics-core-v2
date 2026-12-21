"""Actual default-path counterparts; expected outcomes copied from version-specific cases.
Only historical seed policies are explicitly selected. No current policy override.
"""
from contextlib import nullcontext
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr
from logistics_core._channel_capture_v3 import decode_capture_v3
from logistics_core.operation_store import _canonical, _digest
from test_b35_claim_stage_r2_raw_history import RawHistory, POLICY, LEGACY
from test_b35_claim_stage_r2_evidence import row

import test_b35_claim_stage_r2_integrity as original_module

class DefaultManagedIntegrity(unittest.TestCase):
    setUp=RawHistory.setUp
    good=RawHistory.good
    domain=RawHistory.domain
    acquire=RawHistory.acquire
    def attempt_forgery(self, original, action, args, kwargs, tag, mutation):
        root=copy.deepcopy(kwargs['capture_v3']); mutation(root)
        text=_canonical(root); sha=_digest(text); cap=decode_capture_v3(text,sha)
        bad=dict(kwargs,capture_v3=root,capture_sha256=sha,
                 batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),kwargs['batch']['start_position']))
        result=original(action,'CMD_R2_INTEGRITY_'+tag,*args,**bad)
        self.assertFalse(result.ok,(tag,result)); print('REJECTED',tag,repr(result),flush=True)

    def test_rehashed_selected_occurrence_and_raw_stage_transplant_rejected(self):
        with pr._open_workflow(self.ref) as r:
            original=r.execute;rejected=[]
            def intercept(action,key,*args,**kwargs):
                if action=='finish_query_cycle':
                    def occurrence(root):
                        a,b=root['observations'];a['object_ref'],b['object_ref']=b['object_ref'],a['object_ref']
                    def stage(root):
                        entries=root['raw_facts']['claim_stages'];a=next(v for v in entries.values() if v['item_key']=='3101');b=next(v for v in entries.values() if v['item_key']=='3102')
                        a['claims']=copy.deepcopy(b['claims']);a['current_claim_id']=b['current_claim_id']
                    for name,fn in [('OCCURRENCE',occurrence),('RAW_STAGE',stage)]:
                        self.attempt_forgery(original,action,args,kwargs,name,fn);rejected.append(name)
                return original(action,key,*args,**kwargs)
            with nullcontext(),patch.object(r,'execute',side_effect=intercept):
                q,calls=self.acquire(r,[row(),row('3102',receipt='88002',requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')])
            self.assertEqual(rejected,['OCCURRENCE','RAW_STAGE']);d=self.domain(r)
            self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'HELD'});self.assertFalse(d['mock_box_tracking'])
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_mixed_legacy_receipts_and_latest_final_replay(self):
        from logistics_core import order_workflow as flow
        from logistics_core.identifiers import WorkKind
        from test_b35d3_managed_channel_reads import DAY
        from test_b35d5_naver_ordinary import normal
        from test_b35_claim_stage_r2_protection import ManagedProtection
        receipts={}
        with pr._open_workflow(self.ref) as r:
            original=r.execute
            def observe(action,key,*args,**kwargs):
                result=original(action,key,*args,**kwargs)
                if result.ok and action in ('finish_query_cycle','finish_close_cycle'):
                    receipts[key]=copy.deepcopy(result.value)
                return result
            # Borrow existing completion helper without changing its expected results.
            self.shipment=lambda runtime,item:ManagedProtection.shipment(self,runtime,item)
            self.start=lambda runtime,q,item,tag,kind=WorkKind.P:ManagedProtection.start(self,runtime,q,item,tag,kind)
            with patch.object(r,'execute',side_effect=observe):
                with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',LEGACY):
                    q,_=self.acquire(r,[normal('3102')]);p=ManagedProtection.complete(self,r,q,'3102','R2_OLD_RECEIPT')
                    self.assertEqual(p['after']['session'][0][3],'OPEN')
                old=row(receipt='88000',qty=5,confirmed=False);old['productOrder']['remainQuantity']=14
                with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',ac._NV_CLAIM_STAGE_POLICY): self.acquire(r,[old,normal('3102')],10)
                before=self.domain(r);old_receipts=copy.deepcopy(receipts);self.assertEqual(len(old_receipts),3)
                with nullcontext():
                    q,calls=self.acquire(r,[row(qty=3),normal('3102')],20)
                    self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))]);self.assertEqual(self.shipment(r,'3101')[4],'OPEN')
                    self.assertEqual(self.shipment(r,'3102')[4],'MOCK_COMPLETED')
                    f=ManagedProtection.complete(self,r,q,'3101','R2_NEW_RECEIPT',WorkKind.F)
                    self.assertEqual(f['after']['session'][0][3],'CLOSED')
                d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),7)
                self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
                self.assertEqual(len(receipts),5)
            for key,expected in old_receipts.items(): self.assertEqual(self.good(r.history(key)),expected)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.domain(r),d)
            for key,expected in receipts.items(): self.assertEqual(self.good(r.history(key)),expected)


    def test_other_delivery_receipt_cannot_complete_missing_stage(self):
        with pr._open_workflow(self.ref) as r:
            old=row('3102',receipt='88000',qty=5,confirmed=False); old['productOrder']['remainQuantity']=14
            with patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',LEGACY): self.acquire(r,[old])
            before=self.domain(r); current=row('3101',qty=3)
            sibling=row('3102',receipt='88000',qty=5); sibling['productOrder']['remainQuantity']=14
            original=r.execute; rejected=[]
            def intercept(action,key,*args,**kwargs):
                if action=='finish_query_cycle':
                    def transplant(root):
                        record=next(x for x in root['raw']['prior_claim_evidence'] if x['entry']['evidence']['item_key']=='3102')
                        e=record['entry']['evidence'];e['item_key']='3101';e['delivery_key']='3101'
                    self.attempt_forgery(original,action,args,kwargs,'CROSS_DELIVERY',transplant); rejected.append(1)
                return original(action,key,*args,**kwargs)
            with nullcontext(),patch.object(r,'execute',side_effect=intercept): q,calls=self.acquire(r,[current,sibling],30)
            self.assertEqual(rejected,[1]);self.assertEqual(calls,[('NV_DETAILS',('3101','3102')),('NV_DETAILS',('3101',))])
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'HELD','3102':'OPEN'})
            entries=json.loads(d['order_coverage'][-1][7])['claim_stage_context']; target=next(e for e in entries if e['evidence']['item_key']=='3101')
            self.assertNotIn('88000',target['related_claims']);self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)


def load_tests(loader, tests, pattern):
    suite=unittest.TestSuite()
    suite.addTests(loader.loadTestsFromTestCase(DefaultManagedIntegrity))
    return suite
