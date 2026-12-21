"""Existing expected-mutation boundary, schema6 input (no authority admission)."""
import unittest
from unittest.mock import patch
from logistics_core._ledger_mutation import _ExpectedSql, _inventory, _copy
from logistics_core import _ledger_v2 as fmt, _ledger_transaction as tx, order_workflow as flow
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from test_order_resolution import newer
import test_data04_b3_schema6_release_ledger as release_fixture
import test_data04_b3_schema6_close_ledger as close
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_schema6_query_ledger as q

B=rows.B

class ExpectedMutationSchema6Tests(unittest.TestCase):
    setUp=release_fixture.ReleaseLedgerTests.setUp
    args=release_fixture.ReleaseLedgerTests.args; good=release_fixture.ReleaseLedgerTests.good
    line=release_fixture.ReleaseLedgerTests.line; group=release_fixture.ReleaseLedgerTests.group
    state=release_fixture.ReleaseLedgerTests.state; quantities=release_fixture.ReleaseLedgerTests.quantities
    root=release_fixture.ReleaseLedgerTests.root; detail=release_fixture.ReleaseLedgerTests.detail
    begin=release_fixture.ReleaseLedgerTests.begin; finish=release_fixture.ReleaseLedgerTests.finish; prefix=release_fixture.ReleaseLedgerTests.prefix
    query=release_fixture.ReleaseLedgerTests.query; start=release_fixture.ReleaseLedgerTests.start; complete=release_fixture.ReleaseLedgerTests.complete
    resume=release_fixture.ReleaseLedgerTests.resume; release=release_fixture.ReleaseLedgerTests.release
    setup_pending=release_fixture.ReleaseLedgerTests.setup_pending; observe=release_fixture.ReleaseLedgerTests.observe

    def checked(self,callback):
        real=self.sql
        original=_inventory(real,B)
        adapter=_ExpectedSql(real,B,original)
        self.sql=adapter
        try:
            value=callback()
            expected=adapter.seal()
            self.assertEqual(expected,_inventory(real,B))
            self.assertEqual(tx._physical_expected(expected,B),fmt._physical_snapshot(real,B))
            return value
        finally:
            self.sql=real

    def test_q_p_f_through_expected_adapter(self):
        self.checked(lambda:close.CloseLedgerTests.test_query_partial_final_same_lifecycle(self))
        inv=_inventory(self.sql,B)
        self.assertEqual(len(inv['shipment_items']),3)
        t=flow._target('CP01','D')
        self.assertEqual(inv['shipment_items'][('CP01',t,'A')][3],4)
        self.assertEqual(inv['shipment_items'][('CP01',t,'B')][3],4)
        self.assertEqual(_copy(inv,B),inv)

    def test_partial_query_and_normal_close(self):
        self.checked(lambda:close.CloseLedgerTests.test_partial_query_does_not_block_normal_delivery(self))

    def test_partial_cancellation_safe_release_and_rematch(self):
        self.checked(lambda:release_fixture.ReleaseLedgerTests.test_partial_cancel_replans_and_releases_without_new_tracking(self))

    def test_exact_member_mutation_and_broad_update_denial(self):
        self.checked(lambda:self.query(self.line('A'),self.line('B'),groups=(self.group('D','A','B'),)))
        original=_inventory(self.sql,B); t=flow._target('CP01','D')
        self.con.execute('SAVEPOINT check_member')
        try:
            adapter=_ExpectedSql(self.sql,B,original)
            adapter.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=? AND item_key=?',(1,'CP01',t,'A'))
            expected=adapter.seal()
            self.assertEqual(expected['shipment_items'][('CP01',t,'A')][3],1)
            self.assertEqual(expected['shipment_items'][('CP01',t,'B')],original['shipment_items'][('CP01',t,'B')])
            adapter=_ExpectedSql(self.sql,B,expected)
            with self.assertRaisesRegex(BoundaryError,'UNREGISTERED_MUTATION'):
                adapter.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=?',(0,'CP01',t))
            with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'): adapter.seal()
        finally:
            self.con.execute('ROLLBACK TO check_member'); self.con.execute('RELEASE check_member')
        self.assertEqual(_inventory(self.sql,B),original)

    def test_rowcount_mismatch_and_wrong_member(self):
        self.checked(lambda:self.query(self.line('A'),groups=(self.group('D','A'),)))
        prior=_inventory(self.sql,B); t=flow._target('CP01','D')
        statement='UPDATE shipment_items SET quantity=? WHERE account=? AND target=? AND item_key=?'
        adapter=_ExpectedSql(self.sql,B,prior)
        with self.assertRaisesRegex(BoundaryError,'EXPECTED_UPDATE_PREDICATE'):
            adapter.execute(statement,(1,'CP01',t,'ABSENT'))
        adapter=_ExpectedSql(self.sql,B,prior)
        orig=self.sql.execute
        with patch.object(self.sql,'execute',side_effect=lambda s,p=(): ([],0) if s==statement else orig(s,p)):
            with self.assertRaisesRegex(BoundaryError,'ROWCOUNT_MISMATCH'):
                adapter.execute(statement,(1,'CP01',t,'A'))
        with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'): adapter.seal()
        self.assertEqual(_inventory(self.sql,B),prior)

    def test_unregistered_other_member_change_detected_and_rolled_back(self):
        self.checked(lambda:self.query(self.line('A'),self.line('B'),groups=(self.group('D','A','B'),)))
        before=_inventory(self.sql,B); adapter=_ExpectedSql(self.sql,B,before)
        self.con.execute('SAVEPOINT unexpected_member')
        try:
            self.con.execute("UPDATE shipment_items SET quantity=0 WHERE item_key='B'")
            with self.assertRaisesRegex(BoundaryError,'EXPECTED_ROWS_MISMATCH'): adapter.seal()
        finally:
            self.con.execute('ROLLBACK TO unexpected_member'); self.con.execute('RELEASE unexpected_member')
        self.assertEqual(_inventory(self.sql,B),before)

    def test_coverage_missing_holds_only_open_delivery(self):
        self.checked(lambda:q.QueryLedgerTests.test_missing_known_delivery_preserved(self))

    def test_release_guard_rejects_wrong_owner(self):
        self.checked(lambda:self.setup_pending())
        prior=_inventory(self.sql,B);t=flow._target('CP01','D');adapter=_ExpectedSql(self.sql,B,prior)
        from logistics_core._ledger_mutation import _RELEASE6
        with self.assertRaisesRegex(BoundaryError,'EXPECTED_UPDATE_PREDICATE'):
            adapter.execute(_RELEASE6,('OPEN','PLANNED',None,'CP01',t,'WRONG',1))
        self.assertEqual(_inventory(self.sql,B),prior)
