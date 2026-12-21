"""F13 regressions: synthetic disposable data, no actual API or CompanyData."""
import contextlib
import hashlib
import json
import unittest
from unittest.mock import patch

import data02_business_probe as b
import data02_structure_probe as p
import data02_followup as f
import prepare_data02 as d
import test_data02_structure_probe as fixture


class BusinessR1Tests(unittest.TestCase):
    def setUp(self):
        helper=fixture.StructureProbeTests(); helper.setUp()
        self.addCleanup(helper.doCleanups)
        self.company,self.folder=helper.full_fixture()
        self.stack=contextlib.ExitStack(); self.addCleanup(self.stack.close)
        for name,kwargs in [
            ('windows_parent_guard',{'side_effect':lambda *a:contextlib.nullcontext()}),
            ('verify_live_directory',{}),('credentials',{'side_effect':AssertionError('no credentials')}),
            ('Client',{'side_effect':AssertionError('no network')}),
            ('write_new',{'side_effect':AssertionError('no writes')}),
            ('export_run',{'side_effect':AssertionError('no export')})]:
            self.stack.enter_context(patch.object(d,name,**kwargs))

    def test_legacy_result_and_index_snapshot(self):
        result=d.load_collection(self.folder,'naver')
        rows,counts,limited=result
        self.assertIsInstance(result,tuple)
        self.assertEqual(len(result),3)
        self.assertEqual(len(rows),46)
        self.assertEqual(counts['n_standard']['UNEXPECTED_ENVELOPE'],5)
        self.assertTrue(limited)
        self.assertEqual(result.index_sha256,hashlib.sha256((self.folder/'index.json').read_bytes()).hexdigest())
        self.assertEqual(result.index,json.loads((self.folder/'index.json').read_bytes()))

    def test_interleave_all_five_run_folders(self):
        original=d.load_collection
        for ch,run in b.FOLDERS:
            with self.subTest(channel=ch,run=run):
                folder=self.company/'data'/ch/'raw'/'data02'/run
                target=folder/'index.json'; before=target.read_bytes()
                # Skip preliminary check to exercise the actual analysis path
                # against a change just after its own validation returns.
                def interleave(path,channel):
                    result=original(path,channel)
                    if path==folder:
                        idx=json.loads(before); idx['events'][1]=dict(idx['events'][0])
                        target.write_bytes(d.json_bytes(idx))
                    return result
                try:
                    with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=interleave):
                        with self.assertRaisesRegex(d.Stop,'INDEX_CHANGED'):
                            b.inspect(self.company)
                finally:
                    target.write_bytes(before)

    def test_structure_probe_rejects_changed_diagnostic_index(self):
        original=d.load_collection; target=self.folder/'index.json'; before=target.read_bytes()
        def interleave(path,ch):
            result=original(path,ch)
            if path==self.folder: target.write_bytes(before+b' ')
            return result
        try:
            with patch.object(d,'load_collection',side_effect=interleave):
                with self.assertRaisesRegex(d.Stop,'INDEX_CHANGED'): p.inspect(self.company)
        finally: target.write_bytes(before)

    def test_eligible_rows_are_not_reread(self):
        original=d.read_safe; target=next(self.folder.glob('*_n_origin.json')); reads=0
        def count(path):
            nonlocal reads
            if path==target: reads+=1
            return original(path)
        with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'read_safe',side_effect=count):
            result=b.inspect(self.company)
        self.assertEqual(reads,1)
        self.assertEqual(result['saved_response_files_verified'],126)

    def test_diagnostic_payload_changed_after_validation(self):
        original=d.load_collection; target=next(self.folder.glob('*_n_standard.json'))
        before=target.read_bytes()
        def interleave(path,ch):
            result=original(path,ch)
            if path==self.folder: target.write_bytes(b'{}')
            return result
        try:
            with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}),patch.object(d,'load_collection',side_effect=interleave):
                with self.assertRaisesRegex(d.Stop,'RAW_CHANGED'): b.inspect(self.company)
        finally: target.write_bytes(before)

    def test_late_index_change_after_first_yield(self):
        target=self.company/'data'/'coupang'/'raw'/'data02'/f.APPROVED_PILOT/'index.json'
        before=target.read_bytes()
        with patch.object(p,'inspect',return_value={'saved_response_files_verified':126}):
            rows=b.verified_rows(self.company)
            try:
                next(rows)
                target.write_bytes(before+b' ')
                with self.assertRaisesRegex(d.Stop,'INDEX_CHANGED'): list(rows)
            finally:
                rows.close(); target.write_bytes(before)

    def test_snapshot_checks_approved_counts_independently(self):
        result=d.load_collection(self.folder,'naver')
        # Simulate malformed policy metadata; never trust preliminary counts alone.
        result.index['call_limit']=53
        with self.assertRaisesRegex(d.Stop,'RECOVERY_COUNTS_MISMATCH'):
            b.approved_snapshot('naver',p.RECOVERY_RUN,result)


if __name__=='__main__': unittest.main()
