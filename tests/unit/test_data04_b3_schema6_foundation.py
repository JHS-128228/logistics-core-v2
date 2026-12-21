"""B3-1: actual candidate DDL and scope arithmetic only; no runtime binding."""
from contextlib import closing
from dataclasses import replace
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sqlite3
import unittest

from logistics_core._day_start_capture import _CaptureScopeV2, _remaining_capture_scopes_v2
from logistics_core.order_workflow import (ORDER_DDL_SCHEMA6, ORDER_TABLES_SCHEMA6,
    _delivery_digest_schema6, _delivery_digest, _target)
from logistics_core.workflow_store import _workflow_ddl

ROOT = Path(__file__).resolve().parents[2]


def setup_db(con, ddl):
    con.execute('PRAGMA foreign_keys=ON')
    for stmt in _workflow_ddl():
        con.execute(stmt)
    for stmt in ddl:
        con.execute(stmt)


class Schema6CandidateTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(':memory:')
        self.addCleanup(self.con.close)
        setup_db(self.con, ORDER_DDL_SCHEMA6)
        self.con.executemany('INSERT INTO seller_accounts VALUES (?)', [('CP01',), ('CP02',)])
        self.con.executemany('INSERT INTO orders VALUES (?,?)', [('CP01','O1'), ('CP01','O2'), ('CP02','O1')])
        self.con.executemany('INSERT INTO order_items VALUES (?,?,?, ?,NULL)', [
            ('CP01','A','O1','{}'), ('CP01','B','O1','{}'), ('CP01','C','O2','{}'), ('CP02','A','O1','{}')])
        self.con.executemany('INSERT INTO shipments(account,target,order_key,external_delivery_key,state,reason) VALUES (?,?,?,?,?,?)', [
            ('CP01','D1','O1','001','OPEN','SYN'), ('CP01','D2','O1','002','OPEN','SYN'), ('CP02','D1','O1','001','OPEN','SYN')])
        self.con.commit()

    def test_approved_inventory_matches_candidate(self):
        # Compare actual SQLite definitions with the approved proposal, not a
        # second copy derived from the runtime constant under test.
        with closing(sqlite3.connect(':memory:')) as ref:
            setup_db(ref, ())
            ref.executescript((ROOT/'docs/qa/phase_b2_r5/ORDER_DDL_SCHEMA6_PROPOSAL.sql').read_text())
            names = ['order_work_account'] + [name for name,_ in ORDER_TABLES_SCHEMA6]
            for name in names:
                expected = ref.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()[0]
                actual = self.con.execute('SELECT sql FROM sqlite_master WHERE name=?',(name,)).fetchone()[0]
                self.assertEqual(' '.join(actual.split()), ' '.join(expected.split()), name)
        self.assertIn(('shipment_items','account,target,item_key'),ORDER_TABLES_SCHEMA6)

    def add(self, account,target,item,qty,order):
        self.con.execute('INSERT INTO shipment_items VALUES (?,?,?,?,?)',(account,target,item,qty,order))

    def test_multiline_and_independent_accounts(self):
        self.add('CP01','D1','A',2,'O1'); self.add('CP01','D1','B',3,'O1')
        self.add('CP02','D1','A',1,'O1')
        self.assertEqual(self.con.execute('SELECT account,SUM(quantity) FROM shipment_items GROUP BY account ORDER BY account').fetchall(), [('CP01',5),('CP02',1)])
        self.assertEqual(self.con.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_wrong_parent_rolls_back_whole_transaction(self):
        with self.assertRaises(sqlite3.IntegrityError), self.con:
            self.add('CP01','D1','A',2,'O1')
            self.add('CP01','D1','C',1,'O2')
        self.assertEqual(self.con.execute('SELECT * FROM shipment_items').fetchall(),[])

    def test_cross_account_and_duplicate_assignment(self):
        self.add('CP01','D1','A',2,'O1')
        for args in [('CP02','D1','B',1,'O1'),('CP01','D2','A',1,'O1')]:
            with self.subTest(args=args),self.assertRaises(sqlite3.IntegrityError): self.add(*args)

    def test_null_zero_and_negative(self):
        self.add('CP01','D1','A',None,'O1'); self.add('CP01','D1','B',0,'O1')
        self.assertEqual(self.con.execute('SELECT quantity FROM shipment_items ORDER BY item_key').fetchall(),[(None,),(0,)])
        with self.assertRaises(sqlite3.IntegrityError): self.con.execute('UPDATE shipment_items SET quantity=-1')

    def test_external_key_and_target_encoding(self):
        self.assertEqual(self.con.execute("SELECT external_delivery_key FROM shipments WHERE account='CP01' AND target='D1'").fetchone(),('001',))
        self.assertNotEqual(_target('CP01','001'),_target('CP01','1'))
        self.assertNotEqual(_target('CP01','001'),_target('CP02','001'))
        with self.assertRaises(sqlite3.IntegrityError):
            self.con.execute("INSERT INTO shipments(account,target,order_key,external_delivery_key,state,reason) VALUES ('CP01','D3','O1','001','OPEN','SYN')")

    def test_digest_order_independence_and_quantity(self):
        self.add('CP01','D1','B',3,'O1');self.add('CP01','D1','A',2,'O1')
        shipments=self.con.execute('SELECT * FROM shipments ORDER BY account,target').fetchall()
        allocations=[('CP01','D1','A',2,'O1'),('CP01','D1','B',3,'O1')]
        payload={'shipments':shipments,'shipment_items':allocations}
        expected=hashlib.sha256(json.dumps(payload,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        self.assertEqual(_delivery_digest_schema6(shipments,allocations),expected)
        self.assertEqual(_delivery_digest_schema6(shipments[::-1],allocations[::-1]),expected)
        self.assertNotEqual(_delivery_digest_schema6(shipments,[('CP01','D1','A',3,'O1'),allocations[1]]),expected)
        self.assertNotEqual(_delivery_digest(shipments,allocations[::-1]),expected) # legacy tie behavior intentionally unchanged


BASE=datetime(2026,12,1,tzinfo=timezone.utc)

def scope(lo=0,hi=10,**kwargs):
    return _CaptureScopeV2(**(dict(account='NV01',stream='CONDITIONAL',endpoint='NV_CONDITIONAL',query_basis='PAYED_DATETIME',lower=BASE+timedelta(days=lo),upper=BASE+timedelta(days=hi),status_mode='SET',status_filter=('PAYED',),id_mode='ALL',requested_ids=())|kwargs))


class CaptureScopeTests(unittest.TestCase):
    def test_unselected_mandatory_partition_remains(self):
        p1,p2=scope(0,5),scope(5,10)
        self.assertEqual(_remaining_capture_scopes_v2((),(p1,p2),(p1,)),(p2,))
        self.assertEqual(_remaining_capture_scopes_v2((p2,),(p1,p2),(p1,)),(p2,))
        self.assertEqual(_remaining_capture_scopes_v2((p2,),(p1,p2),(p1,p2)),())

    def test_failure_or_empty_without_terminal_evidence(self):
        p=scope()
        self.assertEqual(_remaining_capture_scopes_v2((),(p,),()),(p,))
        # Only a caller-validated terminal result is passed as applied success.
        self.assertEqual(_remaining_capture_scopes_v2((),(p,),(p,)),())

    def test_gap_free_success_and_gap(self):
        p=scope()
        self.assertEqual(_remaining_capture_scopes_v2((p,),(),(scope(-1,4),scope(4,11))),())
        self.assertEqual(_remaining_capture_scopes_v2((p,),(),(scope(-1,4),scope(5,11))),(scope(4,5),))

    def test_other_scope_cannot_erase(self):
        p=scope()
        for q in (scope(10,20),scope(account='NV02'),scope(stream='CHANGED'),scope(endpoint='OTHER'),scope(query_basis='ORDERED'),scope(status_filter=('CANCELLED',)),scope(id_mode='EMPTY'),scope(status_mode='ALL',status_filter=())):
            with self.subTest(q=q): self.assertEqual(_remaining_capture_scopes_v2((p,),(),(q,)),(p,))

    def test_all_vs_empty_is_explicit(self):
        all_scope=scope(status_mode='ALL',status_filter=())
        empty=scope(status_mode='EMPTY',status_filter=())
        self.assertEqual(_remaining_capture_scopes_v2((all_scope,),(),(empty,)),(all_scope,))
        self.assertEqual(_remaining_capture_scopes_v2((empty,),(),(all_scope,)),(empty,))
        for kw in (dict(status_mode='ALL'),dict(status_mode='SET',status_filter=()),dict(id_mode='EMPTY',requested_ids=('A',))):
            with self.subTest(kw=kw), self.assertRaises(ValueError): scope(**kw)

    def test_detail_id_only_subsets(self):
        required=scope(lower=None,upper=None,id_mode='SET',requested_ids=('A','B','C'))
        a=replace(required,requested_ids=('A','C'))
        b=replace(required,requested_ids=('B',))
        self.assertEqual(_remaining_capture_scopes_v2((required,),(),(a,)),(b,))
        self.assertEqual(_remaining_capture_scopes_v2((required,),(),(a,b)),())

    def test_partial_id_and_time_cross_product(self):
        required=scope(id_mode='SET',requested_ids=('A','B'))
        q=scope(2,8,id_mode='SET',requested_ids=('A',))
        self.assertEqual(_remaining_capture_scopes_v2((required,),(),(q,)),(scope(0,2,id_mode='SET',requested_ids=('A','B')),scope(2,8,id_mode='SET',requested_ids=('B',)),scope(8,10,id_mode='SET',requested_ids=('A','B'))))

    def test_malformed_or_noncanonical_scope(self):
        for args in (dict(lower=None),dict(lower=BASE.replace(tzinfo=None)),dict(lower=BASE.astimezone(timezone(timedelta(hours=9)))),dict(status_filter=('Z','A')),dict(status_filter=('A','A')),dict(id_mode='SET',requested_ids=()),dict(account='NV1')):
            with self.subTest(args=args),self.assertRaises(ValueError): scope(**args)
        with self.assertRaises(ValueError): scope(10,10)
        with self.assertRaises(ValueError): _remaining_capture_scopes_v2([],(),())


if __name__=='__main__': unittest.main()
