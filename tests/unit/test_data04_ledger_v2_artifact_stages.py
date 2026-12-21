"""Stage-local artifact SQL and exact JSONL bytes; no persistent V2 authority."""
from contextlib import nullcontext
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from logistics_core import _ledger_mutation as mutation, _ledger_transaction as tx
from logistics_core import _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core.event_log import EventLog, Stage, Outcome
from logistics_core.raw_store import ContentDisposition, ResponsePurpose
from logistics_core.workflow_artifacts import WorkflowArtifacts, _log_relative
from test_data04_ledger_v2_replay import BINDING, ACCOUNTS
import test_data04_ledger_v2_replay as replay_tests

E='NV01-20261204-Q01-E01'
A=E+'-REQ001-A01'
BODY=b'{"synthetic":true}'
WHEN=datetime(2026,12,4,tzinfo=timezone.utc)
RAW_INSERT=mutation._ARTIFACT_STAGES['RAW_RESERVE']
RAW_PARAMS=(E,'REQ_TEST','TRY_ONE',1,1,A)


class _Harness(WorkflowArtifacts):
    """Test-only use of original artifact callbacks, actual SQLite and files.

    Explicit stage queue stands in for the not-yet-implemented owner. It does
    not provide durable fence, cross-DB evidence or terminal authorization.
    """
    def __init__(self, fixture, path):
        root=SimpleNamespace(path=path, validate=lambda:pb._check(path,True,private=True),
                             _check=pb._checked_stat)
        super().__init__(SimpleNamespace(_gate=SimpleNamespace(hold=lambda a:nullcontext()),
                                         _quarantine=False),root)
        self.fixture=fixture; self.sql=fixture.sql; self.con=fixture.con
        self.prior=mutation._inventory(self.sql); self.stages=[]; self.completed=[]

    def _run(self,action,*,write=False):
        self.con.execute('BEGIN')
        try:
            if write:
                stage=self.stages.pop(0)
                value,rows,expected=tx._artifact_sql(self.sql,BINDING,ACCOUNTS,self.prior,stage=stage,action=action)
                self.assert_physical(rows)
                if expected!=tx._physical_expected(rows,BINDING):raise AssertionError("expected digest mismatch")
            else:
                if mutation._inventory(self.sql)!=self.prior:raise AssertionError('unexpected test state')
                value=action(self.sql)
            self.con.commit()
        except BaseException:
            self.con.rollback();raise
        if write:
            self.prior=rows;self.completed.append(stage)
        return value

    def assert_physical(self,rows):
        if tx._full(self.sql,BINDING,ACCOUNTS)!=tx._physical_expected(rows,BINDING):
            raise AssertionError('physical evidence mismatch')


class LedgerArtifactStageTests(unittest.TestCase):
    def setUp(self):
        fixture=replay_tests.ReplayTests('test_empty');fixture.setUp();self.addCleanup(fixture.doCleanups)
        fixture.golden();fixture.con.commit()
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        path=Path(tmp.name);(path/'data').mkdir(mode=0o700)
        self.h=_Harness(fixture,path)

    def raw(self):
        return self.h.save_raw(A,WHEN,BODY,ContentDisposition.ORIGINAL,purpose=ResponsePurpose.ORDER_RESPONSE)

    def log(self,key='EVT_TEST',count=1):
        return self.h.log(E,key,'execution',Stage.QUERY,Outcome.SUCCEEDED,count=count)

    def test_original_raw_callbacks_all_three_sql_stages(self):
        h=self.h;h.stages=['RAW_RESERVE','RAW_PENDING','RAW_STORED']
        self.assertEqual(h.reserve_attempt(E,'REQ_TEST','TRY_ONE')['attempt_code'],A)
        value=self.raw();self.assertEqual(value['sha256'],hashlib.sha256(BODY).hexdigest())
        self.assertEqual(h.completed,['RAW_RESERVE','RAW_PENDING','RAW_STORED']);self.assertFalse(h.stages)
        self.assertEqual(h.prior['request_attempts'][(A,)][6],'STORED')
        self.assertEqual((h.root.path/value['ref']).read_bytes(),BODY)
        prior=h.prior;self.assertEqual(self.raw(),value);self.assertIs(h.prior,prior)
        self.assertEqual(len(h.cleanup_plan()[0]),1)

    def test_original_log_callbacks_exact_bytes_append_and_duplicate(self):
        h=self.h;h.stages=['LOG_PENDING','LOG_STORED']*2
        prepared=[];original=EventLog._build_row
        def record(writer,*a,**kw):
            row=original(writer,*a,**kw);prepared.append(dict(row));return row
        with patch.object(EventLog,'_build_row',record):
            a=self.log();b=self.log('EVT_NEXT',2);self.assertEqual(self.log(),a)
        self.assertEqual(prepared,[a,b]);self.assertEqual([a['event_seq'],b['event_seq']],[1,2])
        line=lambda row:(json.dumps(row,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode('utf-8')
        file=h.root.path/_log_relative(E)
        self.assertEqual(file.read_bytes(),line(a)+line(b));self.assertFalse(h.stages)
        self.assertEqual(list(a)[:10],['schema_version','event_seq','occurred_at','channel','work_code','execution_code','category','level','event_code','outcome'])
        self.assertEqual(h.completed,['LOG_PENDING','LOG_STORED']*2)
        for row in (a,b):
            self.assertEqual(h.prior['log_event_refs'][(E,row['event_key'])][6],hashlib.sha256(line(row)).hexdigest())
        with self.assertRaisesRegex(BoundaryError,'LOG_EVENT_CONTENT_CONFLICT'):self.log(count=9)
        self.assertEqual(file.read_bytes(),line(a)+line(b))

    def test_log_timestamp_only_tamper_after_append_not_confirmed(self):
        h=self.h;h.stages=['LOG_PENDING']
        original=EventLog._write_once
        def alter(writer,line):
            row=json.loads(line);row['occurred_at']='2026-12-01T00:00:00+00:00'
            return original(writer,EventLog._line_bytes(row))
        with patch.object(EventLog,'_write_once',alter),self.assertRaisesRegex(BoundaryError,'LOG_PREPARED_APPEND_MISMATCH'):
            self.log()
        self.assertEqual(h.prior['log_event_refs'][(E,'EVT_TEST')][4],'PENDING')
        self.assertEqual(h.completed,['LOG_PENDING'])

    def test_raw_publication_failure_preserves_pending(self):
        h=self.h;h.stages=['RAW_RESERVE','RAW_PENDING']
        h.reserve_attempt(E,'REQ_TEST','TRY_ONE')
        with patch('logistics_core.workflow_artifacts.save_response',side_effect=BoundaryError('TEST_STOP')):
            with self.assertRaisesRegex(BoundaryError,'TEST_STOP'):self.raw()
        self.assertEqual(h.prior['request_attempts'][(A,)][6],'PENDING')
        self.assertEqual(h.completed,['RAW_RESERVE','RAW_PENDING'])

    def test_work_scope_cannot_write_artifact_and_wrong_stage_rejected(self):
        h=self.h
        for stage in (None,'LOG_PENDING'):
            h.con.execute('BEGIN')
            try:
                adapter=mutation._ExpectedSql(h.sql,BINDING,h.prior,artifact_stage=stage)
                with self.assertRaisesRegex(BoundaryError,'ARTIFACT_MUTATION_SCOPE'):adapter.execute(RAW_INSERT,RAW_PARAMS)
                with self.assertRaisesRegex(BoundaryError,'MUTATION_BLOCKED'):adapter.seal()
            finally:h.con.rollback()
        self.assertEqual(mutation._inventory(h.sql),h.prior)

    def test_artifact_scope_rejects_work_and_second_mutation(self):
        h=self.h
        for repeat in (False,True):
            h.con.execute('BEGIN')
            try:
                adapter=mutation._ExpectedSql(h.sql,BINDING,h.prior,artifact_stage='RAW_RESERVE')
                if repeat:adapter.execute(RAW_INSERT,RAW_PARAMS)
                with self.assertRaisesRegex(BoundaryError,'ARTIFACT_MUTATION_SCOPE'):
                    if repeat:adapter.execute(RAW_INSERT,RAW_PARAMS)
                    else:adapter.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',('NV02',))
            finally:h.con.rollback()
        self.assertEqual(mutation._inventory(h.sql),h.prior)

    def test_unexpected_sql_effect_rollback_and_empty_stage(self):
        h=self.h;h.con.execute('BEGIN')
        try:
            adapter=mutation._ExpectedSql(h.sql,BINDING,h.prior,artifact_stage='RAW_RESERVE')
            with self.assertRaisesRegex(BoundaryError,'ARTIFACT_STAGE_EMPTY'):adapter.seal()
        finally:h.con.rollback()
        h.con.execute('BEGIN')
        try:
            adapter=mutation._ExpectedSql(h.sql,BINDING,h.prior,artifact_stage='RAW_RESERVE')
            adapter.execute(RAW_INSERT,RAW_PARAMS)
            h.sql.execute('INSERT INTO seller_accounts VALUES(?)',('NV02',))
            with self.assertRaisesRegex(BoundaryError,'EXPECTED_ROWS_MISMATCH'):adapter.seal()
        finally:h.con.rollback()
        self.assertEqual(mutation._inventory(h.sql),h.prior)
