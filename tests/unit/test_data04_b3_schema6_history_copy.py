"""Historical MASTER and actual owned-file candidate copies; not managed authority."""
import json
import unittest
from copy import deepcopy
from unittest.mock import patch
from logistics_core import _persistent_history as hist, _ledger_replay as replay, _ledger_v2 as fmt, backup
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import DisposableDatabase, DbState
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical
import test_data04_b3_schema6_rollover_ledger as roll
import test_data04_b3_schema6_grouped_rows as rows
import test_data04_b3_schema6_query_ledger as q
from test_order_resolution import newer

class HistoryCopyTests(unittest.TestCase):
    setUp=roll.RolloverTests.setUp
    args=roll.RolloverTests.args; good=roll.RolloverTests.good
    line=roll.RolloverTests.line; group=roll.RolloverTests.group
    state=roll.RolloverTests.state; quantities=roll.RolloverTests.quantities
    root=roll.RolloverTests.root; detail=roll.RolloverTests.detail
    begin=roll.RolloverTests.begin; finish=roll.RolloverTests.finish; prefix=roll.RolloverTests.prefix
    query=roll.RolloverTests.query; start=roll.RolloverTests.start; complete=roll.RolloverTests.complete
    begin_next=roll.RolloverTests.begin_next; current=roll.RolloverTests.current
    sessions=roll.RolloverTests.sessions; start_next=roll.RolloverTests.start_next
    pending=roll.RolloverTests.pending; status=roll.RolloverTests.status; cancel=roll.RolloverTests.cancel

    def history(self):
        return self.master._db._run(lambda sql:hist._verify_schema6_candidate_history(self.sql,self.config,self.master,sql,ops_binding=rows.B,accounts=q.ACCOUNTS),read_only=True)

    def records(self):
        return list(replay._logical_records(*replay._read_records(self.sql),rows.B,q.ACCOUNTS))

    def refs(self):
        return replay._schema6_query_ledger_prefix(self.sql,rows.B,q.ACCOUNTS,_master_config=self.config)[1]

    def verify_refs(self,refs):
        return self.master._db._run(lambda sql:hist._verify_references(self.master,sql,refs,self.config,binding=None),read_only=True)

    def create_file(self):
        # Copy actual Q/P/F candidate built by prior test helpers into an
        # owner-checked SQLite file, not production or a persistent pair.
        db=DisposableDatabase(); self.addCleanup(self.dispose,db)
        self.con.commit()
        # Fixture transfer only. The product copy below uses backup._copy,
        # source/target validation, and a separate historical MASTER read.
        import sqlite3
        from contextlib import closing
        db._root.validate()
        with closing(sqlite3.connect(db.path)) as conn:
            self.con.backup(conn)
        db._root.validate()
        self.good(db._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True))
        return db

    def empty(self):
        db=DisposableDatabase(); self.addCleanup(self.dispose,db); return db

    def dispose(self,db):
        # Deliberate integrity-fault tests preserve blocked root until the test
        # ends; clean it using the isolated owner only, never reset product state.
        if not db.cleanup_blocked: db.cleanup()

    def copy(self,source,target):
        return backup._copy_schema6_candidate(source,target,rows.B,q.ACCOUNTS,self.config,self.master)

    def test_grouped_master_history_after_new_revision(self):
        a,b=self.line('A',4),self.line('B',2,code='SYN-TWO')
        e=self.query(a,b,groups=(self.group('D','A','B'),))
        before=self.good(self.history()); old=next(iter(self.refs()))
        self.assertEqual(before.revision,old)
        self.good(self.master.register_item(item_name='OTHER SYN',base_unit='팩',manufacturer_box_qty=3,**self.args()))
        after=self.good(self.history()); self.assertGreater(after.revision,old)
        self.assertEqual(set(self.refs()),{old})
        self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001','000000000002')),))
        self.good(self.history()); self.assertEqual(set(self.refs()),{old,after.revision})

    def test_cancelled_zero_line_not_counted(self):
        a,b=self.line('A',4),self.line('B',2,code='SYN-TWO')
        self.query(a,self.cancel(b),groups=(self.group('D','A','B'),))
        self.assertEqual(self.quantities('D'),[('A',4),('B',0)])
        self.good(self.history()); p=json.loads(next(iter(next(iter(self.refs().values())))))
        self.assertEqual(p['plan']['box_count'],1); self.assertEqual(len(p['lines']),2)

    def test_missing_mapping_remains_local_no_blanket_hold(self):
        a,b=self.line('A'),self.line('B',order_key='02',code='SYN-MISSING')
        self.query(a,b,groups=(self.group('D','A'),self.group('E','B',order_key='02')))
        self.assertEqual(self.state('E')[0],'HELD'); self.assertEqual(self.state('D')[0],'OPEN')
        self.good(self.history())

    def test_forged_lookup_or_box_count_rejected_by_existing_master_history(self):
        self.query(self.line('A'),self.line('B'),groups=(self.group('D','A','B'),))
        rev,plans=next(iter(self.refs().items())); base=json.loads(next(iter(plans)))
        for field in ('lookup','plan','item_packing','contract','lines'):
            with self.subTest(field=field):
                bad=deepcopy(base)
                if field=='lookup': bad[field][0]['components'][0]['quantity']+=1
                elif field=='plan': bad[field]['box_count']+=1
                elif field=='item_packing': bad[field][0]['manufacturer_box_qty']+=1
                elif field=='contract': bad[field]['default_band_code']='FORGED'
                else: bad[field][0]['quantity']+=1
                result=self.verify_refs({rev:{_canonical(bad)}})
                self.assertFalse(result.ok,result)
                self.assertIn('HISTORICAL_',result.error)
                self.assertFalse(self.master._integrity_hold)
        self.good(self.history())

    def test_missing_revision_rejected(self):
        self.query(self.line('A'),groups=(self.group('D','A'),))
        rev,plans=next(iter(self.refs().items()))
        result=self.verify_refs({rev+100:plans}); self.assertFalse(result.ok)
        self.assertEqual(result.error,'PERSISTENT_HISTORICAL_REVISION_MISSING')

    def test_group_plan_bound_to_durable_lines(self):
        self.query(self.line('A'),self.line('B'),groups=(self.group('D','A','B'),))
        row,_=self.records()[-1]; data=json.loads(row[11]); ship=data['after']['order_domain']['shipments'][0]
        plan=json.loads(ship[6]); plan['lines'].pop(); ship[6]=_canonical(plan)
        with self.assertRaisesRegex(BoundaryError,'GROUPED_PLAN_BINDING_MISMATCH'):
            hist._ReferenceCollector(self.config,schema_version=6).add(row[6],_canonical(data))

    def test_second_read_must_match(self):
        self.query(self.line('A'),groups=(self.group('D','A'),)); reg,audit=replay._read_records(self.sql)
        with patch.object(replay,'_read_records',side_effect=[(reg,audit),([],audit)]):
            with self.assertRaisesRegex(BoundaryError,'REPLAY_MISMATCH'): self.refs()

    def test_file_copy_partial_run_and_candidate_resume(self):
        a,b,g,work=self.pending(); source=self.create_file(); target=self.empty(); restored=self.empty()
        self.assertEqual(self.copy(source,target),self.copy(target,restored))
        snapshot=self.good(source._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True))
        self.assertEqual(snapshot,self.good(restored._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True)))
        def resume(sql):
            old=self.sql; self.sql=sql
            try:
                today=self.begin_next()
                self.finish(today,self.current(newer(a),newer(b),known=('A','B')),(g,),position=1)
                self.complete(self.start_next(today,('D',)),today,(('D',('000000000002','000000000003')),))
                return replay._schema6_query_ledger_prefix(sql,rows.B,q.ACCOUNTS)
            finally: self.sql=old
        self.good(restored._run(resume))
        self.assertEqual(self.good(restored._run(lambda sql:sql.execute('SELECT count(*) FROM mock_box_tracking')[0],read_only=True)),[(3,)])
        self.assertEqual(snapshot,self.good(source._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True)))
        self.assertEqual(snapshot,self.good(target._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True)))
        self.good(restored._run(lambda sql:replay._schema6_query_ledger_prefix(sql,rows.B,q.ACCOUNTS),read_only=True))
        # The resumed copy itself remains historically valid.
        final_copy=self.empty(); self.copy(restored,final_copy)
        with self.assertRaisesRegex(BoundaryError,'TARGET_NOT_EMPTY'): self.copy(source,target)

    def test_copy_rejects_unrecorded_row_change(self):
        self.query(self.line('A'),groups=(self.group('D','A'),)); source=self.create_file(); target=self.empty()
        self.good(source._run(lambda sql:sql.execute("UPDATE shipment_items SET quantity=99")))
        with self.assertRaises(BoundaryError): self.copy(source,target)
        self.assertEqual(target.path.stat().st_size,0)

    def test_relevant_master_change_keeps_historical_plan_valid(self):
        from logistics_core.product_master import ManagementEdit
        a,b=self.line('A',4),self.line('B',4)
        e=self.query(a,b,groups=(self.group('D','A','B'),))
        old=next(iter(self.refs())); original=json.loads(next(iter(self.refs()[old])))
        self.assertEqual(original['plan']['box_count'],2)
        view=self.good(self.repo.read_management((('physical_items',(self.item,)),)))
        edit=ManagementEdit('physical_items',(self.item,),view.rows[0].row_version,(('manufacturer_box_qty',2),))
        self.good(self.master.edit(origin=view.origin,edits=(edit,),**self.args()))
        self.good(self.history())
        # A new query uses the changed MASTER; the older two-box plan is
        # still checked against the old revision, not rewritten to four.
        self.query(newer(a),newer(b),groups=(self.group('D','A','B'),),position=1,known=('A','B'),tag='ROOT2')
        revisions=self.refs(); self.assertEqual(len(revisions),2)
        self.assertEqual(json.loads(next(iter(revisions[old])))['plan']['box_count'],2)
        self.assertEqual(json.loads(next(iter(revisions[max(revisions)])))['plan']['box_count'],4)
        self.good(self.history())

    def test_file_transaction_rollback_and_retry(self):
        db=self.empty(); self.good(db._run(lambda sql:fmt._initialize_empty(sql,rows.B)))
        def in_file(sql,fn):
            old=self.sql; self.sql=sql
            try: return fn()
            finally: self.sql=old
        e=self.good(db._run(lambda sql:in_file(sql,self.begin)))
        a=self.line('A'); c=self.root((a,)); g=(self.group('D','A'),)
        before=self.good(db._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True))
        def fail(sql):
            in_file(sql,lambda:self.finish(e,c,g,key='CMD_RETRY'))
            raise BoundaryError('SYNTHETIC_ROLLBACK')
        result=db._run(fail); self.assertEqual(result.state,DbState.NOT_APPLIED);self.assertTrue(result.nonapply_confirmed)
        self.assertEqual(before,self.good(db._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True)))
        self.good(db._run(lambda sql:in_file(sql,lambda:self.finish(e,c,g,key='CMD_RETRY'))))
        self.good(db._run(lambda sql:in_file(sql,lambda:self.complete(self.start(e,WorkKind.F,('D',)),e,(('D',('000000000001',)),)))))
        snapshot=self.good(db._run(lambda sql:fmt._physical_snapshot(sql,rows.B),read_only=True))
        self.assertEqual(snapshot,self.copy(db,self.empty()))

    def test_copy_rejects_managed_dispatch_instead_of_ignoring_it(self):
        self.query(self.line('A'),groups=(self.group('D','A'),)); source=self.create_file(); target=self.empty()
        self.good(source._run(lambda sql:sql.execute("INSERT INTO workflow_dispatches VALUES(?,?,?,?,'RESERVED',NULL)",('CMD_TEST','CP01','a'*64,'SYN'))))
        with self.assertRaisesRegex(BoundaryError,'MANAGED_EVIDENCE'): self.copy(source,target)
        self.assertEqual(target.path.stat().st_size,0)

    def test_legacy_full_authority_still_not_enabled(self):
        self.query(self.line('A'),groups=(self.group('D','A'),)); source=self.create_file()
        result=source._run(lambda sql:replay._full_replay(sql,rows.B,q.ACCOUNTS,allow_unresolved_workflow=True,allow_unresolved_refs=True),read_only=True)
        self.assertFalse(result.ok); self.assertEqual(result.error,'DELTA_V2_REPLAY_BINDING_UNSUPPORTED')

if __name__=='__main__': unittest.main()
