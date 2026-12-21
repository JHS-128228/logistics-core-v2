"""D2 master authority foundation against the existing schema-3 real DB.
No persistent owner/descriptor or operational data. Deliberate corruption is
limited to test-owned disposable roots, with test-only teardown.
"""
import unittest
from unittest.mock import patch
from logistics_core import product_master as pm
from logistics_core._db_boundary import BoundaryError


class MasterAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.m = pm.SyntheticProductMaster()
        self.addCleanup(self.dispose)
        self.n = 0
        self.good(self.m.initialize())

    def dispose(self):
        if self.m._integrity_hold or self.m._db.cleanup_blocked:
            with self.assertRaises(BoundaryError):
                self.m.cleanup()
            # Explicit disposal of the known, isolated test corruption fixture.
            self.m._db._root.cleanup()
            self.m._db._removed = True
        else:
            self.m.cleanup()

    def good(self, result):
        self.assertTrue(result.ok, result)
        return result.value

    def args(self):
        self.n += 1
        return dict(change_id='TEST-' + str(self.n), actor_ref='SYNTHETIC', reason='TEST')

    def item(self, **kw):
        return self.good(self.m.register_item(item_name='ITEM', base_unit='pack', **kw, **self.args())).entity_id

    def product(self, item, code=' X '):
        return self.good(self.m.register_product(product_name='SALE', components=((item, 1),), code=code, **self.args())).entity_id

    def verify(self):
        return self.m._db._run(lambda sql: pm._full_authority(self.m, sql), read_only=True)

    def assert_held(self, message):
        result = self.verify()
        self.assertFalse(result.ok, result)
        self.assertIn(message, result.error)
        self.assertTrue(self.m._integrity_hold)
        self.assertIsNone(result.value)

    def tamper(self, trigger, statements):
        # Restore the exact original trigger before validating, so these tests
        # exercise history/row comparison rather than just schema fingerprint.
        def work(sql):
            ddl = sql.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name=?", (trigger,))[0][0][0]
            sql.execute('DROP TRIGGER ' + trigger)
            for query, args in statements:
                sql.execute(query, args)
            sql.execute(ddl)
        self.good(self.m._db._run(work))

    def test_empty_and_all_domains_with_edits_noop_rejection(self):
        empty = self.good(self.verify()); self.assertEqual(empty.revision, 0)
        group = self.good(self.m.register_packing_group(group_name='G', **self.args())).entity_id
        material = self.good(self.m.register_material(material_name='BOX', material_type='BOX', **self.args())).entity_id
        item = self.item(packing_group_id=group, max_pack_qty=4)
        product = self.product(item)
        contract = self.good(self.m.register_contract(carrier_code='SYN', size_deduction_mm=100, max_size_mm=1700,
                    default_band_code='C', bands=(('C',1200),('E',1600)), **self.args())).entity_id
        self.good(self.m.register_pack_spec(item_id=item, pack_qty=2, is_packable=True,
                    recommended_material_id=material, **self.args()))
        self.good(self.m.register_freight_rule(item_id=item, contract_id=contract, pack_qty=2,
                    calculation_mode='MANUAL', manual_band_code='C', **self.args()))
        first = self.good(self.verify()); self.assertEqual(first.revision, 7)
        repo = self.m.repository()
        snap = self.good(repo.read_management((('physical_items',(item,)), ('product_codes',(' X ',)))))
        edit = pm.ManagementEdit('physical_items',(item,),1,(('item_name','NEW'),))
        self.good(self.m.edit(origin=snap.origin, edits=(edit,), code_changes=(pm.CodeChange(' X ',1,'NEW'),), **self.args()))
        second = self.good(self.verify()); self.assertEqual(second.revision, 8)
        self.assertNotEqual(first.digest, second.digest)
        stale = self.good(self.m.edit(origin=snap.origin, edits=(edit,), **self.args())); self.assertEqual(stale.outcome, 'REJECTED')
        noop = pm.ManagementEdit('physical_items',(item,),2,(('item_name','NEW'),))
        self.assertEqual(self.good(self.m.edit(origin=snap.origin, edits=(noop,), **self.args())).outcome,'NOOP')
        self.good(self.m.register_product(product_name='SALE', components=((item,1),), code='NEW', **self.args()))
        third = self.good(self.verify()); self.assertEqual(third.revision, 8)
        self.assertNotEqual(second.digest, third.digest)
        self.assertEqual(third, self.good(self.verify()))
        self.assertEqual([x.status for x in self.good(repo.read_codes((' X ','NEW'))).results], ['INACTIVE_CODE','FOUND'])

    def test_unrecorded_row(self):
        self.item()
        self.good(self.m._db._run(lambda sql: sql.execute("INSERT INTO physical_items(item_name,base_unit,display_order,is_active) VALUES('EXTRA','pack',0,1)")))
        self.assert_held('MASTER_FULL_CURRENT_PROJECTION_MISMATCH')

    def test_extra_schema_object(self):
        self.good(self.m._db._run(lambda sql: sql.execute('CREATE VIEW EXTRA AS SELECT 1')))
        self.assert_held('MASTER_SCHEMA_OBJECT_MISMATCH')

    def test_unrecorded_sequence(self):
        self.item()
        self.good(self.m._db._run(lambda sql: sql.execute("UPDATE sqlite_sequence SET seq=seq+1 WHERE name='physical_items'")))
        self.assert_held('MASTER_ALLOCATION_SEQUENCE_MISMATCH')

    def test_both_receipt_and_revision_removed(self):
        self.item()
        self.tamper('operation_registry_no_delete', [('DELETE FROM operation_registry', ())])
        self.tamper('master_revisions_no_delete', [('DELETE FROM master_revisions', ())])
        self.assert_held('MASTER_FULL_CURRENT_PROJECTION_MISMATCH')

    def test_changed_current_row_without_receipt(self):
        item = self.item()
        # A legitimate-looking +1 row_version change is not an authorized
        # management action without corresponding receipt/revision evidence.
        self.good(self.m._db._run(lambda sql: sql.execute('UPDATE physical_items SET row_version=2,item_name=? WHERE item_id=?', ('EXTRA',item))))
        self.assert_held('MASTER_FULL_CURRENT_PROJECTION_MISMATCH')

    def test_revision_without_receipt(self):
        self.item()
        self.tamper('operation_registry_no_delete', [('DELETE FROM operation_registry', ())])
        self.assert_held('REVISION_WITHOUT_RECEIPT')

    def test_unrecorded_code_reservation(self):
        product = self.product(self.item())
        self.good(self.m._db._run(lambda sql: sql.execute('INSERT INTO product_codes(code,sales_product_id,is_active) VALUES(?,?,1)', ('UNRECORDED',product))))
        self.assert_held('MASTER_FULL_CURRENT_PROJECTION_MISMATCH')

    def test_rollback_after_allocation_does_not_consume_sequence(self):
        def fail_after_insert(sql, intent, entity, changes):
            self.assertEqual(entity, 1)
            self.assertEqual(sql.execute('SELECT item_id FROM physical_items')[0], [(1,)])
            raise BoundaryError('INJECTED_AFTER_ALLOCATION')
        with patch.object(pm, '_registration_evidence', side_effect=fail_after_insert):
            failed = self.m.register_item(item_name='FAIL', base_unit='pack', **self.args())
        self.assertFalse(failed.ok)
        self.assertEqual(failed.error, 'INJECTED_AFTER_ALLOCATION')
        self.assertEqual(self.good(self.verify()).revision, 0)
        self.assertEqual(self.item(), 1)
        self.assertEqual(self.good(self.verify()).revision, 1)

    def test_unrecorded_composition_change(self):
        self.product(self.item())
        self.tamper('sales_product_components_no_update', [('UPDATE sales_product_components SET quantity=2', ())])
        self.assert_held('MASTER_RECEIPT_EVIDENCE_MISMATCH')

    def test_noop_and_failed_registration_do_not_consume_sequence(self):
        item = self.item(); self.product(item)
        before = self.good(self.verify())
        self.good(self.m.register_product(product_name='SALE', components=((item,1),), code=' X ', **self.args()))
        self.assertFalse(self.m.register_product(product_name='SALE', components=((999,1),), code='NO', **self.args()).ok)
        self.assertEqual(self.item(),2)
        after = self.good(self.verify())
        self.assertEqual(after.revision,before.revision+1)


if __name__ == '__main__':
    unittest.main()
