"""Explicit canonical launch configuration, no Python object transport."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_boundary as pb
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits
from logistics_core.identifiers import WorkKind
from test_data04_persistent_runtime import begin, good

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class OpenConfigTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.raw=pr._open_config(self.ref)
    def snapshot(self):
        return {str(p.relative_to(self.ref.path)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.ref.path.rglob('*') if p.is_file()}
    def edit(self,**values):
        v=json.loads(self.raw);v.update(values);return pb._canonical(v)
    def test_fresh_interpreter_reopens_and_reuses_history(self):
        with pr._open_workflow(self.ref) as r:
            begin(r,WorkKind.Q,'CMD_BOOT')
            expected=good(r.history('CMD_BOOT'))
        script='''import sys,json
from logistics_core import _persistent_runtime as p
ref=p._load_open_config(sys.stdin.buffer.read())
with p._open_workflow(ref) as r:
    result=r.history('CMD_BOOT')
    assert result.ok
    print(json.dumps(result.value,sort_keys=True))
'''
        result=subprocess.run([sys.executable,'-c',script],input=self.raw,capture_output=True,timeout=60,check=True)
        self.assertEqual(json.loads(result.stdout),json.loads(json.dumps(expected)))
    def test_load_is_not_authority_or_write(self):
        before=self.snapshot()
        with patch('logistics_core.database.DisposableDatabase._run',side_effect=AssertionError('SQL forbidden')):
            ref=pr._load_open_config(self.raw)
        self.assertEqual(ref,self.ref);self.assertEqual(before,self.snapshot())
    def test_bad_paths_rejected_before_filesystem_access(self):
        for name in ('../CompanyData','/tmp/'+self.ref.path.name,'logistics-core04-capture-abcdefgh',self.ref.path.name+'/'):
            with self.subTest(name=name),patch.object(pb,'_parent',side_effect=AssertionError('filesystem')):
                with self.assertRaises(BoundaryError):pr._load_open_config(self.edit(root_name=name))
    def test_invalid_canonical_and_identity(self):
        for raw in (self.raw+b' ',b'{"version":1,"version":1}',b'x'*8193,self.edit(root_id=[True,1]),self.edit(version=True),self.edit(extra=1)):
            with self.subTest(raw=raw[:40]),self.assertRaises(BoundaryError):pr._load_open_config(raw)
    def test_stale_descriptor_and_pair_identity(self):
        before=self.snapshot()
        for raw in (self.edit(descriptor_sha256='0'*64),self.edit(pair_id='0'*32),self.edit(ready_id=[1,1])):
            with self.subTest(raw=raw[:40]),self.assertRaises(BoundaryError):pr._load_open_config(raw)
        self.assertEqual(before,self.snapshot())
    def test_no_ready_no_creation(self):
        (self.ref.path/'ready.json').unlink(); before=self.snapshot()
        with self.assertRaises((BoundaryError,FileNotFoundError)):pr._load_open_config(self.raw)
        self.assertEqual(before,self.snapshot())
    def test_dirty_cannot_grant_owner(self):
        with self.assertRaisesRegex(RuntimeError,'simulated'):
            with pr._open_workflow(self.ref):raise RuntimeError('simulated')
        before=self.snapshot();ref=pr._load_open_config(self.raw)
        with self.assertRaisesRegex(BoundaryError,'DIRTY_RESTART'):
            with pr._open_workflow(ref):pass
        self.assertEqual(before,self.snapshot())
    def test_descriptor_same_bytes_replacement_denied(self):
        p=self.ref.path/'descriptor.json'; replacement=p.with_suffix('.copy')
        replacement.write_bytes(p.read_bytes());replacement.chmod(0o600);os.replace(replacement,p)
        with self.assertRaisesRegex(BoundaryError,'DESCRIPTOR_FILE_CHANGED'):pr._load_open_config(self.raw)
