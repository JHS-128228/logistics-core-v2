"""Existing exclusive-owner recovery, no-response channel Q, synthetic only."""
import json
import multiprocessing as mp
import signal
import sys
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.channel_reads import Response
from test_b35d3_managed_channel_reads import NOW, DAY, scope, clock
from test_b35_channel_reads import cp
from test_b35d7_cp_dynamic_details import ordinary
import test_data04_b3_schema6_managed_integration as fixture


def interrupted(config,pipe):
    with pr._open_workflow(pr._load_open_config(config)) as r:
        def block(req):
            pipe.send(req.stream)
            pipe.recv()
            raise AssertionError('parent must stop child')
        r._day_start_channel_reads('CP01',DAY,(scope(),),block,query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC')


class RawFreeReentryTests(unittest.TestCase):
    setUp=fixture.ManagedSchema6Tests.setUp
    good=fixture.ManagedSchema6Tests.good
    def view(self,r):return self.good(r._day_start_view('CP01',capture_context=True,i5_context=True))
    def start(self,r,day=DAY,offset=0):
        now=NOW+timedelta(days=(day-DAY).days,seconds=offset)
        times=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        calls=[]
        def read(req):
            calls.append(req.stream)
            return Response(200,json.dumps(cp([ordinary(qty=4)])).encode(),now+timedelta(seconds=1))
        result=r._day_start_channel_reads('CP01',day,(scope(),),read,query_cutoff=now,clock=lambda:next(times),vendor_id='SYNTHETIC')
        return result,calls
    @unittest.skipUnless(sys.platform=='linux','Linux SIGKILL test')
    def test_killed_before_response_next_owner_retries_declared_query(self):
        ctx=mp.get_context('spawn');recv,send=ctx.Pipe()
        p=ctx.Process(target=interrupted,args=(pr._open_config(self.ref),send))
        p.start();send.close()
        try:
            self.assertTrue(recv.poll(60));self.assertEqual(recv.recv(),'CP_LIST_ACCEPT')
        finally:
            if p.is_alive():p.kill()
            p.join(10);recv.close()
        self.assertEqual(p.exitcode,-signal.SIGKILL)
        with pr._open_workflow(self.ref) as r:
            before=self.view(r);e=before['attempts'][0][0];work=before['pending_works'][0][0]
            self.assertEqual(before['raw_free_channel_queries'],(e,));self.assertFalse(before['history'])
            result,calls=self.start(r)
            self.assertEqual((result.status,calls),('OPENED',['CP_LIST_ACCEPT']))
            after=self.view(r);self.assertFalse(after['pending_works']);self.assertEqual(len(after['history']),1)
            self.assertTrue(after['history'][0].startswith(work+'-'))
            self.assertNotEqual(after['history'][0],e)
            self.assertFalse(after['query_read_context'].required_scopes)
            self.assertEqual(len(after['domain']['shipments']),1)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(self.view(r)['domain'],after['domain'])
            result,calls=self.start(r,offset=10);self.assertEqual((result.status,calls),('ALREADY_OPEN',[]))

    def test_same_owner_never_pauses_current_running_query(self):
        with pr._open_workflow(self.ref) as r:
            def fail(req):raise RuntimeError('SYN_INTERRUPTED')
            with self.assertRaisesRegex(RuntimeError,'SYN_INTERRUPTED'):
                r._acquire_channel_reads('CP01',DAY,(scope(),),fail,query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC',apply=True)
            v=self.view(r);self.assertTrue(v['raw_free_channel_queries']);self.assertFalse(r._inherited_running_queries)
            result,calls=self.start(r)
            self.assertEqual((result.status,result.reason,calls),('DEFERRED','DAY_START_RUNNING_WORK_REQUIRES_RECOVERY',[]))
            self.assertEqual(self.view(r)['pending_works'],v['pending_works'])
        # A later verified owner may take over the actual declared read-only Q.
        with pr._open_workflow(self.ref) as r:
            result,calls=self.start(r,DAY+timedelta(days=1))
            self.assertEqual((result.status,calls),('OPENED',['CP_LIST_ACCEPT']))
            self.assertFalse(self.view(r)['pending_works'])

    def test_raw_bearing_running_stays_protected(self):
        calls=[]
        with pr._open_workflow(self.ref) as r:
            def fail(req):
                calls.append(req.stream)
                if len(calls)==1:return Response(200,json.dumps(cp([ordinary()],'NEXT')).encode(),NOW+timedelta(seconds=1))
                raise RuntimeError('SYN_INTERRUPTED')
            with self.assertRaisesRegex(RuntimeError,'SYN_INTERRUPTED'):
                r._acquire_channel_reads('CP01',DAY,(scope(),),fail,query_cutoff=NOW,clock=clock(),vendor_id='SYNTHETIC',apply=True)
            self.assertTrue(self.view(r)['raw_executions'])
        with pr._open_workflow(self.ref) as r:
            before=self.view(r);self.assertFalse(before['raw_free_channel_queries'])
            result,calls=self.start(r)
            self.assertEqual((result.status,result.reason,calls),('DEFERRED','DAY_START_RUNNING_WORK_REQUIRES_RECOVERY',[]))
            self.assertEqual(self.view(r)['pending_works'],before['pending_works'])
