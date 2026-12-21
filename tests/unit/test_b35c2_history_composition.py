"""D01 source integrity and existing CORE history/packing boundary tests.
No actual channel network, no Capture v3/managed write or raw authority.
"""
import json
import unittest
from dataclasses import replace
from logistics_core.channel_observations import (inventory,project_ordinary,VerifiedCandidate,
    select_against_history,delivery_compositions,prior_observations_from_view)
from logistics_core.order_workflow import projection
from logistics_core.order_resolution import Observation
from logistics_core.channel_reads import CoupangReads, NaverReads, Response
from test_b35c_channel_observations import cp_row,cp_list,nv_row,nv_detail,candidates,line
from test_b35_channel_reads import Fake,cp,DAY,RECEIVED,START,END,changed,conditional,cursor
import test_data04_b3_schema6_grouped_rows as fixture


def row(ship='1001',order='9001',qty=4,seq='001'):
    r=cp_row(ship,order,qty,seq)
    r['orderItems'][0]['externalVendorSkuCode']='SYN-ONE'
    return r


def current(parts, prior=(), known=(), account='CP01'):
    inv=inventory(account,parts)
    return select_against_history(inv,candidates(inv,parts),prior,known_items=known)

class SourceIntegrity(unittest.TestCase):
    def test_deleted_valid_source_detected(self):
        r=cp_list(row());bad=replace(r,sources=r.sources[:-1])
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):inventory('CP01',(('a',bad),))
    def test_deleted_claim_receipt_detected(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([{'receiptId':'321','orderId':'9001','returnItems':[{'shipmentBoxId':'1001'}]}]))).claims(DAY,DAY,'CANCEL')
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):inventory('CP01',(('a',replace(r,sources=r.sources[1:])),))
    def test_duplicate_source_not_manufactured(self):
        r=cp_list(row())
        with self.assertRaisesRegex(ValueError,'SOURCE_POINTER'):inventory('CP01',(('a',replace(r,sources=r.sources+r.sources[-1:])),))
    def test_missing_detail_id_not_deleted(self):
        r=nv_detail(nv_row('101'),ids=['101','102'])
        with self.assertRaisesRegex(ValueError,'RETURNED_SCOPE'):inventory('NV01',(('a',replace(r,missing_ids=())),))
    def test_unexpected_detail_id_not_deleted(self):
        r=nv_detail(nv_row('102'),ids=['101'])
        with self.assertRaisesRegex(ValueError,'RETURNED_SCOPE'):inventory('NV01',(('a',replace(r,unexpected_ids=())),))
    def test_failed_http_not_changed_to_success(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(Response(503,b'{}',RECEIVED))).orders(DAY,DAY,'ACCEPT')
        bad=replace(r,attempts=(replace(r.attempts[0],error=None),))
        with self.assertRaisesRegex(ValueError,'ATTEMPT_MISMATCH'):inventory('CP01',(('a',bad),))
    def test_failed_detail_preserves_requested_ids(self):
        r=NaverReads('NV01',Fake(Response(503,b'{}',RECEIVED))).details(['101'])
        self.assertEqual(inventory('NV01',(('a',r),)).partitions[0].missing_ids,('101',))
    def test_raw_repeated_pages_retained(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([row()],'abc'),cp([row()]))).orders(DAY,DAY,'ACCEPT')
        self.assertEqual(len(inventory('CP01',(('a',r),)).sources),6)

    def test_false_terminal_after_page_limit_rejected(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([row()],'abc')),max_pages=1).orders(DAY,DAY,'ACCEPT')
        with self.assertRaisesRegex(ValueError,'RESULT_METADATA'):inventory('CP01',(('a',replace(r,terminal=True,issues=())),))
    def test_wrong_next_request_cursor_rejected(self):
        r=CoupangReads('CP01','SYNTHETIC',Fake(cp([row()],'abc'),cp([row()]))).orders(DAY,DAY,'ACCEPT')
        a=r.attempts[1];bad=replace(a,request=replace(a.request,params=tuple((k,'other' if k=='nextToken' else v) for k,v in a.request.params)))
        with self.assertRaisesRegex(ValueError,'ATTEMPT_MISMATCH'):inventory('CP01',(('a',replace(r,attempts=(r.attempts[0],bad))),))
    def test_naver_changed_cursor_replayed(self):
        r=NaverReads('NV01',Fake(changed(('101',),cursor(START,'102')),changed(('102',)))).changed(START,END)
        inv=inventory('NV01',(('a',r),));self.assertEqual(len(inv.sources),4);self.assertFalse(inv.incomplete_partitions)
    def test_naver_conditional_pages_replayed(self):
        r=NaverReads('NV01',Fake(conditional(1,True,('101',)),conditional(2,False,('102',)))).conditional(START,END)
        self.assertEqual(len(inventory('NV01',(('a',r),)).sources),4)
    def test_empty_no_attempt_is_not_completed_scope(self):
        r=NaverReads('NV01',Fake()).details([])
        self.assertEqual(inventory('NV01',(('a',r),)).incomplete_partitions,('a',))
    def test_order_and_shipment_detail_replayed(self):
        a=CoupangReads('CP01','SYNTHETIC',Fake(cp([row()]))).order('9001')
        b=CoupangReads('CP01','SYNTHETIC',Fake(cp(row()))).shipment('1001')
        self.assertEqual(len(inventory('CP01',(('a',a),('b',b))).sources),6)

class HistoricalComposition(unittest.TestCase):
    setUp=fixture.GroupedRowsTests.setUp
    args=fixture.GroupedRowsTests.args
    good=fixture.GroupedRowsTests.good
    apply=fixture.GroupedRowsTests.apply
    state=fixture.GroupedRowsTests.state
    quantities=fixture.GroupedRowsTests.quantities
    def prior(self):
        return prior_observations_from_view('CP01',{'domain':projection(self.sql,'CP01',schema_version=6)})
    def apply_selection(self,s,parts):
        lines,groups,missing=delivery_compositions(s,parts,routes={'1001':'HANJIN','1002':'HANJIN','1003':'HANJIN'})
        if lines: self.apply(lines,groups)
        return lines,groups,missing
    def test_first_and_repeated_current_fact_no_version_or_quantity_increase(self):
        p=(('a',cp_list(row())),('b',cp_list(row())))
        s=current(p); lines,groups,_=self.apply_selection(s,('a','b'))
        self.assertEqual(len(lines),1); self.assertTrue(groups[0].complete)
        self.assertEqual(self.quantities('1001'),[(lines[0].item_key,4)])
        plan=json.loads(self.state('1001')[2]); previous=self.prior()
        old_occurrence=previous[0].occurrence
        self.assertEqual(previous[0].version,1)
        s2=current((('fresh',cp_list(row())),),previous)
        lines2,_,_=self.apply_selection(s2,('fresh',))
        self.assertEqual(lines2[0].version,1);self.assertEqual(self.quantities('1001'),[(lines[0].item_key,4)])
        after=json.loads(self.state('1001')[2])
        self.assertEqual(after['plan'],plan['plan'])
        self.assertEqual([x['quantity'] for x in after['lines']],[x['quantity'] for x in plan['lines']])
        self.assertEqual(len(self.prior()),1)
        self.assertEqual(self.con.execute('SELECT COUNT(*) FROM order_observations WHERE account=? AND response_ref=? AND object_ref=?',old_occurrence).fetchone(),(1,))
        self.assertEqual(self.con.execute('SELECT COUNT(*) FROM order_observations').fetchone(),(2,))
    def test_prior_nonunit_version_preserved(self):
        p=(('a',cp_list(row())),); first=current(p).winners[0].observation
        s=current((('fresh',cp_list(row())),),(replace(first,version=17),))
        self.assertEqual(s.winners[0].observation.version,17)
    def test_unverified_change_does_not_resurrect_old_fact_and_independent_proceeds(self):
        first=current((('a',cp_list(row(qty=13))),)); self.apply_selection(first,('a',))
        old=self.prior()[0]
        s=current((('a2',cp_list(row(qty=7),row('1002','9002'))),),self.prior(),(old.item_key,))
        lines,groups,missing=self.apply_selection(s,('a2',))
        self.assertEqual(missing,(old.item_key,));self.assertEqual(len(lines),1)
        self.assertEqual(self.quantities('1001'),[(old.item_key,13)])
        self.assertEqual(self.state('1002')[0],'OPEN')
    def test_different_raw_sheets_not_combined_as_complete(self):
        p=(('a',cp_list(row())),('b',cp_list(row(seq='002'))),('c',cp_list(row('1002','9002'))))
        lines,groups,_=self.apply_selection(current(p),('a','b','c'))
        self.assertEqual(len(lines),3);self.assertEqual([g.complete for g in groups],[False,True])
        self.assertIsNone(self.state('1001'));self.assertEqual(self.state('1002')[0],'OPEN')
    def test_actual_multiline_sheet_packs_once(self):
        r=row(qty=2);r['orderItems'].append(dict(line('002',2),externalVendorSkuCode='SYN-ONE'))
        s=current((('a',cp_list(r)),('b',cp_list(r))))
        lines,groups,_=self.apply_selection(s,('a','b'))
        self.assertEqual(len(lines),2);self.assertTrue(groups[0].complete)
        self.assertEqual(json.loads(self.state('1001')[2])['plan']['box_count'],1)
        self.assertEqual([q for _,q in self.quantities('1001')],[2,2])
    def test_old_sibling_not_reassigned_without_composition(self):
        s=current((('a',cp_list(row())),));self.apply_selection(s,('a',))
        s2=current((('b',cp_list(row('1003','9001'))),),self.prior())
        self.apply_selection(s2,('b',));self.assertIsNone(self.state('1003'))
        self.assertEqual(self.quantities('1001')[0][1],4)
    def test_valid_independent_sibling_with_existing_complete_sheet(self):
        self.apply_selection(current((('a',cp_list(row())),)),('a',))
        p=(('b',cp_list(row(),row('1003','9001'))),)
        self.apply_selection(current(p,self.prior()),('b',))
        self.assertEqual(self.state('1003')[0],'OPEN')
        self.assertEqual(self.quantities('1001')[0][1],4)
    def test_naver_package_not_combined(self):
        p=(('d',nv_detail(nv_row('101',packageNumber='5'),nv_row('102',packageNumber='5'))),)
        lines,groups,missing=delivery_compositions(current(p,account='NV01'),('d',),routes={'101':'HANJIN','102':'HANJIN'})
        self.assertEqual([g.item_keys for g in groups],[('101',),('102',)])
        self.assertTrue(all(g.complete for g in groups));self.assertFalse(missing)
    def test_unknown_route_not_defaulted_to_hanjin(self):
        s=current((('a',cp_list(row())),));_,groups,_=delivery_compositions(s,('a',),routes={})
        self.assertEqual(groups[0].route,'UNKNOWN')
    def test_wrong_account_prior_rejected(self):
        s=current((('a',cp_list(row())),));o=s.winners[0].observation
        with self.assertRaisesRegex(ValueError,'PRIOR_SCOPE'):current((('a',cp_list(row())),),(replace(o,account='CP02'),))
    def test_existing_history_preserved_without_rewrite(self):
        s=current((('a',cp_list(row())),));self.apply_selection(s,('a',))
        before=projection(self.sql,'CP01',schema_version=6)
        p=self.prior(); self.assertEqual(p[0].item_key,s.winners[0].observation.item_key)
        self.assertEqual(projection(self.sql,'CP01',schema_version=6),before)

class VerifiedReadBridge(unittest.TestCase):
    # Existing real isolated managed v2 Q establishes history. This test only
    # reads it; no v3/raw-backed transaction is fabricated.
    def test_actual_managed_read_view_reuses_existing_version_and_receipt(self):
        import test_data04_b3_schema6_managed_integration as managed
        import test_data04_b3_capture_v2 as cap
        from logistics_core import _persistent_runtime as pr
        from logistics_core.order_resolution import DeliveryComposition
        from logistics_core.identifiers import WorkKind
        managed.ManagedSchema6Tests.setUp(self)
        raw=(('current',cp_list(row())),)
        sample=current(raw).winners[0].observation
        # Existing v2 synthetic fixture: not a claimed raw-backed occurrence.
        old=replace(sample,response_ref='SYN-V2-PRIOR',object_ref='SYN-ITEM',version=9)
        p=cap.partition('p1',cap.scope())
        root=cap.build((p,),(cap.result(p,(cap.page(old),)),),(old,))
        groups=(DeliveryComposition('CP01',old.order_key,'1001',(old.item_key,),True,'HANJIN'),)
        with pr._open_workflow(self.ref) as r:
            q=self.good(r.execute('begin','CMD_Q_C2','CP01',managed.DAY,WorkKind.Q)); e=q['after']['attempts'][0][0]
            receipt=self.good(r.execute('finish_query_cycle','CMD_Q_C2_END',e,'EVIDENCE_SYN',1,batch=root.batch_for(('p1',),0),capture_v2=json.loads(root.canonical),capture_sha256=root.sha256,groups=groups))
            view=self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
            prior=prior_observations_from_view('CP01',view)
            self.assertEqual(prior,(old,))
            s=current(raw,prior);lines,gs,_=delivery_compositions(s,('current',),routes={'1001':'HANJIN'})
            self.assertEqual(lines[0].version,9); self.assertTrue(gs[0].complete)
            self.assertEqual(self.good(r.history('CMD_Q_C2_END')),receipt)
            self.assertEqual(self.good(r.order_view('CP01')),view['domain'])
    def good(self,result):
        self.assertTrue(result.ok,result);return result.value

if __name__=='__main__':unittest.main()
