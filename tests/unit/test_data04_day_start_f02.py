"""§152-F02 managed switch contract, actual synthetic DB and replay."""
from dataclasses import replace
from datetime import timedelta
import json, shutil, sqlite3, unittest
from contextlib import closing
from logistics_core import _persistent_runtime as pr, _persistent_backup as backup
from logistics_core.identifiers import make_session_code, WorkKind
from logistics_core._day_start_capture import _make_capture
from test_data04_persistent_runtime import DAY, good
from test_order_resolution import obs
import test_data04_day_start_t1 as t1
from test_data04_day_start_t1 import Provider
import test_data04_day_start_f01 as f01

class SwitchScopeTests(unittest.TestCase):
    create=t1.SupplementTests.create
    query=t1.SupplementTests.query
    capture=t1.SupplementTests.capture
    acquired=t1.SupplementTests.acquired
    today=t1.SupplementTests.today
    run_day=t1.SupplementTests.run_day
    finish_today=f01.DateScopeTests.finish_today
    def switch(self,r,c,*,key='CMD_F02_SWITCH'):
        v=good(r._day_start_view('NV01',capture_context=True))
        root=next(k for k,(source,_) in v['roots'].items() if source==c)
        pos=max(row[4] for row in v['domain']['order_coverage'])
        return r.execute('day_start_switch',key,'NV01',c.acquisition_day,make_session_code('NV01',DAY),'EVIDENCE_F02',batch=c.full_batch((),pos),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),capture_command=root)
    def scenario(self,r):
        a=obs('A'); fresh=replace(a,response_ref='F02_A',version=2)
        b=obs('B',claim='PENDING',initial_quantity=4,remaining_quantity=4)
        c=obs('C',initial_quantity=9,remaining_quantity=9)
        old,_=self.query(r,'FIRST',(a,),0)
        missing=self.capture('F02_MISS',1,(b,c),('A','B','C'))
        omit=self.capture('F02_OMIT',2,(fresh,),('A',))
        full=self.capture('F02_FULL',3,(fresh,b,c),('A','B','C'))
        self.assertEqual(self.run_day(r,Provider(missing)).status,'DEFERRED')
        self.assertEqual(self.run_day(r,Provider(omit)).reason,'DAY_START_CAPTURE_INCOMPLETE')
        return old,omit,full,c
    def test_low_level_omission_then_normal_completion(self):
        ref=self.create()
        with pr._open_workflow(ref) as r:
            old,omit,full,c=self.scenario(r)
            before=good(r._day_start_view('NV01',capture_context=True))
            bad=self.switch(r,omit)
            self.assertTrue(bad.nonapply_confirmed,bad)
            self.assertIn('DAY_START_CAPTURE_INCOMPLETE',bad.error)
            self.assertEqual(good(r._day_start_view('NV01',capture_context=True)),before)
            self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
            with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM workflow_dispatches WHERE command_key='CMD_F02_SWITCH'").fetchone(),(0,))
        with pr._open_workflow(ref) as r:
            result=self.run_day(r,Provider(full));done=self.finish_today(r,result,c)
            self.assertEqual(good(r.history('CMD_Q_FIRST')),old)
        with pr._open_workflow(ref) as r:self.assertEqual(good(r.history('CMD_F01_END')),done)
        f01.DateScopeTests.verify_db(self,ref)
    def test_low_level_complete_and_receipt(self):
        ref=self.create(); a=obs('A'); b=obs('B'); fresh=replace(a,response_ref='F02_A',version=2)
        with pr._open_workflow(ref) as r:
            self.query(r,'FIRST',(a,),0)
            c=self.capture('F02_FULL',1,(fresh,b),('A','B'))
            e=good(r.execute('begin','CMD_F02_Q','NV01',DAY,WorkKind.Q))['after']['attempts'][-1][0]
            good(r.execute('finish_day_start_query','CMD_F02_ROOT',e,'EVIDENCE_ROOT',1,batch=c.batch_for(('A',),1),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),expand_scope=True,prior_scope=True))
            sw=good(self.switch(r,c));self.assertEqual(sw['after']['work'][0][6],'SUCCEEDED')
            self.assertEqual({s[2] for s in sw['after']['order_domain']['shipments']},{'A','B'})
            with closing(sqlite3.connect((ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as conn:
                plan=json.loads(conn.execute("SELECT plan_json FROM operation_registry WHERE step_key='CMD_F02_SWITCH'").fetchone()[0]);self.assertEqual(plan['args']['switch_scope_contract'],1)
            repeat=r.execute('day_start_switch','CMD_F02_SWITCH','NV01',self.today,make_session_code('NV01',DAY),'EVIDENCE_F02',batch=c.full_batch((),2),capture=json.loads(c.canonical),capture_sha256=c.sha256,as_of=c.acquired_at.isoformat(),capture_command='CMD_F02_ROOT')
            self.assertTrue(repeat.existing);self.assertEqual(good(repeat),sw)
        with pr._open_workflow(ref) as r:self.assertEqual(good(r.history('CMD_F02_SWITCH')),sw)
        cap=backup._capture_pair(ref);self.addCleanup(shutil.rmtree,cap.path);self.assertEqual(backup._verify_capture(cap)['version'],2)
    def test_deferred_scope_account_terminal_and_multiday(self):
        from logistics_core._day_start_capture import _deferred_source_items
        # Independent small prefix projection, not an authority fixture.
        root1=self.capture('DAY1',1,(obs('B'),),('A','B','C'))
        root2=_make_capture('NV01','DAY2',self.acquired+timedelta(days=2),('A','D'),(obs('D'),))
        other=_make_capture('NV02','OTHER',self.acquired+timedelta(days=1),('X',),())
        old=make_session_code('NV01',DAY)
        e1,e2=old+'-Q01-E01',old+'-Q01-E02'
        e3=make_session_code('NV02',DAY)+'-Q01-E01'
        def row(account,e):return [account,e,0,1,0,'PARTIAL','SYN',json.dumps({'expected':['A']})]
        roots={'CMD_1':(root1,e1),'CMD_2':(root2,e2),'CMD_3':(other,e3)}
        domain={'order_coverage':[row('NV01',e1),row('NV01',e2),row('NV02',e3)],
                'shipments':[['NV01','S1','C','EXCLUDED'],['NV02','S2','B','MOCK_COMPLETED']]}
        self.assertEqual(_deferred_source_items('NV01',DAY.isoformat(),domain,roots),{'B','D'})
        self.assertEqual(_deferred_source_items('NV01',self.today.isoformat(),domain,roots),set())
        domain['shipments'].append(['NV01','S3','D','MOCK_COMPLETED'])
        self.assertEqual(_deferred_source_items('NV01',DAY.isoformat(),domain,roots),{'B'})
