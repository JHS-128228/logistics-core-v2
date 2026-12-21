"""D2 validator-local reuse: synthetic data, never an external cache."""
import shutil
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from logistics_core import _persistent_history as ph, order_workflow as ow
from logistics_core import _persistent_runtime as pr
from logistics_core._db_boundary import BoundaryError
from logistics_core.identifiers import WorkKind
from logistics_core.operation_store import _canonical
from logistics_core.order_resolution import PlanningLimits
import test_data04_persistent_runtime as rt
from test_order_resolution import obs


class HistoryReuseTests(unittest.TestCase):
    def setUp(self):
        self.config=SimpleNamespace(intent={'identity':'MASTER'},contract_id=1)
        self.master=dict(identity='MASTER',generation=1,schema_version=3,revision_id=3)
        self.plan=_canonical(dict(master=self.master,contract={'contract_id':1}))
        self.coverage=_canonical(dict(master=dict(self.master,contract_id=1)))

    def sql(self,plans,coverage=None,config=None):
        domain=dict(shipments=[[None]*5+[p] for p in plans],order_coverage=[[None]*7+[self.coverage if coverage is None else coverage]])
        args={} if config is None else {'config':config}
        row=(_canonical({'action':'FINISH_QUERY_CYCLE','args':args}),_canonical({'before':{'order_domain':domain},'after':{'order_domain':domain}}))
        return SimpleNamespace(execute=lambda _:([row,row],0))

    def test_unique_text_parsed_once_but_all_distinct_plans_preserved(self):
        second=_canonical(dict(master=self.master,contract={'contract_id':1},other='distinct'))
        with patch.object(ph.json,'loads',wraps=ph.json.loads) as loads:
            self.assertEqual(ph._collect(self.sql([self.plan,self.plan,second]),self.config),{3:{self.plan,second,None}})
        for text in (self.plan,second,self.coverage):
            self.assertEqual(sum(c.args==(text,) for c in loads.call_args_list),1)

    def test_later_different_evidence_and_new_invocation_rejected(self):
        self.assertEqual(ph._collect(self.sql([self.plan]),self.config),{3:{self.plan,None}})
        wrong=_canonical(dict(master=dict(self.master,revision_id=-1),contract={'contract_id':1}))
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_MASTER_MISMATCH'):
            ph._collect(self.sql([self.plan,self.plan,wrong]),self.config)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_MASTER_MISMATCH'):
            ph._collect(self.sql([self.plan]),SimpleNamespace(intent={'identity':'OTHER'},contract_id=1))
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_REFERENCE_INVALID'):
            ph._collect(self.sql([self.plan],coverage='broken'),self.config)
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_CONFIG_MISMATCH'):
            ph._collect(self.sql([self.plan],config={'identity':'OTHER'}),self.config)


class ProjectionReuseTests(unittest.TestCase):
    def setUp(self):
        self.ref=pr._create_pair(('NV01','NV02'),contract_id=1,limits=PlanningLimits(20,100,100))
        self.addCleanup(shutil.rmtree,self.ref.path)
        self.master=pr._PersistentMasterManager(self.ref); self.n=0
        # Reuse existing synthetic fixture, not a parallel registration engine.
        rt.PersistentRuntimeTests.seed(self)

    def args(self):
        self.n+=1; return dict(change_id=f'TEST-{self.n}',actor_ref='TEST',reason='SYNTHETIC')

    def fixture(self,r):
        _,e=rt.begin(r,WorkKind.Q,'CMD_Q'); rt.query(r,e,'CMD_QUERY',(obs('A'),obs('B')),0)
        w,e=rt.begin(r,WorkKind.F,'CMD_CLOSE')
        targets=tuple(s[1] for s in rt.good(r.order_view('NV01'))['shipments'])
        rt.good(r.execute('freeze','CMD_FREEZE',e,targets,'EVIDENCE_FREEZE'))
        boxes=tuple(ow.MockBox('NV01',w,1,t,i,f'{j*10+i:010d}') for j,t in enumerate(targets) for i in range(1,4))
        rt.good(r.execute('finish_close','CMD_FINISH',e,'EVIDENCE_MOCK',mock_boxes=boxes))

    def test_actual_projection_reuses_only_exact_observations_and_scope(self):
        with pr._open_workflow(self.ref) as r:
            self.fixture(r); store=r._runtime._store
            def verify(sql):
                expected=ow.all_projection(sql)
                for _ in range(2):
                    with patch.object(ow,'_observation',wraps=ow._observation) as parse, patch.object(ow,'_one',wraps=ow._one) as lookup:
                        self.assertEqual(ow.validate_projection(sql,binding=store._persistent_binding),expected)
                    self.assertEqual(parse.call_count,2)
                    self.assertEqual(sum('SELECT scope_json FROM run_scope_revisions' in c.args[1] for c in lookup.call_args_list),1)
                    self.assertEqual(sum('SELECT state FROM close_runs' in c.args[1] for c in lookup.call_args_list),1)
                self.assertEqual(len(expected['mock_box_tracking']),6)
            rt.good(store._db._run(verify,read_only=True))

    def test_reused_observation_does_not_bypass_item_binding(self):
        with pr._open_workflow(self.ref) as r:
            self.fixture(r); store=r._runtime._store
            def verify(sql):
                data=ow.all_projection(sql); first,second=data['order_items']
                # Valid canonical text belonging to a different item.
                data['order_items']=[first,second[:3]+(first[3],second[4])]
                with patch.object(ow,'all_projection',return_value=data):
                    with self.assertRaisesRegex(BoundaryError,'ORDER_DOMAIN_EVIDENCE_MISMATCH'):
                        ow.validate_projection(sql,binding=store._persistent_binding)
                # The next invocation must not inherit any cached value.
                self.assertEqual(ow.validate_projection(sql,binding=store._persistent_binding),ow.all_projection(sql))
            rt.good(store._db._run(verify,read_only=True))
