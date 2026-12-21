"""F01 regression on actual schema7 managed Q; synthetic HTTP only."""
import json
import unittest
from datetime import timedelta
from logistics_core import _persistent_runtime as pr
from logistics_core.channel_reads import Response
from test_b35d3_managed_channel_reads import NOW, DAY, clock
from test_b35d6_dynamic_details import markers, window
from test_b35d5_naver_ordinary import normal
import test_b35f01_a2_managed_provenance as fixture

class DiscoveredTests(unittest.TestCase):
    setUp=fixture.ManagedProvenance.setUp
    good=fixture.ManagedProvenance.good
    def view(self,r):
        return self.good(r._day_start_view('NV01',capture_context=True,i5_context=True))
    def interrupt(self,ids=('901','902')):
        with pr._open_workflow(self.ref) as r:
            def transport(req):
                if req.stream=='NV_CHANGED':
                    return Response(200,json.dumps(markers(ids)).encode(),NOW+timedelta(seconds=1))
                raise RuntimeError('SYN_INTERRUPTED')
            with self.assertRaisesRegex(RuntimeError,'SYN_INTERRUPTED'):
                r._acquire_channel_reads('NV01',DAY,(window(),),transport,query_cutoff=NOW,clock=clock(),apply=True)
            v=self.view(r); e=v['attempts'][0][0]; w=v['pending_works'][0][0]
            raw=tuple(r._guard.rows['request_attempts'].values())
        with pr._open_workflow(self.ref) as r:
            self.good(r.execute('pause','CMD_B1_PAUSE',e,'EVIDENCE_SYN',failed=True))
        return w,raw
    def run_next(self,r,now,day,ok):
        calls=[]; ticks=iter((now,now+timedelta(seconds=3),now+timedelta(seconds=4)))
        def read(req):
            calls.append((req.stream,req.ids))
            if req.stream=='NV_CHANGED': data=markers(())
            elif req.stream=='NV_DETAILS':
                if not ok: return Response(503,b'{"error":"SYN"}',now+timedelta(seconds=1))
                data={'data':[normal(i) for i in req.ids]}
            else: raise AssertionError(req.stream)
            return Response(200,json.dumps(data).encode(),now+timedelta(seconds=1))
        got=r._day_start_channel_reads('NV01',day,(window(now),),read,query_cutoff=now,clock=lambda:next(ticks))
        return got,calls
    def test_empty_successor_must_not_erase_then_recovers(self):
        w,raw=self.interrupt()
        with pr._open_workflow(self.ref) as r:
            ctx=self.view(r)['query_read_context']
            self.assertEqual(ctx.known_items,('901','902'))
            got,calls=self.run_next(r,NOW+timedelta(days=1),DAY+timedelta(days=1),False)
            v=self.view(r);ctx=v['query_read_context']
            self.assertIn(('NV_DETAILS',('901','902')),calls)
            self.assertEqual(ctx.checkpoint,0)
            self.assertIn(w,[x[0] for x in v['pending_works']])
            self.assertEqual(ctx.known_items,('901','902'))
            self.assertTrue(all(x in r._guard.rows['request_attempts'].values() for x in raw))
        with pr._open_workflow(self.ref) as r:
            got,calls=self.run_next(r,NOW+timedelta(days=2),DAY+timedelta(days=2),True)
            v=self.view(r); ctx=v['query_read_context']
            self.assertIn(('NV_DETAILS',('901','902')),calls)
            self.assertNotIn(w,[x[0] for x in v['pending_works']])
            self.assertEqual(ctx.checkpoint,1)
            self.assertEqual(len(v['domain']['shipments']),2)
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(len(self.view(r)['domain']['shipments']),2)
    def test_same_day_resume_keeps_discovery(self):
        w,raw=self.interrupt()
        with pr._open_workflow(self.ref) as r:
            now=NOW+timedelta(seconds=10)
            got,calls=self.run_next(r,now,DAY,True)
            self.assertIn(('NV_DETAILS',('901','902')),calls)
            self.assertEqual(len(self.view(r)['domain']['shipments']),2)
            self.assertEqual(self.view(r)['query_read_context'].checkpoint,1)
            self.assertTrue(all(x in r._guard.rows['request_attempts'].values() for x in raw))

class PrefixTests(unittest.TestCase):
    def sample(self, status=200, body=None):
        import hashlib
        from types import SimpleNamespace
        from test_b35f01_provenance_foundation import sample, EX, CODE
        kw={} if body is None else {'body':body}
        decl,a,rkey,akey,text=sample(status,**kw)
        actual=a.response.body
        row=(EX,rkey,akey,1,1,CODE,'STORED',hashlib.sha256(actual).hexdigest(),len(actual),'ORIGINAL','SYN_REF','[1,2]',text)
        return SimpleNamespace(_read=lambda ref:(actual,(1,2))),decl,row
    def test_interrupted_prefix_keeps_real_ids(self):
        from logistics_core._channel_provenance import _naver_list_discoveries
        data=markers(('901','902'));data['data']['more']={'moreFrom':(NOW-timedelta(minutes=30)).isoformat(timespec='milliseconds'),'moreSequence':'902'}
        reader,decl,row=self.sample(body=json.dumps(data).encode())
        self.assertEqual(_naver_list_discoveries(reader,row[0],decl,(row,)),{'901','902'})
    def test_failed_http_and_tampered_scope(self):
        from logistics_core._channel_provenance import _naver_list_discoveries
        reader,decl,row=self.sample(503)
        self.assertEqual(_naver_list_discoveries(reader,row[0],decl,(row,)),set())
        reader,decl,row=self.sample()
        bad=dict(decl,expected_items=['OTHER'])
        with self.assertRaises(ValueError):_naver_list_discoveries(reader,row[0],bad,(row,))
        with self.assertRaises(ValueError):_naver_list_discoveries(reader,row[0],decl,(row,row))
