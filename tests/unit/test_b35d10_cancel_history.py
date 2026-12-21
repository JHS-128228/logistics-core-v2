"""Cumulative cancellation is authoritative; prior verified quantity covers a receipt-window gap."""
import json
import unittest
from dataclasses import replace
from unittest.mock import patch

from logistics_core import _channel_acquisition as acquisition, _persistent_runtime as pr, order_workflow as flow
from logistics_core._channel_capture_v3 import _confirmed_history_covers, _raw_facts, decode_capture_v3, _select
from logistics_core import _channel_capture_v3 as capture_module
from logistics_core.operation_store import _canonical, _digest
from test_b35d8_cp_confirmed_cancel import shipment, receipt, facts
import test_b35d7_cp_dynamic_details as fixture
from test_b35d7_cp_dynamic_details import ordinary, reader
from test_b35d3_managed_channel_reads import DAY, scope
from test_b35_channel_reads import cp


class HistoryContractTests(unittest.TestCase):
    def test_gap_derived_from_distinct_receipts_not_double_subtracted(self):
        claims=reader(cp([receipt(count=2),receipt(count=2)])).claims(DAY,DAY,'CANCEL')
        detail=reader(cp(shipment())).shipment('1001')
        gaps={}
        _, candidates, _ = _raw_facts('CP01',(('R00001',claims),('R00002',detail)),
                                     acquisition._CP_CANCEL_HISTORY_POLICY,cancel_gaps=gaps)
        self.assertEqual(list(gaps.values()),[4])
        new=candidates[0].observation
        self.assertEqual(new.remaining_quantity,7)
        old=replace(new,remaining_quantity=9,version=1)
        self.assertTrue(_confirmed_history_covers(old,new,4))
        self.assertFalse(_confirmed_history_covers(None,new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,remaining_quantity=10),new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,claim='PENDING'),new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,item_key='9999'),new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,destination_ref='DEST_OTHER'),new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,remaining_quantity=6),new,4))
        self.assertFalse(_confirmed_history_covers(replace(old,initial_quantity=14),new,4))

    def test_overcount_and_pending_remain_unresolved(self):
        for rows in ([receipt(count=7)], [receipt(count=2,receiptStatus='RETURNS_UNCHECKED')],
                     [receipt(count=2),receipt(count=3)]):
            with self.subTest(rows=rows):
                a=reader(cp(rows)).claims(DAY,DAY,'CANCEL')
                b=reader(cp(shipment())).shipment('1001')
                gaps={}
                _,c,_=_raw_facts('CP01',(('R00001',a),('R00002',b)),
                                  acquisition._CP_CANCEL_HISTORY_POLICY,cancel_gaps=gaps)
                self.assertFalse(gaps)
                self.assertFalse(any(x.dependencies for x in c))

    def test_old_policy_keeps_original_gap_rejection(self):
        _,c,selection=facts([receipt(count=2)])
        self.assertFalse(any(x.dependencies for x in c))
        self.assertFalse(selection.winners)


class ManagedHistoryTests(unittest.TestCase):
    setUp=fixture.ManagedTests.setUp
    good=fixture.ManagedTests.good
    acquire=fixture.ManagedTests.acquire
    view=fixture.ManagedTests.view
    domain=fixture.ManagedTests.domain

    def claim_response(self,count,total,rid='7777'):
        def response(req):
            if req.stream=='CP_CLAIM_CANCEL':return 200,cp([receipt(rid,count)])
            self.assertEqual(req.stream,'CP_SHIPMENT_DETAIL')
            return 200,cp(shipment(cancel=total))
        return response

    def test_legacy_history_then_new_window_and_repeated_claim(self):
        claim=scope(stream='CP_CLAIM_CANCEL')
        calls=[]; captured=[]
        with pr._open_workflow(self.ref) as r:
            # An actual persisted R1 root, not fabricated prior data.
            with patch.object(acquisition,'_CP_CANCEL_HISTORY_POLICY',acquisition._CP_CANCEL_POLICY):
                q=self.acquire(r,(claim,),self.claim_response(4,4))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            o=flow._observation(self.domain(r)['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(1,9))
        with pr._open_workflow(self.ref) as r:
            original=r.execute
            def intercept(action,key,*args,**kw):
                if action=='finish_query_cycle':
                    captured.append(kw['capture_v3']['raw']['normalization_policy'])
                    self.assertEqual(list(kw['capture_v3']['raw_facts']['cancel_gaps'].values()),[4])
                return original(action,key,*args,**kw)
            def response(req):
                calls.append(req.stream)
                return self.claim_response(2,6,'8888')(req)
            with patch.object(r,'execute',side_effect=intercept):
                q=self.acquire(r,(claim,),response,offset=10)
                self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
                o=flow._observation(self.domain(r)['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
                self.assertEqual(json.loads(self.domain(r)['shipments'][0][6])['plan']['box_count'],2)
                q=self.acquire(r,(claim,),response,offset=20)
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.domain(r);o=flow._observation(d['order_items'][0][3]);self.assertEqual((o.version,o.remaining_quantity),(2,7))
            self.assertEqual(captured,[acquisition._CP_CANCEL_HISTORY_POLICY]*2)
            self.assertEqual(calls,['CP_CLAIM_CANCEL','CP_SHIPMENT_DETAIL']*2)
            self.assertFalse(self.view(r)['query_read_context'].required_scopes)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_gap_not_covered_preserves_other_shipping_and_rejects_forgery(self):
        claim=scope(stream='CP_CLAIM_CANCEL'); rejected=[]; raw_rejected=[]
        with pr._open_workflow(self.ref) as r:
            self.acquire(r,(claim,),self.claim_response(2,2))
            orig=r.execute
            def intercept(action,key,*args,**kw):
                if action=='finish_query_cycle':
                    forged=json.loads(_canonical(kw['capture_v3']))
                    self.assertEqual(list(forged['raw_facts']['cancel_gaps'].values()),[4])
                    # Lower a claimed gap without modifying the actual raw.
                    forged['raw_facts']['cancel_gaps']={k:1 for k in forged['raw_facts']['cancel_gaps']}
                    # Recalculate the whole logical selection so rejection
                    # must also check the actual raw evidence, not just stale output.
                    forged.update(_select(forged,self.domain(r)))
                    text=_canonical(forged); sha=_digest(text); cap=decode_capture_v3(text,sha)
                    bad=dict(kw,capture_v3=forged,capture_sha256=sha,
                             batch=cap.batch_for(tuple(p.partition_id for p in cap.request_plan),1),groups=cap.groups)
                    original_verify=capture_module.verify_raw_capture
                    def checked(*a,**k):
                        try:return original_verify(*a,**k)
                        except ValueError:
                            raw_rejected.append(True)
                            raise
                    with patch.object(capture_module,'verify_raw_capture',side_effect=checked):
                        result=orig(action,'CMD_BAD_CANCEL_GAP',*args[:2],len(bad['batch']['observations']),**bad)
                    self.assertFalse(result.ok);rejected.append(result)
                return orig(action,key,*args,**kw)
            def response(req):
                if req.stream=='CP_LIST_ACCEPT':return 200,cp([shipment(),ordinary('1002','9002',qty=4)])
                return self.claim_response(2,6,'8888')(req)
            with patch.object(r,'execute',side_effect=intercept):
                q=self.acquire(r,(scope(),claim),response,offset=10)
            self.assertEqual(len(rejected),1)
            self.assertTrue(raw_rejected)
            self.assertEqual(q['after']['work'][0][6],'PARTIAL')
            d=self.domain(r)
            self.assertIn('1002',[s[3] for s in d['shipments'] if s[4]=='OPEN'])
            self.assertIn(claim,self.view(r)['query_read_context'].required_scopes)
            self.assertEqual(flow._observation(next(x[3] for x in d['order_items'] if json.loads(x[1])[1]=='1001')).remaining_quantity,11)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

if __name__=='__main__':unittest.main()
