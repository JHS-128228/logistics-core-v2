"""B3-4A: capture consistency and exact selected candidate row application.
No managed checkpoint, actual external API, or recovery authority.
"""
import json
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from logistics_core._day_start_capture import (
    _CaptureScopeV2 as Scope, _CapturePartitionV2 as Partition,
    _CapturePageV2 as Page, _CapturePartitionResultV2 as Result,
    _CaptureV2 as Capture, _decode_capture_v2, _exact_batch_v2, _make_capture,
    _decode_capture)
from logistics_core.operation_store import _canonical, _digest
from logistics_core import order_workflow as flow
from test_order_resolution import obs
import test_data04_b3_schema6_grouped_rows as rows

BASE = datetime(2026,12,1,tzinfo=timezone.utc)
TOKEN = _digest('synthetic-cursor')


def scope(start=0,end=2,**kw):
    return Scope(**(dict(account='CP01',stream='ORDERS',endpoint='CP_LIST',query_basis='ORDERED',
        lower=BASE+timedelta(days=start),upper=BASE+timedelta(days=end),status_mode='SET',
        status_filter=('PAID',),id_mode='ALL',requested_ids=()) | kw))


def page(*lines, request=None, next=None, returned=None):
    return Page(request,next,tuple(sorted(o.occurrence for o in lines)),
                tuple(sorted(o.item_key for o in lines)) if returned is None else returned)


def build(parts, results, lines=(), known=()):
    return Capture('CP01','SYN-CAP-1',BASE+timedelta(days=10),known,
        tuple(sorted(lines,key=lambda o:o.occurrence)),parts,results)


def partition(pid,s): return Partition(pid,s,'SYNTHETIC_HALF_OPEN')
def result(p,pages,reason='TERMINAL'): return Result(p.partition_id,p.scope,p.boundary_conversion,pages,reason)


def fixture(a=None):
    a = a or obs('A',account='CP01')
    p,q = partition('p1',scope(0,2)),partition('p2',scope(2,4))
    return build((p,q),(result(p,(page(a),)),result(q,(),'TRANSPORT_ERROR')),(a,),('B',))


class CaptureTests(unittest.TestCase):
    def test_known_and_discovered_are_not_external_universe(self):
        c=fixture()
        self.assertEqual(c.expected_items,('A','B'))
        self.assertEqual(c.missing_items,('B',))
        self.assertEqual(c.remaining_after((),('p1','p2')),(scope(2,4),))

    def test_valid_empty_terminal_not_transport_failure(self):
        p=partition('p1',scope())
        a=build((p,),(result(p,(page(),)),))
        b=build((p,),(result(p,(),'TRANSPORT_ERROR'),))
        self.assertEqual(a.remaining_after((),('p1',)),())
        self.assertEqual(b.remaining_after((),('p1',)),(p.scope,))

    def test_unselected_required_partition_retained(self):
        p,q=partition('p1',scope(0,2)),partition('p2',scope(2,4))
        c=build((p,q),(result(p,(page(),)),result(q,(page(),))))
        self.assertEqual(c.remaining_after((),('p1',)),(q.scope,))
        self.assertEqual(c.remaining_after((),('p1','p2')),())

    def test_same_root_supplement_retains_prior_applied_partition(self):
        p,q=partition('p1',scope(0,2)),partition('p2',scope(2,4))
        c=build((p,q),(result(p,(page(),)),result(q,(page(),))))
        prior=c.remaining_after((),('p1',))
        self.assertEqual(prior,(q.scope,))
        self.assertEqual(c.remaining_after(prior,('p2',),previously_applied_partition_ids=('p1',)),())
        with self.assertRaises(ValueError): c.remaining_after(prior,('p2',),previously_applied_partition_ids=('unknown',))

    def test_explicit_empty_filter_cannot_return_items(self):
        p=partition('p1',scope(status_mode='EMPTY',status_filter=()))
        a=obs('A',account='CP01')
        with self.assertRaises(ValueError): build((p,),(result(p,(page(a),)),),(a,))

    def test_unrelated_success_cannot_clear_prior_range(self):
        c=fixture(); old=scope(0,2,stream='CLAIMS')
        self.assertEqual(set(c.remaining_after((old,),('p1',))),{old,scope(2,4)})

    def test_prior_gap_recovered_by_eligible_range(self):
        p=partition('p1',scope(0,4)); c=build((p,),(result(p,(page(),)),))
        self.assertEqual(c.remaining_after((scope(2,4),),('p1',)),())

    def test_multi_page_and_cursor_loop(self):
        p=partition('p1',scope())
        r=result(p,(page(next=TOKEN),page(request=TOKEN)))
        self.assertEqual(r.state,'SUCCESS')
        for pages in ((page(next=TOKEN),),(page(),page()),(page(next=TOKEN),page(request=TOKEN,next=TOKEN)),(page(next=TOKEN),page(request=_digest('different')))):
            with self.subTest(pages=pages),self.assertRaises(ValueError): result(p,pages)
        partial=result(p,(page(next=TOKEN),),'TRANSPORT_ERROR')
        self.assertEqual(partial.state,'PARTIAL')

    def test_detail_missing_ids_not_success(self):
        p=partition('p1',scope(lower=None,upper=None,id_mode='SET',requested_ids=('A','B')))
        a=obs('A',account='CP01'); r=result(p,(page(a),))
        c=build((p,),(r,),(a,),('A','B'))
        self.assertEqual(r.state,'PARTIAL')
        self.assertEqual(c.remaining_after((),('p1',)),(p.scope,))

    def test_missing_or_wrong_partition_results_rejected(self):
        c=fixture()
        for results in (c.partition_results[:1],c.partition_results[::-1],(replace(c.partition_results[0],actual_scope=scope(0,1)),c.partition_results[1])):
            with self.subTest(results=results),self.assertRaises(ValueError): replace(c,partition_results=results)

    def test_unbound_and_wrong_ids_rejected(self):
        p=partition('p1',scope()); a=obs('A',account='CP01')
        for pages,lines in (((page(),),(a,)),((page(a),),()),((page(a,returned=('B',)),),(a,)),((page(returned=('A',)),),())):
            with self.subTest(pages=pages),self.assertRaises(ValueError): build((p,),(result(p,pages),),lines)

    def test_exact_batch_rejects_observation_selection_and_digest_tamper(self):
        c=fixture(); batch=c.batch_for(('p1',),7)
        self.assertEqual(_exact_batch_v2(c,json.loads(_canonical(batch))),batch)
        for change in (dict(observations=[]),dict(expected_items=('A',)),dict(capture_sha256='0'*64),dict(selected_partition_ids=('p2',)),dict(end_position=9),dict(acquisition_contract=True)):
            with self.subTest(change=change),self.assertRaises(ValueError): _exact_batch_v2(c,batch|change)

    def test_canonical_decoder_and_v1_separation(self):
        c=fixture(); self.assertEqual(_decode_capture_v2(c.canonical,c.sha256),c)
        d=json.loads(c.canonical); d['partition_results'][1]['state']='SUCCESS'
        t=_canonical(d)
        with self.assertRaises(ValueError): _decode_capture_v2(t,_digest(t))
        with self.assertRaises(ValueError): _decode_capture_v2(c.canonical,'0'*64)
        v1=_make_capture('CP01','SYN-V1',BASE,('A',),(obs('A',account='CP01'),))
        self.assertEqual(_decode_capture(v1.canonical,v1.sha256),v1)
        with self.assertRaises(ValueError): _decode_capture_v2(v1.canonical,v1.sha256)
        with self.assertRaises(ValueError): _decode_capture(c.canonical,c.sha256)


class CandidatePathTests(unittest.TestCase):
    setUp=rows.GroupedRowsTests.setUp
    args=rows.GroupedRowsTests.args
    good=rows.GroupedRowsTests.good
    line=rows.GroupedRowsTests.line
    group=rows.GroupedRowsTests.group
    state=rows.GroupedRowsTests.state
    quantities=rows.GroupedRowsTests.quantities

    def apply_capture(self,c,batch,groups):
        return flow._apply_schema6_capture_rows(self.sql,self.config,'CP01',c,batch,groups,binding=rows.B)

    def test_partial_root_normal_group_is_saved(self):
        a,b=self.line('A'),self.line('B')
        p,q=partition('p1',scope(0,2)),partition('p2',scope(2,4))
        c=build((p,q),(result(p,(page(a,b),)),result(q,(),'TRANSPORT_ERROR')),(a,b),('C',))
        batch=c.batch_for(('p1',),0)
        self.apply_capture(c,batch,(self.group('D','A','B'),))
        self.assertEqual(self.state('D')[0],'OPEN')
        self.assertEqual(self.quantities('D'),[('A',2),('B',2)])
        self.assertEqual(c.remaining_after((),('p1',)),(q.scope,))
        self.assertEqual(c.missing_items,('C',))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6)['order_coverage'],[])

    def test_tampered_batch_no_write(self):
        c=fixture(self.line('A')); before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaises(ValueError): self.apply_capture(c,c.batch_for(('p1',),0)|{'observations':[]},(self.group('D','A'),))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_empty_capture_no_write_or_cancellation(self):
        c=fixture(self.line('A')); self.apply_capture(c,c.batch_for(('p1',),0),(self.group('D','A'),))
        before=flow.projection(self.sql,'CP01',schema_version=6)
        p=partition('p1',scope()); empty=build((p,),(result(p,(page(),)),),known=('A',))
        self.assertEqual(self.apply_capture(empty,empty.batch_for(('p1',),1),()),{})
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(empty.missing_items,('A',))

    def test_unselected_group_cannot_be_changed(self):
        c=fixture(self.line('A')); before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaises(ValueError): self.apply_capture(c,c.batch_for(('p2',),0),(self.group('D','A'),))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

if __name__=='__main__': unittest.main()
