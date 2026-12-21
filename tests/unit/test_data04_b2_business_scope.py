"""B2 acceptance cases on actual synthetic profile2 owner; no product patch model."""
import shutil, sqlite3, unittest
from contextlib import closing
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, order_workflow as ow
from logistics_core._db_boundary import BoundaryError
from logistics_core.account_gate import AccountBusy
from logistics_core._ledger_live_journal import _JournalWitness
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, good, DAY
from test_order_resolution import obs

class BusinessScopeTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(None,None,None),input_limit_version=2)
        self.addCleanup(shutil.rmtree,self.ref.path)
        m=pr._PersistentMasterManager(self.ref)
        def write(action,n,**kw):
            return good(m.execute(action,change_id=f'B2-{n}',actor_ref='TEST',reason='SYNTHETIC',**kw))
        i=write('register_item',1,item_name='SYN ITEM',base_unit='PACK',manufacturer_box_qty=4).entity_id
        write('register_product',2,product_name='SYN SALE',components=((i,1),),code='SYN-ONE')
        write('register_contract',3,carrier_code='SYN',size_deduction_mm=0,max_size_mm=257,default_band_code='C',bands=(('C',257),))

    def finish(self,r,e):
        return r.execute('finish_query','CMD_QE',e,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A',),(obs('A'),)))

    def assert_no_apply(self,*,quarantined=False):
        with closing(sqlite3.connect((self.ref.path/'LogisticsOperations.db').as_uri()+'?mode=ro',uri=True)) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM shipments').fetchone(),(0,))
            self.assertEqual(c.execute("SELECT count(*) FROM operation_registry WHERE step_key='CMD_QE'").fetchone(),(0,))
        with self.assertRaises(AccountBusy if quarantined else BoundaryError):
            with pr._open_workflow(self.ref): self.fail('unexpected reopen')

    def inject(self,fn):
        original=ow.apply_query
        completed=[]
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_Q')
                def fault(a,*args,**kw):
                    fn(a)
                    completed.append(True)
                    return original(a,*args,**kw)
                with patch.object(ow,'apply_query',fault): self.finish(r,e)
        self.assertEqual(completed,[True],"fault assertion must finish inside transaction")
        self.assert_no_apply()

    def test_unarmed_witness_read_latches(self):
        def fault(a):
            with self.assertRaises(BoundaryError): a._sql.execute('SELECT 42')
            self.assertTrue(a._sql._failed)
        self.inject(fault)

    def test_raw_savepoint_latches(self):
        def fault(a):
            with self.assertRaises(sqlite3.DatabaseError): a._sql._conn.execute('SAVEPOINT unauthorized')
            self.assertTrue(a._sql._failed)
        self.inject(fault)

    def test_unarmed_registered_write_latches(self):
        def fault(a):
            with self.assertRaises(BoundaryError): a._sql.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
            self.assertTrue(a._sql._failed)
        self.inject(fault)

    def test_false_occurrence_result_latches(self):
        original=_JournalWitness.execute
        def wrong(w,s,p=()):
            result=original(w,s,p)
            if s=='SELECT observation_json FROM order_observations WHERE account=? AND response_ref=? AND object_ref=?':
                return [('false occurrence',)],-1
            return result
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_Q')
                with patch.object(_JournalWitness,'execute',wrong):self.finish(r,e)
        self.assert_no_apply()

    def test_normal_query(self):
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q')
            b=good(self.finish(r,e));self.assertEqual(len(b['after']['order_domain']['shipments']),1)
        with pr._open_workflow(self.ref) as r:self.assertTrue(r.history('CMD_QE').ok)

    def test_wrong_read_parameters_latch(self):
        original=_JournalWitness.execute
        def fault(a):
            from logistics_core._ledger_mutation import _OBS
            def wrong(w,s,p=()):
                return original(w,s,('NV02',*p[1:]) if s==_OBS else p)
            with patch.object(_JournalWitness,'execute',wrong):
                with self.assertRaises(BoundaryError): a.execute(_OBS,('NV01','RESP','OBJ'))
            self.assertTrue(a._sql._failed)
        self.inject(fault)

    def test_read_false_absence_duplicate_type(self):
        from logistics_core._ledger_mutation import _exact_rows, _business_read_expected, _TRACK, _OBS, _GET, _FREEZE
        rows={'order_items':{('NV01','A'):('NV01','A','ORDER','latest','confirmed')},
              'shipments':{('NV01','T'):('NV01','T','A','OPEN','reason','plan',None,None,None,None)},
              'order_observations':{('NV01','RESP','OBJ'):('NV01','RESP','OBJ',1,'obs')},
              'mock_box_tracking':{('NV01','T',1):('NV01','T','WORK',1,1,'0000000001','1','mock')}}
        for q,p,e in ((_GET,('NV01','A'),[('ORDER','latest','confirmed','T','OPEN','reason','plan',None,None)]),
                      (_OBS,('NV01','RESP','OBJ'),[('obs',)]),(_FREEZE,('NV01','T'),[('A','OPEN',None)]),(_TRACK,('1',),[(1,)])):
            self.assertEqual(_business_read_expected(rows,q,p),e)
            self.assertTrue(_exact_rows(e,e));self.assertFalse(_exact_rows([],e));self.assertFalse(_exact_rows(e+e,e))
            self.assertFalse(_exact_rows([tuple(str(v) for v in e[0])],e)) if q in (_TRACK,_GET,_FREEZE) else None
            with self.assertRaises(BoundaryError):_business_read_expected(rows,q,(True,*p[1:]))
        self.assertFalse(_exact_rows([(True,)],[(1,)]))
        self.assertEqual(_business_read_expected(rows,_OBS,('NV02','RESP','OBJ')),[])

    def test_authorizer_remove_failure_repeated(self):
        from logistics_core._ledger_business_scope import _BusinessGate
        original=_BusinessGate._set_authorizer; seen=[]
        def fail(g,callback):
            if callback is None:
                seen.append(g)
                raise OSError('synthetic removal failure')
            return original(g,callback)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_Q')
                with patch.object(_BusinessGate,'_set_authorizer',fail):self.finish(r,e)
        self.assertGreaterEqual(len(seen),2)
        r=seen[0].witness._db.last_result
        self.assertFalse(r.ok);self.assertFalse(r.nonapply_confirmed)
        self.assertTrue(r.cleanup_errors);self.assertTrue(seen[0].witness._db.cleanup_blocked)
        self.assertFalse(seen[0].witness._active)
        self.assert_no_apply(quarantined=True)

    def test_authorizer_install_or_reinstall_failure(self):
        # Use one invocation for reinstall failure; installation covered separately.
        from logistics_core._ledger_business_scope import _BusinessGate
        original=_BusinessGate._set_authorizer; seen=[]
        def fail(g,callback):
            if callback is not None and g.statement is not None:
                seen.append(g);raise OSError('synthetic reinstall failure')
            return original(g,callback)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_Q')
                with patch.object(_BusinessGate,'_set_authorizer',fail):self.finish(r,e)
        self.assertTrue(seen)
        r=seen[0].witness._db.last_result
        self.assertFalse(r.nonapply_confirmed);self.assertTrue(r.cleanup_errors)
        self.assertFalse(seen[0].witness._active);self.assert_no_apply(quarantined=True)

    def test_raw_cached_sql_denial(self):
        def fault(a):
            q='SELECT 42'
            self.assertEqual(a.execute(q), ([(42,)],-1))
            with self.assertRaises(sqlite3.DatabaseError):a._sql._conn.execute(q)
            self.assertTrue(a._sql._failed)
        self.inject(fault)

    def test_authorizer_install_failure(self):
        from logistics_core._ledger_business_scope import _BusinessGate
        original=_BusinessGate._set_authorizer;seen=[]
        def fail(g,callback):
            if callback is not None and not seen:
                seen.append(g);raise OSError('synthetic install failure')
            return original(g,callback)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_OPERATIONS_COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as r:
                _,e=begin(r,WorkKind.Q,'CMD_Q')
                with patch.object(_BusinessGate,'_set_authorizer',fail):self.finish(r,e)
        self.assertEqual(len(seen),1)
        result=seen[0].witness._db.last_result
        self.assertFalse(result.nonapply_confirmed);self.assertTrue(result.cleanup_errors)
        self.assertFalse(seen[0].witness._active);self.assert_no_apply(quarantined=True)

    def test_target_post_write_mismatch(self):
        original=_JournalWitness.execute
        def fault(a):
            q='INSERT OR IGNORE INTO seller_accounts VALUES(?)'
            # Existing seller account should be observed both before and after the no-op.
            seen=[]
            def wrong(w,s,p=()):
                result=original(w,s,p)
                if s.startswith('SELECT * FROM seller_accounts WHERE '):
                    seen.append(s)
                    if len(seen)==2:return [],result[1]
                return result
            with patch.object(_JournalWitness,'execute',wrong):
                with self.assertRaisesRegex(BoundaryError,'B2_TARGET_MISMATCH'): a.execute(q,('NV01',))
            self.assertEqual(len(seen),2);self.assertTrue(a._failed)
        self.inject(fault)

    def test_noop_fallback_and_other_writer(self):
        original=ow.apply_query; seen=[]
        def probe(a,*args,**kwargs):
            with patch.object(a,'_verify',wraps=a._verify) as verify:
                self.assertEqual(a.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',)),([],0))
                self.assertEqual(verify.call_count,1)
                self.assertEqual(a.execute('SELECT 42'), ([(42,)],-1))
                self.assertEqual(verify.call_count,2)
            with closing(sqlite3.connect(a._sql._db.path,timeout=0)) as other:
                with self.assertRaises(sqlite3.OperationalError) as ex:other.execute('BEGIN IMMEDIATE')
                self.assertEqual(ex.exception.sqlite_errorcode,sqlite3.SQLITE_BUSY)
            seen.append(True)
            return original(a,*args,**kwargs)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q')
            with patch.object(ow,'apply_query',probe):good(self.finish(r,e))
        self.assertEqual(seen,[True])

    def test_actual_ack_loss_and_two_accounts(self):
        from logistics_core.database import _Sql
        from dataclasses import replace
        from logistics_core.order_workflow import MockBox
        from cycle_helpers import close
        original=_Sql.execute; hits=[]
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q');owner=r._guard
            def execute(sql,stmt,*args,**kwargs):
                c=owner.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and owner.fence.record['pending_intent']['stage']=='APPLY' and not hits:
                    self.assertIsNone(sql._business_gate)
                    hits.append(True);original(sql,stmt,*args);raise sqlite3.OperationalError('synthetic ACK loss')
                return original(sql,stmt,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):q=good(self.finish(r,e))
            self.assertEqual(hits,[True]);self.assertEqual(good(r.history('CMD_QE')),q)
            b=good(r.execute('begin','CMD_Q_B','NV02',DAY,WorkKind.Q));eb=b['after']['attempts'][-1][0]
            ob=replace(obs('A'),account='NV02')
            good(r.execute('finish_query','CMD_QE_B',eb,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A',),(ob,))))
            final=close(r,WorkKind.F,'CMD_FINAL','A',10)
            self.assertEqual(final['after']['session'][0][3],'CLOSED')
            self.assertEqual(good(r.order_view('NV02'))['shipments'][0][3],'OPEN')
        with pr._open_workflow(self.ref) as r:
            self.assertEqual(good(r.history('CMD_QE')),q)
            self.assertEqual(good(r.history('CMD_FINAL_FINISH')),final)

    def test_actual_busy_commit_rollback_and_retry(self):
        from logistics_core.database import _Sql,DbState
        original=_Sql.execute;hits=[]
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q');owner=r._guard
            def execute(sql,stmt,*args,**kwargs):
                c=owner.fence._context
                if stmt=='COMMIT' and c is not None and sql is c.witness._sql and owner.fence.record['pending_intent']['stage']=='APPLY' and not hits:
                    self.assertIsNone(sql._business_gate);hits.append(True)
                    with closing(sqlite3.connect(sql._conn.execute('PRAGMA database_list').fetchone()[2],isolation_level=None)) as other:
                        other.execute('BEGIN');other.execute('SELECT * FROM workflow_dispatches').fetchall()
                        return original(sql,stmt,*args,**kwargs)
                return original(sql,stmt,*args,**kwargs)
            with patch.object(_Sql,'execute',execute):result=self.finish(r,e)
            self.assertEqual(hits,[True]);self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed);self.assertFalse(owner.failed)
            self.assertEqual(good(r.order_view('NV01'))['shipments'],[])
            good(r.execute('finish_query','CMD_QE2',e,'EVIDENCE_QUERY',1,batch=QueryBatch(0,1,('A',),(obs('A'),))))

    def test_actual_postcommit_process_death_diagnosis(self):
        import multiprocessing as mp
        from logistics_core import _persistent_diagnosis as d
        from test_data04_ledger_v2_diagnosis import pending_child
        config=pr._open_config(self.ref);ctx=mp.get_context('spawn');a,b=ctx.Pipe()
        p=ctx.Process(target=pending_child,args=(config,b,'apply'));p.start();b.close()
        try:
            self.assertTrue(a.poll(30));self.assertEqual(a.recv(),'APPLY')
        finally:
            if p.is_alive():p.kill()
            p.join(10);a.close()
        self.assertFalse(p.is_alive())
        result=d._diagnose_pending(pr._load_open_config(config),'OPERATIONS')
        self.assertEqual((result.key,result.outcome),('CMD_BEGIN','APPLIED_HISTORY'))
        self.assertFalse(result.authority)
        with self.assertRaises(BoundaryError):
            with pr._open_workflow(self.ref):self.fail('unexpected reopen')
