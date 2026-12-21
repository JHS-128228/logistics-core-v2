"""Profile 2 candidate data/real checked-file tests, no persistent admission."""
from dataclasses import replace
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from logistics_core import _ledger_fence as lf, _ledger_v2 as fmt
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core._db_boundary import BoundaryError
from test_data04_ledger_v2_format import BINDING


class LimitFenceContractTests(unittest.TestCase):
    def setUp(self):
        self.binding=replace(BINDING,input_limit_version=2)
        self.open=lf._candidate_open(lf._initial_record(self.binding,'a'*64),self.binding,'4'*32)

    def plan(self,n):
        return dict(action='START_CLOSE',args=dict(account='NV01',day='2026-12-08',kind='P',
            targets=['TARGET_'+f'{i:048X}' for i in range(n)],coverage_execution='NV01-20261208-Q01-E01',
            evidence='EVIDENCE_TEST',config=dict(identity='a'*32,contract_id=1,
            limits=dict(deliveries=None,boxes_per_delivery=None,boxes_per_cohort=None))))

    def candidate(self,plan):
        return lf._candidate_intent(self.open,self.binding,key='CMD_START',action=plan['action'],scope='NV01',canonical_intent=fmt._bytes(plan).decode('ascii'))

    def test_explicit_binding_and_no_row_format_change(self):
        self.assertEqual(self.binding.row,BINDING.row)
        for version in (True,0,3,None):
            with self.subTest(version=version),self.assertRaises(BoundaryError):
                replace(BINDING,input_limit_version=version)
        self.assertEqual(lf._fence_limit(BINDING),pf._LIMIT)
        self.assertIsNone(lf._fence_limit(self.binding))

    def test_large_real_checked_file_roundtrip(self):
        # A synthetic intent (not a completed business command) that crosses both limits.
        plan=self.plan(80000)
        self.assertGreater(len(fmt._bytes(plan)),pf._LIMIT)
        candidate=self.candidate(plan)
        limit=lf._fence_limit(self.binding)
        raw=pb._canonical(candidate,limit=limit)
        self.assertGreater(len(raw),pf._LIMIT)
        with TemporaryDirectory() as td:
            root=Path(td); root_id=pb._check(root,True,private=True); path=root/'operations.fence.json'
            def check(): self.assertEqual(pb._check(root,True,private=True),root_id)
            pf._publish(path,self.open,root_id=root_id,check=check,limit=limit)
            identity=pf._publish(path,candidate,root_id=root_id,check=check,previous=self.open,limit=limit)
            actual=pb._read_bytes(path,limit=limit,expected=identity)
            self.assertEqual(actual,raw)
            self.assertEqual(lf._parse_record(actual,self.binding),candidate)
            self.assertEqual(lf._clone(candidate,binding=self.binding),candidate)
            self.assertTrue(lf._same(candidate,lf._parse_record(actual,self.binding),binding=self.binding))
            self.assertEqual(pf._digest(candidate,limit=limit),hashlib.sha256(actual).hexdigest())
            with self.assertRaises(BoundaryError): lf._parse_record(actual,BINDING)
            with self.assertRaises(BoundaryError): pf._publish(path,self.open,root_id=root_id,check=check,previous=self.open,limit=limit)
            # Tampered same-length file remains detectable by exact expected bytes.
            altered=bytearray(actual); pos=actual.index(b'TARGET_'); altered[pos+7]=ord('9')
            path.write_bytes(altered)
            with self.assertRaises(BoundaryError): lf._parse_record(pb._read_bytes(path,limit=limit,expected=identity),self.binding)

    def test_contract_and_structural_checks_remain(self):
        plan=self.plan(257)
        self.assertEqual(self.candidate(plan)['pending_intent']['intent'],plan)
        plan['args']['config']['limits']['deliveries']=256
        with self.assertRaises(BoundaryError): self.candidate(plan)
        plan=self.plan(1); plan['args']['targets']=['x'*4097]
        with self.assertRaises(BoundaryError): self.candidate(plan)
        # A bounded binding cannot opt in merely through the intent.
        with self.assertRaises(BoundaryError):
            lf._candidate_intent(self.open,BINDING,key='CMD_START',action='START_CLOSE',scope='NV01',canonical_intent=fmt._bytes(self.plan(1)).decode('ascii'))

    def test_reserve_apply_uses_same_profile(self):
        plan=self.plan(5000); intent=self.candidate(plan); p=intent['pending_intent']; prior=p['prior']
        reserve=dict(content_sha256='b'*64,revision_or_count=0,head_sha256='c'*64,artifact_sha256=prior['artifact_sha256'],terminal_reference=None)
        r=lf._candidate_work_stage(intent,self.binding,'RESERVE',reserve)
        ref=dict(key=p['key'],action=p['action'],scope=p['scope'],intent_sha256=p['intent_sha256'],operation_id='NV01-20261208-P01-D001',logical_result_sha256='d'*64)
        apply=dict(reserve,content_sha256='e'*64,revision_or_count=1,head_sha256='f'*64,terminal_reference=ref)
        a=lf._candidate_work_stage(r,self.binding,'APPLY',apply)
        terminal=lf._candidate_terminal(a,self.binding,apply)
        self.assertIsNone(terminal['pending_intent'])
        self.assertEqual(lf._candidate_close(terminal,self.binding)['state'],'CLEAN')
        with self.assertRaises(BoundaryError): lf._check_record(a,BINDING)

if __name__=='__main__': unittest.main()
