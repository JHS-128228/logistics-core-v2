"""R2 context candidate: history binding without relaxing R04."""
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


def entry(x, token):
    return {'occurrence':['NV01',token,'SYN'], 'evidence':foundation.evidence(x),
            'received_at':'2026-12-11T01:00:01+00:00','normalized_claim':foundation.project(x)[1][0].observation.claim}


class ContextFacts(unittest.TestCase):
    def test_current_sufficient_without_history(self):
        e=entry(foundation.row(),'a');d=_derive(e,[],False,applicable=True)
        self.assertEqual(d['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS')
        self.assertEqual(d['related_claims']['88001']['sources'],[e['occurrence']])
        self.assertEqual(d['confirmation_basis'],e['occurrence'])

    def test_cumulative_split_and_no_repeated_reference_growth(self):
        old=entry(foundation.row(receipt='88000',qty=5,confirmed=False),'old')
        current=entry(foundation.row(qty=3),'new')
        self.assertEqual(_derive(current,[],False,applicable=True)['stage'],'UNRESOLVED')
        repeat=copy.deepcopy(old);repeat['occurrence'][1]='repeat'
        result=_derive(current,[old,repeat],False,applicable=True)
        self.assertEqual(result['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS')
        self.assertEqual(result['related_claims']['88000']['sources'],[old['occurrence']])

    def test_prior_confirmation_not_reclassified_by_new_epoch(self):
        first=entry(foundation.row(requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00'),'first')
        later=foundation.row(requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
        later['productOrder']['placeOrderDate']='2026-11-21T09:00:00+09:00'
        d=_derive(entry(later,'later'),[first],False,applicable=True)
        self.assertEqual(d['stage'],'UNRESOLVED');self.assertEqual(d['earliest_confirmed_at'],first['evidence']['place_order_at'])

    def test_distinct_receipt_equal_quantity_and_inconsistent_history(self):
        old=entry(foundation.row(),'old')
        new=entry(foundation.row(receipt='88002'),'new')
        self.assertEqual(_derive(new,[old],False,applicable=True)['stage'],'UNRESOLVED')
        changed=entry(foundation.row(completed='2026-11-20T08:40:00+09:00'),'changed')
        self.assertTrue(_derive(changed,[old],False,applicable=True)['evidence_conflict'])
        self.assertEqual(_derive(old,[],True,applicable=True)['stage'],'UNRESOLVED')
        self.assertEqual(_derive(old,[],False,applicable=True,source_conflict=True)['stage'],'UNRESOLVED')

    def test_unconfirmed_historical_receipt_not_used(self):
        old=entry(foundation.row(receipt='88000',qty=5,confirmed=False),'old')
        old['normalized_claim']='UNKNOWN'
        current=entry(foundation.row(qty=3),'new')
        self.assertEqual(_derive(current,[old],False,applicable=True)['stage'],'UNRESOLVED')

    def test_future_epoch_and_wrong_item(self):
        x=foundation.row();x['productOrder']['placeOrderDate']='2027-01-01T09:00:00+09:00'
        self.assertEqual(_derive(entry(x,'future'),[],False,applicable=True)['stage'],'UNRESOLVED')
        current=entry(foundation.row(qty=3),'new');wrong=entry(foundation.row(item='3102',qty=5),'old')
        self.assertEqual(_derive(current,[wrong],False,applicable=True)['stage'],'UNRESOLVED')


class ManagedContext(unittest.TestCase):
    setUp=prior.ManagedCancel.setUp
    good=prior.ManagedCancel.good
    domain=prior.ManagedCancel.domain
    acquire=prior.ManagedCancel.acquire
    def test_managed_context_history_replay_and_legacy_unchanged(self):
        with pr._open_workflow(self.ref) as r:
            with patch.object(acquisition,'_NV_SCHEMA7_DEFAULT_POLICY',acquisition._NV_EXTERNAL_POLICY):
                self.acquire(r,[normal('3102')])  # existing policy root
            original=self.domain(r)['order_coverage'][0]
            with patch.object(acquisition,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
                pre=foundation.row(confirmed=False,receipt='88000',qty=5)
                self.acquire(r,[pre,normal('3102')],10)
                current_row=foundation.row(qty=3)
                q,calls=self.acquire(r,[current_row,normal('3102')],20,discovery=True,conditional=True)
                self.assertEqual(calls,[('NV_CHANGED',()),('NV_CONDITIONAL',())])
                first_version=flow._observation(next(row[4] for row in self.domain(r)['order_items'] if row[1]=='3101')).version
                q,calls=self.acquire(r,[current_row,normal('3102')],30)
                self.assertEqual(len(calls),1)
                self.assertEqual(flow._observation(next(row[4] for row in self.domain(r)['order_items'] if row[1]=='3101')).version,first_version)
            d=self.domain(r)
            self.assertIn(original,d['order_coverage'])
            self.assertNotIn('claim_stage_context',json.loads(original[7]))
            current=next(c for c in d['order_coverage'] if c[1]==q['after']['attempts'][-1][0])
            detail=json.loads(current[7]);e=next(v for v in detail['claim_stage_context'] if v['evidence']['item_key']=='3101')
            self.assertEqual(e['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS')
            self.assertEqual(set(e['related_claims']),{'88000','88001'})
            self.assertEqual(e['occurrence'][0],'NV01');self.assertIn(e['occurrence'],detail['occurrences'])
            self.assertEqual({s[3]:s[4] for s in d['shipments']},{'3101':'OPEN','3102':'OPEN'})
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            targets={sh[3]:sh[1] for sh in d['shipments']}
            self.assertEqual(json.loads(next(sh[6] for sh in d['shipments'] if sh[3]=='3101'))['plan']['box_count'],3)
            execution=q['after']['attempts'][-1][0]
            for kind,item,count in ((WorkKind.P,'3101',3),(WorkKind.F,'3102',4)):
                target=targets[item];o=flow._observation(next(row[4] for row in d['order_items'] if row[1]==item))
                start=self.good(r.execute('start_close',f'CMD_R2_CTX_{kind.value}','NV01',DAY,kind,(target,),execution,'EVIDENCE_SYN'))
                end=self.good(r.execute('finish_close_cycle',f'CMD_R2_CTX_{kind.value}END',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                    mock_boxes=tuple(flow.MockBox('NV01',start['work'],1,target,i,f'{i+(100 if kind==WorkKind.F else 0):012d}') for i in range(1,count+1)),
                    resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=execution))
                self.assertEqual(end['after']['session'][0][3],'OPEN' if kind==WorkKind.P else 'CLOSED')
            d=self.domain(r)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_same_facts_new_receipt_protects_and_independent_partial(self):
        with pr._open_workflow(self.ref) as r:
            with patch.object(acquisition,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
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
