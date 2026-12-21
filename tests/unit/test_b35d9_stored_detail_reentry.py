"""Recovery of committed raw with fixed detail-ID declarations. Synthetic only."""
import json
import multiprocessing as mp
import shutil
import signal
import sys
import unittest
from datetime import timedelta
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup, order_workflow as flow
from logistics_core.identifiers import WorkKind
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from logistics_core.channel_reads import Response
from test_b35d3_managed_channel_reads import NOW, DAY, scope, clock
from test_b35d7_cp_dynamic_details import ordinary
from test_b35d5_naver_ordinary import normal
from test_b35_channel_reads import cp
import test_data04_b3_schema6_managed_integration as fixture


def cp_details(*ids):return scope(stream='CP_SHIPMENT_DETAIL',ids=ids)
def nv_details(*ids):return scope('NV01','NV_DETAILS',ids=ids)
def ids_for(req):return (req.url.rsplit('/',1)[-1],) if req.stream=='CP_SHIPMENT_DETAIL' else req.ids

def body_for(req,new=False):
    if req.stream=='CP_SHIPMENT_DETAIL':return json.dumps(cp(ordinary(ids_for(req)[0],qty=7 if new else 13))).encode()
    if req.stream=='NV_DETAILS':return json.dumps({'data':[normal(i) for i in req.ids]}).encode()
    raise AssertionError('unexpected scope')


def killed_after_first(config,pipe):
    with pr._open_workflow(pr._load_open_config(config)) as r:
        count=0
        def transport(req):
            nonlocal count
            count+=1
            if count==2:
                pipe.send(ids_for(req)[0]);pipe.recv();raise AssertionError('expected kill')
            return Response(200,body_for(req),NOW+timedelta(seconds=1))
        r._day_start_channel_reads('CP01',DAY,(cp_details('1001','1002'),),transport,
            query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC')


class StoredDetailReentry(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def view(self,r,account='CP01'):return self.good(r._day_start_view(account,capture_context=True,i5_context=True))
    def start(self,r,account,day,scopes,error_id=None,offset=10):
        now=NOW+timedelta(days=(day-DAY).days,seconds=offset)
        times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)));calls=[]
        def read(req):
            ids=ids_for(req);calls.extend(ids)
            if error_id in ids:return Response(503,b'{}',now+timedelta(seconds=1))
            return Response(200,body_for(req,new=True),now+timedelta(seconds=1))
        result=r._day_start_channel_reads(account,day,scopes,read,query_cutoff=now,
            clock=lambda:next(times),vendor_id='SYNTHETIC' if account=='CP01' else None)
        return result,calls
    def interrupt_after_storage(self,r,account,scopes):
        orig=r.execute
        def interrupt(action,*args,**kwargs):
            if action=='finish_query_cycle':raise RuntimeError('SYN_BEFORE_FINISH')
            return orig(action,*args,**kwargs)
        with patch.object(r,'execute',side_effect=interrupt):
            with self.assertRaisesRegex(RuntimeError,'SYN_BEFORE_FINISH'):
                r._acquire_channel_reads(account,DAY,scopes,
                    lambda req:Response(200,body_for(req),NOW+timedelta(seconds=1)),
                    query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC' if account=='CP01' else None,apply=True)
        return self.view(r,account)
    @unittest.skipUnless(sys.platform=='linux','Linux SIGKILL test')
    def test_killed_after_first_stored_detail_reconciles_declared_ids(self):
        ctx=mp.get_context('spawn');recv,send=ctx.Pipe()
        p=ctx.Process(target=killed_after_first,args=(pr._open_config(self.ref),send));p.start();send.close()
        try:self.assertTrue(recv.poll(60));self.assertEqual(recv.recv(),'1002')
        finally:
            if p.is_alive():p.kill()
            p.join(10);recv.close()
        self.assertEqual(p.exitcode,-signal.SIGKILL)
        with pr._open_workflow(self.ref) as r:
            v=self.view(r);e=v['attempts'][0][0];w=v['pending_works'][0][0]
            self.assertEqual(v['stored_detail_channel_queries'],(e,));self.assertFalse(v['history'])
            files={f:f.read_bytes() for f in r._runtime._artifacts.root.path.rglob('*.json')};self.assertTrue(files)
            result,calls=self.start(r,'CP01',DAY,(cp_details('1002'),))
            self.assertEqual(result.status,'OPENED');self.assertCountEqual(calls,['1001','1002'])
            after=self.view(r);self.assertFalse(after['pending_works']);self.assertEqual(len(after['history']),1)
            self.assertTrue(after['history'][0].startswith(w+'-'));self.assertNotEqual(after['history'][0],e)
            self.assertEqual(after['query_read_context'].required_scopes,());self.assertEqual(len(after['domain']['shipments']),2)
            self.assertEqual([flow._observation(x[3]).remaining_quantity for x in after['domain']['order_items']], [7,7])
            for path,data in files.items():self.assertEqual(path.read_bytes(),data)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.view(r)['domain'],after['domain'])
            result,calls=self.start(r,'CP01',DAY,(cp_details('1002'),),offset=30)
            self.assertEqual((result.status,calls),('ALREADY_OPEN',[]))
        h=backup._capture_pair(self.ref);self.addCleanup(shutil.rmtree,h.path)
        self.assertEqual(len(backup._verify_capture(h)['artifacts']),3)
    def test_naver_next_day_handoff_and_same_owner_protection(self):
        with pr._open_workflow(self.ref) as r:
            v=self.interrupt_after_storage(r,'NV01',(nv_details('101'),));e=v['attempts'][0][0];w=v['pending_works'][0][0]
            self.assertEqual(v['stored_detail_channel_queries'],(e,))
            result,calls=self.start(r,'NV01',DAY,(nv_details('101'),))
            self.assertEqual((result.status,result.reason,calls),('DEFERRED','DAY_START_RUNNING_WORK_REQUIRES_RECOVERY',[]))
        with pr._open_workflow(self.ref) as r:
            result,calls=self.start(r,'NV01',DAY+timedelta(days=1),(nv_details('102'),))
            self.assertEqual(result.status,'OPENED');self.assertCountEqual(calls,['101','102'])
            after=self.view(r,'NV01');self.assertNotIn(w,result.pending_works)
            # No successful initial Q => no prior Session exists. Handoff
            # must not fabricate a historical CLOSED session.
            self.assertEqual([(x[2],x[3]) for x in after['sessions']],[(str(DAY+timedelta(days=1)),'OPEN')])
            self.assertEqual(after['query_read_context'].required_scopes,());self.assertEqual(len(after['domain']['shipments']),2)
            self.assertIn(e,after['raw_executions'])
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.view(r,'NV01')['domain'],after['domain'])
    def test_failed_detail_keeps_obligation_and_independent_shipment(self):
        with pr._open_workflow(self.ref) as r:
            before=self.interrupt_after_storage(r,'CP01',(cp_details('1001'),));w=before['pending_works'][0][0]
        with pr._open_workflow(self.ref) as r:
            result,calls=self.start(r,'CP01',DAY+timedelta(days=1),(cp_details('1002'),),error_id='1001')
            self.assertCountEqual(calls,['1001','1002']);self.assertIn(w,result.pending_works)
            v=self.view(r);self.assertIn(cp_details('1001'),v['query_read_context'].required_scopes)
            self.assertEqual(len(v['domain']['shipments']),1);self.assertEqual(v['domain']['shipments'][0][4],'OPEN')
            e=v['history'][-1];target=v['domain']['shipments'][0][1]
            o=flow._observation(v['domain']['order_items'][0][3])
            started=self.good(r.execute('start_close','CMD_D9_P','CP01',DAY+timedelta(days=1),WorkKind.P,(target,),e,'EVIDENCE_SYN'))
            end=self.good(r.execute('finish_close_cycle','CMD_D9_PE',started['after']['attempts'][0][0],'EVIDENCE_SYN',
                mock_boxes=tuple(flow.MockBox('CP01',started['work'],1,target,i,f'{i:012d}') for i in (1,2)),
                resolutions={target:dict(disposition='MOCK_COMPLETED',occurrences=[list(o.occurrence)])},coverage_execution=e))
            self.assertEqual(end['after']['session'][0][3],'OPEN')
    def test_dirty_raw_pending_is_not_a_clean_reentry(self):
        path=self.ref.path/pf._NAMES['OPERATIONS'];calls=[]
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref) as r:
                def read(req):calls.append(req);return Response(200,body_for(req),NOW+timedelta(seconds=1))
                with patch('logistics_core.workflow_artifacts.save_response',side_effect=BoundaryError('SYN_RAW_IO_FAILURE')):
                    r._acquire_channel_reads('CP01',DAY,(cp_details('1001'),),read,query_cutoff=NOW,
                        clock=clock(),vendor_id='SYNTHETIC',apply=True)
        record=pb._read_file(path);self.assertEqual(record['state'],'DIRTY')
        self.assertEqual(record['pending_intent']['stage'],'RAW_PENDING');self.assertEqual(len(calls),1)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):pass
        self.assertEqual(pb._read_file(path),record)

if __name__=='__main__':unittest.main()
