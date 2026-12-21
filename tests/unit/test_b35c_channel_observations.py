import unittest
from dataclasses import replace
from datetime import timedelta
from logistics_core.channel_reads import CoupangReads,NaverReads,Response
from logistics_core.channel_observations import inventory,project_ordinary,VerifiedCandidate,select_candidates,verify_candidate
from logistics_core.order_resolution import resolve_observation
from logistics_core._day_start_capture import _decode_capture_v2
from logistics_core.operation_store import _canonical,_digest
import json
from test_b35_channel_reads import Fake,cp,sheet,DAY,START,END,RECEIVED


def line(seq='001',qty=13,**kw):
    return dict(sequenceNo=seq,shippingCount=qty,holdCountForCancel=0,cancelCount=0,externalVendorSkuCode='SYN-A',**kw)
def cp_row(ship='1001',order='9001',qty=13,seq='001',state='ACCEPT'):
    r=sheet(ship,order,(seq,),state); r['orderItems']=[line(seq,qty)]; return r
def nv_row(item='101',order='901',qty=13,**kw):
    p=dict(productOrderId=item,productOrderStatus='PAYED',placeOrderStatus='NOT_YET',quantity=qty,initialQuantity=qty,remainQuantity=qty,sellerProductCode='SYN-B'); p.update(kw)
    return dict(order=dict(orderId=order),productOrder=p)
def cp_list(*rows): return CoupangReads('CP01','SYNTHETIC',Fake(cp(list(rows)))).orders(DAY,DAY,'ACCEPT')
def nv_detail(*rows,ids=None): return NaverReads('NV01',Fake({'data':list(rows)})).details(ids if ids is not None else [r['productOrder']['productOrderId'] for r in rows])
def candidates(inv,parts,versions=None):
    table=dict(parts); out=[]
    for s in inv.sources:
        if s.item_key is not None and s.stream!='NV_CHANGED':
            out.append(VerifiedCandidate(project_ordinary(s,table[s.partition],version=(versions or {}).get(s.partition,1),destination_ref='SYN-DEST',claim_clear=True)))
    return tuple(out)
class D01(unittest.TestCase):
    def setup_cp(self,*parts,versions=None):
        inv=inventory('CP01',parts); cs=candidates(inv,parts,versions); return inv,cs,select_candidates(inv,cs)
    def test_cp_keys_and_preserve_multiple_pages(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([cp_row()], 'abc'),cp([cp_row()]))).orders(DAY,DAY,'ACCEPT')
        inv,cs,s=self.setup_cp(('a',r)); self.assertEqual(len(inv.sources),6); self.assertEqual(len(inv.attempts),2); self.assertEqual(len(s.winners),1); self.assertEqual(s.winners[0].observation.item_key,'["9001","1001","001"]'); self.assertEqual(len({x.ref for x in inv.sources if x.item_key}),2)
    def test_newest_verified_version_not_arrival(self):
        # Synthetic comparison evidence supplied explicitly. Not API time inference.
        a=cp_list(cp_row(qty=13)); b=cp_list(cp_row(qty=7)); inv,cs,s=self.setup_cp(('new',b),('old',a),versions={'old':1,'new':2}); self.assertEqual(s.winners[0].observation.remaining_quantity,7); self.assertEqual(len(inv.sources),6)
        self.assertEqual(s.candidate_batch(('old',))[0],()); self.assertEqual(s.candidate_batch(('new',))[0][0].remaining_quantity,7)
    def test_same_version_conflict_only_affected(self):
        _,_,s=self.setup_cp(('a',cp_list(cp_row(),cp_row('1002',qty=4))),('b',cp_list(cp_row(qty=7)))); self.assertEqual(len(s.winners),1); self.assertEqual(s.winners[0].observation.remaining_quantity,4); self.assertEqual(len(s.unresolved_items),1)
    def test_same_facts_duplicate(self):
        _,_,s=self.setup_cp(('a',cp_list(cp_row())),('b',cp_list(cp_row()))); self.assertEqual(len(s.winners),1); self.assertEqual(s.unresolved_items,())
    def test_missing_comparison(self):
        inv,cs,_=self.setup_cp(('a',cp_list(cp_row())),('b',cp_list(cp_row(qty=7)))); s=select_candidates(inv,cs[:1]); self.assertEqual(s.winners,()); self.assertEqual(len(s.unresolved_items),1)
    def test_cp_claim_not_item_and_independent_ship(self):
        claims=CoupangReads('CP01','SYNTHETIC',Fake(cp([{'receiptId':'321','orderId':'9001','returnItems':[{'shipmentBoxId':'1001'}]}]))).claims(DAY,DAY,'CANCEL')
        inv,cs,s=self.setup_cp(('a',cp_list(cp_row(),cp_row('1002'))),('claim',claims)); self.assertEqual(len(s.unresolved_sources),3); self.assertEqual([x.external_id for x in inv.sources if x.kind=='CP_CLAIM_RECEIPT'],['321']); self.assertNotIn('321',s.expected_items); self.assertEqual(len(s.winners),1); self.assertIn('1002',s.winners[0].observation.item_key)
    def test_claim_unknown_shipment_protect_order_only(self):
        claims=CoupangReads('CP01','SYNTHETIC',Fake(cp([{'receiptId':'321','orderId':'9001','returnItems':[]}]))).claims(DAY,DAY,'CANCEL')
        _,_,s=self.setup_cp(('a',cp_list(cp_row(),cp_row('1002',order='9002'))),('c',claims)); self.assertEqual(len(s.winners),1); self.assertEqual(s.winners[0].observation.order_key,'9002')
    def test_cp_duplicate_sequence_same_object(self):
        row=cp_row(); row['orderItems'].append(line()); _,_,s=self.setup_cp(('a',cp_list(row,cp_row('1002')))); self.assertEqual(len(s.winners),1)
    def test_cp_different_sequence_same_vendor_not_collapsed(self):
        row=cp_row(); row['orderItems'].append(line('002')); _,_,s=self.setup_cp(('a',cp_list(row))); self.assertEqual(len(s.winners),2)
    def test_nv_independent_product_orders(self):
        parts=(('d',nv_detail(nv_row('101',packageNumber='5'),nv_row('102',packageNumber='5'))),); inv=inventory('NV01',parts); s=select_candidates(inv,candidates(inv,parts)); self.assertEqual([x.observation.item_key for x in s.winners],['101','102'])
    def test_nv_option_not_fallback_when_present(self):
        parts=(('d',nv_detail(nv_row(optionManageCode='NOT-REGISTERED'))),); inv=inventory('NV01',parts); self.assertEqual(candidates(inv,parts)[0].observation.code,'NOT-REGISTERED')
    def test_nv_malformed_option_no_fallback(self):
        parts=(('d',nv_detail(nv_row(optionManageCode=123))),); inv=inventory('NV01',parts); self.assertIsNone(candidates(inv,parts)[0].observation.code)
    def test_nv_unverified_claim_not_ordinary(self):
        r=nv_detail(nv_row()); inv=inventory('NV01',(('d',r),)); src=next(s for s in inv.sources if s.item_key); o=project_ordinary(src,r,version=1,destination_ref='SYN-DEST'); self.assertEqual(o.claim,'UNKNOWN'); self.assertEqual(resolve_observation(o).action,'HOLD')
    def test_nv_partial_claim_not_inferred(self):
        parts=(('d',nv_detail(nv_row(remainQuantity=7,claimType='CANCEL'))),); inv=inventory('NV01',parts); o=candidates(inv,parts)[0].observation; self.assertIsNone(o.remaining_quantity); self.assertEqual(resolve_observation(o).action,'HOLD')
    def test_cp_claim_quantity_not_inferred(self):
        row=cp_row(); row['orderItems'][0]['cancelCount']=6; inv,cs,s=self.setup_cp(('a',cp_list(row))); self.assertIsNone(cs[0].observation.remaining_quantity); self.assertEqual(resolve_observation(cs[0].observation).action,'HOLD')
    def test_cp_none_tracking_not_delivery_complete(self):
        _,cs,_=self.setup_cp(('a',cp_list(cp_row(state='NONE_TRACKING')))); self.assertEqual(cs[0].observation.status,'UNKNOWN')
    def test_nv_unexpected_detail_preserved_not_selected(self):
        parts=(('d',nv_detail(nv_row('102'),ids=['101'])),); inv=inventory('NV01',parts); s=select_candidates(inv,candidates(inv,parts),known_items=('101',)); self.assertEqual(s.winners,()); self.assertEqual(s.unresolved_items,('101','102')); self.assertIn('102',[x.external_id for x in inv.sources])
    def test_nv_changed_requires_link(self):
        raw={'data':{'count':1,'lastChangeStatuses':[{'orderId':'901','productOrderId':'101','lastChangedDate':START.isoformat(timespec='milliseconds')}]}}; changed=NaverReads('NV01',Fake(raw)).changed(START,END); parts=(('c',changed),('d',nv_detail(nv_row()))); inv=inventory('NV01',parts); cs=candidates(inv,parts); self.assertEqual(select_candidates(inv,cs).winners,()); deps=tuple(s for s in inv.sources if s.stream=='NV_CHANGED' and s.item_key); cs=(replace(cs[0],dependencies=deps),); sel=select_candidates(inv,cs); self.assertEqual(len(sel.winners),1); self.assertEqual(sel.candidate_batch(('d',))[0],()); self.assertEqual(len(sel.candidate_batch(('c','d'))[0]),1)
    def test_wrong_source_pointer(self):
        r=cp_list(cp_row()); r=replace(r,sources=(replace(r.sources[0],id='999'),)+r.sources[1:]); self.assertRaisesRegex(ValueError,'SOURCE_POINTER',inventory,'CP01',(('a',r),))
    def test_wrong_account(self): self.assertRaisesRegex(ValueError,'ACCOUNT',inventory,'NV01',(('a',cp_list(cp_row())),))
    def test_wrong_candidate_ref(self):
        inv,cs,_=self.setup_cp(('a',cp_list(cp_row()))); self.assertRaisesRegex(ValueError,'SOURCE_MISMATCH',select_candidates,inv,(replace(cs[0],observation=replace(cs[0].observation,object_ref='fake')),))
    def test_failed_page_preserves_good(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([cp_row()], 'abc'),Response(503,b'{}',RECEIVED))).orders(DAY,DAY,'ACCEPT'); inv,cs,s=self.setup_cp(('a',r)); self.assertEqual(inv.incomplete_partitions,('a',)); self.assertEqual(len(inv.attempts),2); self.assertEqual(len(s.winners),1)
    def test_no_v2_fallback(self):
        _,_,s=self.setup_cp(('a',cp_list(cp_row()))); self.assertRaisesRegex(ValueError,'VERSION_REQUIRED',_decode_capture_v2,s.canonical,s.sha256); self.assertIn('IN_MEMORY_CANDIDATE',s.canonical)
    def test_candidate_batch_cp_all_lines_needed(self):
        a=cp_row(); b=cp_row(seq='002'); _,_,s=self.setup_cp(('a',cp_list(a)),('b',cp_list(b))); self.assertEqual(s.candidate_batch(('a',))[0],()); self.assertEqual(len(s.candidate_batch(('a','b'))[0]),2)
    def test_prior_known_missing_not_cancel(self):
        inv,cs,_=self.setup_cp(('a',cp_list(cp_row()))); s=select_candidates(inv,cs,known_items=('SYN-MISSING',)); self.assertIn('SYN-MISSING',s.unresolved_items)
    def test_same_occurrence_conflicting_facts_rejected(self):
        inv,cs,_=self.setup_cp(('a',cp_list(cp_row()))); c=replace(cs[0],observation=replace(cs[0].observation,version=2,remaining_quantity=7)); self.assertRaisesRegex(ValueError,'SAME_OCCURRENCE',select_candidates,inv,cs+(c,))
    def test_cp_invalid_sibling_blocks_only_own_shipping_object(self):
        row=cp_row(); row['orderItems'].append({'sequenceNo':None}); _,_,s=self.setup_cp(('a',cp_list(row,cp_row('1002')))); self.assertEqual(len(s.winners),1); self.assertIn('1002',s.winners[0].observation.item_key)
    def test_cp_parent_conflict_same_shipment(self):
        _,_,s=self.setup_cp(('a',cp_list(cp_row(),cp_row('1002'))),('b',cp_list(cp_row(order='9002')))); self.assertEqual(len(s.winners),1); self.assertIn('1002',s.winners[0].observation.item_key)
    def test_nv_same_id_parent_conflict(self):
        parts=(('a',nv_detail(nv_row())),('b',nv_detail(nv_row(order='902')))); inv=inventory('NV01',parts); self.assertEqual(select_candidates(inv,candidates(inv,parts)).winners,())
    def test_current_normal_candidate_reuses_existing_core(self):
        _,cs,_=self.setup_cp(('a',cp_list(cp_row(qty=7)))); d=resolve_observation(cs[0].observation); self.assertEqual((d.action,d.quantity),('REGISTER',7))
    def test_nv_missing_id_automatically_retained(self):
        parts=(('d',nv_detail(nv_row('101'),ids=['101','102'])),); inv=inventory('NV01',parts); s=select_candidates(inv,candidates(inv,parts)); self.assertEqual(s.unresolved_items,('102',)); self.assertEqual(inv.attempts[0].requested_ids,('101','102')); self.assertEqual(inv.partitions[0].missing_ids,('102',))
    def test_candidate_exact_recomputation(self):
        parts=(('a',cp_list(cp_row())),); inv,cs,s=self.setup_cp(*parts); self.assertEqual(verify_candidate(s.canonical,s.sha256,'CP01',parts,cs),s)
    def test_candidate_tamper_rehash_rejected(self):
        parts=(('a',cp_list(cp_row())),); inv,cs,s=self.setup_cp(*parts); payload=json.loads(s.canonical); payload['inventory']['sources'].pop(); text=_canonical(payload); self.assertRaisesRegex(ValueError,'CANDIDATE_MISMATCH',verify_candidate,text,_digest(text),'CP01',parts,cs)
    def test_request_digest_changes_with_actual_params(self):
        a=CoupangReads('CP01','SYNTHETIC',Fake(cp([cp_row()]))).orders(DAY,DAY,'ACCEPT'); b=CoupangReads('CP01','SYNTHETIC',Fake(cp([cp_row()]))).orders(DAY,DAY+timedelta(days=1),'ACCEPT'); inv=inventory('CP01',(('a',a),('b',b))); self.assertEqual(inv.attempts[0].digest,inv.attempts[1].digest); self.assertNotEqual(inv.attempts[0].request_digest,inv.attempts[1].request_digest)
if __name__=='__main__': unittest.main()
