"""Approved Terminal Anchor: actual synthetic authority paths and fixed vectors.
Close Barrier/Artifact authority are separate and not certified by these tests.
"""
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch
from contextlib import closing
from datetime import date
from logistics_core import _ledger_v2 as fmt, _ledger_fence as lf, _ledger_transaction as tx
from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _persistent_pair as pp
from logistics_core._ledger_mutation import _inventory, _ExpectedSql
from logistics_core._db_boundary import BoundaryError
from logistics_core.database import _Sql, DbState
from logistics_core.identifiers import WorkKind
from logistics_core.order_resolution import PlanningLimits
from test_data04_ledger_v2_format import BINDING, ANCHORS


class AnchorFormatTests(unittest.TestCase):
    def test_independent_two_nonapply_vector_and_rollback(self):
        vector=ANCHORS['two_nonapply']; stamp='2026-12-04T00:00:00+00:00'
        with closing(sqlite3.connect(':memory:')) as c:
            c.execute('PRAGMA foreign_keys=ON'); c.execute('BEGIN'); sql=_Sql(c,[])
            fmt._initialize_empty(sql,BINDING); rows=_inventory(sql)
            text=fmt._bytes(vector['plan']).decode('ascii')
            for key in ('CMD_REJECT1','CMD_REJECT2'):
                before=rows['workflow_runtime_scope']
                rows,_=tx._reserve(sql,BINDING,('NV01',),rows,key=key,account='NV01',plan_text=text,stamp=stamp)
                self.assertEqual(rows['workflow_runtime_scope'],before)
                rows,_=tx._nonapply(sql,BINDING,('NV01',),rows,key=key,plan_text=text,failure_code=vector['failure_code'])
            self.assertEqual(fmt._physical_snapshot(sql,BINDING)[2],vector['content_sha256'])
            self.assertEqual(lf._parse_effect(rows['workflow_runtime_scope'][(1,)][2]),vector['anchor'])
            c.commit()
            c.execute('BEGIN'); reserved,_=tx._reserve(sql,BINDING,('NV01',),rows,key='CMD_REJECT3',account='NV01',plan_text=text,stamp=stamp); c.commit()
            c.execute('BEGIN'); changed,_=tx._nonapply(sql,BINDING,('NV01',),reserved,key='CMD_REJECT3',plan_text=text,failure_code=vector['failure_code'])
            self.assertNotEqual(changed['workflow_runtime_scope'],reserved['workflow_runtime_scope']); c.rollback()
            self.assertEqual(_inventory(sql),reserved)

    def test_old_schema4_rejected_without_migration(self):
        ddl=(Path(__file__).resolve().parents[2]/'docs/qa/ledger_v0_2/OPS_SCHEMA4_PROPOSED.sql').read_text()
        with closing(sqlite3.connect(':memory:')) as c:
            c.executescript(ddl); sql=_Sql(c,[])
            with self.assertRaisesRegex(BoundaryError,'SCHEMA_MISMATCH'): fmt._verify_schema(sql)
            self.assertEqual([r[1] for r in c.execute('PRAGMA table_info(workflow_runtime_scope)')],['singleton','receipt_sha256'])

    def test_malformed_anchor_codec(self):
        valid=ANCHORS['two_nonapply']['anchor']; text=fmt._bytes(valid).decode('ascii')
        self.assertEqual(lf._parse_effect(text),valid)
        for bad in ('null',' '+text,text.replace('"terminal":','"terminal":"APPLIED","terminal":',1),
                    fmt._bytes(dict(valid,extra=1)).decode(),fmt._bytes(dict(valid,terminal='INITIALIZED')).decode(),
                    fmt._bytes(dict(valid,terminal_reference=dict(valid['terminal_reference'],scope='NOT_ACCOUNT'))).decode()):
            with self.subTest(bad=bad), self.assertRaises(BoundaryError): lf._parse_effect(bad)


@unittest.skipUnless(sys.platform=='linux','Linux candidate; native Windows pending')
class AnchorAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair_v2(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.path=self.ref.path/pf._NAMES['OPERATIONS']; self.raw=pr._open_config(self.ref)

    def record(self): return pb._read_file(self.path,limit=pf._LIMIT)

    def anchor(self):
        with closing(sqlite3.connect((self.ref.path/pp._OPS).as_uri()+'?mode=ro',uri=True)) as c:
            return c.execute('SELECT last_effect_json FROM workflow_runtime_scope').fetchone()[0]

    def reject(self, key):
        with pr._open_workflow(self.ref) as w:
            w.execute('begin','CMD_SETUP','NV01',date(2026,12,4),WorkKind.Q)
            r=w.execute('begin',key,'NV01',date(2026,12,4),WorkKind.Q)
            self.assertEqual(r.state,DbState.NOT_APPLIED); self.assertTrue(r.nonapply_confirmed)

    def files(self): return {str(p.relative_to(self.ref.path)):p.read_bytes() for p in self.ref.path.rglob('*') if p.is_file()}

    def assert_child_rejected(self):
        before=self.files()
        script='''import sys
from logistics_core import _persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
try:
    with pr._open_workflow(pr._load_open_config(sys.stdin.buffer.read())): pass
except BoundaryError:
    print('ANCHOR_REJECTED')
else:
    raise AssertionError('unexpected authority')
'''
        child=subprocess.run([sys.executable,'-c',script],input=self.raw,capture_output=True,timeout=60)
        self.assertEqual(child.returncode,0,child.stderr.decode());self.assertEqual(child.stdout.strip(),b'ANCHOR_REJECTED')
        self.assertEqual(self.files(),before)

    def test_l01_nonapply_action_change_fresh_process_rejected(self):
        self.reject('CMD_REJECT'); r=self.record()
        self.assertEqual(lf._parse_effect(self.anchor()),dict(terminal='NOT_APPLIED',terminal_reference=r['last_terminal']['terminal_reference']))
        r['last_terminal']['terminal_reference']['action']='RESUME'
        self.path.write_bytes(pb._canonical(r,limit=pf._LIMIT)); self.assert_child_rejected()

    def test_l02_same_intent_older_key_fresh_process_rejected(self):
        self.reject('CMD_REJECT1'); first=self.record()['last_terminal']['terminal_reference']
        self.reject('CMD_REJECT2'); r=self.record(); second=r['last_terminal']['terminal_reference']
        self.assertEqual(first['intent_sha256'],second['intent_sha256']); self.assertNotEqual(first['key'],second['key'])
        r['last_terminal']['terminal_reference']=first
        self.path.write_bytes(pb._canonical(r,limit=pf._LIMIT)); self.assert_child_rejected()

    def test_normal_apply_nonapply_read_and_reopen_preserve_anchor(self):
        self.assertIsNone(self.anchor())
        with pr._open_workflow(self.ref) as w:
            r=w.execute('begin','CMD_BEGIN','NV01',date(2026,12,4),WorkKind.Q); self.assertTrue(r.ok,r)
            first=self.anchor(); t=self.record()['last_terminal']; self.assertEqual(first,lf._effect_text(t['terminal'],t['terminal_reference']))
            self.assertTrue(w.history('CMD_BEGIN').ok); self.assertTrue(w.order_view('NV01').ok)
            d=w.execute('begin','CMD_BEGIN','NV01',date(2026,12,4),WorkKind.Q); self.assertTrue(d.existing)
            self.assertEqual(self.anchor(),first)
            r=w.execute('begin','CMD_REJECT','NV01',date(2026,12,4),WorkKind.Q); self.assertTrue(r.nonapply_confirmed,r)
            last=self.anchor(); self.assertNotEqual(last,first)
            self.assertEqual(lf._parse_effect(last)['terminal'],'NOT_APPLIED')
        self.assertEqual(self.anchor(),last)
        with pr._open_workflow(pr._load_open_config(self.raw)) as w:
            self.assertTrue(w.history('CMD_BEGIN').ok); self.assertEqual(self.anchor(),last)
            self.assertTrue(w.execute('begin','CMD_SECOND','NV02',date(2026,12,4),WorkKind.Q).ok)
        self.assertEqual(lf._parse_effect(self.anchor())['terminal_reference']['scope'],'NV02')

    def test_db_anchor_null_tamper_rejected(self):
        self.reject('CMD_REJECT')
        with closing(sqlite3.connect(self.ref.path/pp._OPS)) as c:
            c.execute('UPDATE workflow_runtime_scope SET last_effect_json=NULL'); c.commit()
        self.assert_child_rejected()

    def test_fence_other_account_rejected(self):
        self.reject('CMD_REJECT'); r=self.record()
        r['last_terminal']['terminal_reference']['scope']='NV02'
        self.path.write_bytes(pb._canonical(r,limit=pf._LIMIT)); self.assert_child_rejected()

    def test_old_scope_on_actual_pair_rejected(self):
        # Synthetic corruption only, not a product migration path.
        with closing(sqlite3.connect(self.ref.path/pp._OPS)) as c:
            c.execute('ALTER TABLE workflow_runtime_scope DROP COLUMN last_effect_json'); c.commit()
        self.assert_child_rejected()

    def test_apply_anchor_write_failure_atomic(self):
        with self.assertRaisesRegex(BoundaryError,'COMMAND_UNCONFIRMED'):
            with pr._open_workflow(self.ref) as w:
                self.assertTrue(w.execute('begin','CMD_FIRST','NV01',date(2026,12,4),WorkKind.Q).ok)
                previous=self.anchor(); hits=[]; original=_ExpectedSql.execute
                def execute(adapter,stmt,parameters=()):
                    result=original(adapter,stmt,parameters)
                    if stmt.startswith('UPDATE workflow_runtime_scope SET last_effect_json='):
                        hits.append(True); raise BoundaryError('SYNTHETIC_ANCHOR_WRITE_FAILURE')
                    return result
                with patch.object(_ExpectedSql,'execute',execute):
                    w.execute('begin','CMD_FAIL','NV02',date(2026,12,4),WorkKind.Q)
        self.assertEqual(hits,[True]); self.assertEqual(self.anchor(),previous)
        with closing(sqlite3.connect(self.ref.path/pp._OPS)) as c:
            self.assertEqual(c.execute('SELECT step_key FROM operation_registry').fetchall(),[('CMD_FIRST',)])
            self.assertEqual(c.execute("SELECT state FROM workflow_dispatches WHERE command_key='CMD_FAIL'").fetchall(),[('RESERVED',)])
        self.assert_child_rejected()
