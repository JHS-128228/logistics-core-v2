"""A2: fresh schema7 managed pair, original writer and terminal; no live API."""
import json
import shutil
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core._channel_provenance import verify_provenance
from logistics_core._day_start_capture import _query_start_scopes_v2
from logistics_core.channel_reads import Response
from logistics_core.order_resolution import PlanningLimits
from test_b35d3_managed_channel_reads import NOW, DAY, clock, scope
from test_b35d6_dynamic_details import markers,window
from test_b35d5_naver_ordinary import normal
import test_data04_b3_schema6_managed_integration as fixture

class ManagedProvenance(unittest.TestCase):
    good=fixture.ManagedSchema6Tests.good
    def setUp(self):
        self.ref=pr._create_pair_schema7(('CP01','NV01'),contract_id=1,limits=PlanningLimits(None,None,None))
        self.addCleanup(shutil.rmtree,self.ref.path)
        m=pr._PersistentMasterManager(self.ref)
        def write(action,n,**kw):
            return self.good(m.execute(action,change_id=f'S7-{n}',actor_ref='TEST',reason='SYNTHETIC',**kw))
        i=write('register_item',1,item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=4).entity_id
        write('register_product',2,product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))

    def rows(self,r):
        return tuple(r._guard.rows['request_attempts'].values())

    def test_actual_dynamic_raw_capture_reopen_backup(self):
        calls=[]; raw_bodies={}
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                calls.append(req.stream)
                data=markers(('101',)) if req.stream=='NV_CHANGED' else {'data':[normal()]}
                body=json.dumps(data).encode();raw_bodies[req.stream]=body
                return Response(200,body,NOW+timedelta(seconds=1))
            result=r._day_start_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(result.status,'OPENED',result)
            self.assertEqual(calls,['NV_CHANGED','NV_DETAILS'])
            domain=self.good(r.order_view('NV01'));self.assertEqual(json.loads(domain['shipments'][0][6])['plan']['box_count'],4)
            raw=self.rows(r);self.assertEqual(len(raw),2)
            for row in raw:
                self.assertEqual(len(row),13);self.assertEqual(row[6],'STORED')
                meta=json.loads(row[12]);self.assertEqual(meta['status'],200)
                self.assertEqual(meta['request']['account'],'NV01')
                self.assertEqual(meta['request']['stream'] in calls,True)
                body,_=r._runtime._artifacts._read(row[10]);self.assertEqual(body,raw_bodies[meta['request']['stream']])
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.rows(r),raw);self.assertEqual(self.good(r.order_view('NV01')),domain)
        h=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path)
        manifest=backup._verify_capture(h)
        self.assertEqual(manifest['source_descriptor']['operations']['business_schema_version'],7)
        self.assertEqual(len(manifest['artifacts']),2)

    def test_actual_300_ids_storage_before_pause_and_reopen(self):
        # Long metadata is structured in the intent, not one >4096 byte string.
        ids=tuple(str(900000000000000+i) for i in range(300))
        from logistics_core._channel_acquisition import _collect
        calls=[]
        def transport(req):
            calls.append(req.ids)
            return Response(503,b'{"error":"SYN"}',NOW+timedelta(seconds=1))
        with pr._open_workflow(self.ref) as r:
            read=_collect(r,'NV01',DAY,(scope('NV01','NV_DETAILS',ids=ids),),transport,query_cutoff=NOW,clock=clock())
            self.assertEqual(read.status,'RAW_ACQUIRED_NOT_APPLIED')
            self.assertEqual(calls,[ids]);raw=self.rows(r);self.assertEqual(len(raw),1)
            meta=json.loads(raw[0][12]);self.assertEqual(meta['status'],503)
            self.assertEqual(tuple(meta['request']['ids']),ids)
            self.assertGreater(len(raw[0][12]),4096)
            self.assertEqual(raw[0][6],'STORED')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.rows(r),raw)
            self.assertFalse(self.good(r.order_view('NV01'))['shipments'])

    def test_bad_declaration_or_missing_metadata_rejected_before_storage(self):
        from logistics_core._channel_acquisition import _plan,_declaration,_request_key,_attempt_key
        from logistics_core._channel_provenance import encode_provenance
        from logistics_core._day_start_capture import _QueryReadContextV2
        from logistics_core.channel_reads import NaverReads
        from logistics_core.identifiers import WorkKind
        from logistics_core.raw_store import ContentDisposition,ResponsePurpose
        from logistics_core.operation_store import _canonical
        from logistics_core._db_boundary import BoundaryError
        with pr._open_workflow(self.ref) as r:
            plan,_=_plan('NV01',(window(),),_QueryReadContextV2('NV01',0,(),(),(),()),NOW)
            decl=_declaration(plan,(),cutoff=NOW)
            q=self.good(r.execute('begin','CMD_A2Q','NV01',DAY,WorkKind.Q,query_scope_v2=decl));e=q['after']['attempts'][0][0]
            result=NaverReads('NV01',lambda req:Response(200,json.dumps(markers(())).encode(),NOW)).changed(window().lower,window().upper)
            a=result.attempts[0];key=_request_key(a.request);ak=_attempt_key('R00001',0,key,a.response)
            text=encode_provenance(decl,'R00001',0,a.request,a.response)
            def save(meta):
                return r.record_synthetic_response(e,key,ak,NOW,a.response.body,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE,provenance=meta)
            for meta in (None,_canonical(dict(json.loads(text),declaration_sha256='f'*64)),_canonical(dict(json.loads(text),status=503))):
                with self.assertRaises((ValueError,BoundaryError)):save(meta)
                self.assertEqual(self.rows(r),())
                self.assertIsNone(r._guard.fence.record['pending_intent'])
            self.assertEqual(save(text),save(text))
            self.assertEqual(len(self.rows(r)),1)

    def test_coupang_raw_to_common_final_close(self):
        from logistics_core import order_workflow as flow
        from logistics_core.identifiers import WorkKind
        from test_b35d7_cp_dynamic_details import ordinary
        from test_b35_channel_reads import cp
        with pr._open_workflow(self.ref) as r:
            q=self.good(r._acquire_channel_reads('CP01',DAY,(scope(stream='CP_SHIPMENT_DETAIL',ids=('1001',)),),
                lambda req:Response(200,json.dumps(cp(ordinary('1001',qty=4))).encode(),NOW+timedelta(seconds=1)),
                query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC',apply=True))
            self.assertEqual(q['after']['work'][0][6],'SUCCEEDED')
            d=self.good(r.order_view('CP01'));target=d['shipments'][0][1];o=flow._observation(d['order_items'][0][3]);e=q['after']['attempts'][-1][0]
            self.assertEqual(json.loads(d['shipments'][0][6])['plan']['box_count'],1)
            start=self.good(r.execute('start_close','CMD_A2_F','CP01',DAY,WorkKind.F,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_A2_FEND',start['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=(flow.MockBox('CP01',start['work'],1,target,1,'000000000001'),),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'CLOSED');d=self.good(r.order_view('CP01'))
            self.assertEqual(json.loads(self.rows(r)[0][12])['request']['stream'],'CP_SHIPMENT_DETAIL')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.good(r.order_view('CP01')),d)

    def test_dirty_raw_guard_unchanged(self):
        from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
        from logistics_core._db_boundary import BoundaryError
        from unittest.mock import patch
        path=self.ref.path/pf._NAMES['OPERATIONS'];calls=[]
        def transport(req):
            calls.append(req);return Response(200,json.dumps(markers(('901','902'))).encode(),NOW+timedelta(seconds=1))
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                with patch('logistics_core.workflow_artifacts.save_response',side_effect=BoundaryError('SYN_RAW_IO_FAILURE')):
                    r._day_start_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock())
        record=pb._read_file(path)
        self.assertEqual(record['state'],'DIRTY');self.assertEqual(record['pending_intent']['stage'],'RAW_PENDING')
        self.assertEqual(record['pending_intent']['intent']['args']['provenance']['request']['stream'],'NV_CHANGED')
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref): pass
        self.assertEqual(pb._read_file(path),record);self.assertEqual(len(calls),1)
