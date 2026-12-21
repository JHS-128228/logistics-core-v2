"""R4-D1: product fresh CREATE and launch reference only, not authority OPEN."""
import hashlib
import json
import shutil
import subprocess
import sys
import unittest
from unittest.mock import patch

from logistics_core import _persistent_runtime as pr, _persistent_pair as pp
from logistics_core import _persistent_boundary as pb, _persistent_fence as pf
from logistics_core import _ledger_v2 as fmt, _ledger_fence as lf
from logistics_core._db_boundary import BoundaryError
from logistics_core.order_resolution import PlanningLimits


@unittest.skipUnless(sys.platform=='linux','R4-D1 Linux candidate')
class LedgerCreationTests(unittest.TestCase):
    def create(self,version=2):
        factory=pr._create_pair_v2 if version==2 else pr._create_pair
        ref=factory(('NV02','NV01'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,ref.path)
        return ref

    def snapshot(self,ref):
        return {str(p.relative_to(ref.path)):hashlib.sha256(p.read_bytes()).hexdigest()
                for p in ref.path.rglob('*') if p.is_file()}

    def test_actual_factory_exact_initial_schema_and_records(self):
        ref=self.create(); p=ref.prepared
        self.assertIs(type(p),pp._PreparedPairV2)
        d=pb._read_file(ref.path/pp._DESCRIPTOR)
        self.assertEqual((d['descriptor_version'],d['master']['business_schema_version'],d['operations']['business_schema_version']),(2,3,4))
        self.assertEqual(d['accounts'],['NV01','NV02'])
        self.assertEqual(pp._digest(pb._canonical(d)),p.descriptor_sha256)
        self.assertEqual(pb._read_file(ref.path/pr._READY),pr._ready_record(p))
        inv=pr._AttachedInventory(ref,'OPERATIONS')
        with pr._hold_inventory(inv):
            db=pp._database(inv,pp._OPS)
            observed=pp._good(db._run(lambda s:fmt._physical_snapshot(s,inv.binding),read_only=True))
            self.assertEqual(observed[2],p.operations_digest)
            self.assertEqual(observed[3],(0,)*10+(1,0,0,0)+(0,)*7+(1,))
            self.assertEqual(pb._read_file(ref.path/pf._NAMES['OPERATIONS']),lf._initial_record(inv.binding,p.operations_digest))
        with pr._hold_inventory(pr._AttachedInventory(ref,'MASTER')) as inv:
            owner=pr._attach_master(inv)
            self.assertEqual(pr._master_evidence(owner)['content_sha256'],p.master_digest)
        self.assertEqual(list((ref.path/pp._ARTIFACTS/pp._DATA).iterdir()),[])

    def test_factory_created_db_reuses_existing_private_owner(self):
        from datetime import date
        from logistics_core.identifiers import WorkKind
        import test_data04_ledger_v2_managed_work as managed
        self.ref=self.create()
        # Reuse the existing private owner test harness, not product OPEN.
        with managed.ManagedWorkTests.owner(self) as (owner,store):
            result=store.begin('CMD_FACTORY','NV01',date(2026,12,4),WorkKind.Q)
            self.assertTrue(result.ok,result)
            again=store.begin('CMD_FACTORY','NV01',date(2026,12,4),WorkKind.Q)
            self.assertTrue(again.ok,again); self.assertTrue(again.existing)
            self.assertEqual(result.value,again.value)
            terminal=pb._read_file(self.ref.path/pf._NAMES['OPERATIONS'])
            self.assertEqual(terminal['last_terminal']['terminal'],'APPLIED')
            self.assertFalse(owner.failed)

    def test_config_roundtrip_no_sql_no_writes_or_authority(self):
        ref=self.create(); before=self.snapshot(ref); raw=pr._open_config(ref)
        self.assertEqual(len(json.loads(raw)),17)
        with patch('logistics_core.database.DisposableDatabase._run',side_effect=AssertionError('SQL forbidden')):
            self.assertEqual(pr._load_open_config(raw),ref)
        self.assertEqual(before,self.snapshot(ref))

    def test_fresh_interpreter_restores_reference_only(self):
        ref=self.create(); raw=pr._open_config(ref); before=self.snapshot(ref)
        script='''import sys
from logistics_core import _persistent_runtime as p
from unittest.mock import patch
with patch('logistics_core.database.DisposableDatabase._run',side_effect=AssertionError('SQL forbidden')):
    ref=p._load_open_config(sys.stdin.buffer.read())
    sys.stdout.buffer.write(p._open_config(ref))
'''
        result=subprocess.run([sys.executable,'-c',script],input=raw,capture_output=True,timeout=30,check=True)
        self.assertEqual(result.stdout,raw); self.assertEqual(self.snapshot(ref),before)

    def test_invalid_and_mixed_configs_no_sql(self):
        ref=self.create(); raw=pr._open_config(ref); value=json.loads(raw); before=self.snapshot(ref)
        cases=[raw+b' ',b'{"version":2,"version":2}',b'x'*8193]
        for changes in ({'version':True},{'version':1},{'version':3},{'descriptor_version':True},
                        {'operations_schema_version':2},{'operations_schema_version':4.0},
                        {'operations_digest_format':'OPS_SCHEMA2_V1'},{'initial_artifact_sha256':'0'*64},
                        {'root_name':'../CompanyData'},{'root_id':[True,2]},{'extra':None},
                        {'operations_digest':'0'*64},{'master_digest':'0'*64},{'descriptor_sha256':'0'*64}):
            cases.append(pb._canonical(dict(value,**changes)))
        for key in value:
            cases.append(pb._canonical({k:v for k,v in value.items() if k!=key}))
        with patch('logistics_core.database.DisposableDatabase._run',side_effect=AssertionError('SQL forbidden')):
            for case in cases:
                with self.subTest(case=case[:100]),self.assertRaises(BoundaryError):pr._load_open_config(case)
        self.assertEqual(self.snapshot(ref),before)

    def test_v1_unchanged_and_no_cross_version_fallback(self):
        v1=self.create(1); v2=self.create(); a=json.loads(pr._open_config(v1)); b=json.loads(pr._open_config(v2))
        self.assertEqual(len(a),13); self.assertEqual(pr._load_open_config(pb._canonical(a)),v1)
        extras=set(b)-set(a)
        for bad in (dict(a,version=2,**{k:b[k] for k in extras}),
                    dict({k:v for k,v in b.items() if k not in extras},version=1)):
            with self.assertRaises(BoundaryError):pr._load_open_config(pb._canonical(bad))

    def test_missing_ready_never_recreates(self):
        ref=self.create(); raw=pr._open_config(ref); (ref.path/pr._READY).unlink(); before=self.snapshot(ref)
        with self.assertRaises((BoundaryError,FileNotFoundError)):pr._load_open_config(raw)
        self.assertEqual(self.snapshot(ref),before)

    def test_nonempty_initial_ops_never_publishes_ready(self):
        original=fmt._initialize_empty; roots=[]; create=pb._create_bootstrap
        def track():
            b=create(); roots.append(b.path); self.addCleanup(shutil.rmtree,b.path); return b
        def nonempty(sql,binding):
            result=original(sql,binding)
            sql.execute('INSERT INTO seller_accounts VALUES(?)',('NV01',))
            return result
        with patch.object(pb,'_create_bootstrap',side_effect=track),patch.object(fmt,'_initialize_empty',side_effect=nonempty):
            with self.assertRaises(BoundaryError):pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.assertEqual(len(roots),1); root=roots[0]
        self.assertFalse((root/pr._READY).exists()); self.assertTrue((root/pb._INITIAL).exists())
        self.assertFalse((root/pf._NAMES['OPERATIONS']).exists())

    def test_nonempty_initial_master_never_publishes_ready(self):
        from logistics_core.product_master import SyntheticProductMaster
        original=SyntheticProductMaster.initialize; roots=[]; create=pb._create_bootstrap
        def track():
            b=create(); roots.append(b.path); self.addCleanup(shutil.rmtree,b.path); return b
        def nonempty(owner):
            result=original(owner)
            pp._good(owner.register_item(item_name='SYN EXTRA',base_unit='팩',manufacturer_box_qty=4,
                        change_id='INIT-INJECT',actor_ref='TEST',reason='SYNTHETIC'))
            return result
        with patch.object(pb,'_create_bootstrap',side_effect=track),patch.object(SyntheticProductMaster,'initialize',nonempty):
            with self.assertRaises(BoundaryError):pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.assertEqual(len(roots),1); root=roots[0]
        self.assertFalse((root/pr._READY).exists()); self.assertTrue((root/pb._INITIAL).exists())
        self.assertFalse((root/pf._NAMES['MASTER']).exists())

    def test_ready_publication_failure_preserves_initialization(self):
        roots=[]; create=pb._create_bootstrap; publish=pf._publish
        def track():
            b=create(); roots.append(b.path); self.addCleanup(shutil.rmtree,b.path); return b
        def fail(path,*args,**kwargs):
            if path.name==pr._READY: raise BoundaryError('INJECTED_READY_FAILURE')
            return publish(path,*args,**kwargs)
        with patch.object(pb,'_create_bootstrap',side_effect=track),patch.object(pf,'_publish',side_effect=fail):
            with self.assertRaisesRegex(BoundaryError,'INJECTED_READY_FAILURE'):
                pr._create_pair_v2(('NV01',),contract_id=1,limits=PlanningLimits(20,100,100))
        self.assertEqual(len(roots),1); root=roots[0]
        self.assertFalse((root/pr._READY).exists()); self.assertTrue((root/pp._DESCRIPTOR).exists())
        self.assertTrue((root/pf._NAMES['OPERATIONS']).exists())
