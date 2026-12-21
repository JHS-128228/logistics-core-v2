"""R2 evidence-only candidate. Does not authorize a held delivery to ship."""
import copy
import json
import unittest
from unittest.mock import patch
from logistics_core import _channel_acquisition as acquisition, _persistent_runtime as pr
from logistics_core._channel_capture_v3 import _raw_facts, _inventory_payload, _from_payload, decode_capture_v3
from logistics_core.channel_reads import NaverReads
from logistics_core.operation_store import _canonical, _digest
from test_b35_channel_reads import Fake
import test_b35_nv_confirmed_cancel as prior
from test_b35d5_naver_ordinary import normal

POLICY=acquisition._NV_CLAIM_STAGE_POLICY


def row(item='3101', receipt='88001', *, confirmed=True, requested='2026-11-20T08:00:00+09:00', completed='2026-11-20T08:30:00+09:00', qty=8):
    x=prior.cancelled(item,remain=11,receipt=receipt,qty=qty,placeOrderStatus='OK' if confirmed else 'NOT_YET',quantity=19,initialQuantity=19)
    if confirmed: x['productOrder']['placeOrderDate']='2026-11-20T09:00:00+09:00'
    for detail in (x['currentClaim']['cancel'],x['completedClaims'][0]):
        detail.update(claimRequestDate=requested,cancelCompletedDate=completed)
    return x


def project(*rows, policy=POLICY):
    ids=tuple(r['productOrder']['productOrderId'] for r in rows)
    result=NaverReads('NV01',Fake({'data':list(rows)})).details(ids)
    stages={}
    inv,facts,routes=_raw_facts('NV01',(('D',result),),policy,claim_stages=stages)
    return _inventory_payload(inv,facts,routes,policy,claim_stages=stages),facts


def evidence(x):
    payload,_=project(x)
    return next(iter(payload['claim_stages'].values()))


class ClaimStageEvidence(unittest.TestCase):
    def test_equal_facts_different_receipt_and_stage(self):
        a=row(); b=row(receipt='88002',requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
        pa,fa=project(a); pb,fb=project(b)
        self.assertEqual(fa[0].observation.facts,fb[0].observation.facts)
        ea,eb=evidence(a),evidence(b)
        self.assertEqual(ea['current_claim_id'],'88001');self.assertEqual(eb['current_claim_id'],'88002')
        self.assertEqual(ea['current_stage_evidence'],'COMPLETE_BEFORE_CURRENT_CONFIRMATION')
        self.assertEqual(eb['current_stage_evidence'],'UNRESOLVED')
        self.assertNotEqual(set(pa['claim_stages']),set(pb['claim_stages']))

    def test_partial_sum_not_whole_stage_and_duplicate_receipt_not_counted_twice(self):
        x=row(qty=3);x['completedClaims'].append(copy.deepcopy(x['completedClaims'][0]))
        e=evidence(x)
        self.assertEqual(e['remaining_quantity'],11)
        self.assertEqual(sum(r['quantity'] for r in e['claims'].values()),3)
        self.assertEqual(e['current_stage_evidence'],'UNRESOLVED')
        other=copy.deepcopy(x['completedClaims'][0]);other.update(claimId='88000',requestQuantity=5)
        x['completedClaims'].append(other)
        e=evidence(x)
        self.assertEqual(sum(r['quantity'] for r in e['claims'].values()),8)
        self.assertEqual(e['current_stage_evidence'],'COMPLETE_BEFORE_CURRENT_CONFIRMATION')

    def test_missing_equal_naive_conflicting_and_future_times(self):
        for completion in (None,'2026-11-20T09:00:00+09:00','2026-11-20T08:30:00','2026-11-20T07:30:00+09:00','2026-12-20T08:30:00+09:00'):
            with self.subTest(completion=completion):
                self.assertEqual(evidence(row(completed=completion))['current_stage_evidence'],'UNRESOLVED')
        x=row();x['completedClaims'][0]['cancelCompletedDate']='2026-11-20T08:40:00+09:00'
        e=evidence(x);self.assertTrue(e['evidence_conflict']);self.assertEqual(e['current_stage_evidence'],'UNRESOLVED')

    def test_equivalent_timezones_and_no_assumption_of_first_epoch(self):
        x=row();x['completedClaims'][0]['cancelCompletedDate']='2026-11-19T23:30:00Z'
        e=evidence(x)
        self.assertEqual(e['claims']['88001']['completed_at'],'2026-11-19T23:30:00+00:00')
        self.assertFalse(e['evidence_conflict'])
        y=row(confirmed=False); self.assertEqual(evidence(y)['place_order_status'],'NOT_YET')
        # The local classification is not a release authorization, even on re-confirmation.
        x['productOrder']['placeOrderDate']='2026-11-21T09:00:00+09:00'
        self.assertEqual(evidence(x)['current_stage_evidence'],'COMPLETE_BEFORE_CURRENT_CONFIRMATION')
        from logistics_core.order_resolution import resolve_observation
        self.assertEqual(resolve_observation(project(x)[1][0].observation).reason,'CONFIRMED_ORDER_CLAIM')

    def test_legacy_payload_and_exact_source_binding(self):
        payload,facts=project(row())
        self.assertEqual(_from_payload(payload,POLICY)[1],facts)
        old,oldfacts=project(row(),policy=acquisition._NV_EXTERNAL_POLICY)
        self.assertNotIn('claim_stages',old);self.assertEqual(oldfacts,facts)
        corrupt=copy.deepcopy(payload);next(iter(corrupt['claim_stages'].values()))['delivery_key']='9999'
        with self.assertRaisesRegex(ValueError,'RAW_BACKED_CAPTURE_V3_MISMATCH'):_from_payload(corrupt,POLICY)


class ManagedEvidence(unittest.TestCase):
    setUp=prior.ManagedCancel.setUp
    good=prior.ManagedCancel.good
    domain=prior.ManagedCancel.domain
    acquire=prior.ManagedCancel.acquire
    def test_candidate_capture_raw_replay_and_rehashed_forgery_rejection(self):
        # Test-only selection of the immutable evidence-only contract.
        with pr._open_workflow(self.ref) as r:
            original=r.execute; rejected=[]; captured=[]
            def intercept(action,key,*args,**kwargs):
                if action=='finish_query_cycle':
                    root=kwargs['capture_v3'];captured.append(copy.deepcopy(root))
                    forged=copy.deepcopy(root)
                    entry=next(v for v in forged['raw_facts']['claim_stages'].values() if v['item_key']=='3101')
                    entry['claims']['88001']['completed_at']='2026-11-19T23:15:00+00:00'
                    text=_canonical(forged);sha=_digest(text);cap=decode_capture_v3(text,sha)
                    bad=dict(kwargs,capture_v3=forged,capture_sha256=sha,batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),0))
                    result=original(action,'CMD_CLAIM_STAGE_FORGE',*args,**bad)
                    self.assertFalse(result.ok,result);rejected.append(result)
                return original(action,key,*args,**kwargs)
            with patch.object(acquisition,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY),patch.object(r,'execute',side_effect=intercept):
                q,_=self.acquire(r,[row(),normal('3102')])
            self.assertEqual(len(rejected),1)
            self.assertEqual(captured[0]['raw']['normalization_policy'],POLICY)
            cap=decode_capture_v3(_canonical(captured[0]),_digest(_canonical(captured[0])))
            selected=cap.selected_claim_stage_evidence()
            self.assertEqual(set(selected),{o.occurrence for o in cap.observations})
            selected_o=next(o for o in cap.observations if o.item_key=='3101')
            entry=selected[selected_o.occurrence]
            self.assertEqual(entry['current_claim_id'],'88001')
            self.assertEqual(entry['current_stage_evidence'],'COMPLETE_BEFORE_CURRENT_CONFIRMATION')
            d=self.domain(r);self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'HELD','3102':'OPEN'})
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
