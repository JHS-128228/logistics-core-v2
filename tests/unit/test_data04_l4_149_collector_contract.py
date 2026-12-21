"""Valid synthetic collector inputs; no claim of whole-ledger validity."""
from types import SimpleNamespace
import unittest
from logistics_core import _persistent_history as h
from logistics_core._db_boundary import BoundaryError
from logistics_core.operation_store import _canonical


def master(revision):
    return dict(identity='SYNTHETIC',generation=1,schema_version=3,revision_id=revision)


def plan(revision,reason=None):
    return _canonical(dict(master=master(revision),contract={'contract_id':1},plan={'reason':reason},label='합성 품목'))


def coverage(revision):
    return _canonical({'master':dict(master(revision),contract_id=1)})


def domain(plans,revisions,reason='OPEN'):
    return {'order_domain':{'shipments':[[None,None,None,None,reason,p] for p in plans],
                           'order_coverage':[[None]*7+[coverage(r)] for r in revisions]}}


def record(before,after,args=None):
    return _canonical({'action':'FINISH_QUERY_CYCLE','args':args or {}}),_canonical(dict(before=before,after=after))


def collect(rows,profile=2,identity='SYNTHETIC'):
    cfg=SimpleNamespace(intent={'identity':identity},contract_id=1,input_limit_version=profile)
    sql=SimpleNamespace(execute=lambda _: (rows,0))
    return h._collect(sql,cfg)


class CollectorContractTests(unittest.TestCase):
    def test_overwritten_plan_multirevision_unicode_and_no_plan(self):
        a,b=plan(3),plan(4)
        first=record(domain([],[]),domain([a],[3]))
        second=record(domain([a],[3]),domain([b],[3,4,5]))
        expected={3:{a,None},4:{b,None},5:{None}}
        for version in (1,2):
            self.assertEqual(collect([first,second,second],version),expected)
        # A separate invocation must not retain references from previous calls.
        self.assertEqual(collect([record(domain([],[]),domain([],[6]))]),{6:{None}})

    def test_profile2_forbids_old_limit_dispositions_but_profile1_preserved(self):
        for reason in ('COHORT_LIMIT','SYNTHETIC_BOX_LIMIT'):
            row=record(domain([],[]),domain([None],[3],reason=reason))
            self.assertEqual(collect([row],1),{3:{None}})
            with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_COHORT_MISMATCH'):
                collect([row],2)
        text=plan(3,'SYNTHETIC_BOX_LIMIT')
        row=record(domain([],[]),domain([text],[3]))
        self.assertEqual(collect([row],1),{3:{text,None}})
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_COHORT_MISMATCH'):
            collect([row],2)

    def test_config_and_master_mismatch(self):
        row=record(domain([],[]),domain([plan(3)],[3]),{'config':{'identity':'OTHER'}})
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_CONFIG_MISMATCH'):
            collect([row])
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_MASTER_MISMATCH'):
            collect([record(domain([],[]),domain([plan(3)],[3]))],identity='OTHER')

    def test_late_invalid_reference_and_stream_exception(self):
        first=record(domain([],[]),domain([plan(3)],[3]))
        bad=record(domain([],[]),domain(['broken'],[]))
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_REFERENCE_INVALID'):
            collect([first,bad])
        def stream():
            yield first
            raise ValueError('synthetic late failure')
        with self.assertRaisesRegex(BoundaryError,'PERSISTENT_HISTORICAL_REFERENCE_INVALID'):
            collect(stream())
