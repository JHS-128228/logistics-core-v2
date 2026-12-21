"""R4-C2a record/transition tests; no product V2 authority or live journal permit."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from logistics_core import _ledger_fence as fence, _persistent_fence as legacy
from logistics_core import _persistent_boundary as pb, _ledger_v2 as fmt
from logistics_core._db_boundary import BoundaryError
from logistics_core._persistent_schema import _Binding
from test_data04_ledger_v2_format import BINDING, VECTORS


class FenceRecordTests(unittest.TestCase):
    def setUp(self):
        self.initial=fence._initial_record(BINDING,VECTORS['initial']['content_sha256'])
        self.open=fence._candidate_open(self.initial,BINDING,'4'*32)
        self.intent=fence._candidate_intent(self.open,BINDING,key='CMD_BEGIN',action='BEGIN',scope='NV01',canonical_intent=fmt._bytes(VECTORS['begin']['plan']).decode())
        self.er=deepcopy(VECTORS['begin']['expected_reserve'])
        self.ea=deepcopy(VECTORS['begin']['expected_apply'])
        self.reserve=fence._candidate_work_stage(self.intent,BINDING,'RESERVE',self.er)
        self.apply=fence._candidate_work_stage(self.reserve,BINDING,'APPLY',self.ea)
        self.en=dict(self.er,content_sha256='9'*64,terminal_reference=dict(self.ea['terminal_reference'],operation_id=None,logical_result_sha256=None))

    def test_initial_and_golden_pending(self):
        self.assertEqual(len(self.initial),17)
        self.assertEqual(self.initial['last_terminal']['artifact_sha256'],VECTORS['artifact_empty_sha256'])
        p=self.apply['pending_intent']; self.assertEqual(len(p),11)
        self.assertEqual(p['intent_sha256'],VECTORS['begin']['plan_sha256'])
        self.assertEqual(p['reserve_expected'],self.er); self.assertEqual(p['apply_expected'],self.ea)
        for record in (self.initial,self.open,self.intent,self.reserve,self.apply):
            raw=pb._canonical(record,limit=legacy._LIMIT)
            self.assertEqual(fence._parse_record(raw,BINDING),record)
            self.assertEqual(legacy._digest(record),__import__('hashlib').sha256(raw).hexdigest())

    def test_applied_candidate_and_clean_close_preserve_terminal(self):
        result=fence._candidate_terminal(self.apply,BINDING,self.ea)
        self.assertEqual(result['last_terminal'],{k:v for k,v in dict(self.ea,terminal='APPLIED').items() if k!='head_sha256'})
        self.assertEqual(result['record_seq'],self.apply['record_seq']+1)
        self.assertIsNone(result['pending_intent'])
        closed=fence._candidate_close(result,BINDING)
        self.assertEqual(closed['state'],'CLEAN'); self.assertEqual(closed['last_terminal'],result['last_terminal'])
        self.assertEqual(fence._candidate_open(closed,BINDING,'5'*32)['epoch'],2)

    def test_preapply_nonapply_candidate(self):
        r=fence._candidate_work_stage(self.reserve,BINDING,'NONAPPLY',self.en)
        p=r['pending_intent']; self.assertEqual(p['nonapply_basis'],'PRE_APPLY_CONFIRMED')
        self.assertIsNone(p['apply_expected']); self.assertEqual(p['reserve_expected'],self.er)
        self.assertEqual(fence._candidate_terminal(r,BINDING,self.en)['last_terminal']['terminal'],'NOT_APPLIED')

    def test_commit_rollback_nonapply_candidate_keeps_both_commitments(self):
        r=fence._candidate_work_stage(self.apply,BINDING,'NONAPPLY',self.en)
        p=r['pending_intent']; self.assertEqual(p['nonapply_basis'],'COMMIT_ROLLBACK_CONFIRMED')
        self.assertEqual(p['reserve_expected'],self.er); self.assertEqual(p['apply_expected'],self.ea)
        self.assertEqual(r['last_terminal'],self.initial['last_terminal'])
        self.assertEqual(fence._candidate_terminal(r,BINDING,self.en)['last_terminal']['terminal'],'NOT_APPLIED')

    def test_wrong_stage_cannot_skip_or_repeat(self):
        for record,stage,e in ((self.intent,'APPLY',self.ea),(self.intent,'NONAPPLY',self.en),(self.reserve,'RESERVE',self.er),(self.apply,'RESERVE',self.er),(self.apply,'APPLY',self.ea)):
            with self.subTest(stage=stage),self.assertRaises(BoundaryError): fence._candidate_work_stage(record,BINDING,stage,e)
        with self.assertRaises(BoundaryError): fence._candidate_close(self.apply,BINDING)
        with self.assertRaises(BoundaryError): fence._candidate_terminal(self.reserve,BINDING,self.er)

    def test_postclose_mismatch_not_rebased(self):
        original=deepcopy(self.apply)
        for field,value in (('content_sha256','a'*64),('head_sha256','a'*64),('artifact_sha256','a'*64),('revision_or_count',2),('terminal_reference',dict(self.ea['terminal_reference'],logical_result_sha256='a'*64))):
            with self.subTest(field=field),self.assertRaises(BoundaryError): fence._candidate_terminal(self.apply,BINDING,dict(self.ea,**{field:value}))
        self.assertEqual(self.apply,original)

    def test_no_mutable_aliases_in_candidates(self):
        prior=deepcopy(self.apply); self.er['content_sha256']='0'*64; self.ea['terminal_reference']['key']='CMD_OTHER'
        self.assertEqual(self.apply,prior)
        terminal=fence._candidate_terminal(self.apply,BINDING,deepcopy(prior['pending_intent']['expected']))
        terminal['last_terminal']['terminal_reference']['key']='CMD_OTHER'
        self.assertEqual(self.apply,prior)

    def test_invalid_envelope_and_legacy_mix(self):
        for changes in ({'envelope_version':True},{'business_schema_version':2},{'record_seq':False},{'record_seq':2**63},{'epoch':-1},{'owner_instance':'BAD'},{'digest_format':'OPS_V1'},{'extra':0}):
            with self.subTest(changes=changes),self.assertRaises(BoundaryError): fence._check_record(dict(self.apply,**changes),BINDING)
        v1=_Binding('OPERATIONS',BINDING.pair_id,BINDING.descriptor_sha256,BINDING.logical_identity,2)
        old=legacy._initial_record(v1,{'content_sha256':'a'*64,'revision_or_count':0,'terminal':'INITIALIZED'})
        with self.assertRaises(BoundaryError): fence._check_record(old,BINDING)
        with self.assertRaises(BoundaryError): legacy._check_record(self.initial,v1)

    def test_invalid_pending_and_commitment(self):
        for changes in ({'scope':'CP01'},{'intent_sha256':'0'*64},{'expected':dict(self.ea,revision_or_count=True)},{'reserve_expected':dict(self.er,revision_or_count=1)},{'nonapply_basis':'COMMIT_ROLLBACK_CONFIRMED'},{'apply_expected':None}):
            r=deepcopy(self.apply); r['pending_intent'].update(changes)
            with self.subTest(changes=changes),self.assertRaises(BoundaryError): fence._check_record(r,BINDING)
        r=deepcopy(self.apply)
        for key in ('reserve_expected','apply_expected','nonapply_basis'): del r['pending_intent'][key]
        with self.assertRaises(BoundaryError): fence._check_record(r,BINDING)

    def test_invalid_reference(self):
        for changes in ({'scope':'CP01'},{'operation_id':'CP01-20261204-Q01-D001'},{'operation_id':'NV01-20261204-Q01-D0001'},{'operation_id':'NV01-20261203-Q01-D001'},{'operation_id':None},{'logical_result_sha256':None},{'key':'CMD_OTHER'}):
            e=deepcopy(self.ea); e['terminal_reference'].update(changes)
            with self.subTest(changes=changes),self.assertRaises(BoundaryError): fence._candidate_work_stage(self.reserve,BINDING,'APPLY',e)

    def test_counter_overflow(self):
        r=dict(self.open,record_seq=2**63-1)
        with self.assertRaises(BoundaryError): fence._candidate_close(r,BINDING)

    def test_malformed_bytes(self):
        raw=pb._canonical(self.apply,limit=legacy._LIMIT)
        for invalid in (b' '+raw, b'{"epoch":0,"epoch":0}', b'\xff', b'{"x":NaN}', b'\xef\xbb\xbf'+raw):
            with self.subTest(invalid=invalid[:30]),self.assertRaises(BoundaryError): fence._parse_record(invalid,BINDING)

    def test_artifact_intent_shape_but_no_stage_writer(self):
        execution='NV01-20261204-Q01-E01'; key=execution+':EVT_TEST'
        plan={'action':'ARTIFACT_LOG','args':{'execution':execution,'event_key':'EVT_TEST','method':'execution','args':[],'kwargs':{}}}
        r=fence._candidate_intent(self.open,BINDING,key=key,action='ARTIFACT_LOG',scope='NV01',canonical_intent=fmt._bytes(plan).decode())
        self.assertEqual(r['pending_intent']['stage'],'INTENT')
        with self.assertRaises(BoundaryError): fence._candidate_work_stage(r,BINDING,'RESERVE',self.er)

    def test_real_checked_publication_roundtrip(self):
        # Test-only isolated directory. This does not prove live owner/journal
        # publication, role lease, or COMMIT authority.
        with TemporaryDirectory() as temp:
            root=Path(temp); root_id=pb._check(root,True,private=True); path=root/'operations.fence.json'
            def check(): self.assertEqual(pb._check(root,True,private=True),root_id)
            old=None
            for record in (self.initial,self.open,self.intent,self.reserve,self.apply):
                identity=legacy._publish(path,record,root_id=root_id,check=check,previous=old)
                self.assertEqual(pb._check(path,False,private=True),identity)
                self.assertEqual(fence._parse_record(path.read_bytes(),BINDING),record); old=record
            self.assertEqual(set(p.name for p in root.iterdir()),{path.name})
            with self.assertRaisesRegex(BoundaryError,'PUBLICATION_STALE'):
                legacy._publish(path,self.intent,root_id=root_id,check=check,previous=self.reserve)
            self.assertEqual(fence._parse_record(path.read_bytes(),BINDING),self.apply)

    def test_failed_flush_no_terminal_claim(self):
        with TemporaryDirectory() as temp:
            root=Path(temp); root_id=pb._check(root,True,private=True); path=root/'operations.fence.json'
            def check(): self.assertEqual(pb._check(root,True,private=True),root_id)
            legacy._publish(path,self.reserve,root_id=root_id,check=check)
            with patch.object(pb,'_fsync_dir',side_effect=OSError('test flush failure')):
                with self.assertRaises(OSError): legacy._publish(path,self.apply,root_id=root_id,check=check,previous=self.reserve)
            # Publication may have replaced the record despite the exception.
            # Nothing in the codec gives this owner a successful terminal.
            self.assertEqual(fence._parse_record(path.read_bytes(),BINDING),self.apply)
            self.assertEqual(self.apply['last_terminal'],self.initial['last_terminal'])

    def test_c1_independent_map_to_golden_commitment(self):
        import sqlite3
        from datetime import date
        from logistics_core.database import _Sql
        from logistics_core import _ledger_transaction as tx
        from logistics_core._ledger_mutation import _inventory
        from logistics_core.workflow_store import WorkflowStore
        from logistics_core.identifiers import WorkKind
        con=sqlite3.connect(':memory:'); self.addCleanup(con.close)
        con.execute('PRAGMA foreign_keys=ON'); con.execute('BEGIN'); sql=_Sql(con,[])
        fmt._initialize_empty(sql,BINDING)
        rows=_inventory(sql); v=VECTORS['begin']; text=fmt._bytes(v['plan']).decode('ascii')
        stamp=next(r[3][3] for r in VECTORS['reserved']['records'] if r[:2]==['ROW','workflow_dispatches'])
        reserved,_=tx._reserve(sql,BINDING,('NV01','NV02'),rows,key='CMD_BEGIN',account='NV01',plan_text=text,stamp=stamp)
        er=fence._work_commitment(self.intent,BINDING,'RESERVE',reserved)
        self.assertEqual(er,self.er)
        record=fence._candidate_work_stage(self.intent,BINDING,'RESERVE',er)
        con.execute('SAVEPOINT reserve_fixture')
        class Capture(WorkflowStore):
            def _command(self,*args,**kw): return args[3]
        capture=Capture.__new__(Capture); a=v['plan']['args']
        transition=capture.begin('CMD_BEGIN',a['account'],date.fromisoformat(a['day']),WorkKind(a['kind']))
        stamp=next(r[3][10] for r in VECTORS['applied']['records'] if r[:2]==['ROW','operation_registry'])
        _,applied,_=tx._apply(sql,BINDING,('NV01','NV02'),reserved,key='CMD_BEGIN',plan_text=text,transition=transition,stamp=stamp)
        ea=fence._work_commitment(record,BINDING,'APPLY',applied)
        self.assertEqual(ea,self.ea)
        with self.assertRaises(BoundaryError): fence._work_commitment(record,BINDING,'APPLY',reserved)
        proposed=fence._candidate_work_stage(record,BINDING,'APPLY',ea)
        con.execute('ROLLBACK TO reserve_fixture'); con.execute('RELEASE reserve_fixture')
        after,_=tx._nonapply(sql,BINDING,('NV01','NV02'),reserved,key='CMD_BEGIN',plan_text=text,failure_code=fmt._bytes({'state':'NOT_APPLIED','nonapply_confirmed':True,'failure_stage':'WORK','error':'TEST','sqlite_code':None}).decode())
        en=fence._work_commitment(proposed,BINDING,'NONAPPLY',after)
        nonapply=fence._candidate_work_stage(proposed,BINDING,'NONAPPLY',en)
        self.assertEqual(nonapply['pending_intent']['apply_expected'],ea)
        self.assertEqual(nonapply['pending_intent']['reserve_expected'],er)
        self.assertEqual(en['head_sha256'],er['head_sha256'])
        # Fixture rollback tests expected map -> record bytes only, not original
        # _run ticket, commit attempt, or authority to transition in product.
