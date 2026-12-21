"""R4-C1 private callback tests; no persistent owner/fence authority."""
from datetime import date
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import _ledger_v2 as fmt, _ledger_transaction as tx, _ledger_replay as replay
from logistics_core._ledger_mutation import _ExpectedSql, _inventory
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql, DbState
from logistics_core.operation_store import _canonical, _now
from logistics_core.workflow_store import WorkflowStore
from logistics_core.identifiers import WorkKind
from test_data04_ledger_v2_replay import BINDING, ACCOUNTS
from test_data04_ledger_v2_format import VECTORS
from test_order_resolution import obs
import test_order_workflow as legacy


class CallbackHarness(WorkflowStore):
    """Test-only driver, original production transition closures + actual _run.

    Intentionally no publication/recovery/authority; never a product entry.
    """
    def __init__(self, config):
        super().__init__(); self._order_config=config
        result=self._db._run(lambda s:fmt._initialize_empty(s,BINDING))
        if not result.ok: raise AssertionError(result)
        self.rows=self._db._run(_inventory,read_only=True).value
        self._ready=True
        self.expected=result.value
        self.inject=None

    def _command(self,key,action_name,args,transition,*,verify_final=None):
        from logistics_core.workflow_runtime import _account
        text=_canonical({'action':action_name,'args':args})
        result=self._db._run(lambda s:tx._reserve(s,BINDING,ACCOUNTS,self.rows,key=key,account=_account(args),plan_text=text,stamp=_now()))
        if not result.ok: raise AssertionError(result)
        self.rows,self.expected=result.value
        def apply(s):
            def run(adapter):
                out=transition(adapter)
                if self.inject is not None: self.inject(s)
                return out
            return tx._apply(s,BINDING,ACCOUNTS,self.rows,key=key,plan_text=text,transition=run,stamp=_now(),verify_final=verify_final)
        result=self._db._run(apply)
        if not result.ok: return result
        body,self.rows,self.expected=result.value
        from dataclasses import replace
        return replace(result,value=body)

    def execute(self,name,*a,**kw): return getattr(self,name)(*a,**kw)


class MutationTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:'); self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON'); self.con.execute('BEGIN')
        self.sql=_Sql(self.con,[]); fmt._initialize_empty(self.sql,BINDING)
        self.rows=_inventory(self.sql)

    def test_expected_initial_digest(self):
        self.assertEqual(tx._physical_expected(self.rows,BINDING)[2],VECTORS['initial']['content_sha256'])

    def test_expected_reserve_and_apply_golden(self):
        v=VECTORS['begin']; event=v['event']; text=_canonical(v['plan'])
        stamp=next(r[3][3] for r in VECTORS['reserved']['records'] if r[:2]==['ROW','workflow_dispatches'])
        rows,expected=tx._reserve(self.sql,BINDING,ACCOUNTS,self.rows,key=event['command_key'],account=event['account'],plan_text=text,stamp=stamp)
        self.assertEqual(expected[2],VECTORS['reserved']['content_sha256'])
        # Capture original begin transition without replacing its business logic.
        class Capture(WorkflowStore):
            def _command(self,*args,**kw): return args[3]
        capture=Capture.__new__(Capture)
        a=v['plan']['args']; transition=capture.begin(event['command_key'],a['account'],date.fromisoformat(a['day']),WorkKind(a['kind']))
        stamp=next(r[3][10] for r in VECTORS['applied']['records'] if r[:2]==['ROW','operation_registry'])
        body,after,expected=tx._apply(self.sql,BINDING,ACCOUNTS,rows,key=event['command_key'],plan_text=text,transition=transition,stamp=stamp)
        self.assertEqual(body,v['body']);self.assertEqual(expected[2],VECTORS['applied']['content_sha256'])
        self.assertEqual(after,_inventory(self.sql))
        self.assertEqual(self.rows['workflow_dispatches'],{})

    def test_prior_mismatch(self):
        self.con.execute("INSERT INTO seller_accounts VALUES('NV02')")
        with self.assertRaisesRegex(BoundaryError,'EXPECTED_ROWS_MISMATCH'): _ExpectedSql(self.sql,BINDING,self.rows)

    def test_unregistered_write_poison(self):
        s=_ExpectedSql(self.sql,BINDING,self.rows)
        with self.assertRaisesRegex(BoundaryError,'UNREGISTERED_MUTATION'): s.execute("INSERT INTO seller_accounts VALUES('NV01')")
        with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'): s.seal()
        self.assertEqual(_inventory(self.sql),self.rows)

    def test_rowcount_is_not_expected(self):
        s=_ExpectedSql(self.sql,BINDING,self.rows)
        original=self.sql.execute
        def execute(statement,parameters=()):
            if statement=='INSERT OR IGNORE INTO seller_accounts VALUES(?)': return [],0
            return original(statement,parameters)
        with patch.object(self.sql,'execute',execute):
            with self.assertRaisesRegex(BoundaryError,'ROWCOUNT_MISMATCH'): s.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
        with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'): s.seal()

    def test_read_before_consumption_detects_unexpected_change(self):
        s=_ExpectedSql(self.sql,BINDING,self.rows)
        s.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
        self.con.execute("INSERT INTO seller_accounts VALUES('NV02')")
        with self.assertRaisesRegex(BoundaryError,'EXPECTED_ROWS_MISMATCH'): s.execute('SELECT * FROM seller_accounts')

    def test_ignore_exact_only_and_seal(self):
        s=_ExpectedSql(self.sql,BINDING,self.rows)
        self.assertEqual(s.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))[1],1)
        self.assertEqual(s.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))[1],0)
        rows=s.seal();self.assertEqual(rows['seller_accounts'],{('NV01',):('NV01',)})
        with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'):s.execute('SELECT * FROM seller_accounts')

    def test_nonapply_exact_dispatch_and_anchor_only(self):
        text=_canonical(VECTORS['begin']['plan']);key=VECTORS['begin']['event']['command_key']
        rows,_=tx._reserve(self.sql,BINDING,ACCOUNTS,self.rows,key=key,account='NV01',plan_text=text,stamp='synthetic')
        failure=_canonical(dict(state='NOT_APPLIED',nonapply_confirmed=True,failure_stage='WORK',error='TEST',sqlite_code=None))
        after,expected=tx._nonapply(self.sql,BINDING,ACCOUNTS,rows,key=key,plan_text=text,failure_code=failure)
        self.assertEqual(after['workflow_dispatches'][(key,)][4:],('NOT_APPLIED',failure))
        self.assertEqual({k for k in rows if rows[k]!=after[k]},{'workflow_dispatches','workflow_runtime_scope'})
        self.assertEqual(expected,fmt._physical_snapshot(self.sql,BINDING))

    def test_other_account_change_detected_at_seal(self):
        s=_ExpectedSql(self.sql,BINDING,self.rows)
        self.con.execute("INSERT INTO seller_accounts VALUES('NV02')")
        with self.assertRaisesRegex(BoundaryError,'EXPECTED_ROWS_MISMATCH'): s.seal()

    def test_actual_callbacks_multi_account_close_and_rollback(self):
        fixture=legacy.ManagedOrderTests('test_normal_query_freeze_complete_and_replay')
        self.addCleanup(fixture.doCleanups);fixture.setUp()
        r=CallbackHarness(fixture.config);self.addCleanup(r._db.cleanup)
        _,e=fixture.begin(r);fixture.good(fixture.query(r,e,(obs('A'),)))
        _,e2=fixture.begin(r,account='NV02',key='CMD_B2');fixture.good(fixture.query(r,e2,(obs('B',account='NV02'),),key='CMD_Q2'))
        work,close=fixture.begin(r,WorkKind.F,key='CMD_CB')
        target=next(row[1] for row in r.rows['shipments'].values() if row[0]=='NV01')
        fixture.good(r.execute('freeze','CMD_FR',close,(target,),'EVIDENCE_FREEZE'))
        result=fixture.good(fixture.finish(r,work,close,((target,3),)))
        self.assertEqual(result['after']['session'][0][3],'CLOSED')
        observed=fixture.good(r._db._run(lambda s:replay._full_replay(s,BINDING,ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True,key='CMD_FINISH'),read_only=True))
        plan=next(row[6] for row in r.rows['operation_registry'].values() if row[2]=='CMD_FINISH')
        self.assertEqual(observed,(r.expected,(plan,result)))
        # Actual transaction injection on another account; no event/row may survive.
        r.inject=lambda s:s.execute("UPDATE shipment_items SET quantity=99 WHERE account='NV01'")
        failed=r.execute('begin','CMD_INJECT','NV02',legacy.DAY,WorkKind.Q)
        self.assertEqual(failed.state,DbState.NOT_APPLIED);self.assertTrue(failed.nonapply_confirmed,failed)
        self.assertEqual(failed.error,'DELTA_V2_EXPECTED_ROWS_MISMATCH')
        self.assertEqual(r._db._run(_inventory,read_only=True).value,r.rows)

    def test_actual_partial_resume_pause_revise(self):
        fixture=legacy.ManagedOrderTests('test_normal_query_freeze_complete_and_replay')
        self.addCleanup(fixture.doCleanups);fixture.setUp()
        r=CallbackHarness(fixture.config);self.addCleanup(r._db.cleanup)
        work,e=fixture.begin(r)
        a,b=obs('A'),obs('B')
        partial=fixture.good(fixture.query(r,e,(a,),expected=('A','B')))
        self.assertEqual(partial['after']['work'][0][6],'PARTIAL')
        resumed=fixture.good(r.execute('resume','CMD_RESUME',work));e=resumed['after']['attempts'][-1][0]
        fixture.good(r.execute('pause','CMD_PAUSE',e,'EVIDENCE_FAILED',failed=True))
        resumed=fixture.good(r.execute('resume','CMD_RESUME2',work));e=resumed['after']['attempts'][-1][0]
        fixture.good(fixture.query(r,e,(a,b),key='CMD_QUERY2'))
        work,e=fixture.begin(r,WorkKind.P,key='CMD_CLOSE_BEGIN')
        targets=tuple(row[1] for row in r.rows['shipments'].values())
        fixture.good(r.execute('freeze','CMD_FREEZE',e,targets,'EVIDENCE_FREEZE'))
        scope={t:'HELD' if i==0 else 'ELIGIBLE' for i,t in enumerate(targets)}
        body=fixture.good(r.execute('revise','CMD_REVISE',e,1,scope,'EVIDENCE_REVISE'))
        self.assertEqual(body['after']['revisions'][-1][1],2)
        self.assertEqual({row[3] for row in r.rows['shipments'].values()},{'FROZEN_HELD','FROZEN'})
        self.assertEqual(fixture.good(r._db._run(_inventory,read_only=True)),r.rows)

    def test_final_callback_failure_rolls_back(self):
        fixture=legacy.ManagedOrderTests('test_normal_query_freeze_complete_and_replay')
        self.addCleanup(fixture.doCleanups);fixture.setUp()
        r=CallbackHarness(fixture.config);self.addCleanup(r._db.cleanup)
        _,e=fixture.begin(r)
        with patch('logistics_core.order_workflow.verify_query_evidence',side_effect=BoundaryError('SYNTHETIC_FINAL_FAILURE')):
            failed=fixture.query(r,e,(obs('A'),))
        self.assertEqual(failed.state,DbState.NOT_APPLIED);self.assertTrue(failed.nonapply_confirmed,failed)
        self.assertEqual(failed.error,'SYNTHETIC_FINAL_FAILURE')
        self.assertEqual(fixture.good(r._db._run(_inventory,read_only=True)),r.rows)
        self.assertEqual(r.rows['orders'],{})
        self.assertEqual(len(r.rows['operation_registry']),1)
