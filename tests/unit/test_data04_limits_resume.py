"""D2 bounded command admission and real frozen Run restart, synthetic only."""
from dataclasses import asdict, replace
import shutil
import sys
import unittest
from unittest.mock import patch
from logistics_core import _persistent_runtime as pr, _persistent_fence as pf, _persistent_boundary as pb
from logistics_core.operation_store import _canonical
from logistics_core.order_resolution import PlanningLimits
from logistics_core.order_workflow import QueryBatch, MockBox
from logistics_core.identifiers import WorkKind
from test_order_resolution import obs
from test_data04_persistent_runtime import begin, query, good
import test_data04_persistent_runtime as helpers

class BoundedPayloadTests(unittest.TestCase):
    def test_exact_ascii_canonical_size(self):
        for value in (None, True, -12, '한😀\\\"', {'x': [1, '한', None]}, asdict(obs())):
            self.assertEqual(pr._validate_payload(value),len(_canonical(value).encode('utf-8')))
        self.assertEqual(pr._validate_payload(obs()),len(_canonical(asdict(obs())).encode('utf-8')))

    def test_utf8_field_and_signed_integer(self):
        self.assertGreater(pr._validate_payload('한'*1365),0)
        for value in ('한'*1366, '\ud800', 2**63, -2**63-1):
            with self.subTest(value_type=type(value)), self.assertRaises(ValueError): pr._validate_payload(value)

    def test_aggregate_limit_before_full_serialization(self):
        with patch.object(pr,'_canonical', wraps=pr._canonical) as encode:
            with self.assertRaisesRegex(ValueError,'COMMAND_INPUT_LIMIT'):
                pr._validate_payload(['x'*4096]*513)
            self.assertTrue(all(type(c.args[0]) is str for c in encode.call_args_list))

    def test_exact_command_byte_boundary(self):
        prefix=['x'*4096]*511
        last_size=pf._INTENT_LIMIT-(2+511+511*4098+2)
        self.assertTrue(0<=last_size<=4096)
        self.assertEqual(pr._validate_payload(prefix+['x'*last_size]),pf._INTENT_LIMIT)
        with self.assertRaisesRegex(ValueError,'COMMAND_INPUT_LIMIT'):
            pr._validate_payload(prefix+['x'*(last_size+1)])

    def test_observation_escaped_size(self):
        v='\x01'*4096
        o=replace(obs(),order_key=v,object_ref=v)
        with self.assertRaisesRegex(ValueError,'OBSERVATION_LIMIT'): pr._validate_payload(o)

@unittest.skipUnless(sys.platform=='linux','native Linux publication candidate only')
class PersistentAdmissionResumeTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01',),contract_id=1,limits=PlanningLimits(256,4096,4096))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
    args=helpers.PersistentRuntimeTests.args
    seed=helpers.PersistentRuntimeTests.seed
    fence=helpers.PersistentRuntimeTests.fence

    def test_oversized_observation_no_command_change(self):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q'); before=self.fence('OPERATIONS')
            value='\x01'*4096; o=replace(obs('A'),order_key=value,object_ref=value)
            with self.assertRaisesRegex(ValueError,'OBSERVATION_LIMIT'):
                query(r,e,'CMD_BAD',(o,),0)
            self.assertEqual(self.fence('OPERATIONS'),before)
            query(r,e,'CMD_OK',(obs('A'),),0)
            self.assertEqual(len(good(r.order_view('NV01'))['shipments']),1)

    def test_aggregate_query_rejected_without_dispatch(self):
        self.seed()
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q'); before=self.fence('OPERATIONS')
            items=tuple(replace(obs(f'A{i}'),code='\x01'*4096) for i in range(90))
            self.assertLess(pr._validate_payload(items[0]),32*1024)
            with self.assertRaisesRegex(ValueError,'COMMAND_INPUT_LIMIT'):
                query(r,e,'CMD_BAD',items,0)
            self.assertEqual(self.fence('OPERATIONS'),before)
            query(r,e,'CMD_OK',(obs('A'),),0)

    def test_master_identifier_rejected_without_dirty_intent(self):
        before=self.fence('MASTER')
        with self.assertRaisesRegex(ValueError,'IDENTIFIER_LIMIT'):
            self.master.execute('register_item',item_name='ITEM',base_unit='팩',manufacturer_box_qty=4,change_id='X'*1025,actor_ref='TEST',reason='SYNTHETIC')
        self.assertEqual(self.fence('MASTER'),before)

    def test_frozen_run_pause_close_reopen_resume(self):
        self.seed()
        config=pr._open_config(self.ref)
        with pr._open_workflow(self.ref) as r:
            _,e=begin(r,WorkKind.Q,'CMD_Q'); query(r,e,'CMD_QUERY',(obs('A'),),0)
            w,e=begin(r,WorkKind.F,'CMD_F'); target=good(r.order_view('NV01'))['shipments'][0][1]
            good(r.execute('freeze','CMD_FREEZE',e,(target,),'EVIDENCE_FREEZE'))
            good(r.execute('pause','CMD_PAUSE',e,'EVIDENCE_PAUSE'))
            prior=good(r.order_view('NV01'))
            self.assertEqual(prior['shipments'][0][3],'FROZEN')
        with pr._open_workflow(pr._load_open_config(config)) as r:
            self.assertEqual(good(r.order_view('NV01')),prior)
            resumed=good(r.execute('resume','CMD_RESUME',w))
            e2=resumed['after']['attempts'][-1][0]
            self.assertNotEqual(e,e2); self.assertEqual(resumed['work'],w)
            good(r.execute('finish_close','CMD_FINISH',e2,'EVIDENCE_MOCK',mock_boxes=tuple(MockBox('NV01',w,1,target,i,f'{i:010d}') for i in range(1,4))))
            self.assertEqual(good(r.order_view('NV01'))['shipments'][0][3],'MOCK_COMPLETED')
