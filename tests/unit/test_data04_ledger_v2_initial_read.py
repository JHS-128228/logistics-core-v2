"""C1: actual adapter tests; private witness probes are not owner entry tests."""
import shutil
import sqlite3
import unittest
from unittest.mock import patch
from logistics_core import _ledger_transaction as tx, _ledger_replay as replay, _ledger_v2 as fmt
from logistics_core._ledger_mutation import _ExpectedSql, _inventory
from logistics_core._ledger_live_journal import _JournalWitness
from logistics_core.database import DisposableDatabase, DbState
from test_data04_ledger_v2_format import BINDING


class InitialReadTests(unittest.TestCase):
    def setUp(self):
        self.db=DisposableDatabase()
        self.addCleanup(shutil.rmtree,self.db._root._envelope or self.db._root.path)
        self.assertTrue(self.db._run(lambda s:fmt._initialize_empty(s,BINDING)).ok)
        self.prior=self.db._run(_inventory,read_only=True).value
        self.accounts=('NV01','NV02')
        self.expected=tx._physical_expected(self.prior,BINDING)

    def exercise(self, callback, *, ok=False):
        saved=[]
        def action(s):
            w=_JournalWitness(self.db,s,BINDING)
            a=_ExpectedSql(w,BINDING,self.prior); saved.append(a)
            callback(a,w,s)
            if ok: w.seal()
        result=self.db._run(action)
        self.assertEqual(result.ok,ok,result)
        self.assertFalse(saved[0]._initial_read)
        if not ok:
            self.assertEqual(result.state,DbState.NOT_APPLIED)
            self.assertTrue(result.nonapply_confirmed,result)
            self.assertTrue(saved[0]._failed)
        self.assertEqual(self.db._run(_inventory,read_only=True).value,self.prior)

    def test_private_entry_keeps_full_reads(self):
        def exercise(a,w,s):
            fallback=tx._start(w,BINDING,self.accounts,self.prior)
            self.assertFalse(fallback._initial_used)
            with patch.object(a,'_verify',wraps=a._verify) as verify:
                a._initial_replay(self.accounts,self.expected)
                self.assertEqual(verify.call_count,1)
                a.execute('SELECT * FROM seller_accounts')
                self.assertEqual(verify.call_count,2)
            a.seal()
        self.exercise(exercise,ok=True)

    def test_scope_rejects_writes_and_nonread_sql(self):
        for stmt,params in [('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV02',)),
                            ('CREATE TEMP TABLE bad(x)',()),('PRAGMA foreign_keys=OFF',()),
                            ('WITH x AS (SELECT 1) DELETE FROM seller_accounts',()),('SELECT 1; SELECT 2',())]:
            with self.subTest(stmt=stmt):
                def exercise(a,w,s):
                    def inject(sql,*args,**kw):
                        sql.execute(stmt,params)
                        self.fail('unexpected SQL acceptance')
                    with patch.object(replay,'_full_replay',inject):
                        a._initial_replay(self.accounts,self.expected)
                self.exercise(exercise)

    def test_second_scope_rejected(self):
        def exercise(a,w,s):
            a._initial_replay(self.accounts,self.expected)
            a._initial_replay(self.accounts,self.expected)
        self.exercise(exercise)

    def test_seal_attempt_even_if_caught_latches_failure(self):
        def exercise(a,w,s):
            original=replay._full_replay
            def inject(sql,*args,**kw):
                result=original(sql,*args,**kw)
                try: sql.seal()
                except Exception: pass
                return result
            with patch.object(replay,'_full_replay',inject): a._initial_replay(self.accounts,self.expected)
        self.exercise(exercise)

    def test_physical_mismatch(self):
        def exercise(a,w,s):
            bad=list(self.expected); bad[2]='0'*64
            a._initial_replay(self.accounts,tuple(bad))
        self.exercise(exercise)

    def test_read_failure_preserved(self):
        def exercise(a,w,s):
            original=w.execute
            def inject(stmt,*args):
                if stmt=='PRAGMA integrity_check': raise sqlite3.OperationalError('synthetic read failure')
                return original(stmt,*args)
            with patch.object(w,'execute',inject):
                with self.assertRaisesRegex(sqlite3.OperationalError,'synthetic read failure'):
                    a._initial_replay(self.accounts,self.expected)
                raise sqlite3.OperationalError('synthetic read failure')
        self.exercise(exercise)

    def test_exit_inventory_mismatch(self):
        def exercise(a,w,s):
            w.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
            w._conn.execute("DELETE FROM seller_accounts WHERE account='NV01'")
            original=replay._full_replay
            def inject(sql,*args,**kw):
                result=original(sql,*args,**kw)
                w._conn.execute("INSERT INTO seller_accounts VALUES('NV02')")
                return result
            with patch.object(replay,'_full_replay',inject): a._initial_replay(self.accounts,self.expected)
        self.exercise(exercise)

    def test_business_savepoint_rollback_still_detected(self):
        def exercise(a,w,s):
            a._initial_replay(self.accounts,self.expected)
            w._conn.execute('SAVEPOINT synthetic')
            a.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV02',))
            count=w._conn.total_changes; identity=w.observe()
            w._conn.execute('ROLLBACK TO synthetic')
            self.assertEqual(w._conn.total_changes,count); self.assertEqual(w.observe(),identity)
            a.execute('SELECT * FROM seller_accounts')
        self.exercise(exercise)

    def test_initial_transient_restored_policy(self):
        def exercise(a,w,s):
            w.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV01',))
            w._conn.execute("DELETE FROM seller_accounts WHERE account='NV01'")
            original=fmt._physical_snapshot
            def inject(sql,binding):
                w._conn.execute("INSERT INTO seller_accounts VALUES('NV02')")
                try: sql.execute('PRAGMA foreign_keys')
                finally: w._conn.execute("DELETE FROM seller_accounts WHERE account='NV02'")
                return original(sql,binding)
            with patch.object(fmt,'_physical_snapshot',inject): a._initial_replay(self.accounts,self.expected)
            a.seal()
        self.exercise(exercise,ok=True)
