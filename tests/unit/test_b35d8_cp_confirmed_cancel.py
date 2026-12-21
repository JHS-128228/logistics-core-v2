"""R2: real reader receipt sources and cumulative current PO facts, synthetic only."""
import json
import unittest
from copy import deepcopy
from logistics_core import _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_acquisition import _CP_CANCEL_POLICY
from logistics_core._channel_capture_v3 import _raw_facts
from logistics_core.channel_observations import select_candidates
from test_b35d7_cp_dynamic_details import ordinary, reader
import test_b35d7_cp_dynamic_details as fixture
from test_b35d3_managed_channel_reads import scope, DAY
from test_b35_channel_reads import cp


def shipment(cancel=6, **kw):
    row=ordinary(cancel=cancel, **kw)
    row['orderItems'][0]['vendorItemId']='5678'
    return row


def receipt(rid='7777',count=6, **kw):
    row=dict(receiptId=rid,orderId='9001',receiptType='CANCEL',receiptStatus='RETURNS_COMPLETED',
        returnItems=[dict(shipmentBoxId='1001',vendorItemId='5678',purchaseCount=13,cancelCount=count,releaseStatus='N')])
    row.update(kw)
    return row


def facts(receipts, detail=None, policy=_CP_CANCEL_POLICY, token=''):
    a=reader(cp(receipts,token), cp([])).claims(DAY,DAY,'CANCEL')
    b=reader(cp(detail if detail is not None else shipment())).shipment('1001')
    inv,candidates,routes=_raw_facts('CP01',(('R00001',a),('R00002',b)),policy)
    selected=select_candidates(inv,candidates,resolve_claim_dependencies=policy==_CP_CANCEL_POLICY)
    return inv,candidates,selected


class ClaimContractTests(unittest.TestCase):
    def test_exact_receipt_and_duplicate_source_links(self):
        inv,candidates,selected=facts([receipt(),receipt()])
        self.assertEqual(len(selected.winners),1)
        o=selected.winners[0].observation
        self.assertEqual((o.remaining_quantity,o.claim),(7,'PARTIAL_COMPLETED'))
        self.assertEqual(json.loads(o.item_key),['9001','1001','001'])
        self.assertEqual(len(selected.winners[0].dependencies),6)
        self.assertEqual(selected.unresolved_sources,())
        self.assertEqual(len([s for s in inv.sources if s.kind=='CP_CLAIM_RECEIPT']),2)

    def test_multiple_distinct_receipts_sum_once(self):
        inv,candidates,selected=facts([receipt(count=2),receipt('8888',4),receipt(count=2)])
        self.assertEqual(len(selected.winners),1)
        self.assertEqual(selected.winners[0].observation.remaining_quantity,7)
        self.assertEqual(len(selected.winners[0].dependencies),9)

    def test_ambiguous_or_conflicting_or_not_completed_not_cleared(self):
        bad=[]
        r=receipt(receiptStatus='RETURNS_UNCHECKED');bad.append(([r],shipment()))
        r=receipt();r['returnItems'][0]['releaseStatus']='Y';bad.append(([r],shipment()))
        r=receipt();r['returnItems'][0]['purchaseCount']=12;bad.append(([r],shipment()))
        r=receipt();r['returnItems'][0]['vendorItemId']='9999';bad.append(([r],shipment()))
        bad.append(([receipt(count=4)],shipment()))
        bad.append(([receipt(),receipt(count=4)],shipment()))
        s=shipment();line=deepcopy(s['orderItems'][0]);line['sequenceNo']='002';s['orderItems'].append(line);bad.append(([receipt()],s))
        s=shipment();s['orderItems'][0]['holdCountForCancel']=1;bad.append(([receipt()],s))
        s=shipment();s['orderId']='9002';bad.append(([receipt()],s))
        for receipts,s in bad:
            with self.subTest(receipts=receipts,detail=s):
                _,c,sel=facts(receipts,s)
                self.assertTrue(all(not v.dependencies for v in c))
                self.assertTrue(sel.unresolved_sources)

    def test_legacy_policy_remains_unresolved(self):
        _,c,sel=facts([receipt()],policy=None)
        self.assertFalse(sel.winners)
        self.assertTrue(sel.unresolved_sources)

    def test_full_cancel_not_negative_quantity(self):
        _,_,sel=facts([receipt(count=13)],shipment(cancel=13))
        self.assertEqual(len(sel.winners),1)
        self.assertEqual((sel.winners[0].observation.remaining_quantity,sel.winners[0].observation.claim),(0,'FULL_COMPLETED'))

    def test_repeated_receipt_pending_conflict_not_resolved(self):
        _,c,sel=facts([receipt(),receipt(receiptStatus='RETURNS_UNCHECKED')])
        self.assertFalse(any(v.dependencies for v in c))
        self.assertFalse(sel.winners)

class ManagedClaimTests(unittest.TestCase):
    setUp=fixture.ManagedTests.setUp
    good=fixture.ManagedTests.good
    acquire=fixture.ManagedTests.acquire
    view=fixture.ManagedTests.view
    domain=fixture.ManagedTests.domain

    def test_completed_claim_updates_packing_repeated_claim_no_double_reduction(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,(scope(),),lambda req:(200,cp([shipment(cancel=0)])))
            def response(req):
                calls.append(req.stream)
                return 200,cp([receipt(),receipt()]) if req.stream=='CP_CLAIM_CANCEL' else cp(shipment())
            q=self.acquire(r,(scope(stream='CP_CLAIM_CANCEL'),),response,offset=10)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],2)
            self.assertFalse(self.view(r)['query_read_context'].required_scopes)
            q=self.acquire(r,(scope(stream='CP_CLAIM_CANCEL'),),response,offset=20)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(calls,['CP_CLAIM_CANCEL','CP_SHIPMENT_DETAIL']*2)
            self.assertFalse(self.view(r)['query_read_context'].required_scopes)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_unresolved_claim_preserves_independent_shipping(self):
        def response(req):
            if req.stream=='CP_LIST_ACCEPT':return 200,cp([shipment(),ordinary('1002','9002',qty=4)])
            if req.stream=='CP_CLAIM_CANCEL':return 200,cp([receipt(count=4)])
            return 200,cp(shipment())
        with pr._open_workflow(self.ref) as r:
            q=self.acquire(r,(scope(),scope(stream='CP_CLAIM_CANCEL')),response)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            d=self.domain(r)
            self.assertEqual([s[3] for s in d['shipments'] if s[4]=='OPEN'],['1002'])
            self.assertIn(scope(stream='CP_CLAIM_CANCEL'),self.view(r)['query_read_context'].required_scopes)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
