"""§152-F01: automatic date attribution, exact previous history and real P."""
from dataclasses import replace
from datetime import timedelta
from contextlib import closing
import json
import sqlite3
import unittest
from logistics_core import _persistent_runtime as pr
from logistics_core._day_start_capture import _make_capture
from logistics_core.identifiers import WorkKind
from logistics_core.order_workflow import MockBox
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_t1 as t1
from test_data04_day_start_t1 import Provider


class DateScopeTests(unittest.TestCase):
    create = t1.SupplementTests.create
    query = t1.SupplementTests.query
    prepare = t1.SupplementTests.prepare
    acquired = t1.SupplementTests.acquired
    today = t1.SupplementTests.today
    capture = t1.SupplementTests.capture
    run_day = t1.SupplementTests.run_day

    def inputs(self):
        a=obs('A',initial_quantity=4,remaining_quantity=4)
        fresh=replace(a,response_ref='NEXT_A',version=2)
        b=obs('B',claim='PENDING',initial_quantity=4,remaining_quantity=4)
        c=obs('C',initial_quantity=9,remaining_quantity=9)
        return a,fresh,b,c

    def finish_today(self,r,result,c):
        self.assertEqual(result.status,'OPEN_PARTIAL',result)
        v=good(r._day_start_view('NV01',capture_context=True))
        self.assertEqual([s[3] for s in v['sessions']],['CLOSED','OPEN'])
        self.assertEqual(len(v['pending_works']),1)
        self.assertEqual(v['pending_works'][0][2],self.today.isoformat())
        e=v['history'][-1]
        target=next(s[1] for s in v['domain']['shipments'] if s[2]=='C')
        p=good(r.execute('start_close','CMD_F01_P','NV01',self.today,WorkKind.P,(target,),e,'EVIDENCE_F01_P'))
        boxes=tuple(MockBox('NV01',p['work'],1,target,i,f'{i:010d}') for i in range(1,4))
        done=good(r.execute('finish_close_cycle','CMD_F01_END',p['after']['attempts'][0][0],'EVIDENCE_F01_END',
            mock_boxes=boxes,resolutions={target:{'disposition':'MOCK_COMPLETED','occurrence':list(c.occurrence)}},coverage_execution=e))
        d=done['after']['order_domain']
        self.assertEqual({s[2]:s[3] for s in d['shipments']},{'A':'OPEN','B':'HELD','C':'MOCK_COMPLETED'})
        self.assertEqual(len(d['mock_box_tracking']),3)
        return done

    def verify_db(self,ref):
        with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as con:
            self.assertEqual(con.execute('PRAGMA integrity_check').fetchall(),[('ok',)])
            self.assertEqual(con.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(con.execute('SELECT count(*) FROM mock_box_tracking').fetchone(),(3,))

    def test_direct_and_staged_same_today_business_result(self):
        a,fresh,b,c=self.inputs()
        full=self.capture('FULL',2,(fresh,b,c),('A','B','C'))
        missing=self.capture('MISS',1,(b,c),('A','B','C'))
        for staged in (False,True):
            with self.subTest(staged=staged):
                ref=self.create()
                with pr._open_workflow(ref) as r:
                    old,_=self.query(r,'FIRST',(a,),0)
                    provider=Provider(missing,full) if staged else Provider(full)
                    result=self.run_day(r,provider)
                    done=self.finish_today(r,result,c)
                    self.assertEqual(len(provider.calls),2 if staged else 1)
                    self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
                    for row in good(r.order_view('NV01'))['order_coverage']:
                        from logistics_core.identifiers import parse_identifier
                        if parse_identifier(row[1]).work_date==DAY:
                            self.assertEqual(json.loads(row[7])['expected'],['A'])
                with pr._open_workflow(ref) as r:
                    self.assertEqual(good(r.history('CMD_F01_END')),done)
                self.verify_db(ref)

    def test_reopen_retains_source_only_and_rejects_omission(self):
        a,fresh,b,c=self.inputs();ref=self.create()
        missing=self.capture('MISS',1,(b,c),('A','B','C'))
        omitted=self.capture('OMITTED',2,(fresh,),('A',))
        full=self.capture('FULL',3,(fresh,b,c),('A','B','C'))
        with pr._open_workflow(ref) as r:
            old,_=self.query(r,'FIRST',(a,),0)
            first=self.run_day(r,Provider(missing));self.assertEqual(first.status,'DEFERRED')
            saved={k:good(r.history(k)) for k in first.applied_commands}
            v=good(r._day_start_view('NV01',capture_context=True))
            self.assertEqual(json.loads(v['domain']['order_coverage'][-1][7])['expected'],['A'])
            self.assertEqual({s[2] for s in v['domain']['shipments']},{'A'})
            self.assertTrue(any(cap==missing for cap,_ in v['roots'].values()))
        with pr._open_workflow(ref) as r:
            p=Provider(omitted);second=self.run_day(r,p)
            self.assertEqual(second.status,'DEFERRED',second)
            self.assertEqual(p.calls[0][3],('A','B','C'))
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['OPEN'])
            saved.update({k:good(r.history(k)) for k in second.applied_commands})
        with pr._open_workflow(ref) as r:
            p=Provider(full);result=self.run_day(r,p);done=self.finish_today(r,result,c)
            self.assertEqual(p.calls[0][3],('A','B','C'))
            self.assertEqual({k:good(r.history(k)) for k in saved},saved)
            self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
        with pr._open_workflow(ref) as r: self.assertEqual(good(r.history('CMD_F01_END')),done)
        self.verify_db(ref)

    def test_persistent_prior_missing_no_false_completion(self):
        a,_,b,c=self.inputs();ref=self.create()
        first=self.capture('MISS',1,(b,c),('A','B','C'))
        still=self.capture('STILL',2,(b,c),('A','B','C'))
        with pr._open_workflow(ref) as r:
            old,_=self.query(r,'FIRST',(a,),0)
            p=Provider(first,still);result=self.run_day(r,p)
            self.assertEqual(result.status,'DEFERRED');self.assertEqual(len(p.calls),2)
            self.assertIsNone(result.session)
            v=good(r._day_start_view('NV01',capture_context=True))
            self.assertEqual([s[3] for s in v['sessions']],['OPEN'])
            self.assertEqual(json.loads(v['domain']['order_coverage'][-1][7])['outcomes'],{'A':'MISSING'})
            self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
            self.assertFalse(v['domain']['mock_box_tracking'])
            self.assertTrue(any(cap==still for cap,_ in v['roots'].values()))
            self.assertEqual(v['pending_works'][0][2],DAY.isoformat())

    def test_legacy_union_is_not_shrunk_and_real_hold_resolution_allows_switch(self):
        a,fresh,b,c=self.inputs();ref=self.create()
        missing=self.capture('LEGACY',1,(b,c),('A','B','C'))
        full=self.capture('FULL',2,(fresh,b,c),('A','B','C'))
        cancelled=replace(b,response_ref='NEXT_B',version=2,claim='FULL_COMPLETED',status='CANCELLED',remaining_quantity=0)
        resolved=self.capture('RESOLVED',3,(fresh,cancelled,c),('A','B','C'))
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            e=good(r.execute('begin','CMD_LEGACY_BEGIN','NV01',DAY,WorkKind.Q))['after']['attempts'][0][0]
            batch=missing.full_batch((),1)
            old=good(r.execute('finish_day_start_query','CMD_LEGACY_Q',e,'EVIDENCE_LEGACY',len(batch.observations),
                batch=batch,capture=json.loads(missing.canonical),capture_sha256=missing.sha256,
                as_of=missing.acquired_at.isoformat(),expand_scope=True))
            self.assertEqual(old['after']['work'][0][6],'PARTIAL')
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,Provider(full));self.assertEqual(result.status,'DEFERRED',result)
            self.assertEqual(result.reason,'DAY_START_PRIOR_QUERY_UNRESOLVED')
            self.assertEqual(good(r.history('CMD_LEGACY_Q')),old)
            domain=good(r.order_view('NV01'))
            d=json.loads(domain['order_coverage'][-1][7]);self.assertEqual(d['expected'],['A','B','C']);self.assertEqual(d['outcomes']['B'],'HOLD')
            self.assertFalse(domain['mock_box_tracking'])
            # Even the legacy projected normal C cannot legally be closed
            # today using yesterday's Q, or backdated with today's facts.
            target=next(s[1] for s in domain['shipments'] if s[2]=='C')
            cutoff=good(r._day_start_view('NV01',capture_context=True))['history'][-1]
            with self.assertRaisesRegex(ValueError,'INVALID_CLOSE_COVERAGE'):
                r.execute('start_close','CMD_LEGACY_TODAY','NV01',self.today,WorkKind.P,(target,),cutoff,'EVIDENCE_LEGACY_TODAY')
            denied=r.execute('start_close','CMD_LEGACY_BACKDATE','NV01',DAY,WorkKind.P,(target,),cutoff,'EVIDENCE_LEGACY_BACKDATE')
            self.assertTrue(denied.nonapply_confirmed,denied)
            self.assertIn('ORDER_CURRENT_FACTS_UNCONFIRMED',denied.error)
            result=self.run_day(r,Provider(resolved));self.assertEqual(result.status,'OPENED',result)
            self.assertEqual([s[3] for s in good(r._day_start_view('NV01'))['sessions']],['CLOSED','OPEN'])
            self.assertEqual(good(r.history('CMD_LEGACY_Q')),old)
        with pr._open_workflow(ref) as r:self.assertEqual(good(r.history('CMD_LEGACY_Q')),old)

    def test_today_new_missing_then_hold_allows_normal_p(self):
        a,fresh,b,c=self.inputs();ref=self.create()
        first=self.capture('NEW_MISSING',1,(fresh,c),('A','B','C'))
        full=self.capture('FULL',2,(fresh,b,c),('A','B','C'))
        with pr._open_workflow(ref) as r:
            old,_=self.query(r,'FIRST',(a,),0)
            p=Provider(first,full);result=self.run_day(r,p)
            done=self.finish_today(r,result,c)
            self.assertEqual(len(p.calls),2)
            self.assertEqual(p.calls[1][-1],('B',))
            self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
        with pr._open_workflow(ref) as r:self.assertEqual(good(r.history('CMD_F01_END')),done)
        self.verify_db(ref)
