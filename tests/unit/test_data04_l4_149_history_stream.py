"""§149: reference aggregation is local to a complete, twice-read replay."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from logistics_core import _ledger_replay as rp, _persistent_history as h
from logistics_core import workflow_runtime, workflow_artifacts, backup
from logistics_core._db_boundary import BoundaryError
import test_data04_ledger_v2_replay as fixture
from test_data04_ledger_v2_replay import BINDING, ACCOUNTS


class HistoryStreamTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixture.ReplayTests('test_golden_writer_and_logical_history')
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.fixture.golden()
        self.sql = self.fixture.sql
        self.config = SimpleNamespace(intent={'identity':'SYNTHETIC'},contract_id=1)
        self.kw = dict(allow_unresolved_workflow=True,allow_unresolved_refs=True)

    def replay(self, **kw):
        return rp._full_replay(self.sql,BINDING,ACCOUNTS,**self.kw,**kw)

    def test_two_reads_one_stream_and_default_result(self):
        original = self.replay(key='CMD_BEGIN')
        records = rp._read_records(self.sql)
        expected = h._collect(self.sql,self.config,logical_records=rp._logical_records(*records,BINDING,ACCOUNTS))
        with patch.object(rp,'_read_records',wraps=rp._read_records) as read, patch.object(rp,'_logical_records',wraps=rp._logical_records) as stream:
            for _ in range(2):
                result=self.replay(key='CMD_BEGIN',_master_config=self.config)
                self.assertEqual(result[:2],original)
                self.assertEqual(result[2],expected)
            self.assertEqual(read.call_count,4)
            self.assertTrue(all(c.args==(self.sql,) for c in read.call_args_list))
            self.assertEqual(stream.call_count,2)
        self.assertEqual(len(self.replay()),2)

    def test_second_physical_read_value_type_length_and_order(self):
        first=rp._read_records(self.sql)
        row=first[0][0]
        variants=[([(*row[:3],float(row[3]),*row[4:])],first[1]),
                  ([(*row[:3],row[3]+1,*row[4:])],first[1]),
                  ([],first[1]), (first[0],[]),
                  (first[0],[(*first[1][0][:2],True,*first[1][0][3:])])]
        for second in variants:
            with self.subTest(second=second),patch.object(rp,'_read_records',side_effect=[first,second]):
                with self.assertRaisesRegex(BoundaryError,'DELTA_V2_REPLAY_MISMATCH'):
                    self.replay(_master_config=self.config)
        self.assertFalse(rp._same_physical_rows(([('a',),('b',)],[]),([('b',),('a',)],[])))
        self.assertTrue(rp._same_physical_rows(first,deepcopy(first)))

    def test_reference_error_deferred_after_second_read(self):
        error=BoundaryError('PERSISTENT_HISTORICAL_CONFIG_MISMATCH')
        with patch.object(h._ReferenceCollector,'add',side_effect=error),patch.object(rp,'_read_records',wraps=rp._read_records) as read:
            with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_CONFIG_MISMATCH'):
                self.replay(_master_config=self.config)
            self.assertEqual(read.call_count,2)
        first=rp._read_records(self.sql)
        with patch.object(h._ReferenceCollector,'add',side_effect=error),patch.object(rp,'_read_records',side_effect=[first,BoundaryError('SYNTHETIC_SECOND_READ')]):
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_SECOND_READ'):
                self.replay(_master_config=self.config)

    def test_late_replay_dispatch_and_artifact_errors_take_precedence(self):
        for module,name in ((workflow_runtime,'_validate_dispatches'),(workflow_artifacts,'validate_artifact_refs')):
            with self.subTest(name=name),patch.object(h._ReferenceCollector,'add',side_effect=BoundaryError('COLLECTOR_ERROR')),patch.object(module,name,side_effect=BoundaryError('LATE_VALIDATION')),patch.object(rp,'_read_records',wraps=rp._read_records) as read:
                with self.assertRaisesRegex(BoundaryError,'LATE_VALIDATION'):
                    self.replay(_master_config=self.config)
                self.assertEqual(read.call_count,1)

    def test_stream_failure_after_valid_record_does_not_return_refs(self):
        original=rp._logical_records
        def broken(*args,**kwargs):
            yield from original(*args,**kwargs)
            raise BoundaryError('SYNTHETIC_STREAM_FAILURE')
        with patch.object(rp,'_logical_records',broken),patch.object(rp,'_read_records',wraps=rp._read_records) as read:
            with self.assertRaisesRegex(BoundaryError,'SYNTHETIC_STREAM_FAILURE'):
                self.replay(_master_config=self.config)
            self.assertEqual(read.call_count,1)

    def test_resource_error_is_not_deferred(self):
        with patch.object(h._ReferenceCollector,'add',side_effect=MemoryError('SYNTHETIC_RESOURCE')),patch.object(rp,'_read_records',wraps=rp._read_records) as read:
            with self.assertRaises(MemoryError): self.replay(_master_config=self.config)
            self.assertEqual(read.call_count,1)
