"""A1 live boundary fault injection on a fresh synthetic pair."""
import os
import unittest
from unittest.mock import patch
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf, _ledger_fence as lf
from logistics_core._ledger_publication import _LivePublication
from logistics_core._db_boundary import BoundaryError
import test_data04_ledger_v2_publication as fixture


class ExactFenceTests(unittest.TestCase):
    setUp=fixture.LivePublicationTests.setUp
    run_case=fixture.LivePublicationTests.run_case
    assert_unapplied_sql=fixture.LivePublicationTests.assert_unapplied_sql

    def assert_blocked(self, action):
        result,fence=self.run_case(action)
        self.assertFalse(result.ok,result)
        self.assertTrue(fence.failed)
        self.assert_unapplied_sql()

    def test_repeated_checks_skip_semantic_codec_but_commit_uses_it(self):
        def action(c,rows):
            with patch.object(lf,'_check_record',wraps=lf._check_record) as codec, patch.object(pb,'_read_bytes',wraps=pb._read_bytes) as read:
                for _ in range(5): c.check()
                self.assertEqual(codec.call_count,0)
                reads=[call for call in read.call_args_list if call.args[0]==self.path]
                self.assertEqual(len(reads),5)
                self.assertTrue(all(call.kwargs['expected']==c.old_id for call in reads))
            c.publish_work('RESERVE',rows)
            original=c.before_commit
            def commit():
                with patch.object(lf,'_check_record',wraps=lf._check_record) as codec:
                    original()
                    self.assertGreater(codec.call_count,0)
            c.before_commit=commit
        result,fence=self.run_case(action)
        self.assertTrue(result.ok,result); self.assertFalse(fence.failed)

    def test_old_owner_clone_and_disk_coherent_drift(self):
        def action(c,rows):
            c.old['record_seq']+=1; c.fence.record['record_seq']+=1
            self.path.write_bytes(pb._canonical(c.old,limit=pf._LIMIT))
            c.check()
        self.assert_blocked(action)

    def test_phase4_pre_promotion_old_drift(self):
        original=_LivePublication._phase
        def phase(c,name,old_id,stage_id):
            original(c,name,old_id,stage_id)
            if c.phase==4:
                self.assertFalse(c.published)
                c.old['record_seq']+=1; c.fence.record['record_seq']+=1
                c.check()
        def action(c,rows):
            with patch.object(_LivePublication,'_phase',phase): c.publish_work('RESERVE',rows)
        self.assert_blocked(action)

    def test_new_candidate_rejected_before_capture(self):
        candidate=lf._candidate_work_stage
        def invalid(*a,**k):
            record=candidate(*a,**k); record['state']='INVALID'; return record
        def action(c,rows):
            with patch.object(lf,'_candidate_work_stage',side_effect=invalid):
                try: c.publish_work('RESERVE',rows)
                finally: self.assertIsNone(c.new_raw); self.assertFalse(c.attempted)
        self.assert_blocked(action)

    def test_post_promotion_new_and_disk_drift(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows)
            c.new['record_seq']+=1; c.fence.record['record_seq']+=1
            self.path.write_bytes(pb._canonical(c.new,limit=pf._LIMIT)); c.check()
        self.assert_blocked(action)

    def test_same_bytes_replaced_inode(self):
        def action(c,rows):
            replacement=self.path.with_name('.injected-replacement')
            pb._new_file(replacement,self.path.read_bytes()); os.replace(replacement,self.path)
            c.check()
        self.assert_blocked(action)

    def test_binding_same_value_different_object(self):
        def action(c,rows):
            c.fence.binding=type(c.binding)(c.binding.pair_id,c.binding.descriptor_sha256,c.binding.logical_identity)
            c.check()
        self.assert_blocked(action)

    def test_short_read_is_not_accepted(self):
        original=pb._read_bytes
        def short(path,**kwargs):
            raw=original(path,**kwargs)
            return raw[:-1] if path==self.path else raw
        def action(c,rows):
            with patch.object(pb,'_read_bytes',side_effect=short): c.check()
        self.assert_blocked(action)

    def test_before_commit_semantic_failure_blocks(self):
        def action(c,rows):
            c.publish_work('RESERVE',rows)
            original=c.before_commit
            def commit():
                with patch.object(lf,'_check_record',side_effect=BoundaryError('INJECTED_SEMANTIC_FAILURE')): original()
            c.before_commit=commit
        self.assert_blocked(action)
