"""F01 CP discovery regression through actual managed schema7 Q."""
import json
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, order_workflow as flow, _persistent_backup as backup
from logistics_core.identifiers import WorkKind
import shutil
from logistics_core.channel_reads import Response
from test_b35d3_managed_channel_reads import NOW, DAY, clock, scope
from test_b35_channel_reads import cp
from test_b35d7_cp_dynamic_details import ordinary
import test_b35f01_a2_managed_provenance as fixture

class CoupangDiscoveryTests(unittest.TestCase):
    setUp = fixture.ManagedProvenance.setUp
    good = fixture.ManagedProvenance.good

    def view(self, runtime):
        return self.good(runtime._day_start_view('CP01', capture_context=True, i5_context=True))

    def interrupt(self, stream='CP_LIST_ACCEPT'):
        with pr._open_workflow(self.ref) as runtime:
            def read(req):
                if req.stream == stream and 'nextToken' not in dict(req.params):
                    rows = ([ordinary()] if stream == 'CP_LIST_ACCEPT' else
                            [{'receiptId':'7777','orderId':'9001','returnItems':[{'shipmentBoxId':'1001'}]}])
                    return Response(200, json.dumps(cp(rows, 'NEXT')).encode(), NOW+timedelta(seconds=1))
                raise RuntimeError('SYN_INTERRUPTED')
            with self.assertRaisesRegex(RuntimeError, 'SYN_INTERRUPTED'):
                runtime._acquire_channel_reads('CP01', DAY, (scope(stream=stream),), read,
                    query_cutoff=NOW, clock=clock(), vendor_id='SYNTHETIC', apply=True)
            v = self.view(runtime)
            execution = v['attempts'][0][0]
            work = v['pending_works'][0][0]
        with pr._open_workflow(self.ref) as runtime:
            self.good(runtime.execute('pause','CMD_B2_PAUSE',execution,'EVIDENCE_SYN',failed=True))
        return work

    def test_cp_list_discovery_survives_empty_next_day(self):
        old = self.interrupt()
        with pr._open_workflow(self.ref) as runtime:
            ctx = self.view(runtime)['query_read_context']
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL', ids=('1001',)), ctx.required_scopes)
            self.assertEqual(ctx.known_items, ('["9001","1001","001"]',))
            self.assertEqual(ctx.checkpoint, 0)
            self.assertIn(old, [w[0] for w in self.view(runtime)['pending_works']])

    def test_cp_claim_discovery_is_shipment_not_receipt(self):
        self.interrupt('CP_CLAIM_CANCEL')
        with pr._open_workflow(self.ref) as runtime:
            ctx = self.view(runtime)['query_read_context']
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL', ids=('1001',)), ctx.required_scopes)
            self.assertFalse(any('7777' in s.requested_ids for s in ctx.required_scopes))

    def run_next(self, runtime, day, ok, *, independent=False):
        now = NOW + timedelta(days=(day-DAY).days, seconds=10)
        orig = scope(); current = scope(lower=orig.lower+timedelta(days=(day-DAY).days),upper=orig.upper+timedelta(days=(day-DAY).days))
        ticks = iter((now, now+timedelta(seconds=3), now+timedelta(seconds=4)))
        calls = []
        def read(req):
            calls.append((req.stream,req.url.rsplit('/',1)[-1]))
            if req.stream=='CP_LIST_ACCEPT':
                body=cp([ordinary('1002','9002',qty=7)] if independent and dict(req.params)['createdAtFrom'][:10]==str(day) else [])
            elif req.stream=='CP_SHIPMENT_DETAIL':
                if not ok: return Response(503,b'{}',now+timedelta(seconds=1))
                body=cp(ordinary())
            else: raise AssertionError(req.stream)
            return Response(200,json.dumps(body).encode(),now+timedelta(seconds=1))
        report=runtime._day_start_channel_reads('CP01',day,(current,),read,query_cutoff=now,clock=lambda:next(ticks),vendor_id='SYNTHETIC')
        return report,calls

    def test_actual_next_day_failure_partial_and_later_handoff(self):
        old=self.interrupt()
        with pr._open_workflow(self.ref) as runtime:
            original=tuple(runtime._guard.rows['request_attempts'].values())
            report,calls=self.run_next(runtime,DAY+timedelta(days=1),False,independent=True)
            self.assertEqual(calls.count(('CP_SHIPMENT_DETAIL','1001')),1)
            v=self.view(runtime)
            self.assertIn(old,[w[0] for w in v['pending_works']])
            self.assertEqual(v['query_read_context'].checkpoint,0)
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',)),v['query_read_context'].required_scopes)
            self.assertEqual([x[3] for x in v['domain']['shipments'] if x[4]=='OPEN'],['1002'])
            target=v['domain']['shipments'][0][1]; e=v['history'][-1]
            o=flow._observation(v['domain']['order_items'][0][3])
            started=self.good(runtime.execute('start_close','CMD_B2_P','CP01',DAY+timedelta(days=1),WorkKind.P,(target,),e,'EVIDENCE_SYN'))
            end=self.good(runtime.execute('finish_close_cycle','CMD_B2_PE',started['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('CP01',started['work'],1,target,i,f'{i:012d}') for i in (1,2)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'OPEN')
        with pr._open_workflow(self.ref) as runtime:
            report,calls=self.run_next(runtime,DAY+timedelta(days=2),True)
            self.assertEqual(calls.count(('CP_SHIPMENT_DETAIL','1001')),1)
            v=self.view(runtime)
            self.assertNotIn(old,[w[0] for w in v['pending_works']])
            self.assertEqual(v['query_read_context'].checkpoint,1)
            self.assertEqual({x[3] for x in v['domain']['shipments']},{'1001','1002'})
            self.assertTrue(all(x in runtime._guard.rows['request_attempts'].values() for x in original))
        with pr._open_workflow(self.ref) as runtime:
            self.assertEqual(self.view(runtime)['domain'],v['domain'])
        handle=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,handle.path)
        self.assertTrue(backup._verify_capture(handle)['artifacts'])

    def test_actual_same_day_resume(self):
        old=self.interrupt()
        with pr._open_workflow(self.ref) as runtime:
            report,calls=self.run_next(runtime,DAY,True)
            self.assertEqual(calls.count(('CP_SHIPMENT_DETAIL','1001')),1)
            v=self.view(runtime)
            self.assertNotIn(old,[w[0] for w in v['pending_works']])
            self.assertEqual(v['query_read_context'].checkpoint,1)
            self.assertEqual([x[3] for x in v['domain']['shipments']],['1001'])

    def test_current_full_list_reuses_discovery_without_detail(self):
        old=self.interrupt()
        now=NOW+timedelta(days=1); day=DAY+timedelta(days=1)
        orig=scope(); current=scope(lower=orig.lower+timedelta(days=1),upper=orig.upper+timedelta(days=1))
        ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)));calls=[]
        with pr._open_workflow(self.ref) as runtime:
            def read(req):
                calls.append(req.stream)
                self.assertEqual(req.stream,'CP_LIST_ACCEPT')
                rows=[ordinary()] if dict(req.params)['createdAtFrom'][:10]==str(day) else []
                return Response(200,json.dumps(cp(rows)).encode(),now+timedelta(seconds=1))
            result=runtime._day_start_channel_reads('CP01',day,(current,),read,query_cutoff=now,clock=lambda:next(ticks),vendor_id='SYNTHETIC')
            v=self.view(runtime)
            self.assertEqual(calls,['CP_LIST_ACCEPT','CP_LIST_ACCEPT'])
            self.assertNotIn(old,[w[0] for w in v['pending_works']])
            self.assertEqual(v['query_read_context'].checkpoint,1)
            self.assertEqual([x[3] for x in v['domain']['shipments']],['1001'])
        with pr._open_workflow(self.ref) as runtime:
            self.assertEqual(self.view(runtime)['domain'],v['domain'])

class NaverReuseTests(unittest.TestCase):
    setUp=fixture.ManagedProvenance.setUp
    good=fixture.ManagedProvenance.good
    from test_b35f01_b1_discovered import DiscoveredTests as _B1
    view=_B1.view
    interrupt=_B1.interrupt

    def test_current_conditional_reuses_discovered_ids_without_detail(self):
        from test_b35d6_dynamic_details import markers,window
        from test_b35d5_naver_ordinary import normal
        old,_=self.interrupt()
        now=NOW+timedelta(days=1); day=DAY+timedelta(days=1)
        cond=scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now)
        ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)));calls=[]
        with pr._open_workflow(self.ref) as runtime:
            def read(req):
                calls.append(req.stream)
                if req.stream=='NV_CHANGED': body=markers(())
                elif req.stream=='NV_CONDITIONAL': body={'data':{'contents':[{'content':normal(i)} for i in ('901','902')],'pagination':{'page':1,'hasNext':False}}}
                else: self.fail('unnecessary detail query')
                return Response(200,json.dumps(body).encode(),now+timedelta(seconds=1))
            result=runtime._day_start_channel_reads('NV01',day,(window(now),cond),read,query_cutoff=now,clock=lambda:next(ticks))
            v=self.view(runtime)
            self.assertEqual(calls.count('NV_DETAILS'),0)
            self.assertNotIn(old,[w[0] for w in v['pending_works']])
            self.assertEqual(v['query_read_context'].checkpoint,1)
            self.assertEqual(len(v['domain']['shipments']),2)
        with pr._open_workflow(self.ref) as runtime:
            self.assertEqual(self.view(runtime)['domain'],v['domain'])

class RecoveryPlanTests(unittest.TestCase):
    def test_discovery_only_reuse_does_not_subtract_actual_scope(self):
        from logistics_core._channel_acquisition import _plan
        from logistics_core._day_start_capture import _QueryReadContextV2
        old=scope('NV01','NV_DETAILS',ids=('901','902'))
        actual=scope('NV01','NV_DETAILS',ids=('901',))
        from test_b35d6_dynamic_details import window
        context=_QueryReadContextV2('NV01',0,('901','902'),(actual,),(),(),(old,))
        plan,_=_plan('NV01',(window(),),context,NOW,reuse_discoveries=True)
        self.assertEqual(tuple(p.scope for p in plan),(window(),actual))
        self.assertIn(old,context.required_scopes)

    def test_cp_known_missing_is_targeted_and_full_list_reused(self):
        from logistics_core._channel_acquisition import _cp_next_details,_verify_dynamic_plan,_CP_RECOVERY_DYNAMIC_POLICY
        from test_b35d7_cp_dynamic_details import reader,part
        keys=('["9001","1001","001"]','["9002","1002","001"]','LEGACY')
        base=(part(1),)
        result=reader(cp([ordinary()])).orders(DAY,DAY,'ACCEPT')
        suffix=_cp_next_details('CP01',base,(('R00001',result),),known_items=keys)
        self.assertEqual(suffix,(part(2,'CP_SHIPMENT_DETAIL',('1002',)),))
        full=(('R00001',result),('R00002',reader(cp(ordinary('1002','9002'))).shipment('1002')))
        _verify_dynamic_plan('CP01',base,base+suffix,full,_CP_RECOVERY_DYNAMIC_POLICY,known_items=keys)
        with self.assertRaises(ValueError):
            _verify_dynamic_plan('CP01',base,base,full[:1],_CP_RECOVERY_DYNAMIC_POLICY,known_items=keys)

    def test_nv_known_missing_is_targeted_and_full_conditional_reused(self):
        from logistics_core._channel_acquisition import _dynamic_details,_NV_RECOVERY_DYNAMIC_POLICY,_CONVERSION
        from logistics_core._day_start_capture import _CapturePartitionV2
        from logistics_core.channel_reads import NaverReads
        from test_b35_channel_reads import Fake
        from test_b35d5_naver_ordinary import normal
        from test_b35d6_dynamic_details import markers,window
        cond=scope('NV01','NV_CONDITIONAL',lower=NOW-timedelta(hours=1),upper=NOW)
        base=(_CapturePartitionV2('R00001',window(),_CONVERSION),_CapturePartitionV2('R00002',cond,_CONVERSION))
        a=NaverReads('NV01',Fake(markers(()))).changed(window().lower,window().upper)
        b=NaverReads('NV01',Fake({'data':{'contents':[{'content':normal('901')}],'pagination':{'page':1,'hasNext':False}}})).conditional(cond.lower,cond.upper)
        suffix=_dynamic_details('NV01',base,(('R00001',a),('R00002',b)),_NV_RECOVERY_DYNAMIC_POLICY,known_items=('901','902','LEGACY'))
        self.assertEqual(tuple(p.scope.requested_ids for p in suffix),(('902',),))

class DynamicClaimPrefixTests(unittest.TestCase):
    setUp=fixture.ManagedProvenance.setUp
    good=fixture.ManagedProvenance.good
    view=CoupangDiscoveryTests.view
    def test_claim_order_detail_prefix_keeps_actual_found_shipment(self):
        with pr._open_workflow(self.ref) as runtime:
            def read(req):
                if req.stream=='CP_CLAIM_CANCEL': body=cp([{'receiptId':'7777','orderId':'9001','returnItems':[]}])
                elif req.stream=='CP_ORDER_DETAIL': body=cp([ordinary(),ordinary('1002')])
                else: raise RuntimeError('SYN_INTERRUPTED')
                return Response(200,json.dumps(body).encode(),NOW+timedelta(seconds=1))
            with self.assertRaisesRegex(RuntimeError,'SYN_INTERRUPTED'):
                runtime._acquire_channel_reads('CP01',DAY,(scope(stream='CP_CLAIM_CANCEL'),),read,query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC',apply=True)
            execution=self.view(runtime)['attempts'][0][0]
        with pr._open_workflow(self.ref) as runtime:
            self.good(runtime.execute('pause','CMD_B2_DYNAMIC_PAUSE',execution,'EVIDENCE_SYN',failed=True))
            ctx=self.view(runtime)['query_read_context']
            self.assertEqual(ctx.known_items,('["9001","1001","001"]','["9001","1002","001"]'))
            self.assertIn(scope(stream='CP_ORDER_DETAIL',ids=('9001',)),ctx.required_scopes)
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',)),ctx.required_scopes)
            self.assertIn(scope(stream='CP_SHIPMENT_DETAIL',ids=('1002',)),ctx.required_scopes)
            self.assertFalse(any('7777' in s.requested_ids for s in ctx.required_scopes))

class RawPrefixProtectionTests(unittest.TestCase):
    def test_wrong_dynamic_order_target_even_with_recomputed_keys_rejected(self):
        import hashlib
        from types import SimpleNamespace
        from logistics_core._channel_acquisition import (_declaration,_request_key,_attempt_key,
            _CP_DYNAMIC_POLICY,_CP_CANCEL_HISTORY_POLICY)
        from logistics_core._channel_provenance import _coupang_discoveries,encode_provenance
        from test_b35d7_cp_dynamic_details import reader,part
        execution='CP01-20261211-Q01-E01'
        base=(part(1,'CP_CLAIM_CANCEL'),)
        declaration=_declaration(base,(),cutoff=NOW,normalization_policy=_CP_CANCEL_HISTORY_POLICY,dynamic_detail_policy=_CP_DYNAMIC_POLICY)
        claim=reader(Response(200,json.dumps(cp([{'receiptId':'7777','orderId':'9001','returnItems':[]}])).encode(),NOW+timedelta(seconds=1))).claims(DAY,DAY,'CANCEL')
        wrong=reader(Response(200,json.dumps(cp([ordinary('1009','9999')])).encode(),NOW+timedelta(seconds=2))).order('9999')
        raw={}; rows=[]
        for i,result in enumerate((claim,wrong),1):
            a=result.attempts[0]; pid=f'R{i:05d}'; body=a.response.body; raw[pid]=body
            rkey=_request_key(a.request); akey=_attempt_key(pid,0,rkey,a.response)
            text=encode_provenance(declaration,pid,0,a.request,a.response)
            rows.append((execution,rkey,akey,i,1,'SYN_ATTEMPT','STORED',hashlib.sha256(body).hexdigest(),len(body),'ORIGINAL',pid,'[1,2]',text))
        with self.assertRaisesRegex(ValueError,'CHANNEL_DISCOVERY_PREFIX_MISMATCH'):
            _coupang_discoveries(SimpleNamespace(_read=lambda ref:(raw[ref],(1,2))),execution,declaration,rows)

class NaverRecoveryAdvanceTests(unittest.TestCase):
    setUp=fixture.ManagedProvenance.setUp
    good=fixture.ManagedProvenance.good
    view=NaverReuseTests.view
    def test_normal_confirmation_changes_from_current_conditional(self):
        from test_b35d6_dynamic_details import markers,window
        from test_b35d5_naver_ordinary import normal
        with pr._open_workflow(self.ref) as r:
            self.good(r._acquire_channel_reads('NV01',DAY,(scope('NV01','NV_DETAILS',ids=('901',)),),
                lambda req:Response(200,json.dumps({'data':[normal('901')]}).encode(),NOW+timedelta(seconds=1)),
                query_cutoff=NOW,clock=clock(),apply=True))
            prior=self.good(r.order_view('NV01'))
            self.assertEqual(flow._observation(prior['order_items'][0][3]).confirmation,'NO')
            now=NOW+timedelta(seconds=10)
            ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
            def interrupt(req):
                if req.stream=='NV_CHANGED':return Response(200,json.dumps(markers(('901',))).encode(),now+timedelta(seconds=1))
                raise RuntimeError('SYN_INTERRUPTED')
            with self.assertRaisesRegex(RuntimeError,'SYN_INTERRUPTED'):
                r._acquire_channel_reads('NV01',DAY,(window(now),),interrupt,query_cutoff=now,clock=lambda:next(ticks),apply=True)
            execution=self.view(r)['attempts'][-1][0]
        with pr._open_workflow(self.ref) as r:
            self.good(r.execute('pause','CMD_B2_ADVANCE_PAUSE',execution,'EVIDENCE_SYN',failed=True))
            now=NOW+timedelta(seconds=20);cond=scope('NV01','NV_CONDITIONAL',lower=now-timedelta(hours=1),upper=now)
            ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)));calls=[]
            def current(req):
                calls.append(req.stream)
                if req.stream=='NV_CHANGED':body=markers(())
                elif req.stream=='NV_CONDITIONAL':body={'data':{'contents':[{'content':normal('901',placeOrderStatus='OK')}],'pagination':{'page':1,'hasNext':False}}}
                else:self.fail('unexpected detail')
                return Response(200,json.dumps(body).encode(),now+timedelta(seconds=1))
            self.good(r._acquire_channel_reads('NV01',DAY,(cond,),current,query_cutoff=now,clock=lambda:next(ticks),apply=True))
            self.assertNotIn('NV_DETAILS',calls)
            result=self.good(r.order_view('NV01'));o=flow._observation(result['order_items'][0][3])
            self.assertEqual((o.version,o.confirmation,o.remaining_quantity),(2,'YES',13))
            self.assertEqual(json.loads(result['shipments'][0][6])['plan']['box_count'],4)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.good(r.order_view('NV01')),result)
