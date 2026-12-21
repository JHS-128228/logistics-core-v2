"""Actual schema6 candidate DB row application. Not a managed workflow or live API."""
import json
import sqlite3
import unittest
from dataclasses import replace
from unittest.mock import patch

from logistics_core import _ledger_v2 as fmt, order_workflow as flow
from logistics_core.database import _Sql
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import DeliveryComposition
from test_data04_b3_schema6_physical import B, OLD
import test_order_resolution as fixtures
from test_order_resolution import obs, newer


class GroupedRowsTests(unittest.TestCase):
    args = fixtures.CohortTests.args
    good = fixtures.CohortTests.good

    def setUp(self):
        fixtures.CohortTests.setUp(self)
        self.con = sqlite3.connect(':memory:')
        self.addCleanup(self.con.close)
        self.con.execute('PRAGMA foreign_keys=ON')
        self.con.execute('BEGIN')
        self.sql = _Sql(self.con, [])
        fmt._initialize_empty(self.sql, B)
        self.con.executemany('INSERT INTO seller_accounts VALUES (?)', [('CP01',), ('CP02',), ('NV01',)])
        self.config = flow.OrderConfig(self.repo, self.contract, self.limits)

    def line(self, key, qty=2, **kw):
        return obs(key, **(dict(account='CP01', initial_quantity=qty, remaining_quantity=qty) | kw))

    def group(self, key, *items, **kw):
        return DeliveryComposition(**(dict(account='CP01', order_key='01', external_delivery_key=key,
                   item_keys=items, complete=True, route='HANJIN') | kw))

    def apply(self, lines, groups, account='CP01'):
        return flow._apply_schema6_grouped_rows(self.sql, self.config, account, lines, groups, binding=B)

    def state(self, key, account='CP01'):
        return self.con.execute('SELECT state,reason,plan_json FROM shipments WHERE account=? AND external_delivery_key=?', (account,key)).fetchone()

    def quantities(self, key, account='CP01'):
        return self.con.execute('SELECT a.item_key,a.quantity FROM shipment_items a JOIN shipments s USING(account,target) WHERE s.account=? AND s.external_delivery_key=? ORDER BY a.item_key',(account,key)).fetchall()

    def test_multiline_storage_and_idempotent_repeat(self):
        a,b,c = [self.line(k) for k in 'ABC']
        groups=(self.group('D1','A','B'),self.group('D2','C'))
        self.apply((a,b,c),groups)
        self.assertEqual(self.quantities('D1'), [('A',2),('B',2)])
        self.assertEqual(json.loads(self.state('D1')[2])['plan']['box_count'],1)
        self.assertEqual(json.loads(self.state('D1')[2])['plan']['runs'][0]['pack_qty'],4)
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.apply((c,b,a,a),groups[::-1])
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(before['order_coverage'],[])

    def test_partial_cancel_and_zero_persist(self):
        a,b=self.line('A',4),self.line('B',4)
        group=self.group('D','A','B')
        self.apply((a,b),(group,))
        self.apply((newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=1),
                    newer(b,status='CANCELLED',remaining_quantity=0,code=None)),(group,))
        self.assertEqual(self.quantities('D'), [('A',1),('B',0)])
        plan=json.loads(self.state('D')[2])
        self.assertEqual(plan['plan']['box_count'],1)
        self.assertEqual(plan['plan']['runs'][0]['pack_qty'],1)
        self.assertEqual([x['quantity'] for x in plan['lines']],[1,0])

    def test_missing_durable_member_holds_only_delivery(self):
        a,b,c=[self.line(k) for k in 'ABC']
        g,h=self.group('D','A','B'),self.group('E','C')
        self.apply((a,b,c),(g,h))
        self.apply((a,c),(self.group('D','A'),h))
        self.assertEqual(self.state('D')[:2],('HELD','DELIVERY_COMPOSITION_UNCONFIRMED'))
        self.assertEqual(self.quantities('D'), [('A',2),('B',2)])
        self.assertEqual(self.state('E')[0],'OPEN')
        self.apply((a,b,c),(g,h))
        self.assertEqual(self.state('D')[0],'OPEN')

    def test_unregistered_holds_only_group_and_replans(self):
        a,b,c=self.line('A'),self.line('B',code='SYN-MISSING'),self.line('C')
        g,h=self.group('D','A','B'),self.group('E','C')
        self.apply((a,b,c),(g,h))
        self.assertEqual(self.state('D')[:2],('HELD','UNREGISTERED_CODE'))
        self.assertEqual(self.state('E')[0],'OPEN')
        self.good(self.master.register_product(product_name='SYN NEW',code='SYN-MISSING',components=((self.item,1),),**self.args()))
        self.apply((a,b,c),(g,h))
        self.assertEqual(self.state('D')[0],'OPEN')

    def test_conflicting_ownership_not_reassigned(self):
        a,b=self.line('A'),self.line('B',order_key='02')
        self.apply((a,),(self.group('D','A'),))
        result=self.apply((a,b),(self.group('NEW','A'),self.group('E','B',order_key='02')))
        self.assertEqual(result['NEW'][0],'HELD')
        self.assertIsNone(self.state('NEW'))
        self.assertEqual(self.state('D')[0],'HELD')
        self.assertEqual(self.quantities('D'), [('A',2)])
        self.assertEqual(self.state('E')[0],'OPEN')

    def test_ambiguous_new_sibling_not_assumed_new_delivery(self):
        a,b=self.line('A'),self.line('B')
        self.apply((a,),(self.group('D','A'),))
        result=self.apply((b,),(self.group('NEW','B'),))
        self.assertEqual(result['NEW'],('HELD','DELIVERY_REASSIGNMENT_UNCONFIRMED'))
        self.assertIsNone(self.state('NEW'))
        self.apply((a,b),(self.group('D','A'),self.group('NEW','B')))
        self.assertEqual(self.state('NEW')[0],'OPEN')

    def test_parent_and_duplicate_membership_no_wrong_rows(self):
        a,b=self.line('A'),self.line('B',order_key='02')
        result=self.apply((a,b),(self.group('D','A','B'),self.group('E','B',order_key='02')))
        self.assertEqual([result[k][0] for k in ('D','E')],['HELD','HELD'])
        self.assertEqual(self.con.execute('SELECT count(*) FROM shipments').fetchone()[0],0)

    def test_direct_and_naver_group_contract(self):
        self.apply((self.line('A'),),(self.group('D','A',route='DIRECT'),))
        self.assertEqual(self.state('D'),('HELD','DIRECT_EXISTING_WORKFLOW_REQUIRED',None))
        a,b=obs('A'),obs('B')
        result=self.apply((a,b),(self.group('D','A','B',account='NV01'),),account='NV01')
        self.assertEqual(result['D'][0],'HELD')
        self.assertIsNone(self.state('D','NV01'))
        self.apply((a,b),(self.group('A','A',account='NV01'),self.group('B','B',account='NV01')),account='NV01')
        self.assertEqual(self.state('A','NV01')[0],'OPEN')
        self.assertEqual(self.state('B','NV01')[0],'OPEN')

    def test_account_scope_and_no_legacy_binding(self):
        a=self.line('A'); g=self.group('D','A')
        with self.assertRaises(BoundaryError):
            flow._apply_schema6_grouped_rows(self.sql,self.config,'CP01',(a,),(g,),binding=OLD)
        self.apply((a,),(g,))
        self.apply((replace(a,account='CP02'),),(replace(g,account='CP02'),),account='CP02')
        self.assertEqual(self.quantities('D','CP01'),[('A',2)])
        self.assertEqual(self.quantities('D','CP02'),[('A',2)])

    def test_occurrence_conflict_before_mutation(self):
        a=self.line('A'); g=self.group('D','A')
        self.apply((a,),(g,))
        before=flow.projection(self.sql,'CP01',schema_version=6)
        with self.assertRaisesRegex(BoundaryError,'OCCURRENCE_CONFLICT'):
            self.apply((replace(a,remaining_quantity=1),),(g,))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_rollback_of_candidate_rows(self):
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.con.execute('SAVEPOINT grouped')
        self.apply((self.line('A'),self.line('B')),(self.group('D','A','B'),))
        self.con.execute('ROLLBACK TO grouped'); self.con.execute('RELEASE grouped')
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def test_external_shipped_not_reopened(self):
        a=self.line('A'); g=self.group('D','A')
        self.apply((a,),(g,))
        self.apply((newer(a,status='SHIPPED'),),(g,))
        self.assertEqual(self.state('D')[0],'RECONCILE')
        self.apply((replace(a,response_ref='R3',version=3),),(g,))
        self.assertEqual(self.state('D')[0],'RECONCILE')

    def test_stale_observation_does_not_replace_confirmed_quantity(self):
        a=self.line('A',4); g=self.group('D','A')
        self.apply((a,),(g,))
        self.apply((newer(a,claim='PARTIAL_COMPLETED',remaining_quantity=2),),(g,))
        self.apply((a,),(g,))
        self.assertEqual(self.state('D')[0],'HELD')
        self.assertEqual(self.quantities('D'),[('A',2)])

    def test_same_version_conflict_requires_newer_verified_facts(self):
        a=self.line('A',4); g=self.group('D','A')
        self.apply((a,),(g,))
        bad=replace(a,response_ref='R2',code='SYN-TWO')
        self.apply((bad,),(g,))
        self.assertEqual(self.state('D')[:2],('HELD','DELIVERY_OBSERVATION_CONFLICT'))
        self.apply((a,),(g,))
        self.assertEqual(self.state('D')[0],'HELD')
        self.apply((replace(a,version=2,response_ref='R3'),),(g,))
        self.assertEqual(self.state('D')[0],'OPEN')

    def test_replayed_equivalent_reference_not_restored(self):
        a=self.line('A'); g=self.group('D','A')
        self.apply((a,),(g,))
        current=replace(a,response_ref='R2')
        self.apply((current,),(g,))
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.apply((a,),(g,))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)

    def _owned_fixture(self, key, *, completed=False):
        # Real SQL constraints, synthetic Run fixture; not a completed managed command.
        day='20261204'; session='CP01-20261204'; work=session+'-P01'
        target=flow._target('CP01',key)
        self.con.execute('INSERT INTO business_days VALUES (?)',(day,))
        self.con.execute("INSERT INTO work_sessions VALUES (?,?,?,'OPEN','SYN',NULL)",(session,'CP01',day))
        self.con.execute("INSERT INTO work_executions VALUES (?,?,?,'P',1,?,'RUNNING',NULL)",(work,'CP01',day,session))
        self.con.execute("INSERT INTO close_runs VALUES (?,?,1,'IN_PROGRESS','SYN',NULL)",(work,session))
        self.con.execute("INSERT INTO run_scope_revisions VALUES (?,1,?,'SYN')",(work,json.dumps({target:'ELIGIBLE'})))
        state, rep = ('MOCK_COMPLETED','000000000010') if completed else ('FROZEN',None)
        self.con.execute('UPDATE shipments SET state=?,run_work=?,scope_revision=1,representative=? WHERE account=? AND target=?',(state,work,rep,'CP01',target))
        if completed:
            self.con.execute('INSERT INTO mock_box_tracking VALUES (?,?,?,1,1,?,?,?)',('CP01',target,work,rep,'10','SYN'))

    def test_frozen_multiline_retains_plan_and_owner_on_conflict(self):
        a,b,c=[self.line(k) for k in 'ABC']; g,h=self.group('D','A','B'),self.group('E','C')
        self.apply((a,b,c),(g,h)); self._owned_fixture('D')
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.apply((a,b,c),(g,h))
        self.assertEqual(self.state('D')[0],'FROZEN')
        self.apply((a,newer(b,status='CANCELLED',remaining_quantity=0),c),(g,h))
        self.assertEqual(self.state('D')[:2],('FROZEN_HELD','DELIVERY_FROZEN_FACT_CONFLICT'))
        after=flow.projection(self.sql,'CP01',schema_version=6)
        target=flow._target('CP01','D')
        old=next(r for r in before['shipments'] if r[1]==target); new=next(r for r in after['shipments'] if r[1]==target)
        self.assertEqual(new[6:],old[6:])
        self.assertEqual(self.quantities('D'),[('A',2),('B',2)])
        self.assertEqual(self.state('E')[0],'OPEN')

    def test_completed_fixture_preserves_tracking_and_no_new_demand(self):
        a,b=self.line('A'),self.line('B'); g=self.group('D','A','B')
        self.apply((a,b),(g,)); self._owned_fixture('D',completed=True)
        before=flow.projection(self.sql,'CP01',schema_version=6)
        self.apply((newer(a,status='SHIPPED'),newer(b,status='SHIPPED')),(g,))
        self.assertEqual(flow.projection(self.sql,'CP01',schema_version=6),before)
        self.assertEqual(self.state('D')[0],'MOCK_COMPLETED')

if __name__=='__main__': unittest.main()
