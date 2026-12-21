"""R2 CS09 managed synthetic protection; no issuance or transmission endpoint."""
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


class ManagedProtection(unittest.TestCase):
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
        with pr._open_workflow(self.ref) as r,patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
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

    def test_frozen_same_partial_does_not_allow_second_owner(self):
        with pr._open_workflow(self.ref) as r,patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            q,_=self.acquire(r,[row(),normal('3102')]);start=self.good(self.start(r,q,'3101','OWNER'))
            self.good(r.execute('pause','CMD_PROTECT_PAUSE',start['after']['attempts'][0][0],'EVIDENCE_SYN'))
            frozen=self.shipment(r,'3101');self.assertEqual(frozen[4],'FROZEN')
            q,_=self.acquire(r,[row(),normal('3102')],10)
            self.assertEqual(self.shipment(r,'3101'),frozen)
            self.assertFalse(self.start(r,q,'3101','SECOND_OWNER').ok)
            self.assertFalse(self.domain(r)['mock_box_tracking'])
            end=self.complete(r,q,'3102','INDEPENDENT');self.assertEqual(end['after']['session'][0][3],'OPEN')
            d=self.domain(r);self.assertEqual(self.shipment(r,'3101'),frozen);self.assertEqual(len(d['mock_box_tracking']),4)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_verified_external_shipment_is_not_reopened_or_mock_dispatched(self):
        with pr._open_workflow(self.ref) as r,patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
            initial=normal('3101',placeOrderStatus='OK')
            q,_=self.acquire(r,[initial,normal('3102')]);self.assertEqual(self.shipment(r,'3101')[4],'OPEN')
            q,_=self.acquire(r,[nv_shipped('3101'),normal('3102')],10)
            external=self.shipment(r,'3101');self.assertEqual(external[4:6],('RECONCILE','EXTERNAL_SHIPMENT_RECONCILED'))
            self.assertFalse(self.domain(r)['mock_box_tracking'])
            q,_=self.acquire(r,[initial,normal('3102')],20)
            self.assertEqual(self.shipment(r,'3101'),external)
            self.assertFalse(self.start(r,q,'3101','EXT_DUP').ok)
            end=self.complete(r,q,'3102','INDEPENDENT');self.assertEqual(end['after']['session'][0][3],'OPEN')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),4);self.assertEqual(self.shipment(r,'3101'),external)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_selected_unconfirmed_external_effect_stays_nonterminal(self):
        with pr._open_workflow(self.ref) as r,patch.object(ac,'_NV_SCHEMA7_DEFAULT_POLICY',POLICY):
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
