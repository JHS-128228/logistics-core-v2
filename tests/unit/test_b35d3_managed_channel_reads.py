"""Existing managed Pair with real reader code and mock transport only."""
from dataclasses import replace
from datetime import datetime,timedelta,timezone
import hashlib
import json
import shutil
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._channel_acquisition import read_scope, _plan, _pieces, _verify_stored_read
from logistics_core._day_start_capture import _QueryReadContextV2,_CaptureV2,_CapturePartitionResultV2
from logistics_core._db_boundary import BoundaryError
from logistics_core.channel_reads import Response,TransportError
from logistics_core.channel_observations import inventory
import test_data04_b3_schema6_managed_integration as fixture
import test_b35_channel_reads as samples
import test_data04_b3_capture_v2 as cap

DAY=fixture.DAY
NOW=datetime(2026,12,11,1,tzinfo=timezone.utc)
LOW=datetime(2026,12,10,15,tzinfo=timezone.utc)
UP=LOW+timedelta(days=1)

def scope(account='CP01',stream='CP_LIST_ACCEPT',**kw):
    return read_scope(account,stream,**(kw or dict(lower=LOW,upper=UP)))

def clock():
    values=iter((NOW,NOW+timedelta(seconds=3),NOW+timedelta(seconds=4)))
    return lambda:next(values)

class ScopeTests(unittest.TestCase):
    def test_split_and_exact_old_remaining(self):
        prior=scope(lower=LOW-timedelta(days=32),upper=UP)
        old_other=scope(stream='CP_LIST_INSTRUCT')
        legacy=cap.scope()
        ctx=_QueryReadContextV2('CP01',0,(),(prior,old_other,legacy),(),())
        p,unsupported=_plan('CP01',(scope(),),ctx,NOW)
        self.assertEqual(unsupported,(legacy,))
        self.assertEqual([x.scope.stream for x in p],['CP_LIST_ACCEPT']*3+['CP_LIST_INSTRUCT'])
        self.assertEqual(p[1].scope.lower,prior.lower)
        self.assertEqual(p[2].scope.upper,LOW)
        self.assertTrue(all(x.scope.upper-x.scope.lower<=timedelta(days=31) for x in p))
        overlapping=scope(lower=LOW-timedelta(days=1),upper=UP)
        simple=_QueryReadContextV2('CP01',0,(),(),(),())
        p,_=_plan('CP01',(scope(),overlapping),simple,NOW)
        self.assertEqual(tuple((x.scope.lower,x.scope.upper) for x in p),((LOW,UP),(LOW-timedelta(days=1),LOW)))
    def test_detail_chunking_and_filter_separation(self):
        s=scope('NV01','NV_DETAILS',ids=tuple(str(i) for i in range(1,302)))
        self.assertEqual([len(p.requested_ids) for p in _pieces(s,NOW)],[300,1])
        a=scope(stream='CP_CLAIM_CANCEL');b=scope(stream='CP_CLAIM_RETURN_RU')
        self.assertNotEqual(a.comparison_key,b.comparison_key)
        with self.assertRaisesRegex(ValueError,'CHANNEL_SCOPE_UNSUPPORTED'):
            _pieces(replace(a,query_basis=b.query_basis),NOW)
    def test_v2_cannot_claim_new_scope(self):
        p=cap.partition('p1',scope());res=cap.result(p,(cap.page(),))
        with self.assertRaisesRegex(ValueError,'RAW_BACKED_CAPTURE_V3_REQUIRED'):
            cap.build((p,),(res,))

class ManagedReads(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def view(self,r,account='CP01'):
        return self.good(r._day_start_view(account,capture_context=True,i5_context=True))
    def run_read(self,r,scopes,transport,account='CP01',**kw):
        return r._acquire_channel_reads(account,DAY,scopes,transport,query_cutoff=NOW,clock=clock(),
                    vendor_id='SYNTHETIC' if account=='CP01' else None,**kw)
    def test_cp_raw_before_parse_and_reopen_backup(self):
        first=json.dumps(samples.cp([samples.sheet()],'T1')).encode()
        second=b'not-json'
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                v=self.view(r);self.assertEqual(v['query_read_context'].required_scopes,(scope(),))
                self.assertEqual(v['pending_works'][0][6],'RUNNING')
                if 'nextToken' in dict(req.params):
                    self.assertTrue(v['raw_executions']); return Response(200,second,NOW+timedelta(seconds=2))
                return Response(200,first,NOW+timedelta(seconds=1))
            got=self.run_read(r,(scope(),),transport)
            self.assertEqual(got.status,'RAW_ACQUIRED_NOT_APPLIED')
            self.assertEqual([a.sha256 for a in got.stored],[hashlib.sha256(b).hexdigest() for b in (first,second)])
            self.assertEqual(got.partitions[0][1].attempts[-1].error,'INVALID_JSON')
            self.assertEqual(len(got.partitions[0][1].sources),4)
            self.assertEqual(got.acquired_at,NOW+timedelta(seconds=3))
            self.assertEqual(got.verified_at,NOW+timedelta(seconds=4))
            for link,body in zip(got.stored,(first,second)):
                self.assertEqual((r._runtime._artifacts.root.path/link.raw_ref).read_bytes(),body)
            self.assertEqual(self.view(r)['pending_works'][0][6],'FAILED')
            self.assertEqual(self.good(r.order_view('CP01'))['order_coverage'],[])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.view(r)['query_read_context'].required_scopes,(scope(),))
            self.assertTrue(_verify_stored_read(r,got,vendor_id='SYNTHETIC'))
            # A caller-provided altered reference must not poison the owner.
            altered=replace(got,stored=(replace(got.stored[0],raw_ref='SYN-WRONG'),got.stored[1]))
            with self.assertRaisesRegex(ValueError,'CHANNEL_RAW_LINK_MISMATCH'):
                _verify_stored_read(r,altered,vendor_id='SYNTHETIC')
            # Different HTTP status with same bytes cannot be represented by the stored key.
            result=got.partitions[0][1]
            a=result.attempts[0]
            a=replace(a,response=replace(a.response,status=503))
            altered=replace(got,partitions=((got.partitions[0][0],replace(result,attempts=(a,*result.attempts[1:]))),))
            with self.assertRaisesRegex(ValueError,'CHANNEL_RAW_LINK_MISMATCH'):
                _verify_stored_read(r,altered,vendor_id='SYNTHETIC')
            altered=replace(got,partitions=((got.partitions[0][0],replace(result,sources=result.sources[:-1])),))
            with self.assertRaisesRegex(ValueError,'CHANNEL_RESULT_MISMATCH'):
                _verify_stored_read(r,altered,vendor_id='SYNTHETIC')
            self.assertTrue(_verify_stored_read(r,got,vendor_id='SYNTHETIC'))
        h=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path)
        self.assertEqual({a['sha256'] for a in backup._verify_capture(h)['artifacts']},{hashlib.sha256(b).hexdigest() for b in (first,second)})
    def test_nv_details_missing_transport_and_independent_chunk(self):
        ids=tuple(str(i) for i in range(1,302)); s=scope('NV01','NV_DETAILS',ids=ids)
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append(req.ids)
                if len(calls)==1: raise TransportError('SYNTHETIC')
                return Response(503,b'{"error":"SYN"}',NOW+timedelta(seconds=1))
            got=self.run_read(r,(s,),transport,'NV01')
            self.assertEqual([len(c) for c in calls],[300,1]);self.assertEqual(len(got.stored),1)
            self.assertEqual([x[1].attempts[0].error for x in got.partitions],['TRANSPORT_ERROR','HTTP_ERROR'])
            self.assertEqual(got.partitions[0][1].missing_ids,calls[0]);self.assertEqual(got.partitions[1][1].missing_ids,calls[1])
            self.assertEqual(self.view(r,'CP01')['raw_executions'],())
    def test_earlier_scope_reused_without_duplicate(self):
        prior=scope(stream='CP_LIST_INSTRUCT')
        with pr._open_workflow(self.ref) as r:
            def error(req): raise TransportError('SYNTHETIC')
            old=self.run_read(r,(prior,),error);calls=[]
            def transport(req):
                calls.append(req.stream);return Response(200,json.dumps(samples.cp([])).encode(),NOW+timedelta(seconds=1))
            new=self.run_read(r,(scope(),scope()),transport)
            self.assertEqual(calls,['CP_LIST_ACCEPT','CP_LIST_INSTRUCT']);self.assertNotEqual(old.execution,new.execution)
            self.assertEqual(set(self.view(r)['query_read_context'].required_scopes),{scope(),prior})
    def test_storage_failure_never_retries_http(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append(req);return Response(200,b'{"code":200,"data":[],"nextToken":""}',NOW+timedelta(seconds=1))
            # Before publication failure; existing Q declaration remains.
            with patch.object(r,'record_synthetic_response',side_effect=BoundaryError('SYNTHETIC_STORE_FAILURE')):
                with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_STORE_FAILURE'):
                    self.run_read(r,(scope(),),transport)
            self.assertEqual(len(calls),1);v=self.view(r)
            self.assertEqual(v['query_read_context'].required_scopes,(scope(),));self.assertEqual(v['pending_works'][0][6],'RUNNING')
            self.assertEqual(v['raw_executions'],());self.assertEqual(v['domain']['order_coverage'],[])
            with self.assertRaisesRegex(BoundaryError,'EXISTING_RECOVERY'):
                self.run_read(r,(scope(),),transport)
            self.assertEqual(len(calls),1)
    def test_wrong_account_or_scope_never_calls_transport(self):
        with pr._open_workflow(self.ref) as r:
            def never(req): self.fail('unexpected transport')
            with self.assertRaisesRegex(ValueError,'CHANNEL_SCOPE_ACCOUNT'):
                self.run_read(r,(scope('NV01','NV_DETAILS',ids=('101',)),),never)
            self.assertEqual(self.view(r)['pending_works'],[])
    def test_midnight_preserves_raw_and_declaration(self):
        with pr._open_workflow(self.ref) as r:
            def transport(req): return Response(200,b'{"code":200,"data":[],"nextToken":""}',NOW+timedelta(days=1))
            with self.assertRaisesRegex(BoundaryError,'CHANNEL_ACQUISITION_DAY_CHANGED'):
                self.run_read(r,(scope(),),transport)
            v=self.view(r);self.assertEqual(v['pending_works'][0][6],'RUNNING');self.assertEqual(len(v['raw_executions']),1)
            self.assertEqual(v['domain']['order_coverage'],[])

if __name__=='__main__':unittest.main()
