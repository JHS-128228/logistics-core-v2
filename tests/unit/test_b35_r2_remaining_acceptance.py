"""Post-F01-audit residual checks, current default DISPATCH, synthetic only.
Expected results from CS03/07/09/11; no policy or product mutation.
Notice meaning at resolver boundary is not a GUI notification test.
"""
import copy
import json
import unittest
from logistics_core import _channel_acquisition as ac, _persistent_runtime as pr, order_workflow as flow
from logistics_core.order_resolution import resolve_observation, PriorDelivery
from logistics_core._claim_stage_context import domain_context_index
from logistics_core.identifiers import WorkKind
from test_b35_r2_dispatch_conflict import ManagedDispatch as Fixture, ordinary
from test_b35_claim_stage_r2_evidence import row
from test_b35_ordinary_external import nv_shipped
from test_order_resolution import obs

class NoticeContract(unittest.TestCase):
    def test_important_notification_semantics_only(self):
        for confirmation,claim,remaining,expected in (
            ('NO','PENDING',10,('HOLD',False)),
            ('YES','PENDING',10,('HOLD',True)),
            ('YES','PARTIAL_COMPLETED',7,('HOLD',True)),
            ('YES','FULL_COMPLETED',0,('HOLD',True)),
            ('NO','FULL_COMPLETED',0,('EXCLUDE',False)),
        ):
            with self.subTest(confirmation=confirmation,claim=claim):
                d=resolve_observation(obs(confirmation=confirmation,claim=claim,remaining_quantity=remaining))
                self.assertEqual((d.action,d.important),expected)
        d=resolve_observation(obs(status='SHIPPED',confirmation='YES',claim='PENDING'))
        self.assertEqual((d.action,d.important),('RECONCILE',False))

class RemainingManaged(unittest.TestCase):
    setUp=Fixture.setUp
    good=Fixture.good
    domain=Fixture.domain
    shipment=Fixture.shipment
    start=Fixture.start
    query=Fixture.query
    states=Fixture.states
    context=Fixture.context
    close=Fixture.close

    def test_release_and_new_quantity_reconfirm_cannot_reclassify_post_confirmation_claim(self):
        self.assertEqual(ac._NV_SCHEMA7_DEFAULT_POLICY,ac._NV_DISPATCH_POLICY)
        first=row();neighbor=ordinary('3102',qty=5)
        # New receipt of 2 after the original 09:00 KST confirmation.
        newer=row(receipt='88002',qty=2,confirmed=False,requested='2026-11-20T01:00:00+00:00',completed='2026-11-20T01:30:00+00:00')
        newer['productOrder']['remainQuantity']=9
        newer['completedClaims'].append(copy.deepcopy(first['completedClaims'][0]))
        renewed=copy.deepcopy(newer)
        renewed['productOrder'].update(placeOrderStatus='OK',placeOrderDate='2026-11-21T00:00:00+00:00')
        with pr._open_workflow(self.ref) as r:
            self.query(r,[first,neighbor]);before=self.domain(r)
            confirmed=next(i[4] for i in before['order_items'] if i[1]=='3101')
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            q,_=self.query(r,[newer,neighbor],[[newer]],offset=30)
            self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            self.assertFalse(self.start(r,q,'3101','REL_QTY_P').ok)
            q,_=self.query(r,[renewed,neighbor],[[renewed]],offset=60)
            self.assertEqual(self.states(r),{'3101':'HELD','3102':'OPEN'})
            d=self.domain(r);current=next(i for i in d['order_items'] if i[1]=='3101')
            self.assertEqual(current[4],confirmed)
            c=self.context(r);self.assertEqual(c['earliest_confirmed_at'],'2026-11-20T00:00:00+00:00')
            self.assertEqual(c['stage'],'UNRESOLVED')
            self.assertEqual(c['evidence']['current_claim_id'],'88002')
            self.assertEqual(c['evidence']['remaining_quantity'],9)
            o=flow._observation(current[3]);old=flow._observation(confirmed)
            decision=resolve_observation(o,PriorDelivery(old,'OPEN'),claim_context=domain_context_index(d))
            self.assertEqual((decision.action,decision.important),('HOLD',True))
            self.assertFalse(self.start(r,q,'3101','REL_QTY_F',WorkKind.F).ok)
            end=self.close(r,q,'3102','REL_QTY_NEIGHBOR',WorkKind.P,2)
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),2)
            self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_release_with_related_history_and_timezone_equivalence_closes_normally(self):
        pre=row(receipt='88000',qty=5,confirmed=False)
        pre['productOrder']['remainQuantity']=14
        first=row(qty=3);neighbor=ordinary('3102',qty=5)
        released=row(qty=3,confirmed=False,requested='2026-11-19T23:00:00+00:00',completed=None)
        renewed=row(qty=3,requested='2026-11-19T23:00:00+00:00',completed='2026-11-19T23:30:00+00:00')
        renewed['productOrder']['placeOrderDate']='2026-11-21T00:00:00+00:00'
        with pr._open_workflow(self.ref) as r:
            self.query(r,[pre,neighbor]);q,calls=self.query(r,[first,neighbor],offset=30)
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))])
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            q,calls=self.query(r,[released,neighbor],offset=60)
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))])
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            self.assertEqual(self.context(r)['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS')
            q,calls=self.query(r,[renewed,neighbor],offset=90)
            self.assertEqual(calls,[('NV_DETAILS',('3101','3102'))])
            c=self.context(r);self.assertEqual(c['stage'],'COMPLETE_BEFORE_KNOWN_CONFIRMATIONS')
            self.assertEqual(c['earliest_confirmed_at'],'2026-11-20T00:00:00+00:00')
            self.assertEqual({k:v['record']['quantity'] for k,v in c['related_claims'].items()},{'88000':5,'88001':3})
            self.assertEqual(self.states(r),{'3101':'OPEN','3102':'OPEN'})
            end=self.close(r,q,'3101','RELEASE_TIME_P',WorkKind.P,3)
            self.assertEqual(end['after']['session'][0][3],'OPEN')
            end=self.close(r,q,'3102','RELEASE_TIME_F',WorkKind.F,2)
            self.assertEqual(end['after']['session'][0][3],'CLOSED')
            d=self.domain(r);self.assertEqual(len(d['mock_box_tracking']),5)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_shipped_with_completed_partial_is_not_ordinary_release_or_mock_dispatch(self):
        # A genuine current shipping status plus claim history is not the
        # ordinary no-claim external reconciliation contract. Never redispatch.
        x=row();x['productOrder']['productOrderStatus']='DELIVERING'
        x['delivery']=nv_shipped('3101')['delivery'];neighbor=ordinary('3102',qty=5)
        with pr._open_workflow(self.ref) as r:
            q,calls=self.query(r,[x,neighbor],[[x]])
            d=self.domain(r);protected=self.shipment(r,'3101')
            self.assertEqual(protected[4:6],('RECONCILE','EXTERNAL_SHIPMENT_OBSERVED'))
            self.assertTrue(any(flow._observation(v[4]).status=='SHIPPED' for v in d['order_observations'] if v[3]=='3101'))
            self.assertFalse(self.start(r,q,'3101','SHIPPED_CLAIM_P').ok)
            self.assertFalse(self.start(r,q,'3101','SHIPPED_CLAIM_F',WorkKind.F).ok)
            self.assertFalse(d['mock_box_tracking'])
            end=self.close(r,q,'3102','SHIPPED_CLAIM_NEIGHBOR',WorkKind.F,2)
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
            self.assertEqual(len(d['mock_box_tracking']),2)
            self.assertEqual(self.shipment(r,'3101'),protected)
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)

    def test_mixed_confirmed_and_current_claim_context_rehashed_ledger_rejected(self):
        from logistics_core import _ledger_replay as replay, _ledger_v2 as fmt
        from logistics_core.operation_store import _canonical
        from logistics_core._db_boundary import BoundaryError
        with pr._open_workflow(self.ref) as r:
            first=row();neighbor=ordinary('3102',qty=5)
            self.query(r,[first,neighbor]);before=self.domain(r);old_context=self.context(r)
            current=row(receipt='88002',requested='2026-11-20T10:00:00+09:00',completed='2026-11-20T10:30:00+09:00')
            q,_=self.query(r,[current,neighbor],offset=30)
            d=self.domain(r);new_context=self.context(r)
            i=next(x for x in d['order_items'] if x[1]=='3101');confirmed=flow._observation(i[4]);latest=flow._observation(i[3])
            self.assertEqual((confirmed.facts,confirmed.version),(latest.facts,latest.version));self.assertNotEqual(confirmed.occurrence,latest.occurrence)
            self.assertEqual((old_context['stage'],new_context['stage']),('COMPLETE_BEFORE_KNOWN_CONFIRMATIONS','UNRESOLVED'))
            self.assertEqual(tuple(old_context['occurrence']),confirmed.occurrence)
            self.assertEqual(tuple(new_context['occurrence']),latest.occurrence)
            self.assertEqual(resolve_observation(latest,PriorDelivery(confirmed,'OPEN'),claim_context=domain_context_index(d)).important,True)
            registry=list(r._guard.rows['operation_registry'].values());audits=sorted(r._guard.rows['audit_trail'].values(),key=lambda a:a[0]);binding=r._guard.fence.binding
            logical,audit=list(replay._logical_records(registry,audits,binding,('CP01','NV01')))[-1]
            body=json.loads(logical[11]);row0=next(x for x in registry if x[0]==logical[0]);event=json.loads(row0[11])
            change=next(x for x in event['changes'] if x['table']=='order_coverage')
            forged=copy.deepcopy(body);ev=copy.deepcopy(event);ar=list(audits[-1]);rr=list(row0)
            cov=next(x for x in forged['after']['order_domain']['order_coverage'] if x[:2]==change['after'][:2]);detail=json.loads(cov[7])
            idx=next(j for j,x in enumerate(detail['claim_stage_context']) if x['evidence']['item_key']=='3101')
            # Transplant an older *genuine* eligible context onto the newer
            # same-facts occurrence; recompute all ledger/audit hashes.
            transplant=copy.deepcopy(old_context);transplant['occurrence']=new_context['occurrence'];transplant['received_at']=new_context['received_at']
            detail['claim_stage_context'][idx]=transplant;cov[7]=_canonical(detail)
            next(x for x in ev['changes'] if x['table']=='order_coverage')['after']=cov
            ev['logical_result_sha256']=fmt._hash(forged);rr[11]=_canonical(ev);rr[12]=fmt._hash(ev)
            ar[5]=replay._audit_ref(ev,'BEFORE',forged['before']);ar[6]=replay._audit_ref(ev,'AFTER',forged['after'])
            altered=[tuple(rr) if x[0]==rr[0] else x for x in registry]
            self.assertEqual(fmt._chain(altered,binding)[0],len(registry))
            with self.assertRaisesRegex(BoundaryError,'SCHEMA6_QUERY_LEDGER_SEMANTICS'):
                list(replay._logical_records(altered,[*audits[:-1],tuple(ar)],binding,('CP01','NV01')))
            self.assertFalse(self.start(r,q,'3101','MIXED_FORGE_F',WorkKind.F).ok)
            end=self.close(r,q,'3102','MIXED_FORGE_NEIGHBOR',WorkKind.F,2)
            self.assertEqual(end['after']['session'][0][3],'OPEN');d=self.domain(r)
            self.assertEqual(next(x[4] for x in d['order_items'] if x[1]=='3101'),i[4]);self.assertEqual(len(d['mock_box_tracking']),2)
            self.assertTrue(all(x in d['order_coverage'] for x in before['order_coverage']))
        with pr._open_workflow(self.ref) as r:self.assertEqual(self.domain(r),d)
