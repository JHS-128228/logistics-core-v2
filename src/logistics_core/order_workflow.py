"""D5-B: normal synthetic Naver order domain inside the managed Workflow.

No API, operational paths, actual issuance, or external delivery assertion.
Only the existing command transaction may call these domain transitions.
"""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import date
import json
from functools import lru_cache
import sqlite3

from ._db_boundary import BoundaryError
from .identifiers import parse_identifier
from .operation_store import _canonical, _digest
from .order_resolution import (Observation, PriorDelivery, PlanningLimits, DeliveryComposition,
                               plan_cohort, representative_tracking_number, resolve_observation,
                               _validate_observation, _frozen_fact_decision, _validate_limit_contract)
from .product_master import ProductMasterRepository, MasterSnapshot, _int, _text, _TEST_BATCH

# Restricted synthetic materialization bound, NOT the operational workload limit.
_TEST_MOCK_BOXES = 4096

# Account-scoped, ordinary product order == shipment. Composite FKs prevent
# cross-account and wrong-item assignment; no such global constraint on future
# channel/combined-delivery schemas is implied.
ORDER_DDL = (
    'CREATE UNIQUE INDEX order_work_account ON work_executions(work,account)',
    '''CREATE TABLE orders(account TEXT NOT NULL REFERENCES seller_accounts,
        order_key TEXT NOT NULL, PRIMARY KEY(account,order_key)) STRICT''',
    '''CREATE TABLE order_items(account TEXT NOT NULL, item_key TEXT NOT NULL,
        order_key TEXT NOT NULL, latest_json TEXT NOT NULL, confirmed_json TEXT,
        PRIMARY KEY(account,item_key), FOREIGN KEY(account,order_key) REFERENCES orders) STRICT''',
    '''CREATE TABLE shipments(account TEXT NOT NULL, target TEXT NOT NULL, item_key TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('OPEN','HELD','EXCLUDED','RECONCILE','FROZEN','FROZEN_HELD','MOCK_COMPLETED')),
        reason TEXT NOT NULL, plan_json TEXT, run_work TEXT REFERENCES close_runs,
        scope_revision INTEGER, representative TEXT,
        PRIMARY KEY(account,target), UNIQUE(account,item_key), UNIQUE(account,target,item_key),
        FOREIGN KEY(account,item_key) REFERENCES order_items,
        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,
        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account),
        CHECK((state IN ('FROZEN','FROZEN_HELD','MOCK_COMPLETED'))=(run_work IS NOT NULL)),
        CHECK((run_work IS NULL)=(scope_revision IS NULL)),
        CHECK((state='MOCK_COMPLETED')=(representative IS NOT NULL))) STRICT''',
    '''CREATE TABLE shipment_items(account TEXT NOT NULL,target TEXT NOT NULL,item_key TEXT NOT NULL,
        quantity INTEGER CHECK(quantity>=0), PRIMARY KEY(account,target), UNIQUE(account,item_key),
        FOREIGN KEY(account,target,item_key) REFERENCES shipments(account,target,item_key)) STRICT''',
    '''CREATE TABLE order_observations(account TEXT NOT NULL,response_ref TEXT NOT NULL,object_ref TEXT NOT NULL,
        item_key TEXT NOT NULL, observation_json TEXT NOT NULL,
        PRIMARY KEY(account,response_ref,object_ref), FOREIGN KEY(account,item_key) REFERENCES order_items) STRICT''',
    '''CREATE TABLE order_coverage(account TEXT NOT NULL,execution TEXT NOT NULL REFERENCES execution_attempts,
        start_position INTEGER NOT NULL CHECK(start_position>=0), end_position INTEGER NOT NULL,
        checkpoint INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('SUCCESS','PARTIAL')),
        evidence TEXT NOT NULL, detail_json TEXT NOT NULL, PRIMARY KEY(account,execution),
        FOREIGN KEY(account) REFERENCES seller_accounts,
        CHECK(end_position=start_position+1), CHECK(checkpoint IN (start_position,end_position)),
        CHECK((state='SUCCESS')=(checkpoint=end_position))) STRICT''',
    '''CREATE TABLE mock_box_tracking(account TEXT NOT NULL,target TEXT NOT NULL,run_work TEXT NOT NULL,
        scope_revision INTEGER NOT NULL, ordinal INTEGER NOT NULL CHECK(ordinal>0),
        tracking_number TEXT NOT NULL, numeric_number TEXT NOT NULL UNIQUE, evidence TEXT NOT NULL,
        PRIMARY KEY(account,target,ordinal), FOREIGN KEY(account,target) REFERENCES shipments,
        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,
        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account)) STRICT''',
)
ORDER_TABLES = (('orders','account,order_key'), ('order_items','account,item_key'),
                ('shipments','account,target'), ('shipment_items','account,target'),
                ('order_observations','account,response_ref,object_ref'),
                ('order_coverage','account,execution'), ('mock_box_tracking','account,target,ordinal'))
ORDER_NAMES = frozenset(n for n,_ in ORDER_TABLES)


# B3-1: approved schema6 order-domain inventory fragment. Deliberately not
# selected by any runtime initializer, descriptor, replay or backup path yet.
# Reuse unchanged schema5 DDL; the old constants and their interpretation stay exact.
ORDER_DDL_SCHEMA6 = (
    ORDER_DDL[0], ORDER_DDL[1],
    '''CREATE TABLE order_items(account TEXT NOT NULL, item_key TEXT NOT NULL,
        order_key TEXT NOT NULL, latest_json TEXT NOT NULL, confirmed_json TEXT,
        PRIMARY KEY(account,item_key), UNIQUE(account,order_key,item_key), FOREIGN KEY(account,order_key) REFERENCES orders) STRICT''',
    '''CREATE TABLE shipments(account TEXT NOT NULL, target TEXT NOT NULL, order_key TEXT NOT NULL, external_delivery_key TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('OPEN','HELD','EXCLUDED','RECONCILE','FROZEN','FROZEN_HELD','MOCK_COMPLETED')),
        reason TEXT NOT NULL, plan_json TEXT, run_work TEXT REFERENCES close_runs,
        scope_revision INTEGER, representative TEXT,
        PRIMARY KEY(account,target), UNIQUE(account,external_delivery_key), UNIQUE(account,target,order_key),
        FOREIGN KEY(account,order_key) REFERENCES orders,
        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,
        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account),
        CHECK((state IN ('FROZEN','FROZEN_HELD','MOCK_COMPLETED'))=(run_work IS NOT NULL)),
        CHECK((run_work IS NULL)=(scope_revision IS NULL)),
        CHECK((state='MOCK_COMPLETED')=(representative IS NOT NULL))) STRICT''',
    '''CREATE TABLE shipment_items(account TEXT NOT NULL,target TEXT NOT NULL,item_key TEXT NOT NULL,
        quantity INTEGER CHECK(quantity>=0), order_key TEXT NOT NULL,
        PRIMARY KEY(account,target,item_key), UNIQUE(account,item_key),
        FOREIGN KEY(account,target,order_key) REFERENCES shipments(account,target,order_key),
        FOREIGN KEY(account,order_key,item_key) REFERENCES order_items(account,order_key,item_key)) STRICT''',
    *ORDER_DDL[5:],
)
ORDER_TABLES_SCHEMA6 = tuple(
    (name, 'account,target,item_key' if name == 'shipment_items' else keys)
    for name, keys in ORDER_TABLES
)


@dataclass(frozen=True, slots=True)
class QueryBatch:
    start_position: int
    end_position: int
    expected_items: tuple[str, ...]
    observations: tuple[Observation, ...]


@dataclass(frozen=True, slots=True)
class MockBox:
    account: str
    work: str
    scope_revision: int
    target: str
    ordinal: int
    tracking_number: str


@dataclass(frozen=True, slots=True)
class OrderConfig:
    repository: ProductMasterRepository
    contract_id: int
    limits: PlanningLimits

    @property
    def input_limit_version(self):
        from ._persistent_runtime import _PersistentReadRepository
        return self.repository._input_limit_version if type(self.repository) is _PersistentReadRepository else 1

    def __post_init__(self):
        from ._persistent_runtime import _PersistentReadRepository
        if type(self.repository) not in (ProductMasterRepository,_PersistentReadRepository) or type(self.limits) is not PlanningLimits:
            raise ValueError('SYNTHETIC_ORDER_CONFIG_REQUIRED')
        if type(self.repository) is ProductMasterRepository:
            self.repository._owner._check()
        _int(self.contract_id)
        if self.input_limit_version==2:
            _validate_limit_contract(self.limits,2)
        else:
            _int(self.limits.deliveries); _int(self.limits.boxes_per_delivery); _int(self.limits.boxes_per_cohort)
            if (self.limits.deliveries > _TEST_BATCH or self.limits.boxes_per_delivery > _TEST_MOCK_BOXES or
                    self.limits.boxes_per_cohort > _TEST_MOCK_BOXES):
                raise ValueError('SYNTHETIC_ORDER_LIMIT')

    @property
    def intent(self):
        return {'identity':self.repository._owner._identity if type(self.repository) is ProductMasterRepository else self.repository._authority_identity(), 'contract_id':self.contract_id,
                'limits':asdict(self.limits)}


def _above_limit(value,limit):
    return limit is not None and value>limit


def _valid_box_count(value,limit):
    return type(value) is int and 0<value<2**63 and not _above_limit(value,limit)


def schema_present(sql):
    return bool(sql.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='orders'")[0])


def _projection_tables(schema_version):
    if type(schema_version) is not int or schema_version not in (4,5,6,7):
        raise BoundaryError('ORDER_DOMAIN_SCHEMA_VERSION_INVALID')
    return ORDER_TABLES_SCHEMA6 if schema_version in (6,7) else ORDER_TABLES


def projection(sql, account, *, schema_version=4):
    return {name:sql.execute('SELECT * FROM '+name+' WHERE account=? ORDER BY '+keys,(account,))[0]
            for name,keys in _projection_tables(schema_version)}


def all_projection(sql, *, schema_version=4):
    return {name:sql.execute('SELECT * FROM '+name+' ORDER BY '+keys)[0]
            for name,keys in _projection_tables(schema_version)}


def _target(account,item_key):
    return 'TARGET_'+_digest(_canonical([account,item_key]))[:48].upper()


def _observation(text):
    o=Observation(**json.loads(text))
    _validate_observation(o)
    if _canonical(asdict(o))!=text:
        raise ValueError('NONCANONICAL_OBSERVATION')
    return o


def _rows(sql,query,args=()):
    return sql.execute(query,args)[0]


def _one(sql,query,args=()):
    rows=_rows(sql,query,args)
    if len(rows)>1: raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    return rows[0] if rows else None


def _get(sql,account,item):
    return _one(sql,'''SELECT i.order_key,i.latest_json,i.confirmed_json,s.target,s.state,s.reason,s.plan_json,s.run_work,s.scope_revision
                       FROM order_items i JOIN shipments s USING(account,item_key) WHERE i.account=? AND i.item_key=?''',(account,item))


def _progress(state):
    return {'FROZEN':'FROZEN','FROZEN_HELD':'FROZEN','MOCK_COMPLETED':'COMPLETED','RECONCILE':'UNKNOWN'}.get(state,'OPEN')


def _prior(row):
    # A known newer claim/hold must not be forgotten by supplying an old
    # confirmed observation. Parent remains bound to the initial identity.
    latest=_observation(row[1]); confirmed=_observation(row[2]) if row[2] is not None else None
    if latest.order_key!=row[0]:
        if confirmed is None: raise BoundaryError('ORDER_PARENT_UNRESOLVED')
        latest=confirmed
    return PriorDelivery(latest,_progress(row[4]))


def _plan_evidence(cohort,candidate):
    if candidate.packing is None: return None
    snapshot=cohort.snapshot
    code=candidate.decision.observation.code
    matched=[asdict(r) for r in snapshot.results if r.code==code]
    item_ids={c['item_id'] for r in matched for c in r['components']}
    return _canonical({'master':{'identity':snapshot.identity,'generation':snapshot.generation,
        'schema_version':snapshot.schema_version,'revision_id':snapshot.revision_id},
        'observation':asdict(candidate.decision.observation),'quantity':candidate.decision.quantity,
        'lookup':matched,'contract':asdict(snapshot.packing.contract),
        'item_packing':[asdict(i) for i in snapshot.packing.items if i.item_id in item_ids],
        'plan':asdict(candidate.packing)})


def _same_frozen_plan(frozen_text, current_text):
    # The historical revision is provenance, not a change to the shipment.
    # Compare all remaining selected inputs AND the computed plan, including
    # authority identity, configuration, contract and physical output. Keep
    # the original stored text intact for historical validation.
    if current_text is None:
        return False
    frozen, current = json.loads(frozen_text), json.loads(current_text)
    revisions = []
    for evidence in (frozen, current):
        revision = evidence['master'].pop('revision_id')
        if (type(revision) is not int or revision < 0 or
                type(evidence['plan']['revision_id']) is not int or
                evidence['plan'].pop('revision_id') != revision):
            return False
        revisions.append(revision)
    return revisions[0] <= revisions[1] and _canonical(frozen) == _canonical(current)


def batch_payload(config,batch,account):
    if type(batch) is not QueryBatch or type(batch.expected_items) is not tuple or type(batch.observations) is not tuple:
        raise ValueError('QUERY_BATCH_REQUIRED')
    _int(batch.start_position,0); _int(batch.end_position)
    if batch.end_position!=batch.start_position+1 or _above_limit(len(batch.expected_items),config.limits.deliveries) or _above_limit(len(batch.observations),config.limits.deliveries):
        raise ValueError('INVALID_SYNTHETIC_COVERAGE')
    for item in batch.expected_items: _text(item)
    if len(set(batch.expected_items))!=len(batch.expected_items): raise ValueError('DUPLICATE_EXPECTED_ITEM')
    by_item={}; occurrences={}
    for o in batch.observations:
        _validate_observation(o)
        if o.account!=account or o.item_key not in batch.expected_items:
            raise ValueError('QUERY_ACCOUNT_OR_COVERAGE_MISMATCH')
        if by_item.setdefault(o.item_key,o)!=o or occurrences.setdefault(o.occurrence,o)!=o:
            raise ValueError('QUERY_OBSERVATION_CONFLICT')
    return {'batch':asdict(batch),'config':config.intent}


def _checkpoint(sql,account):
    return _rows(sql,'SELECT COALESCE(MAX(checkpoint),0) FROM order_coverage WHERE account=?',(account,))[0][0]


@dataclass(frozen=True, slots=True)
class _QueryEvidence:
    success: bool
    coverage: tuple
    delivery_digest: str


def _delivery_digest(shipments, allocations):
    # Canonical full rows, including reason, exact plan JSON and allocation.
    # Accept both SQLite tuples and historical JSON lists.
    return _digest(_canonical({
        'shipments': sorted(shipments, key=lambda r: (r[0], r[1])),
        'shipment_items': sorted(allocations, key=lambda r: (r[0], r[1])),
    }))


def _delivery_digest_schema6(shipments, allocations):
    """Version-specific full-row digest; not a validator or write authority.

    The schema6 binding must validate full rows and their ownership before
    using this function. Legacy schema4/5 bytes retain _delivery_digest.
    """
    return _digest(_canonical({
        'shipments': sorted(shipments, key=lambda r: (r[0], r[1])),
        'shipment_items': sorted(allocations, key=lambda r: (r[0], r[1], r[2])),
    }))


def verify_query_evidence(sql, account, execution, expected):
    # Called at the final command transaction boundary, independently of the
    # recorded projection. The expectation originates in the decision path,
    # not in a reread of the written rows.
    if (type(expected) is not _QueryEvidence or
            _one(sql,'SELECT * FROM order_coverage WHERE account=? AND execution=?',
                 (account,execution)) != expected.coverage or
            _delivery_digest(_rows(sql,'SELECT * FROM shipments WHERE account=?',(account,)),
                             _rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,))) != expected.delivery_digest):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')


# A local mapping hold is not a claim of physical delivery eligibility.
_LOCAL_UNREGISTERED = 'LOCAL_UNREGISTERED_CODE'


def _local_plan(plan, observation, quantity):
    """Bind local evidence to exact observation and selected missing lookup."""
    if plan is None or type(quantity) is not int or quantity <= 0:
        return False
    p=json.loads(plan); pp=p['plan']; lookup=p['lookup']
    return (p['observation']==asdict(observation) and p['quantity']==quantity==observation.remaining_quantity and
            pp['status']=='HELD' and pp['reason']=='UNREGISTERED_CODE' and pp['box_count']==0 and not pp['runs'] and
            len(lookup)==1 and lookup[0]['code']==observation.code and lookup[0]['status']=='UNREGISTERED_CODE' and
            not lookup[0]['components'] and not p['item_packing'])


def _local_current(row,quantity):
    return (row is not None and row[4:6]==('HELD',_LOCAL_UNREGISTERED) and
            row[7:]==(None,None) and row[1]==row[2] and row[2] is not None and
            _observation(row[2]).order_key==row[0] and
            _local_plan(row[6],_observation(row[2]),quantity))


def _local_retry(row,o,decision,quantity):
    return (_local_current(row,quantity) and decision.action=='KEEP' and
            o.version==_observation(row[2]).version and o.facts==_observation(row[2]).facts)


def _local_replay(row,o,decision,quantity,unfinished):
    return (_local_retry(row,o,decision,quantity) and row[2]==_canonical(asdict(o)) and
            any(d['outcomes'].get(o.item_key)=='LOCAL_HOLD' and list(o.occurrence) in d['occurrences']
                for d in unfinished))


def _confirmed_decision(row,o,decision):
    if row is not None and row[2] is not None and decision.action in ('REGISTER','UPDATE','KEEP','EXCLUDE'):
        confirmed=resolve_observation(o,PriorDelivery(_observation(row[2]),'OPEN'))
        if confirmed.action=='HOLD':
            return confirmed
    return decision


_FROZEN_OBSERVED = 'FROZEN_OBSERVED'


def _capture_prior_outcome(domain, o, outcome):
    # Exact already-observed facts, not a fabricated occurrence or new write.
    # Only used after the APPLIED capture reference has been bound and checked.
    return any(c[0]==o.account and d['outcomes'].get(o.item_key)==outcome and
               list(o.occurrence) in d['occurrences']
               for c in domain['order_coverage'] for d in (json.loads(c[7]),))


def _capture_local_replan(row, o, decision, quantity, domain):
    return (_local_retry(row,o,decision,quantity) and row[2]==_canonical(asdict(o)) and
            _capture_prior_outcome(domain,o,'LOCAL_HOLD'))


def _frozen_query_outcome(row, o, domain, unfinished, *, capture_reuse=False):
    """Determine observation completeness only, retaining the frozen plan.

    Historical conflicting occurrences cannot be hidden by the retained
    confirmed observation. Exact partial coverage may reuse a still-valid
    occurrence; it does not create a new release authorization.
    """
    if row[4] not in ('FROZEN','FROZEN_HELD') or row[7] is None or row[2] is None:
        raise ValueError('FROZEN_PRIOR_REQUIRED')
    confirmed=_observation(row[2])
    prior=PriorDelivery(confirmed,'FROZEN')
    d=_frozen_fact_decision(o,prior)
    if d.action not in ('KEEP','UPDATE','REGISTER') and (d.action,d.reason)!=('EXCLUDE','CANCELLED'):
        return 'HOLD',d.reason
    past=[_observation(r[4]) for r in domain['order_observations'] if (r[0],r[3])==o.key]
    if any(p.status=='SHIPPED' for p in past):
        return 'HOLD','PREVIOUS_SHIPMENT_EVIDENCE'
    highest=max((p.version for p in past),default=confirmed.version)
    if o.version<highest or any(p.version==o.version and p.facts!=o.facts for p in past):
        return 'HOLD','OBSERVATION_ORDER_UNCONFIRMED'
    # Preserve all prior cancellation evidence; no reappearance on a newer
    # paid observation. Other newer consistent facts must obey prior rules.
    trusted_refs={tuple(ref) for c in domain['order_coverage'] for detail in (json.loads(c[7]),)
                  if detail['outcomes'].get(o.item_key) in ('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED)
                  for ref in detail['occurrences']}
    trusted_highest=max((p.version for p in past if p.occurrence in trusted_refs and p.order_key==confirmed.order_key),default=confirmed.version)
    for p in past:
        if p.order_key!=confirmed.order_key:
            if o.version<=p.version: return 'HOLD','IDENTITY_OR_PARENT_CONFLICT'
            continue
        if p.occurrence in trusted_refs and (p.status=='CANCELLED' or p.claim=='FULL_COMPLETED'):
            if d.action!='EXCLUDE': return 'HOLD','CANCELLED_ORDER_REAPPEARED'
        if p.occurrence in trusted_refs and p.version==trusted_highest and p.facts!=confirmed.facts:
            other=_frozen_fact_decision(o,PriorDelivery(p,'FROZEN'))
            if other.action=='HOLD': return 'HOLD',other.reason
    if row[4]=='FROZEN_HELD' and row[5] not in (_FROZEN_OBSERVED,'COVERAGE_MISSING','FROZEN_OBSERVATION_REPLAY') and o.version<=highest:
        return 'HOLD',row[5]
    if row[4]=='FROZEN' and o.facts==confirmed.facts:
        return 'FROZEN_UNCHANGED',row[5]
    if any(p.occurrence==o.occurrence for p in past):
        if not (row[5]==_FROZEN_OBSERVED and any(
                x['outcomes'].get(o.item_key)==_FROZEN_OBSERVED and list(o.occurrence) in x['occurrences'] for x in unfinished) or
                row[5]==_FROZEN_OBSERVED and capture_reuse and _capture_prior_outcome(domain,o,_FROZEN_OBSERVED)):
            return 'HOLD','FROZEN_OBSERVATION_REPLAY'
    return _FROZEN_OBSERVED,_FROZEN_OBSERVED


def _partial_scope_matches(unfinished, expected, *, expand_scope=False, retirement=()):
    if not unfinished:
        return True
    previous=set().union(*(set(d['expected']) for d in unfinished))
    current=set(expected)
    return previous-set(retirement) <= current if expand_scope else previous == current


def apply_query(sql,config,account,execution,evidence,batch,*,cycle=False,acquisition_day=None,capture_reuse=False,expand_scope=False,retirement=()):
    batch_payload(config,batch,account)
    if batch.start_position!=_checkpoint(sql,account): raise BoundaryError('ORDER_CHECKPOINT_CONFLICT')
    # A resumed partial retains every previously required item. Only the
    # capture-bound scope-union command may add verified new items.
    unfinished=_rows(sql,"SELECT detail_json FROM order_coverage WHERE account=? AND start_position=? AND state='PARTIAL'",(account,batch.start_position))
    unfinished=[json.loads(x[0]) for x in unfinished]
    if not _partial_scope_matches(unfinished,batch.expected_items,expand_scope=expand_scope,retirement=retirement):
        raise BoundaryError('ORDER_COVERAGE_SCOPE_CONFLICT')
    prior_domain=projection(sql,account) if cycle else None
    observations=tuple(dict.fromkeys(batch.observations))
    previous={o.item_key:_get(sql,account,o.item_key) for o in observations}
    replayed=set()
    for o in observations:
        old=_one(sql,'SELECT observation_json FROM order_observations WHERE account=? AND response_ref=? AND object_ref=?',o.occurrence)
        if old and old[0]!=_canonical(asdict(o)): raise BoundaryError('ORDER_OCCURRENCE_CONFLICT')
        if old: replayed.add(o.occurrence)
    priors=tuple(_prior(row) for row in previous.values() if row)
    if observations:
        cohort=plan_cohort(config.repository,account,observations,priors,contract_id=config.contract_id,limits=config.limits)
        candidates=cohort.candidates
        master_ref={'identity':cohort.snapshot.identity,'generation':cohort.snapshot.generation,'schema_version':cohort.snapshot.schema_version,'revision_id':cohort.snapshot.revision_id,'contract_id':config.contract_id}
    else:
        # An explicitly empty observed range still verifies the master owner.
        result=config.repository.read_codes((),contract_id=config.contract_id)
        if not result.ok or type(result.value) is not MasterSnapshot: raise BoundaryError('COHORT_MASTER_READ_UNCONFIRMED')
        s=result.value
        master_ref={'identity':s.identity,'generation':s.generation,'schema_version':s.schema_version,'revision_id':s.revision_id,'contract_id':config.contract_id}
        cohort=None; candidates=()
    outcomes={}; missing=set(batch.expected_items)-{o.item_key for o in observations}
    expected_ships={r[1]:list(r) for r in _rows(sql,'SELECT * FROM shipments WHERE account=?',(account,))}
    expected_alloc={r[1]:list(r) for r in _rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,))}
    keep_plan=object()
    def update_shipment(target,state,reason,plan=keep_plan):
        row=expected_ships[target]
        row[3:5]=[state,reason]
        if plan is not keep_plan:
            row[5]=plan
            sql.execute('UPDATE shipments SET state=?,reason=?,plan_json=? WHERE account=? AND target=?',(state,reason,plan,account,target))
        else:
            sql.execute('UPDATE shipments SET state=?,reason=? WHERE account=? AND target=?',(state,reason,account,target))
    def update_quantity(target,quantity):
        expected_alloc[target][3]=quantity
        sql.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=?',(quantity,account,target))
    for candidate in candidates:
        d=candidate.decision; o=d.observation; row=previous[o.item_key]
        text=_canonical(asdict(o)); target=_target(account,o.item_key)
        if row is None:
            sql.execute('INSERT OR IGNORE INTO orders VALUES(?,?)',(account,o.order_key))
            sql.execute('INSERT INTO order_items VALUES(?,?,?,?,NULL)',(account,o.item_key,o.order_key,text))
            sql.execute("INSERT INTO shipments VALUES(?,?,?,'HELD','UNCONFIRMED',NULL,NULL,NULL,NULL)",(account,target,o.item_key))
            sql.execute('INSERT INTO shipment_items VALUES(?,?,?,NULL)',(account,target,o.item_key))
            expected_ships[target]=[account,target,o.item_key,'HELD','UNCONFIRMED',None,None,None,None]
            expected_alloc[target]=[account,target,o.item_key,None]
            row=_get(sql,account,o.item_key)
        sql.execute('INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)',(*o.occurrence,o.item_key,text))
        if row[3]!=target: raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        previous_observation=_observation(row[1]); state=row[4]
        same_facts=(o.facts==previous_observation.facts and o.version>=previous_observation.version)
        if cycle and state in ('FROZEN','FROZEN_HELD'):
            outcome,reason=_frozen_query_outcome(row,o,prior_domain,unfinished,capture_reuse=capture_reuse)
            if outcome!='FROZEN_UNCHANGED':
                update_shipment(target,'FROZEN_HELD',reason)
            outcomes[o.item_key]=outcome
            continue
        # Old response replay never replaces a previously confirmed or held
        # plan. A prior successful occurrence can fill the same explicit gap.
        # New occurrences, not replayed old ones, may update current facts.
        # A capture-bound exact local hold can use the existing current-master
        # planner again; no new occurrence or frozen dispatch is synthesized.
        replan=(capture_reuse and o.occurrence in replayed and
                _capture_local_replan(row,o,d,expected_alloc[target][3],prior_domain))
        if o.occurrence in replayed and not replan:
            if _local_replay(row,o,d,expected_alloc[target][3],unfinished): outcomes[o.item_key]='LOCAL_HOLD'
            elif d.action=='HISTORY' and state=='MOCK_COMPLETED': outcomes[o.item_key]='HISTORY'
            elif same_facts and d.reason=='PRIOR_WORK_PROTECTED' and state=='FROZEN': outcomes[o.item_key]='FROZEN_UNCHANGED'
            elif same_facts and state=='OPEN' and d.action=='KEEP' and (cycle or cohort.status=='CANDIDATES'): outcomes[o.item_key]='PLANNED'
            elif same_facts and state=='EXCLUDED' and d.action=='EXCLUDE': outcomes[o.item_key]='EXCLUDED'
            else: outcomes[o.item_key]='HOLD'
            continue
        # Completed mock history is retained even on conflicting evidence.
        if state=='MOCK_COMPLETED':
            outcomes[o.item_key]='HISTORY' if d.action=='HISTORY' else 'HOLD'; continue
        if state in ('FROZEN','FROZEN_HELD'):
            # Even an unchanged later observation must never replace a frozen
            # plan or its quantity. Any actual conflict latches the Run hold.
            if state=='FROZEN' and same_facts and d.action=='HOLD' and d.reason=='PRIOR_WORK_PROTECTED':
                outcomes[o.item_key]='FROZEN_UNCHANGED'; continue
            update_shipment(target,'FROZEN_HELD',d.reason)
            outcomes[o.item_key]='HOLD'; continue
        # Never let an intermediate HOLD erase last-confirmed identity or
        # quantity/terminal evidence. Reuse the same decision function for
        # that reference rather than invent a second status mapping.
        d=_confirmed_decision(row,o,d)
        # Only a proven local mapping hold may replan at the same version.
        # A new conflicting occurrence withdraws that privilege, without
        # changing the last-confirmed observation, quantity or packing plan.
        if state=='HELD' and row[5]!='UNCONFIRMED' and o.version<=previous_observation.version:
            if not _local_retry(row,o,d,expected_alloc[target][3]):
                if row[5]==_LOCAL_UNREGISTERED:
                    update_shipment(target,'HELD',d.reason)
                outcomes[o.item_key]='HOLD'; continue
        # Persist newest unambiguous observation, but never change immutable
        # parent or confirmed quantity on a HOLD. Same-version conflict retains
        # old facts and stays held until a strictly newer verified observation.
        newer=(o.order_key==row[0] and (o.version>previous_observation.version or same_facts))
        if newer:
            sql.execute('UPDATE order_items SET latest_json=? WHERE account=? AND item_key=?',(text,account,o.item_key))
        if d.action in ('REGISTER','UPDATE','KEEP') and (state!='HELD' or row[5]=='UNCONFIRMED' or newer):
            plan=_plan_evidence(cohort,candidate)
            # The V2 query records individual plans, not a materialized dispatch.
            # Keep the cohort limit at freeze/actual box processing only.
            within_query_cohort=cycle or cohort.status=='CANDIDATES'
            good=(candidate.packing is not None and candidate.packing.status=='PLANNED' and within_query_cohort)
            reason='PLANNED' if good else ('COHORT_LIMIT' if not within_query_cohort else candidate.packing.reason)
            sql.execute('UPDATE order_items SET confirmed_json=? WHERE account=? AND item_key=?',(text,account,o.item_key))
            update_quantity(target,d.quantity)
            local=(not good and within_query_cohort and reason=='UNREGISTERED_CODE' and
                   _local_plan(plan,o,d.quantity))
            update_shipment(target,'OPEN' if good else 'HELD',_LOCAL_UNREGISTERED if local else reason,plan)
            outcomes[o.item_key]='PLANNED' if good else ('LOCAL_HOLD' if local else 'HOLD')
        elif d.action=='EXCLUDE':
            sql.execute('UPDATE order_items SET confirmed_json=? WHERE account=? AND item_key=?',(text,account,o.item_key))
            update_quantity(target,0)
            update_shipment(target,'EXCLUDED',d.reason,None)
            outcomes[o.item_key]='EXCLUDED'
        else:
            update_shipment(target,'RECONCILE' if d.action=='RECONCILE' or state=='RECONCILE' else 'HELD',d.reason)
            outcomes[o.item_key]='HOLD'
    for item in missing:
        row=_get(sql,account,item)
        if row and row[4] not in ('MOCK_COMPLETED','EXCLUDED','RECONCILE'):
            update_shipment(row[3],'FROZEN_HELD' if row[7] else 'HELD','COVERAGE_MISSING')
        outcomes[item]='MISSING'
    success=all(v not in ('HOLD','MISSING') for v in outcomes.values())
    delivery_digest=_delivery_digest(expected_ships.values(),expected_alloc.values())
    detail={'expected':list(batch.expected_items),'occurrences':[list(o.occurrence) for o in observations],
            'outcomes':outcomes,'master':master_ref,'delivery_digest':delivery_digest}
    if acquisition_day is not None:
        detail['acquisition_day']=acquisition_day
    coverage=(account,execution,batch.start_position,batch.end_position,batch.end_position if success else batch.start_position,'SUCCESS' if success else 'PARTIAL',evidence,_canonical(detail))
    sql.execute('INSERT INTO order_coverage VALUES(?,?,?,?,?,?,?,?)',coverage)
    if ({r[1]:list(r) for r in _rows(sql,'SELECT * FROM shipments WHERE account=?',(account,))}!=expected_ships or
            {r[1]:list(r) for r in _rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,))}!=expected_alloc or
            _one(sql,'SELECT * FROM order_coverage WHERE account=? AND execution=?',(account,execution))!=coverage):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    return _QueryEvidence(success,coverage,delivery_digest)



def _grouped_plan_evidence(cohort, candidate):
    """Schema6 plan shape; legacy _plan_evidence bytes are unchanged."""
    if candidate.packing is None:
        return None
    snapshot = cohort.snapshot
    codes = {d.observation.code for d in candidate.decisions if d.quantity is not None}
    matched = [asdict(r) for r in snapshot.results if r.code in codes]
    matched.sort(key=lambda r: r['code'])
    item_ids = {c['item_id'] for r in matched for c in r['components']}
    return _canonical({'schema_version': 6,
        'master': {'identity': snapshot.identity, 'generation': snapshot.generation,
                   'schema_version': snapshot.schema_version, 'revision_id': snapshot.revision_id},
        'delivery': {'order_key': candidate.composition.order_key,
                     'external_delivery_key': candidate.composition.external_delivery_key,
                     'route': candidate.composition.route},
        'lines': [{'observation': asdict(d.observation),
                   'quantity': 0 if d.action == 'EXCLUDE' else d.quantity}
                  for d in candidate.decisions],
        'lookup': matched, 'contract': asdict(snapshot.packing.contract),
        'item_packing': [asdict(i) for i in snapshot.packing.items if i.item_id in item_ids],
        'plan': asdict(candidate.packing)})


def _apply_schema6_grouped_rows(sql, config, account, observations, groups, *, binding):
    """Apply grouped rows inside a caller-owned *candidate* transaction.

    This is the order-domain portion of future FINISH_QUERY v2. No coverage,
    ledger publication, Run ownership, API, or authority is conferred here.
    The managed schema6 workflow remains disabled until semantic replay and
    capture binding are implemented. Inputs are normalized synthetic facts.
    """
    from ._persistent_schema import _verify_ops_schema6_binding
    _verify_ops_schema6_binding(sql, binding)
    if not _one(sql,'SELECT 1 FROM seller_accounts WHERE account=?',(account,)):
        raise BoundaryError('ORDER_ACCOUNT_UNKNOWN')
    result,_=_apply_schema6_grouped_domain(sql,account,observations,groups,
        planner=lambda lines,priors,groups,claim_context=None:plan_cohort(config.repository,account,lines,priors,
            contract_id=config.contract_id,limits=config.limits,delivery_groups=groups,claim_context=claim_context))
    return result


def _apply_schema6_grouped_domain(sql,account,observations,groups,*,planner,claim_context=None):
    """Shared existing grouped row algorithm; domain-only historical comparison also uses it."""
    if type(observations) is not tuple or type(groups) is not tuple or not groups:
        raise ValueError('INVALID_DELIVERY_GROUPS')
    current = {}; replayed = set()
    for o in observations:
        _validate_observation(o)
        if o.account != account:
            raise ValueError('COHORT_ACCOUNT_MISMATCH')
        if current.setdefault(o.item_key, o) != o:
            raise ValueError('MULTIPLE_OBSERVATIONS_FOR_TARGET')
        old = _one(sql, 'SELECT observation_json FROM order_observations WHERE account=? AND response_ref=? AND object_ref=?', o.occurrence)
        if old and old[0] != _canonical(asdict(o)):
            raise BoundaryError('ORDER_OCCURRENCE_CONFLICT')
        if old:
            replayed.add(o.occurrence)
    domain = projection(sql, account, schema_version=6)
    ships = {r[3]: r for r in domain['shipments']}
    by_target = {r[1]: r for r in domain['shipments']}
    items = {r[1]: r for r in domain['order_items']}
    assigned = {r[2]: r for r in domain['shipment_items']}
    members = defaultdict(set)
    for r in assigned.values():
        members[r[1]].add(r[2])
    if set(items) != set(assigned):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    # A previously applied occurrence with the same verified facts must not
    # replace the current reference with an older response reference.
    for k in current.keys() & items.keys():
        o = current[k]; latest = _observation(items[k][3])
        if o.occurrence in replayed and o.version == latest.version and o.facts == latest.facts:
            current[k] = latest
    siblings = defaultdict(list)
    for ship in ships.values():
        siblings[ship[2]].append(ship)
    membership = Counter()
    requested = {}
    for g in groups:
        if type(g) is not DeliveryComposition or g.account != account:
            raise ValueError('INVALID_DELIVERY_GROUP_ACCOUNT')
        _text(g.order_key); _text(g.external_delivery_key)
        if (g.external_delivery_key in requested or type(g.item_keys) is not tuple or
                not g.item_keys or type(g.complete) is not bool or
                g.route not in ('HANJIN','DIRECT','UNKNOWN')):
            raise ValueError('INVALID_DELIVERY_GROUP')
        for k in g.item_keys:
            _text(k)
        if len(set(g.item_keys)) != len(g.item_keys):
            raise ValueError('DUPLICATE_DELIVERY_GROUP_ITEM')
        requested[g.external_delivery_key] = g
        membership.update(g.item_keys)
    if not set(current) <= membership.keys():
        raise ValueError('UNASSIGNED_COHORT_OBSERVATION')
    priors = []
    for k in current.keys() & items.keys():
        r = items[k]; ship = by_target[assigned[k][1]]
        prior = _observation(r[3])
        if prior.key != (account, k) or prior.order_key != r[2]:
            raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        priors.append(PriorDelivery(prior, _progress(ship[4])))
    # A missing durable member cannot be silently dropped by a caller's
    # complete flag. Conflicting assignments protect both affected targets.
    blocked = {}; affected = set()
    for g in groups:
        key = g.external_delivery_key; ship = ships.get(key)
        keys = set(g.item_keys)
        if ship and ship[2] != g.order_key:
            blocked[key] = 'DELIVERY_PARENT_CONFLICT'
        elif ship and not members[ship[1]] <= keys:
            blocked[key] = 'DELIVERY_COMPOSITION_UNCONFIRMED'
        elif (not g.complete or not keys <= current.keys()):
            blocked[key] = 'DELIVERY_COMPOSITION_UNCONFIRMED'
        if account.startswith('NV') and g.item_keys != (key,):
            blocked[key] = 'NAVER_PRODUCT_ORDER_DELIVERY_REQUIRED'
        for k in keys:
            old = assigned.get(k)
            if membership[k] != 1 or (old and by_target[old[1]][3] != key):
                blocked[key] = 'DELIVERY_ITEM_OWNERSHIP_CONFLICT'
                if old:
                    affected.add(by_target[old[1]][3])
            if ((k in items and items[k][2] != g.order_key) or
                    (k in current and current[k].order_key != g.order_key)):
                blocked[key] = 'DELIVERY_PARENT_CONFLICT'
        # CP line keys are not stable across a seller's external split. A new
        # sibling alone is insufficient; require the known sibling membership
        # to be present, unchanged and complete in this same normalized input.
        # A future authoritative reattribution contract may resolve other cases.
        if account.startswith('CP') and not ship:
            for old in siblings[g.order_key]:
                prev = requested.get(old[3]); known = members[old[1]]
                if (prev is None or not prev.complete or prev.order_key != old[2] or
                        set(prev.item_keys) != known or not known <= current.keys() or
                        any(current[k].facts != _observation(items[k][3]).facts or
                            current[k].version < _observation(items[k][3]).version for k in known)):
                    blocked.setdefault(key, 'DELIVERY_REASSIGNMENT_UNCONFIRMED')
                    break
    for key in affected:
        blocked[key] = 'DELIVERY_ITEM_OWNERSHIP_CONFLICT'
    # A conflicting known sibling is not positive evidence for a new CP
    # delivery under the same parent. Keep only the related candidate held.
    for g in groups:
        if account.startswith('CP') and g.external_delivery_key not in ships:
            if any(old[3] in blocked for old in siblings[g.order_key]):
                blocked.setdefault(g.external_delivery_key, 'DELIVERY_REASSIGNMENT_UNCONFIRMED')
    # Check last-confirmed facts as well as newest observation. A newer HOLD
    # may not erase the original quantity/terminal evidence.
    for g in groups:
        for k in g.item_keys:
            if k not in items or k not in current or items[k][4] is None:
                continue
            d = resolve_observation(current[k], PriorDelivery(_observation(items[k][4]), 'OPEN'),claim_context=claim_context)
            if d.action == 'HOLD':
                # Genuine claim/state HOLD is handled by the planner; only
                # a prior-confirmed contradiction needs an extra gate.
                p = resolve_observation(current[k], PriorDelivery(_observation(items[k][3]), 'OPEN'),claim_context=claim_context)
                if p.action in ('REGISTER', 'UPDATE', 'KEEP', 'EXCLUDE'):
                    blocked.setdefault(g.external_delivery_key, d.reason)
    historical = defaultdict(list)
    for row in domain['order_observations']:
        if row[3] in current:
            observed = _observation(row[4])
            if observed.version == current[row[3]].version:
                historical[row[3]].append(observed)
    for g in groups:
        if any(any(old.facts != current[k].facts for old in historical[k])
               for k in g.item_keys if k in current):
            blocked.setdefault(g.external_delivery_key, 'DELIVERY_OBSERVATION_CONFLICT')
    adjusted = tuple(replace(g, complete=False) if g.external_delivery_key in blocked else g for g in groups)
    cohort = (planner(tuple(current.values()),tuple(priors),adjusted,claim_context=claim_context)
              if claim_context else planner(tuple(current.values()),tuple(priors),adjusted))
    result = {}

    def hold(key, reason):
        ship = ships.get(key)
        if ship and ship[4] not in ('MOCK_COMPLETED', 'RECONCILE'):
            state = 'FROZEN_HELD' if ship[7] is not None else 'HELD'
            sql.execute('UPDATE shipments SET state=?,reason=? WHERE account=? AND target=?',
                        (state, reason, account, ship[1]))
        result[key] = ('HELD', reason)

    # All structure/occurrence/MASTER checks precede writes. Preserve exact
    # observed facts for known frozen lines even when the delivery is held
    # for incomplete membership. In particular a shipped observation must
    # not disappear just because a sibling was missing.
    for k,o in current.items():
        if k in assigned and by_target[assigned[k][1]][4] in ('FROZEN','FROZEN_HELD') and o.order_key==items[k][2]:
            sql.execute('INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)',
                        (*o.occurrence,k,_canonical(asdict(o))))
    # No implicit membership deletion or reassignment.
    for key in affected - requested.keys():
        hold(key, blocked[key])
    for candidate in cohort.candidates:
        g = candidate.composition; key = g.external_delivery_key; ship = ships.get(key)
        if key in blocked:
            if blocked[key] == 'DELIVERY_OBSERVATION_CONFLICT' and ship and ship[4] not in ('FROZEN','FROZEN_HELD','MOCK_COMPLETED','RECONCILE'):
                for k in g.item_keys:
                    if (k in current and k in members[ship[1]] and
                            current[k].order_key == ship[2]):
                        o = current[k]
                        sql.execute('INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)',
                                    (*o.occurrence,k,_canonical(asdict(o))))
            hold(key, blocked[key]); continue
        # A known unowned, previously planned delivery may have shipped outside
        # this workflow before any Run was created. Use the same confirmed-line
        # predicate as the owned disposition; no mock tracking or new ownership.
        if (ship and ship[4]=='OPEN' and tuple(ship[7:])==(None,None,None) and ship[6] and
                g.route=='HANJIN' and set(g.item_keys)==members[ship[1]] and
                all(current[k].occurrence not in replayed for k in g.item_keys)):
            saved=json.loads(ship[6])
            if saved.get('delivery')=={'order_key':ship[2],'external_delivery_key':ship[3],'route':'HANJIN'}:
                alloc=sorted((assigned[k] for k in g.item_keys),key=lambda r:r[2])
                past=defaultdict(list)
                for r in domain['order_observations']:
                    if r[3] in g.item_keys: past[r[3]].append(_observation(r[4]))
                for k in g.item_keys: past[k].append(current[k])
                if _schema6_external_lines(ship,alloc,items,past,current,saved) is not None:
                    for k in g.item_keys:
                        o=current[k]
                        sql.execute('INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)',(*o.occurrence,k,_canonical(asdict(o))))
                    sql.execute('UPDATE shipments SET state=?,reason=?,plan_json=? WHERE account=? AND target=?',
                                ('RECONCILE',_EXTERNAL_RECONCILED,None,account,ship[1]))
                    result[key]=('RECONCILE',_EXTERNAL_RECONCILED)
                    continue
        if ship and ship[4] in ('FROZEN','FROZEN_HELD','MOCK_COMPLETED','RECONCILE'):
            # Keep every owned row, plan and box. Q never releases ownership.
            from ._claim_stage_context import same_claim_stage
            if ship[4] in ('FROZEN','FROZEN_HELD') and (set(g.item_keys) != members[ship[1]] or
                    any(current[k].facts != _observation(items[k][3]).facts or
                        current[k].version < _observation(items[k][3]).version or
                        not same_claim_stage(current[k],_observation(items[k][3]),claim_context) for k in g.item_keys)):
                hold(key, 'DELIVERY_FROZEN_FACT_CONFLICT')
            else:
                result[key] = (ship[4], ship[5])
            continue
        target = _target(account, key)
        if ship and ship[1] != target:
            raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        if not ship:
            sql.execute('INSERT OR IGNORE INTO orders VALUES(?,?)', (account,g.order_key))
            sql.execute("INSERT INTO shipments VALUES(?,?,?,?,'HELD','UNCONFIRMED',NULL,NULL,NULL,NULL)",
                        (account,target,g.order_key,key))
        for d in candidate.decisions:
            o = d.observation; k = o.item_key; text = _canonical(asdict(o)); old = items.get(k)
            if old is None:
                sql.execute('INSERT INTO order_items VALUES(?,?,?,?,NULL)', (account,k,g.order_key,text))
                sql.execute('INSERT INTO shipment_items VALUES(?,?,?,NULL,?)', (account,target,k,g.order_key))
            sql.execute('INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)', (*o.occurrence,k,text))
            prior = _observation(old[3]) if old else None
            if prior is None or o.version > prior.version or (o.version == prior.version and o.facts == prior.facts):
                sql.execute('UPDATE order_items SET latest_json=? WHERE account=? AND item_key=?', (text,account,k))
            if d.action in ('REGISTER','UPDATE','KEEP','EXCLUDE'):
                qty = 0 if d.action == 'EXCLUDE' else d.quantity
                sql.execute('UPDATE order_items SET confirmed_json=? WHERE account=? AND item_key=?', (text,account,k))
                sql.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=? AND item_key=?', (qty,account,target,k))
        status, reason = candidate.status, candidate.reason
        if status == 'PLANNED' and cohort.status != 'CANDIDATES':
            status, reason = 'HELD', 'COHORT_LIMIT'
        if status == 'PLANNED':
            state, reason = 'OPEN', 'PLANNED'
        elif status == 'EXCLUDED':
            state = 'EXCLUDED'
        elif any(d.action == 'RECONCILE' for d in candidate.decisions):
            state, reason = 'RECONCILE', 'EXTERNAL_SHIPMENT_OBSERVED'
        else:
            state = 'HELD'
        plan = _grouped_plan_evidence(cohort, candidate) if state == 'OPEN' else None
        sql.execute('UPDATE shipments SET state=?,reason=?,plan_json=? WHERE account=? AND target=?',
                    (state,reason,plan,account,target))
        result[key] = (state, reason)
    return result,cohort.snapshot


def _coverage_order(sql,account):
    """Use applied Ledger order, not lexical execution or timestamps."""
    return [r[0] for r in _rows(sql,"""SELECT c.execution FROM audit_trail a
        JOIN operation_registry r ON r.operation_id=a.operation_id
        JOIN order_coverage c ON c.execution=json_extract(r.plan_json,'$.args.execution')
        WHERE c.account=? AND a.reason IN ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH') ORDER BY a.audit_id""",(account,))]


def _coverage_acquisition_day(row, detail=None):
    """Legacy coverage uses its Work day; cross-day evidence carries its day.

    Authority for the new field is established by capture-bound command replay,
    not by this accessor. Existing callers use verified projections.
    """
    work_day = parse_identifier(row[1]).work_date.isoformat()
    if detail is None:
        detail = json.loads(row[7])
    if "acquisition_day" not in detail:
        return work_day
    actual = detail["acquisition_day"]
    if type(actual) is not str or date.fromisoformat(actual).isoformat()!=actual or actual<=work_day:
        raise ValueError("CAPTURE_DAY_OR_ACCOUNT_MISMATCH")
    return actual


def _close_cutoff_facts(domain,account,day,coverage_execution,coverage_order,*,fact_day=None,release_proofs=None):
    """Existing per-item current fact proof shared by admission and closure.

    Incomplete unrelated coverage is not a selected-item failure. Structural
    coverage/identity errors are not normal closure deferrals.
    """
    coverages={r[1]:r for r in domain['order_coverage'] if r[0]==account}
    if (len(coverage_order)!=len(coverages) or set(coverage_order)!=set(coverages)):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    if not coverage_order or coverage_order[-1]!=coverage_execution:
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    cutoff=coverages[coverage_execution]
    if parse_identifier(coverage_execution).work_date.isoformat()!=day:
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    latest={}; first_seen={}; acquisition_days={}
    for e in coverage_order:
        d=json.loads(coverages[e][7])
        acquisition_days[e]=_coverage_acquisition_day(coverages[e],d)
        for ref in d['occurrences']:
            first_seen.setdefault(tuple(ref),acquisition_days[e])
        for item,outcome in d['outcomes'].items():
            latest[item]=(e,outcome,d['occurrences'])
    fact_day=day if fact_day is None else fact_day
    occurrences={tuple(r[:3]):r for r in domain['order_observations']}
    items={r[1]:r for r in domain['order_items']}
    quantities={r[1]:r[3] for r in domain['shipment_items']}
    shipments={r[1]:r for r in domain['shipments']}
    def verified(row,expected):
        item=row[2]; info=latest.get(item); record=items[item]
        if (info is None or info[1]!=expected or acquisition_days[info[0]]!=fact_day
                or record[3]!=record[4] or record[4] is None or row[6] is not None):
            return False
        confirmed=_observation(record[4]); refs=[occurrences[tuple(ref)] for ref in info[2]]
        if first_seen.get(confirmed.occurrence)!=fact_day:
            return False
        return any(r[3]==item and _observation(r[4]).facts==confirmed.facts and
                   _observation(r[4]).version==confirmed.version for r in refs)
    def local_hold(row):
        target=row[1]; i=items[row[2]]
        prior=(i[2],i[3],i[4],target,*row[3:8])
        return _local_current(prior,quantities[target]) and (verified(row,'LOCAL_HOLD') or
            (release_proofs and _released_current(row,domain,fact_day,coverage_execution,verified,release_proofs)))
    return cutoff,shipments,verified,local_hold,latest


def _record_safe_release(proofs, plan, work, changes):
    """Collect only verified prefix safe release deltas, not row labels.

    Caller has validated the APPLIED event (live) or just validated its full
    chronological transition (replay). No durable proof or new authority.
    """
    args=plan['args']
    if plan['action']!='FINISH_CLOSE_CYCLE' or (args.get('cross_day_contract')!=1 and args.get('scope_contract')!=1):
        return
    for delta in changes:
        if delta['table']!='shipments': continue
        before,after=delta['before'],delta['after']
        if before is None or after is None: continue
        t=after[1]; res=args['resolutions'].get(t,{})
        if (res.get('disposition')=='SAFE_UNSHIPPED' and before[6]==work and
                before[:3]==after[:3] and before[3] in ('FROZEN','FROZEN_HELD') and
                after[3:5] in (['OPEN','PLANNED'],['HELD',_LOCAL_UNREGISTERED]) and after[6:]==[None,None,None]):
            proofs[(after[0],t)]=(args.get('rollover_day',parse_identifier(work).work_date.isoformat()),args['coverage_execution'],
                                   tuple(res['occurrence']),tuple(after))


def _verified_safe_releases(sql,account):
    """Read existing physical release deltas only inside verified SQL paths."""
    proofs={}
    for work,text,event in _rows(sql,"""SELECT r.work_code,r.plan_json,r.result_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id
        WHERE r.state='APPLIED' AND a.reason='FINISH_CLOSE_CYCLE' ORDER BY a.audit_id"""):
        if parse_identifier(work).account_code!=account: continue
        plan=json.loads(text)
        if plan['args'].get('cross_day_contract')==1 or plan['args'].get('scope_contract')==1:
            from ._ledger_v2 import _event
            _record_safe_release(proofs,plan,work,_event(event)['changes'])
    return proofs


def _release_covers_item(proof,day,info,coverage_positions):
    """Check the latest item outcome against the verified release cutoff.

    A subsequent unrelated coverage does not invalidate the release. The
    latest item outcome must still belong to the verified release prefix.
    Callers separately check acquisition day, occurrence, plan and ownership.
    """
    return (proof is not None and info is not None and proof[0]==day and
            info[0] in coverage_positions and proof[1] in coverage_positions and
            coverage_positions[info[0]]<=coverage_positions[proof[1]])


def _released_current(row,domain,day,coverage_execution,verified,proofs,*,latest_item=None,coverage_positions=None):
    proof=proofs.get((row[0],row[1]))
    if not proof or proof[3]!=tuple(row): return False
    # LOCAL_HOLD keeps its existing classification pending separate F02 review.
    if coverage_positions is None:
        if proof[:2]!=(day,coverage_execution): return False
    elif not _release_covers_item(proof,day,latest_item,coverage_positions): return False
    item=next(i for i in domain['order_items'] if i[1]==row[2])
    if item[4] is None: return False
    confirmed=_observation(item[4]); plan=json.loads(row[5])
    qty=next(i[3] for i in domain['shipment_items'] if i[1]==row[1])
    return (confirmed.occurrence==proof[2] and plan['observation']==asdict(confirmed) and
            plan['quantity']==qty and any(verified(row,outcome) for outcome in ('FROZEN_UNCHANGED','FROZEN_OBSERVED')))


def _start_close_cutoff(domain,account,day,kind,targets,coverage_execution,coverage_order,*,close_contract=False,release_proofs=None):
    """The common selected-OPEN proof; strict historical F remains readable.

    Return the original F cutoff classification for the existing replay only.
    No persistent evidence or alternative query/close engine.
    """
    cutoff,shipments,verified,local_hold,latest=_close_cutoff_facts(domain,account,day,coverage_execution,coverage_order,release_proofs=release_proofs)
    coverage_positions={e:i for i,e in enumerate(coverage_order)}
    strict_final=kind=='F' and not close_contract
    if strict_final and cutoff[5]!='SUCCESS':
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    eligible={t for t,r in shipments.items() if r[3]=='OPEN'}
    selected=set(targets)
    if not selected<=eligible or (strict_final and selected!=eligible) or (not selected and eligible):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    for t in selected:
        if not (verified(shipments[t],'PLANNED') or (release_proofs and
                _released_current(shipments[t],domain,day,coverage_execution,verified,release_proofs,
                                  latest_item=latest.get(shipments[t][2]),coverage_positions=coverage_positions))):
            raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    if kind!='F': return None
    # An expected but missing item at the cutoff is already known, even
    # before its first shipment row is created by the ordinary query engine.
    initial={_target(account,item):'MISSING' for item,info in latest.items() if info[1]=='MISSING'}
    for t,row in shipments.items():
        # Only a positively confirmed local hold can later become a safe
        # newly eligible residual. Never infer that from the HELD label.
        safe=row[3]=='HELD' and local_hold(row)
        initial[t]='LOCAL_HOLD' if safe else row[3]
        if strict_final and t not in selected and row[3] not in ('MOCK_COMPLETED','EXCLUDED') and not safe:
            raise BoundaryError('ORDER_FINAL_UNRESOLVED')
    return initial


def _session_closure_scope(plan,work,domain,history,works,sessions,roots,last_event,raw_rows,dispositions=None):
    """Closure-only exclusions from an already verified chronological prefix.

    No lifecycle transfer or persisted proof. Old frozen owners stay intact.
    Roots contain only validated applied full captures and their event indexes.
    """
    from ._day_start_capture import _require_handoff_root
    args=plan['args']; q=parse_identifier(args['coverage_execution'])
    account=q.account_code; day=q.work_date.isoformat()
    cutoff,ships,_,_,latest=_close_cutoff_facts(domain,account,day,args['coverage_execution'],history)
    if cutoff[5]!='SUCCESS': return True,()
    covers={r[1]:r for r in domain['order_coverage']}
    selected=set(args.get('targets',args.get('resolutions',{})))
    excluded=set(); blocked=False
    for w,s in works.items():
        row=s['work'][0]
        if row[1]!=account or w==work or row[6] in ('SUCCEEDED','ROLLED_OVER'): continue
        if row[2]>=day or row[6] not in ('FAILED','PARTIAL') or not s['attempts'] or any(a[3]=='RUNNING' for a in s['attempts']):
            blocked=True; continue
        if row[3]=='Q':
            executions={a[0] for a in s['attempts']}
            if s['run'] or raw_rows is None or any(r[0] in executions for r in raw_rows):
                blocked=True; continue
            # Root application already proved retirement_contract:2 scope
            # against the prefix (including prior PARTIAL and deferred items).
            # Require a subsequent root in this actual business day and
            # evidence for each root obligation through the latest coverage.
            ok=False
            for root,index in roots:
                e=root['execution']; p=parse_identifier(e)
                if (p.account_code!=account or p.work_date.isoformat()!=day or
                        index<=last_event.get(w,0) or e not in covers or
                        _coverage_acquisition_day(covers[e])!=day): continue
                try: _require_handoff_root(root,day)
                except ValueError: continue
                tail=history[history.index(e):]; outcomes={}
                for ex in tail:
                    outcomes.update(json.loads(covers[ex][7])['outcomes'])
                if all(outcomes.get(i) not in (None,'HOLD','MISSING') for i in root['batch']['expected_items']):
                    ok=True; break
            if not ok: blocked=True
            continue
        prior_session=sessions.get((account,row[2]),[])
        if (row[3] not in ('P','F') or len(prior_session)!=1 or prior_session[0][0]!=row[5] or
                not s['run'] or s['run'][0][1]!=row[5]):
            blocked=True; continue
        snapshot={**s,'session':prior_session,'order_domain':domain}
        prior_done=(dispositions or {}).get(w)
        owned={t for t,r in ships.items() if r[6]==w and r[3] in ('FROZEN','FROZEN_HELD')}
        if (owned & selected or not _independent_partial_resume(snapshot,w,history,close_contract=True,
                rollover_day=day,require_fresh_occurrence=True,dispositions=prior_done,require_all=True) or
                any(covers[latest[ships[t][2]][0]][5]!='SUCCESS' for t in owned)):
            blocked=True; continue
        excluded.update(owned)
    return blocked,tuple(sorted(excluded))


def _record_prior_session_scope(scopes,query_sessions,plan,work,before,after,history,roots,sessions):
    """Derive actual Session obligations from validated prefix events only.

    A newer capture's source-only items belong to its acquisition day, not
    the older Work on which a prior-only capture was applied. Foreign Run
    ownership is not acquired merely by observing that shipment. This is
    transient replay state, never stored or supplied by a caller.
    """
    from ._day_start_capture import _scope_context, _deferred_retirement_items, _retirement_step
    p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
    args=plan['args']; action=plan['action']
    def scope(d):
        return scopes.setdefault((account,d),{'ordinary':set(),'deferred':set()})
    def transfer(d,items):
        # A proven later intake retires only the ordinary responsibility of
        # earlier Sessions. Never discharge a source-only obligation this way.
        # Subsequent observations of the transferred item belong to its new
        # scope, not the old Session's historical union of expected items.
        for (a,old_day),s in scopes.items():
            if a==account and old_day<d: s['ordinary'].difference_update(items)
    if action in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
        execution=args['execution']
        old=before['order_domain']; new=after['order_domain']
        old_rows={r[1]:r for r in old['order_coverage']}
        row=next(r for r in new['order_coverage'] if r[1]==execution)
        actual=_coverage_acquisition_day(row); detail=json.loads(row[7]); expected=set(detail['expected'])
        owners={r[2]:parse_identifier(r[6]).work_date.isoformat() for r in old['shipments'] if r[6] is not None}
        foreign={i for i,d in owners.items() if d!=actual}
        if after['session'] and after['work'][0][5]==after['session'][0][0]:
            query_sessions[execution]=after['session'][0][0]
            current=scope(day)
            foreign_work={i for i,d in owners.items() if d!=day}
            if day==actual:
                inherited=_deferred_retirement_items(account,old_rows,history,roots,contract=2)
                if not before['session']:
                    previous,known,_=_scope_context(account,old,history,row[2])
                    expected.update(previous|known)
                current['deferred'].update((inherited&expected)-foreign_work)
            # Applied expected belongs to the actual Work. Only source-only
            # omissions (below) use acquisition-day attribution.
            current['ordinary'].update(expected-foreign_work)
            if day==actual and after['session'][0][3]=='OPEN' and any(a==account and d<day and s['ordinary'] for (a,d),s in scopes.items()):
                _,ships,verified,local_hold,_=_close_cutoff_facts(new,account,day,execution,[*history,execution])
                acquired={r[2] for r in ships.values() if r[2] in current['ordinary'] and (
                    (r[3]=='OPEN' and verified(r,'PLANNED')) or
                    (r[3]=='EXCLUDED' and verified(r,'EXCLUDED')) or local_hold(r))}
                transfer(day,acquired)
        # Discharge only according to existing contract 2. Later omissions
        # enter their own acquisition-day scope after this discharge.
        for (a,_),s in scopes.items():
            if a==account: _retirement_step(s['deferred'],row,(),contract=2)
        if action=='FINISH_DAY_START_QUERY' and args['capture_command'] is None:
            from ._day_start_capture import _binding_shape
            capture=_binding_shape(args,execution)
            omitted=set(capture.expected_items)-set(detail['expected'])-foreign
            if omitted: scope(actual)['deferred'].update(omitted)
    elif action in ('START_CLOSE','FREEZE','REVISE') and after['run']:
        # Run revisions are independently verified by the common engine.
        # A detached target remains in the original Session's historical scope.
        targets={r[1]:r[2] for r in after['order_domain']['shipments']}
        for revision in after['revisions']:
            scope(day)['ordinary'].update(targets[t] for t in json.loads(revision[2]))
        if action=='START_CLOSE':
            transfer(day,{targets[t] for t in args['targets']})
    elif action=='FINISH_CLOSE_CYCLE' and args.get('rollover_day'):
        # The existing common cycle has already proved a safe release and
        # current fact identity. A newer OPEN Session that actually acquired
        # that coverage can now take the released target, without requerying.
        acquisition=args['rollover_day']; ex=args['coverage_execution']
        later=sessions.get((account,acquisition),[])
        if len(later)==1 and later[0][3]=='OPEN' and query_sessions.get(ex)==later[0][0]:
            targets={r[1]:r[2] for r in after['order_domain']['shipments']}
            acquired={targets[t] for t,r in args['resolutions'].items() if r['disposition']=='SAFE_UNSHIPPED'}
            scope(acquisition)['ordinary'].update(acquired)
            transfer(acquisition,acquired)


def _prior_session_eligible(plan,work,domain,history,works,sessions,scopes,query_sessions,raw_rows,*,raw_handoffs=()):
    """Independent prior closure, shared by protected APPLY and replay.

    Ordinary expected items can be individually resolved despite unrelated
    PARTIAL coverage. Source-only omissions retain contract-2 discharge.
    No owner, observation, external effect or checkpoint is changed here.
    """
    args=plan['args']; p=parse_identifier(work); q=parse_identifier(args['coverage_execution'])
    account=p.account_code; day=p.work_date.isoformat()
    if (args['work']!=work or p.kind.value!='work' or p.work_kind.value!='Q' or p.work_no!=1 or
            q.kind.value!='execution' or q.work_kind.value!='Q' or q.account_code!=account or
            not history or history[-1]!=args['coverage_execution'] or work not in works):
        return False
    session=sessions.get((account,day),[]); anchor=works[work]['work'][0]
    if (len(session)!=1 or session[0][3]!='OPEN' or anchor[5]!=session[0][0] or
            (account,day) not in scopes): return False
    covers={r[1]:r for r in domain['order_coverage']}
    if set(covers)!=set(history) or len(covers)!=len(history):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    actual=_coverage_acquisition_day(covers[history[-1]])
    if actual<=day or actual!=max(_coverage_acquisition_day(r) for r in covers.values()): return False
    own=[]
    for w,s in works.items():
        row=s['work'][0]
        if row[1]!=account: continue
        if row[6]=='RUNNING' or row[2]>actual: return False
        if row[2]==day or row[5]==session[0][0]:
            own.append(s)
            if (row[6] not in ('SUCCEEDED','ROLLED_OVER') or
                    any(a[3]=='RUNNING' for a in s['attempts']) or
                    any(r[3] not in ('COMPLETED','ROLLED_OVER') for r in s['run'])):
                return False
    # Only a contract-2 HANDOFF already verified in this replay prefix can
    # supersede a raw-bearing Q. Its original attempts and files remain.
    # Other retirement routes retain the original raw protection; the usual
    # deferred, owner, observation and Session eligibility checks still apply.
    if raw_rows is None: return False
    retired_attempts={a[0] for s in own if s['work'][0][3]=='Q' and s['work'][0][6]=='ROLLED_OVER'
                      and s['work'][0][0] not in raw_handoffs for a in s['attempts']}
    if any(r[0] in retired_attempts for r in raw_rows): return False
    scope=scopes[(account,day)]
    if scope['deferred']: return False
    _,ships,_,_,latest=_close_cutoff_facts(domain,account,q.work_date.isoformat(),history[-1],history,fact_day=actual)
    by_item={r[2]:r for r in ships.values()}
    items={r[1]:r for r in domain['order_items']}; quantities={r[1]:r[3] for r in domain['shipment_items']}
    facts={}
    for item in scope['ordinary']:
        row=by_item.get(item); info=latest.get(item)
        if row is None or info is None: return False
        owner=row[6]
        if owner is not None and owner not in works:
            raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        if owner is not None and parse_identifier(owner).work_date.isoformat()>day:
            # A later real Run can acquire only an unfrozen, currently
            # verified target via the existing start-close transition. Exact
            # owner/revision/Run validation is already part of prefix replay.
            owned=works[owner]; o=owned['work'][0]; runs=owned['run']
            sess=sessions.get((account,o[2]),[])
            if (len(sess)!=1 or o[5]!=sess[0][0] or len(runs)!=1 or runs[0][1]!=o[5] or
                    not any(rev[1]==row[7] and row[1] in json.loads(rev[2]) for rev in owned['revisions'])):
                raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
            if row[3] in ('FROZEN','FROZEN_HELD','MOCK_COMPLETED'): continue
            return False
        if info[1] in ('HOLD','MISSING'): return False
        if row[3] in ('MOCK_COMPLETED','EXCLUDED'): continue
        if owner is not None: return False
        ex=info[0]; acquisition=_coverage_acquisition_day(covers[ex]); later=sessions.get((account,acquisition),[])
        # An unowned live obligation needs actual intake by a newer OPEN
        # Session, not merely a prior-only capture on the older Work.
        if (acquisition<=day or len(later)!=1 or later[0][3]!='OPEN' or
                query_sessions.get(ex)!=later[0][0] or item not in scopes.get((account,acquisition),{}).get('ordinary',())):
            return False
        if acquisition not in facts:
            facts[acquisition]=_close_cutoff_facts(domain,account,q.work_date.isoformat(),history[-1],history,fact_day=acquisition)[2:4]
        verified,local_hold=facts[acquisition]
        # Same current-fact and local-hold rules as normal Day Start switch;
        # frozen outcomes here require the already verified detached release.
        if row[3]=='OPEN' and any(verified(row,o) for o in ('PLANNED','FROZEN_UNCHANGED','FROZEN_OBSERVED')):
            continue
        record=items[item]
        if row[3]=='HELD' and (local_hold(row) or (_local_current((record[2],record[3],record[4],row[1],*row[3:8]),quantities[row[1]]) and
                any(verified(row,o) for o in ('FROZEN_UNCHANGED','FROZEN_OBSERVED')))):
            continue
        return False
    return True


def _session_close_eligible(domain,account,day,coverage_execution,coverage_order,*,initial,release_targets=(),other_unresolved=False,prior_frozen=(),release_proofs=None,earlier_releases=()):
    """Normal termination eligibility, after common disposition.

    False is not a failed close. Existing authoritative shape, identity and
    history checks remain exceptions rather than being caught as deferral.
    """
    if type(initial) is not dict:
        raise BoundaryError('ORDER_CYCLE_START_REQUIRED')
    cutoff,shipments,verified,local_hold,latest=_close_cutoff_facts(domain,account,day,coverage_execution,coverage_order,release_proofs=release_proofs)
    coverage_positions={e:i for i,e in enumerate(coverage_order)}
    if other_unresolved or cutoff[5]!='SUCCESS': return False
    for t,row in shipments.items():
        if t in release_targets or t in prior_frozen or row[3] in ('MOCK_COMPLETED','EXCLUDED'): continue
        if row[3]=='OPEN':
            if (t in initial and initial[t]!='LOCAL_HOLD' and t not in earlier_releases) or not (verified(row,'PLANNED') or (release_proofs and
                    _released_current(row,domain,day,coverage_execution,verified,release_proofs,
                                      latest_item=latest.get(row[2]),coverage_positions=coverage_positions))):
                return False
        elif not local_hold(row): return False
    return True


def _residual_scope(before, work, dispositions, *, local=False):
    """Original atomic scope minus prior APPLIED exact dispositions.

    `local` is for event encoding only: it cannot establish the history prefix.
    Live execution and chronological replay must supply verified dispositions.
    """
    if len(before['revisions'])!=1 or before['revisions'][0][1]!=1:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    scope=json.loads(before['revisions'][0][2]); domain=before['order_domain']
    ships={r[1]:r for r in domain['shipments']}
    if not scope or set(scope.values())!={'ELIGIBLE'} or not set(scope)<=set(ships):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    owned={t for t,r in ships.items() if r[6]==work}
    frozen={t for t in owned if ships[t][3] in ('FROZEN','FROZEN_HELD')}
    mock={t for t in owned if ships[t][3]=='MOCK_COMPLETED'}
    if any(ships[t][7]!=1 for t in owned) or owned!=frozen|mock or not owned<=set(scope):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    if local:
        # No authority is inferred: full replay independently verifies D.
        dispositions={t:'MOCK_COMPLETED' if t in mock else 'SAFE_UNSHIPPED' for t in set(scope)-frozen}
    if type(dispositions) is not dict or not set(dispositions)<=set(scope) or set(dispositions.values())-{'MOCK_COMPLETED','EXCLUDED','SAFE_UNSHIPPED'}:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    residual=set(scope)-set(dispositions)
    done_mock={t for t,d in dispositions.items() if d=='MOCK_COMPLETED'}
    detached=set(dispositions)-done_mock
    boxes={b[1] for b in domain['mock_box_tracking'] if b[2]==work}
    if frozen!=residual or mock!=done_mock or boxes!=done_mock or owned!=residual|done_mock or detached&owned:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    if any(ships[t][8] is not None for t in residual):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    return residual


def _record_dispositions(prior, args):
    """Accumulate exact already-validated FINISH dispositions once."""
    current={t:r['disposition'] for t,r in args['resolutions'].items()}
    if not current or set(prior)&set(current):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    return {**prior,**current}


def _verified_dispositions(sql, work):
    """Read the existing registry inside a fully verified live SQL path."""
    prior={}
    for text, in _rows(sql,"SELECT plan_json FROM operation_registry WHERE work_code=? AND state='APPLIED' AND json_extract(plan_json,'$.action')='FINISH_CLOSE_CYCLE' ORDER BY sequence_no",(work,)):
        prior=_record_dispositions(prior,json.loads(text)['args'])
    return prior


def _independent_partial_resume(before,work,coverage_order,*,close_contract=False,rollover_day=None,require_fresh_occurrence=False,release_proofs=None,dispositions=None,require_all=False):
    """Only the existing frozen close scope may resume during an unrelated Q gap.

    No new shipment authority: actual close still checks current MASTER,
    dispositions, box matching, and the latest coverage. Works on the live
    snapshot and the same chronological history prefix in full replay.
    """
    p=parse_identifier(work); day=p.work_date.isoformat(); domain=before['order_domain']
    if (p.work_kind.value not in (('P','F') if close_contract else ('P',)) or len(before['session'])!=1 or before['session'][0][3]!='OPEN' or
            len(before['work'])!=1 or before['work'][0][0]!=work or before['work'][0][6] not in ('PARTIAL','FAILED') or
            len(before['run'])!=1 or before['run'][0][0]!=work or before['run'][0][3]!='IN_PROGRESS' or
            len(before['revisions'])!=1 or before['revisions'][0][1]!=1):
        return False
    scope=json.loads(before['revisions'][0][2]); covers={c[1]:c for c in domain['order_coverage']}
    if not scope or set(scope.values())!={'ELIGIBLE'} or len(coverage_order)!=len(covers) or set(coverage_order)!=set(covers):
        return False
    fact_day=day if rollover_day is None else rollover_day
    if rollover_day is not None and (rollover_day<=day or not coverage_order or
            _coverage_acquisition_day(covers[coverage_order[-1]])!=rollover_day):
        return False
    ships={r[1]:r for r in domain['shipments'] if r[6]==work}
    if dispositions is not None:
        residual=_residual_scope(before,work,dispositions)
        ships={t:ships[t] for t in residual}
    elif set(ships)!=set(scope) or any(b[1] in scope for b in domain['mock_box_tracking']):
        return False
    coverage_positions={e:i for i,e in enumerate(coverage_order)}
    latest={}; acquisition_days={}; first_seen={}; refs={tuple(r[:3]):r for r in domain['order_observations']}
    for e in coverage_order:
        d=json.loads(covers[e][7]); acquisition_days[e]=_coverage_acquisition_day(covers[e],d); by_item={refs[tuple(r)][3]:tuple(r) for r in d['occurrences']}
        if require_fresh_occurrence:
            for ref in by_item.values(): first_seen[ref]=min(first_seen.get(ref,acquisition_days[e]),acquisition_days[e])
        for item,outcome in d['outcomes'].items():
            latest[item]=(e,outcome,by_item.get(item))
    items={r[1]:r for r in domain['order_items']}
    def eligible(sh):
        info=latest.get(sh[2]); item=items[sh[2]]
        if (sh[7]!=1 or sh[8] is not None or item[4] is None or sh[5] is None or info is None or
                acquisition_days[info[0]]!=fact_day or info[2] is None or
                (require_fresh_occurrence and first_seen.get(info[2])!=fact_day)):
            return False
        observed=_observation(refs[info[2]][4]); confirmed=_observation(item[4])
        if rollover_day is not None:
            decision=_frozen_fact_decision(observed,PriorDelivery(confirmed,'FROZEN'))
            if not ((observed.status=='PAID' and decision.action in ('KEEP','UPDATE','REGISTER')) or
                    (decision.action,decision.reason)==('EXCLUDE','CANCELLED')):
                return False
        # A validated post-release START may have frozen a freshly planned
        # target whose original query outcome remains FROZEN_OBSERVED. The
        # exact APPLIED release (not the label) must still match today's fact.
        released=False
        if (release_proofs and rollover_day is None and sh[3]=='FROZEN' and info[1]=='FROZEN_OBSERVED'):
            proof=release_proofs.get((sh[0],sh[1]))
            if _release_covers_item(proof,day,info,coverage_positions) and proof[2]==confirmed.occurrence:
                prior=proof[3]; prior_plan=json.loads(prior[5]); current_plan=json.loads(sh[5])
                qty=next(r[3] for r in domain['shipment_items'] if r[1]==sh[1])
                released=(prior[:3]==tuple(sh[:3]) and prior[3:5]==('OPEN','PLANNED') and
                          prior_plan['observation']==current_plan['observation']==asdict(confirmed) and
                          prior_plan['quantity']==current_plan['quantity']==qty and info[2]==confirmed.occurrence)
        if sh[3]=='FROZEN' and (info[1] in ('PLANNED','FROZEN_UNCHANGED') or released):
            if observed.facts!=confirmed.facts or observed.version<confirmed.version:
                return False
        elif sh[3:5]==['FROZEN_HELD',_FROZEN_OBSERVED] and info[1]==_FROZEN_OBSERVED:
            d=_frozen_fact_decision(observed,PriorDelivery(confirmed,'FROZEN'))
            if d.action not in ('KEEP','UPDATE','REGISTER') and (d.action,d.reason)!=('EXCLUDE','CANCELLED'):
                return False
        else:
            return False
        return True
    return bool(ships) and (all if dispositions is None or require_all else any)(eligible(sh) for sh in ships.values())


def _schema6_run_scope(sql, account, work, binding):
    """Candidate-only: inspect the existing Run and latest scope, not authority."""
    from ._persistent_schema import _verify_ops_schema6_binding
    _verify_ops_schema6_binding(sql, binding)
    row = _one(sql, "SELECT w.kind FROM work_executions w JOIN close_runs r ON r.work=w.work "
               "JOIN work_sessions s ON s.session=r.session WHERE w.work=? AND w.account=? "
               "AND w.state='RUNNING' AND r.state='IN_PROGRESS' AND s.state='OPEN'", (work,account))
    if not row or row[0] not in ('P','F'):
        raise BoundaryError('ORDER_SCOPE_UNRESOLVED')
    rev = _one(sql, 'SELECT revision,scope_json FROM run_scope_revisions WHERE work=? ORDER BY revision DESC LIMIT 1', (work,))
    if not rev:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    scope = json.loads(rev[1])
    if type(scope) is not dict or any(v not in ('ELIGIBLE','HELD') for v in scope.values()):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    return rev[0], scope


def _schema6_current_plans(sql, config, account, targets, *, state, work=None, revision=None):
    """Rebuild selected deliveries using the existing planner and durable lines.

    This is a synthetic domain step, not a fresh API capture or semantic replay.
    Only the selected deliveries are inspected; unrelated HELD rows are not a
    reason to refuse an otherwise valid delivery. No row is changed here.
    """
    from ._claim_stage_context import context_index
    claim_context=context_index(json.loads(r[0]) for r in _rows(sql,'SELECT detail_json FROM order_coverage WHERE account=?',(account,)))
    observations, groups, selected = [], [], []
    for target in targets:
        sh = _one(sql, 'SELECT * FROM shipments WHERE account=? AND target=?', (account,target))
        if not sh or sh[4] != state or sh[7:10] != (work,revision,None) or not sh[6]:
            raise BoundaryError('ORDER_NOT_FREEZABLE' if state=='OPEN' else 'ORDER_SCOPE_UNRESOLVED')
        if target != _target(account,sh[3]):
            raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        saved = json.loads(sh[6])
        if (saved.get('schema_version') != 6 or saved.get('delivery') !=
                {'order_key':sh[2],'external_delivery_key':sh[3],'route':'HANJIN'}):
            raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        rows = _rows(sql, 'SELECT a.item_key,a.quantity,a.order_key,i.order_key,i.latest_json,i.confirmed_json '
                     'FROM shipment_items a JOIN order_items i USING(account,item_key) '
                     'WHERE a.account=? AND a.target=? ORDER BY a.item_key', (account,target))
        lines = []
        for key,qty,parent,item_parent,latest,confirmed in rows:
            if parent!=sh[2] or item_parent!=parent or not confirmed or latest!=confirmed:
                raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
            o = _observation(confirmed)
            if o.key!=(account,key) or o.order_key!=parent or not _one(sql,
                    'SELECT 1 FROM order_observations WHERE account=? AND response_ref=? AND object_ref=? AND item_key=? AND observation_json=?',
                    (*o.occurrence,key,confirmed)):
                raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
            d=resolve_observation(o,claim_context=claim_context)
            expected=0 if d.action=='EXCLUDE' and d.reason=='CANCELLED' else d.quantity
            if expected is None or qty!=expected:
                raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
            lines.append({'observation':asdict(o),'quantity':qty})
            observations.append(o)
        if not rows or saved.get('lines')!=lines:
            raise BoundaryError('ORDER_DELIVERY_COMPOSITION_MISMATCH')
        groups.append(DeliveryComposition(account,sh[2],sh[3],tuple(r[0] for r in rows),True,'HANJIN'))
        selected.append(sh)
    cohort=plan_cohort(config.repository,account,tuple(observations),(),contract_id=config.contract_id,
                       limits=config.limits,delivery_groups=tuple(groups),claim_context=claim_context)
    if cohort.status!='CANDIDATES' or any(c.status!='PLANNED' or c.packing is None for c in cohort.candidates):
        raise BoundaryError('ORDER_FREEZE_PLAN_HELD')
    plans={sh[1]:_grouped_plan_evidence(cohort,c) for sh,c in zip(selected,cohort.candidates,strict=True)}
    return selected, plans


def freeze_orders(sql,config,account,work,scope,*,binding=None):
    if _above_limit(len(scope),config.limits.deliveries): raise BoundaryError('ORDER_SCOPE_LIMIT')
    if binding is not None:
        rev, durable = _schema6_run_scope(sql,account,work,binding)
        if rev!=1 or not scope or scope!=durable or any(v!='ELIGIBLE' for v in scope.values()):
            raise BoundaryError('ORDER_SCOPE_CONFLICT')
        rows,plans=_schema6_current_plans(sql,config,account,tuple(scope),state='OPEN')
        prepared=((sh[1],plans[sh[1]]) for sh in rows)
    else:
        rows=[]
        for target in scope:
            r=_one(sql,'SELECT item_key,state,run_work FROM shipments WHERE account=? AND target=?',(account,target))
            if not r or r[1:]!=('OPEN',None): raise BoundaryError('ORDER_NOT_FREEZABLE')
            row=_get(sql,account,r[0])
            if not row[2] or row[1]!=row[2]: raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
            rows.append(row)
        observations=tuple(_observation(row[2]) for row in rows)
        cohort=plan_cohort(config.repository,account,observations,tuple(PriorDelivery(o,'OPEN') for o in observations),contract_id=config.contract_id,limits=config.limits)
        if cohort.status!='CANDIDATES' or any(c.packing is None or c.packing.status!='PLANNED' for c in cohort.candidates):
            raise BoundaryError('ORDER_FREEZE_PLAN_HELD')
        prepared=((row[3],_plan_evidence(cohort,candidate)) for row,candidate in zip(rows,cohort.candidates,strict=True))
    for target,plan in prepared:
        if sql.execute("UPDATE shipments SET state='FROZEN',reason='MOCK_FROZEN',plan_json=?,run_work=?,scope_revision=1 WHERE account=? AND target=? AND state='OPEN' AND run_work IS NULL",(plan,work,account,target))[1]!=1:
            raise BoundaryError('ORDER_FREEZE_CONFLICT')


def _complete_schema6_mock_rows(sql,config,account,work,evidence,boxes,targets,*,binding):
    """Candidate P/F shared delivery mutation only; never finish Run/Session.

    The managed close/coverage/semantic replay path must later bind the latest
    external observations and dispositions before invoking this internal step.
    Caller transaction owns commit/rollback; no API or authority is granted.
    """
    rev,scope=_schema6_run_scope(sql,account,work,binding)
    if type(targets) is not tuple or not targets or len(set(targets))!=len(targets) or any(scope.get(t)!='ELIGIBLE' for t in targets):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    box_payload(config,boxes,account,work)
    selected,plans=_schema6_current_plans(sql,config,account,targets,state='FROZEN',work=work,revision=rev)
    for sh in selected:
        if _one(sql,'SELECT 1 FROM mock_box_tracking WHERE account=? AND target=?',(account,sh[1])):
            raise BoundaryError('MOCK_TRACKING_ALREADY_USED')
    rows=[(sh[1],sh[4],sh[8],sh[6]) for sh in selected]
    _complete_mock_rows(sql,config,account,work,evidence,boxes,rows,current_plans=plans)


def revise_orders(sql,account,work,expected_revision,scope):
    rows=_rows(sql,'SELECT target,state,scope_revision FROM shipments WHERE account=? AND run_work=?',(account,work))
    if {r[0] for r in rows}!=set(scope) or any(r[2]!=expected_revision for r in rows): raise BoundaryError('ORDER_SCOPE_CONFLICT')
    # No automatic release/exclusion or re-freeze authority in this increment.
    for target,state,_ in rows:
        if scope[target] not in ('ELIGIBLE','HELD') or (state=='FROZEN_HELD' and scope[target]!='HELD') or state not in ('FROZEN','FROZEN_HELD'):
            raise BoundaryError('ORDER_SCOPE_RELEASE_UNSUPPORTED')
        sql.execute('UPDATE shipments SET state=?,scope_revision=? WHERE account=? AND target=?',('FROZEN_HELD' if scope[target]=='HELD' else 'FROZEN',expected_revision+1,account,target))


def box_payload(config,boxes,account,work):
    if type(boxes) is not tuple or _above_limit(len(boxes),config.limits.boxes_per_cohort):
        raise ValueError('INVALID_MOCK_BOX_BATCH')
    for b in boxes:
        if type(b) is not MockBox or b.account!=account or b.work!=work:
            raise ValueError('MOCK_BOX_SCOPE_MISMATCH')
        _int(b.scope_revision); _int(b.ordinal); _text(b.target)
        representative_tracking_number((b.tracking_number,))
    return [asdict(b) for b in boxes]


def close_orders(sql,config,account,work,kind,evidence,boxes,empty):
    box_payload(config,boxes,account,work)
    rows=_rows(sql,'SELECT target,state,scope_revision,plan_json FROM shipments WHERE account=? AND run_work=? ORDER BY target',(account,work))
    if empty:
        if rows or boxes: raise BoundaryError('ORDER_EMPTY_CLOSE_CONFLICT')
        # No assertion of complete real API coverage. Only a completed synthetic
        # query of an explicit empty range with no remaining order qualifies.
        coverage=_rows(sql,'SELECT state,detail_json FROM order_coverage WHERE account=? ORDER BY checkpoint DESC,execution DESC LIMIT 1',(account,))
        if not coverage or coverage[0][0]!='SUCCESS' or json.loads(coverage[0][1])['expected']:
            raise BoundaryError('ORDER_EMPTY_COVERAGE_REQUIRED')
    else:
        if not rows or any(r[1]!='FROZEN' for r in rows): raise BoundaryError('ORDER_SCOPE_UNRESOLVED')
        _complete_mock_rows(sql,config,account,work,evidence,boxes,rows)
    if kind=='F' or empty:
        if _rows(sql,"SELECT 1 FROM shipments WHERE account=? AND state NOT IN ('EXCLUDED','MOCK_COMPLETED')",(account,)):
            raise BoundaryError('ORDER_FINAL_UNRESOLVED')


def _complete_mock_rows(sql,config,account,work,evidence,boxes,rows,*,current_plans=None):
    # Same-owner current master must still support the exact frozen
    # synthetic plan. This is not a distributed transaction and never
    # grants live dispatch permission. Only unrelated revision changes
    # are allowed; the frozen evidence remains at its original revision.
    if current_plans is None:
        observations=tuple(Observation(**json.loads(r[3])['observation']) for r in rows)
        fresh=plan_cohort(config.repository,account,observations,tuple(PriorDelivery(o,'OPEN') for o in observations),contract_id=config.contract_id,limits=config.limits)
        if fresh.status!='CANDIDATES': raise BoundaryError('ORDER_FROZEN_MASTER_CHANGED')
        current_plans={r[0]:_plan_evidence(fresh,c) for r,c in zip(rows,fresh.candidates,strict=True)}
    if any(not _same_frozen_plan(r[3],current_plans.get(r[0])) for r in rows):
        raise BoundaryError('ORDER_FROZEN_MASTER_CHANGED')
    counts={r[0]:json.loads(r[3])['plan']['box_count'] for r in rows}
    total=sum(counts.values())
    if any(not _valid_box_count(c,config.limits.boxes_per_delivery) for c in counts.values()) or total>=2**63 or _above_limit(total,config.limits.boxes_per_cohort) or total!=len(boxes): raise BoundaryError('MOCK_BOX_COUNT_MISMATCH')
    revisions={r[0]:r[2] for r in rows}
    # Check total first; no unbounded expansion.
    expected={(target,i) for target,count in counts.items() for i in range(1,count+1)}
    actual={(b.target,b.ordinal) for b in boxes}
    if expected!=actual or len(actual)!=len(boxes) or any(b.scope_revision!=revisions.get(b.target) for b in boxes):
        raise BoundaryError('MOCK_BOX_MATCH_MISMATCH')
    numbers=tuple(b.tracking_number for b in boxes)
    try: representative_tracking_number(numbers)
    except ValueError: raise BoundaryError('MOCK_TRACKING_DUPLICATE') from None
    for b in boxes:
        if _one(sql,'SELECT 1 FROM mock_box_tracking WHERE numeric_number=?',(str(int(b.tracking_number)),)):
            raise BoundaryError('MOCK_TRACKING_ALREADY_USED')
    # All matching checks precede representative selection per shipment.
    for b in boxes:
        sql.execute('INSERT INTO mock_box_tracking VALUES(?,?,?,?,?,?,?,?)',(account,b.target,work,b.scope_revision,b.ordinal,b.tracking_number,str(int(b.tracking_number)),evidence))
    for target in counts:
        representative=representative_tracking_number(tuple(b.tracking_number for b in boxes if b.target==target))
        sql.execute("UPDATE shipments SET state='MOCK_COMPLETED',reason='MOCK_RESULT_ONLY',representative=? WHERE account=? AND target=?",(representative,account,target))


def _same_dispatch_plan(frozen_text,current_text):
    """Ignore observation identity/order metadata, not dispatch facts."""
    a,b=json.loads(frozen_text),json.loads(current_text)
    for k in ('response_ref','object_ref','version'):
        b['observation'][k]=a['observation'][k]
    return _same_frozen_plan(_canonical(a),_canonical(b))


def _cycle_close_projection(before, args, work, coverage_order=None, *, release_plans=None, initial=None, other_unresolved=False, prior_frozen=(), local_close=None, _facts_only=False, release_proofs=None, dispositions=None):
    """Expected synthetic disposition, using verified historical facts.

    Release plans are recomputed from the actual current MASTER at execution;
    replay checks their semantics and the existing historical MASTER verifier
    independently recomputes the recorded plan at its recorded revision.
    The private facts-only branch is a pre-intent read check, returns no
    projection/authority, and never substitutes for complete APPLY validation.
    """
    from copy import deepcopy
    from .identifiers import IdentifierKind, WorkKind
    from .workflow_store import _token
    p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
    q=parse_identifier(args['coverage_execution']); ex=parse_identifier(args['execution'])
    common_final=args.get('close_contract') in (2,3)
    rollover_day=args.get('rollover_day'); rollover='rollover_day' in args
    if rollover and (type(rollover_day) is not str or date.fromisoformat(rollover_day).isoformat()!=rollover_day or rollover_day<=day or args['mock_boxes']!=[] or any(r.get('disposition') not in ('EXCLUDED','SAFE_UNSHIPPED') for r in args['resolutions'].values())):
        raise BoundaryError('ORDER_ROLLOVER_FACTS_REQUIRED')
    if _facts_only and not rollover: raise ValueError('ROLLOVER_PREFLIGHT_REQUIRED')
    fact_day=rollover_day if rollover else day
    evidence=_token(args['evidence'],'EVIDENCE_'); cfg=args['config']
    if (p.kind is not IdentifierKind.WORK or p.work_kind not in (WorkKind.P,WorkKind.F) or
            q.kind is not IdentifierKind.EXECUTION or q.work_kind is not WorkKind.Q or
            q.account_code!=account or (q.work_date.isoformat()!=rollover_day if args.get('cross_day_contract')==1 else q.work_date!=p.work_date) or
            ex.kind is not IdentifierKind.EXECUTION or (ex.account_code,ex.work_date,ex.work_kind,ex.work_no)!=(account,p.work_date,p.work_kind,p.work_no)):
        raise BoundaryError('ORDER_CLOSE_COVERAGE_INVALID')
    if (len(before['work'])!=1 or before['work'][0][0]!=work or before['work'][0][6]!='RUNNING' or
            len(before['session'])!=1 or before['session'][0][3]!='OPEN' or
            before['work'][0][5]!=before['session'][0][0] or len(before['run'])!=1 or before['run'][0][3]!='IN_PROGRESS' or
            not before['revisions'] or not before['attempts'] or before['attempts'][-1][0]!=args['execution'] or before['attempts'][-1][3]!='RUNNING'):
        raise BoundaryError('ORDER_SCOPE_UNRESOLVED')
    result=deepcopy(before); domain=result['order_domain']; old=before['order_domain']
    scope=json.loads(before['revisions'][-1][2]); rev=before['revisions'][-1][1]
    resolutions=args['resolutions']
    scoped=args.get('scope_contract')==1
    residual=_residual_scope(before,work,dispositions,local=coverage_order is None) if scoped else set(scope)
    if (type(resolutions) is not dict or not resolutions or not scope or (not set(resolutions)<=residual if scoped else set(resolutions)!=set(scope)) or
            set(scope)!=set(json.loads(before['revisions'][0][2])) or _above_limit(len(scope),cfg['limits']['deliveries'])):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    ships={r[1]:r for r in domain['shipments']}; items={r[1]:r for r in domain['order_items']}; alloc={r[1]:r for r in domain['shipment_items']}
    if not scoped and {t for t,r in ships.items() if r[6]==work}!=set(scope):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    covers={r[1]:r for r in old['order_coverage']}
    if args['coverage_execution'] not in covers or (p.work_kind is WorkKind.F and not common_final and covers[args['coverage_execution']][5]!='SUCCESS'):
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    # Full replay and actual execution have the exact ledger order; event
    # encoding alone checks local evidence and later full replay checks order.
    if coverage_order is not None and (len(coverage_order)!=len(covers) or set(coverage_order)!=set(covers) or not coverage_order or coverage_order[-1]!=args['coverage_execution']):
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    if rollover and _coverage_acquisition_day(covers[args['coverage_execution']])!=fact_day:
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    refs={tuple(r[:3]):r for r in old['order_observations']}; latest={}; supported=defaultdict(set); acquisition_days={}; first_seen={}
    for e in coverage_order if coverage_order is not None else covers:
        c=covers[e]; detail=json.loads(c[7]); acquisition_days[e]=_coverage_acquisition_day(c,detail); by_item={refs[tuple(r)][3]:tuple(r) for r in detail['occurrences']}
        if args.get('cross_day_contract')==1:
            for ref in by_item.values(): first_seen[ref]=min(first_seen.get(ref,acquisition_days[e]),acquisition_days[e])
        for item,outcome in detail['outcomes'].items():
            current=(outcome,by_item.get(item),e)
            latest[item]=current
            supported[item].add(current)
    counts={}; release_plans=release_plans or {}; release_targets=set()
    for t,res in resolutions.items():
        if type(res) is not dict or set(res)!={'disposition','occurrence'} or type(res['occurrence']) is not list or len(res['occurrence'])!=3 or any(type(v) is not str for v in res['occurrence']):
            raise ValueError('INVALID_CLOSE_RESOLUTION')
        if res['disposition'] not in ('EXCLUDED','MOCK_COMPLETED','SAFE_UNSHIPPED'):
            raise BoundaryError('ORDER_CLOSE_DISPOSITION_UNSUPPORTED')
        sh=ships[t]; item=items[sh[2]]; ref=tuple(res['occurrence']); record=refs.get(ref)
        if record is None or ref[0]!=account or record[3]!=sh[2] or sh[7]!=rev or sh[8] is not None or any(b[1]==t for b in old['mock_box_tracking']):
            raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
        o=_observation(record[4]); confirmed=_observation(item[4]); plan=json.loads(sh[5]); disposition=res['disposition']
        allowed=(_FROZEN_OBSERVED,) if disposition=='EXCLUDED' else ('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED)
        entries=[v for v in ([latest.get(sh[2])] if coverage_order is not None else supported[sh[2]]) if v is not None and v[0] in allowed and v[1]==ref and acquisition_days[v[2]]==fact_day and (p.work_kind is WorkKind.P or common_final or covers[v[2]][5]=='SUCCESS')]
        if (not entries or o.key!=confirmed.key or o.order_key!=confirmed.order_key or
                (args.get('cross_day_contract')==1 and first_seen.get(ref)!=fact_day)):
            raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
        if disposition=='MOCK_COMPLETED':
            if not (sh[3]=='FROZEN' or sh[3:5]==['FROZEN_HELD',_FROZEN_OBSERVED]) or scope[t]!='ELIGIBLE' or o.facts!=confirmed.facts or o.version<confirmed.version or plan['observation']!=asdict(confirmed):
                raise BoundaryError('ORDER_SCOPE_UNRESOLVED')
            counts[t]=plan['plan']['box_count']
        elif disposition=='EXCLUDED':
            decision=_frozen_fact_decision(o,PriorDelivery(confirmed,'FROZEN'))
            if sh[3:5]!=['FROZEN_HELD',_FROZEN_OBSERVED] or (decision.action,decision.reason)!=('EXCLUDE','CANCELLED') or o.occurrence==confirmed.occurrence:
                raise BoundaryError('ORDER_CANCELLATION_UNCONFIRMED')
            item[3:]=[record[4],record[4]]; alloc[t][3]=0
            sh[3:]=['EXCLUDED','CANCELLED',None,None,None,None]
        else:
            decision=_frozen_fact_decision(o,PriorDelivery(confirmed,'FROZEN'))
            if (not (sh[3]=='FROZEN' or sh[3:5]==['FROZEN_HELD',_FROZEN_OBSERVED]) or
                    decision.action not in ('KEEP','UPDATE','REGISTER') or o.status!='PAID'):
                raise BoundaryError('ORDER_SAFE_UNSHIPPED_UNCONFIRMED')
            if _facts_only: continue
            text=release_plans.get(t)
            if type(text) is not str: raise BoundaryError('ORDER_SAFE_UNSHIPPED_PLAN_REQUIRED')
            fresh=json.loads(text); pp=fresh['plan']; master=fresh['master']; old_plan=sh[5]
            if (_canonical(fresh)!=text or fresh['observation']!=asdict(o) or fresh['quantity']!=decision.quantity or
                    master['identity']!=cfg['identity'] or master['revision_id']<plan['master']['revision_id'] or
                    master['revision_id']<json.loads(covers[args['coverage_execution']][7])['master']['revision_id'] or
                    fresh['contract']['contract_id']!=cfg['contract_id'] or (not rollover and _same_dispatch_plan(old_plan,text))):
                raise BoundaryError('ORDER_SAFE_UNSHIPPED_NO_CHANGE')
            # The existing local mapping proof is the only approved HELD
            # subtype that can be positively treated as safe for now.
            if pp['status']=='PLANNED' and _valid_box_count(pp['box_count'],cfg['limits']['boxes_per_delivery']):
                state,reason='OPEN','PLANNED'
            elif _local_plan(text,o,decision.quantity):
                state,reason='HELD',_LOCAL_UNREGISTERED
            else: raise BoundaryError('ORDER_SAFE_UNSHIPPED_PLAN_UNSUPPORTED')
            item[3:]=[record[4],record[4]]; alloc[t][3]=decision.quantity
            sh[3:]=[state,reason,text,None,None,None]; release_targets.add(t)
    if _facts_only: return None
    if set(release_plans)!=release_targets: raise ValueError('INVALID_RELEASE_PLAN_SCOPE')
    boxes=args['mock_boxes']; limits=cfg['limits']; expected_total=sum(counts.values())
    if (type(boxes) is not list or any(not _valid_box_count(c,limits['boxes_per_delivery']) for c in counts.values()) or expected_total>=2**63 or _above_limit(expected_total,limits['boxes_per_cohort']) or expected_total!=len(boxes)):
        raise BoundaryError('MOCK_BOX_COUNT_MISMATCH')
    expected={(t,i) for t,c in counts.items() for i in range(1,c+1)}; actual=set(); numbers=set()
    for b in boxes:
        if (type(b) is not dict or set(b)!={'account','work','scope_revision','target','ordinal','tracking_number'} or b['account']!=account or b['work']!=work or type(b['scope_revision']) is not int or b['scope_revision']!=rev or type(b['ordinal']) is not int):
            raise BoundaryError('MOCK_BOX_MATCH_MISMATCH')
        representative_tracking_number((b['tracking_number'],)); num=str(int(b['tracking_number'])); key=(b['target'],b['ordinal'])
        if key in actual or num in numbers or any(r[6]==num for r in old['mock_box_tracking']):
            raise BoundaryError('MOCK_TRACKING_DUPLICATE')
        actual.add(key); numbers.add(num)
        domain['mock_box_tracking'].append([account,b['target'],work,rev,b['ordinal'],b['tracking_number'],num,evidence])
    if expected!=actual: raise BoundaryError('MOCK_BOX_MATCH_MISMATCH')
    domain['mock_box_tracking'].sort(key=lambda r:(r[0],r[1],r[4]))
    for t in counts:
        sh=ships[t]; sh[3:5]=['MOCK_COMPLETED','MOCK_RESULT_ONLY']
        sh[8]=representative_tracking_number(tuple(b['tracking_number'] for b in boxes if b['target']==t))
    if scoped and residual-set(resolutions):
        result['work'][0][6:]=['PARTIAL',evidence]; result['attempts'][-1][3:]=['PARTIAL',evidence]
        return result
    if p.work_kind is WorkKind.F and not rollover:
        if common_final:
            if coverage_order is None:
                # Local event encoding only; chronological full replay is
                # required to prove the actual termination eligibility.
                if type(local_close) is not bool: raise ValueError('INVALID_LOCAL_CLOSE_RESULT')
                can_close=local_close
            else:
                can_close=_session_close_eligible(domain,account,day,args['coverage_execution'],coverage_order,
                    initial=initial,release_targets=release_targets,other_unresolved=other_unresolved,prior_frozen=prior_frozen,release_proofs=release_proofs,
                    earlier_releases={t for t,d in (dispositions or {}).items() if d=='SAFE_UNSHIPPED'} if scoped else ())
        else:
            # Old F contract: the full start scope was verified at its start.
            if coverage_order is not None:
                residual=dict(domain,shipments=[s for s in domain['shipments'] if s[1] not in release_targets])
                _start_close_cutoff(residual,account,day,'F',tuple(s[1] for s in residual['shipments'] if s[3]=='OPEN'),args['coverage_execution'],coverage_order)
            can_close=True
        if can_close:
            result['session'][0][3]='CLOSED'; result['session'][0][5]=evidence
    result['run'][0][3]='ROLLED_OVER' if rollover else 'COMPLETED'; result['run'][0][5]=evidence
    result['work'][0][6:]=['ROLLED_OVER' if rollover else 'SUCCEEDED',evidence]; result['attempts'][-1][3:]=['SUCCEEDED',evidence]
    return result


def close_orders_cycle(sql,config,account,work,before,args,*,initial=None,other_unresolved=False,prior_frozen=(),release_proofs=None):
    # Only the new atomic start has a proven exact cutoff. Old synthetic
    # split BEGIN/FREEZE histories are outside this new entry point.
    if not _one(sql,"SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='START_CLOSE'",(work,)):
        raise BoundaryError('ORDER_CYCLE_START_REQUIRED')
    normalized=json.loads(_canonical(before)); domain=normalized['order_domain']
    scope=json.loads(normalized['revisions'][-1][2]) if normalized['revisions'] else {}
    resolutions=args['resolutions']
    dispositions=_verified_dispositions(sql,work) if args.get('scope_contract')==1 else None
    residual=_residual_scope(normalized,work,dispositions) if dispositions is not None else set(scope)
    if type(resolutions) is not dict or not resolutions or not scope or (not set(resolutions)<=residual if dispositions is not None else set(resolutions)!=set(scope)):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    ships={r[1]:r for r in domain['shipments']}; refs={tuple(r[:3]):r for r in domain['order_observations']}
    planning=[]; planned_targets=[]; mock_rows=[]; release_targets=set()
    for t,res in resolutions.items():
        if type(res) is not dict or set(res)!={'disposition','occurrence'} or type(res['occurrence']) is not list or len(res['occurrence'])!=3 or any(type(v) is not str for v in res['occurrence']):
            raise ValueError('INVALID_CLOSE_RESOLUTION')
        if res['disposition']=='MOCK_COMPLETED':
            sh=ships[t]; planning.append(Observation(**json.loads(sh[5])['observation'])); planned_targets.append(t)
            mock_rows.append((t,sh[3],sh[7],sh[5]))
        elif res['disposition']=='SAFE_UNSHIPPED':
            record=refs.get(tuple(res['occurrence']))
            if record is None or record[0]!=account or record[3]!=ships[t][2]:
                raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
            planning.append(_observation(record[4])); planned_targets.append(t); release_targets.add(t)
    # One authoritative snapshot for all actual mock and release plans. A
    # release is not a dispatch and does not consume the mock box budget.
    plans={}
    if planning:
        cohort=plan_cohort(config.repository,account,tuple(planning),(),contract_id=config.contract_id,limits=config.limits)
        plans={t:_plan_evidence(cohort,c) for t,c in zip(planned_targets,cohort.candidates,strict=True)}
    expected=_cycle_close_projection(normalized,args,work,_coverage_order(sql,account),release_plans={t:plans[t] for t in release_targets},initial=initial,other_unresolved=other_unresolved,prior_frozen=prior_frozen,release_proofs=release_proofs,dispositions=dispositions)
    boxes=tuple(MockBox(**b) for b in args['mock_boxes'])
    if mock_rows:
        _complete_mock_rows(sql,config,account,work,args['evidence'],boxes,mock_rows,current_plans=plans)
    for sh in expected['order_domain']['shipments']:
        t=sh[1]
        if t not in args['resolutions'] or args['resolutions'][t]['disposition']=='MOCK_COMPLETED': continue
        item=sh[2]; record=next(r for r in expected['order_domain']['order_items'] if r[1]==item)
        sql.execute('UPDATE order_items SET latest_json=? WHERE account=? AND item_key=?',(record[3],account,item))
        sql.execute('UPDATE order_items SET confirmed_json=? WHERE account=? AND item_key=?',(record[4],account,item))
        qty=next(r[3] for r in expected['order_domain']['shipment_items'] if r[1]==t)
        sql.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=?',(qty,account,t))
        if sh[3]=='EXCLUDED':
            sql.execute("UPDATE shipments SET state='EXCLUDED',reason='CANCELLED',plan_json=NULL,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?",(account,t))
        else:
            sql.execute('UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?',(sh[3],sh[4],sh[5],account,t))
    return expected


_SCHEMA_OBJECTS_SQL = 'SELECT type,name,tbl_name,sql FROM main.sqlite_master ORDER BY type,name'


@lru_cache(maxsize=2)
def _expected_schema(persistent=False):
    # Compile only trusted existing DDL in an ephemeral in-memory SQLite DB.
    # This is not an alternative business connection/transaction engine.
    # SQLite itself supplies implicit autoindex names for this SQLite version.
    from .workflow_store import _workflow_ddl
    from .workflow_runtime import _SCOPE_DDL, _DISPATCH_DDL
    from .workflow_artifacts import ARTIFACT_DDL
    conn=sqlite3.connect(':memory:')
    try:
        for ddl in (*_workflow_ddl(),_SCOPE_DDL,_DISPATCH_DDL,*ARTIFACT_DDL,*ORDER_DDL):
            conn.execute(ddl).close()
        if persistent:
            from ._persistent_schema import BINDING_DDL
            for ddl in BINDING_DDL:
                conn.execute(ddl).close()
        cursor=conn.execute(_SCHEMA_OBJECTS_SQL)
        try:
            return tuple(cursor.fetchall())
        finally:
            cursor.close()
    finally:
        conn.close()


def validate_schema(sql, *, binding=None):
    if tuple(_rows(sql,_SCHEMA_OBJECTS_SQL))!=_expected_schema(binding is not None) or _rows(sql,'SELECT name FROM sqlite_temp_master'):
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    if binding is not None:
        from ._persistent_schema import _verify_binding
        _verify_binding(sql,binding,'OPERATIONS')


def validate_projection(sql, *, binding=None, _delta_v2=False):
    """Validate the domain's current relations and evidence, in addition to
    the existing ledger replay. No second operation registry or lifecycle.
    """
    if _delta_v2:
        from ._ledger_v2 import _verify_schema
        from ._persistent_schema import _verify_ops_v2_binding
        _verify_schema(sql,binding)
        _verify_ops_v2_binding(sql,binding)
    else:
        validate_schema(sql,binding=binding)
    data=all_projection(sql)
    try:
        if any(parse_identifier(r[0]).prefix!='NV' for name in data for r in data[name]): raise ValueError
        items={(r[0],r[1]):r for r in data['order_items']}
        shipments={(r[0],r[1]):r for r in data['shipments']}
        allocations={(r[0],r[1]):r for r in data['shipment_items']}
        occurrences={(r[0],r[1],r[2]):r for r in data['order_observations']}
        # All derived values belong to this invocation of the validator.
        # Reuse exact observation text only; every row still checks ownership.
        observations={}
        def observation(text):
            if text not in observations:
                observations[text]=_observation(text)
            return observations[text]
        boxes_by_target=defaultdict(list)
        for box in data['mock_box_tracking']:
            boxes_by_target[box[:2]].append(box)
        scopes={}; runs={}
        if len(items)!=len(shipments) or set(shipments)!=set(allocations): raise ValueError
        if {r[:3:2] for r in items.values()}!={r for r in data['orders']}: raise ValueError
        for r in occurrences.values():
            o=observation(r[4])
            if o.occurrence!=r[:3] or o.item_key!=r[3] or (r[0],r[3]) not in items: raise ValueError
        for account,item,order,latest,confirmed in items.values():
            for text in (latest,confirmed):
                if text is None: continue
                o=observation(text)
                if o.key!=(account,item) or o.order_key!=order or occurrences.get(o.occurrence)!=(account,o.response_ref,o.object_ref,item,text): raise ValueError
            target=_target(account,item); sh=shipments[(account,target)]; al=allocations[(account,target)]
            if sh[2]!=item or al[2]!=item: raise ValueError
            state,reason,plan,work,revision,representative=sh[3:]
            confirmed_o=observation(confirmed) if confirmed else None
            qty=al[3]
            if state=='EXCLUDED':
                if qty!=0 or plan is not None or confirmed_o is None: raise ValueError
            elif confirmed_o is None:
                if qty is not None or plan is not None: raise ValueError
            elif confirmed_o.status=='UNPAID' or confirmed_o.status=='CANCELLED' or confirmed_o.claim=='FULL_COMPLETED':
                if qty!=0: raise ValueError
            elif qty!=confirmed_o.remaining_quantity: raise ValueError
            if plan is not None:
                p=json.loads(plan); pp=p['plan']; o=Observation(**p['observation']); _validate_observation(o)
                if _canonical(p)!=plan or o.key!=(account,item) or o.order_key!=order or p['quantity']!=o.remaining_quantity or pp['master_identity']!=p['master']['identity'] or pp['revision_id']!=p['master']['revision_id'] or pp['contract_id']!=p['contract']['contract_id']:
                    raise ValueError
                if pp['box_count']!=sum(x['count'] for x in pp['runs']): raise ValueError
                _int(pp['box_count'],0)
                if pp['status']=='PLANNED':
                    from collections import Counter
                    totals=Counter()
                    for pack in pp['runs']:
                        _int(pack['count']); _int(pack['pack_qty']); _int(pack['item_id'])
                        totals[pack['item_id']]+=pack['count']*pack['pack_qty']
                        _int(totals[pack['item_id']])
                    expected=Counter()
                    for lookup in p['lookup']:
                        if lookup['code']!=o.code or lookup['status']!='FOUND': raise ValueError
                        for component in lookup['components']:
                            expected[component['item_id']]+=component['quantity']*p['quantity']
                            _int(expected[component['item_id']])
                    if len(p['lookup'])!=1 or totals!=expected: raise ValueError
                if state in ('OPEN','FROZEN','FROZEN_HELD','MOCK_COMPLETED') and (pp['status']!='PLANNED' or pp['box_count']<=0 or qty!=p['quantity']): raise ValueError
            elif state in ('OPEN','FROZEN','FROZEN_HELD','MOCK_COMPLETED'): raise ValueError
            if reason==_LOCAL_UNREGISTERED and (representative is not None or not _local_current(
                    (order,latest,confirmed,target,state,reason,plan,work,revision),qty)):
                raise ValueError
            if work:
                scope_key=(work,revision)
                if scope_key not in scopes:
                    sr=_one(sql,'SELECT scope_json FROM run_scope_revisions WHERE work=? AND revision=?',scope_key)
                    scopes[scope_key]=None if not sr else json.loads(sr[0])
                if work not in runs:
                    runs[work]=_one(sql,'SELECT state FROM close_runs WHERE work=?',(work,))
                scope=scopes[scope_key]; run=runs[work]
                if parse_identifier(work).account_code!=account or scope is None or target not in scope or not run: raise ValueError
                if state in ('FROZEN','MOCK_COMPLETED') and scope[target]!='ELIGIBLE': raise ValueError
                if state=='MOCK_COMPLETED' and run[0] not in ('COMPLETED','IN_PROGRESS','ROLLED_OVER'): raise ValueError
                if state!='MOCK_COMPLETED' and run[0]!='IN_PROGRESS': raise ValueError
            boxes=boxes_by_target.get((account,target),())
            if state=='MOCK_COMPLETED':
                if len(boxes)!=pp['box_count'] or {b[4] for b in boxes}!=set(range(1,len(boxes)+1)) or any(b[2:4]!=(work,revision) or b[6]!=str(int(b[5])) for b in boxes) or representative_tracking_number(tuple(b[5] for b in boxes))!=representative:
                    raise ValueError
            elif boxes: raise ValueError
        # Current relational consistency; chronological replay proves every
        # disposition against its own historical prefix and actual delta.
        disposed={}; terminal={}; scoped_works=set()
        for work,text in _rows(sql,"SELECT work_code,plan_json FROM operation_registry WHERE state='APPLIED' AND json_extract(plan_json,'$.action')='FINISH_CLOSE_CYCLE' ORDER BY work_code,sequence_no"):
            args=json.loads(text)['args']
            if work in disposed and args.get('scope_contract')!=1: raise ValueError
            if args.get('scope_contract')==1: scoped_works.add(work)
            disposed[work]=_record_dispositions(disposed.get(work,{}),args)
            terminal[work]='ROLLED_OVER' if 'rollover_day' in args else 'COMPLETED'
        for work,rev,scope in _rows(sql,'SELECT r.work,r.revision,r.scope_json FROM run_scope_revisions r WHERE r.revision=(SELECT MAX(q.revision) FROM run_scope_revisions q WHERE q.work=r.work)'):
            account=parse_identifier(work).account_code; targets=json.loads(scope)
            done=disposed.get(work,{})
            mock={t for t,d in done.items() if d=='MOCK_COMPLETED'}; detached=set(done)-mock
            owned={s[1] for s in shipments.values() if s[0]==account and s[6]==work and s[7]==rev}
            if (not set(done)<=set(targets) or any((account,t) not in shipments for t in detached) or set(targets)-detached!=owned): raise ValueError
            if work in disposed:
                state=_one(sql,'SELECT state FROM close_runs WHERE work=?',(work,))
                if work in scoped_works:
                    domain={name:[list(r) for r in data[name] if r[0]==account] for name in ('shipments','mock_box_tracking')}
                    revisions=_rows(sql,'SELECT * FROM run_scope_revisions WHERE work=? ORDER BY revision',(work,))
                    remaining=_residual_scope({'revisions':revisions,'order_domain':domain},work,done)
                else:
                    remaining=set(targets)-set(done)
                expected_state='IN_PROGRESS' if remaining and work in scoped_works else terminal[work]
                if state!=(expected_state,) or (remaining and work not in scoped_works): raise ValueError
                if any(shipments[(account,t)][3]!='MOCK_COMPLETED' for t in mock): raise ValueError
                if any(shipments[(account,t)][3] not in ('FROZEN','FROZEN_HELD') for t in remaining): raise ValueError
            elif any(shipments[(account,t)][3]=='MOCK_COMPLETED' for t in owned) and _one(sql,'SELECT state FROM close_runs WHERE work=?',(work,))!=('COMPLETED',):
                raise ValueError
        # Verify coverage against execution state and occurrence ownership.
        for account,execution,start,end,checkpoint,state,evidence,detail in data['order_coverage']:
            d=json.loads(detail); expected=d['expected']; outcomes=d['outcomes']; refs=d['occurrences']
            _coverage_acquisition_day((account,execution,start,end,checkpoint,state,evidence,detail),d)
            if _canonical(d)!=detail or len(set(expected))!=len(expected) or set(expected)!=set(outcomes) or len({tuple(x) for x in refs})!=len(refs): raise ValueError
            seen={occurrences[tuple(x)][3] for x in refs}
            if any(x[0]!=account for x in refs) or seen!=set(expected)-{k for k,v in outcomes.items() if v=='MISSING'}: raise ValueError
            if set(outcomes.values())-{'HISTORY','FROZEN_UNCHANGED','FROZEN_OBSERVED','PLANNED','HOLD','LOCAL_HOLD','EXCLUDED','MISSING'}: raise ValueError
            if (state=='SUCCESS')!=all(v not in ('HOLD','MISSING') for v in outcomes.values()): raise ValueError
            e=_one(sql,'SELECT state,evidence FROM execution_attempts WHERE execution=?',(execution,))
            if parse_identifier(execution).account_code!=account or e!=('SUCCEEDED' if state=='SUCCESS' else 'PARTIAL',evidence): raise ValueError
        for account in {r[0] for r in data['order_coverage']}:
            successes=sorted(r[4] for r in data['order_coverage'] if r[0]==account and r[5]=='SUCCESS')
            if successes!=list(range(1,len(successes)+1)): raise ValueError
            if any(r[2]>len(successes) for r in data['order_coverage'] if r[0]==account): raise ValueError
    except (KeyError,IndexError,TypeError,ValueError,AttributeError) as exc:
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH') from exc
    return data


def _validate_query_outcomes(old,new,account,detail,observations,start,*,cycle=False,capture_reuse=False):
    """Bind coverage claims to their historical transaction's projections.

    HOLD/MISSING may preserve a terminal or replayed result; do not infer
    cancellation, replace frozen plans, or compare old coverage to today's state.
    """
    def keyed(domain,name,index):
        return {r[index]:r for r in domain[name] if r[0]==account}
    prior=keyed(old,'shipments',2); current=keyed(new,'shipments',2)
    allocations=keyed(new,'shipment_items',2); old_alloc=keyed(old,'shipment_items',2)
    items=keyed(new,'order_items',1); old_items=keyed(old,'order_items',1)
    observed={o['item_key']:Observation(**o) for o in observations.values()}
    old_occ={tuple(r[:3]) for r in old['order_observations']}
    unfinished=[json.loads(r[7]) for r in old['order_coverage'] if r[0]==account and r[2]==start and r[5]=='PARTIAL']
    def combined(item,sh,items):
        i=items.get(item)
        return None if sh is None or i is None else (i[2],i[3],i[4],sh[1],*sh[3:8])
    for item,outcome in detail['outcomes'].items():
        sh=current.get(item); prev=prior.get(item); allocation=allocations.get(item)
        unchanged=(sh==prev and allocation==old_alloc.get(item) and items.get(item)==old_items.get(item))
        if outcome=='MISSING':
            if item in observed: raise ValueError
            if prev is None or prev[3] in ('MOCK_COMPLETED','EXCLUDED','RECONCILE'):
                if not unchanged: raise ValueError
            elif (sh is None or sh[3:5]!=['FROZEN_HELD' if prev[6] else 'HELD','COVERAGE_MISSING'] or
                    sh[:3]!=prev[:3] or sh[5:]!=prev[5:] or allocation!=old_alloc.get(item) or items.get(item)!=old_items.get(item)):
                raise ValueError
            continue
        if item not in observed or sh is None or allocation is None or item not in items: raise ValueError
        o=observed[item]; qty=allocation[3]; state,reason,plan=sh[3:6]
        prev_row=combined(item,prev,old_items); current_row=combined(item,sh,items)
        if cycle and prev is not None and prev[3] in ('FROZEN','FROZEN_HELD'):
            expected,why=_frozen_query_outcome(prev_row,o,old,unfinished,capture_reuse=capture_reuse)
            if (outcome!=expected or allocation!=old_alloc[item] or items[item]!=old_items[item] or
                    sh[:3]!=prev[:3] or sh[5:]!=prev[5:] or
                    sh[3:5]!=(prev[3:5] if expected=='FROZEN_UNCHANGED' else ['FROZEN_HELD',why])):
                raise ValueError('INVALID_FROZEN_OBSERVATION')
            continue
        if outcome==_FROZEN_OBSERVED or reason==_FROZEN_OBSERVED:
            raise ValueError('INVALID_FROZEN_OBSERVATION')
        replan=(capture_reuse and o.occurrence in old_occ and prev_row is not None and
                _capture_local_replan(prev_row,o,resolve_observation(o,_prior(prev_row)),old_alloc[item][3],old))
        if cycle and (o.occurrence not in old_occ or replan) and (prev is None or prev[3] != 'MOCK_COMPLETED'):
            decision=_confirmed_decision(prev_row,o,resolve_observation(o,_prior(prev_row) if prev_row is not None else None))
            previous_qty=old_alloc[item][3] if item in old_alloc else None
            can_plan=(decision.action in ('REGISTER','UPDATE','KEEP') and
                      (prev_row is None or prev_row[4]!='HELD' or prev_row[5]=='UNCONFIRMED' or
                       o.version>_observation(prev_row[1]).version or _local_retry(prev_row,o,decision,previous_qty)))
            if can_plan:
                if plan is None or items[item][3:]!=[_canonical(asdict(o))]*2 or qty!=decision.quantity:
                    raise ValueError('INVALID_QUERY_INDIVIDUAL_PLAN')
                p=json.loads(plan); pp=p['plan']
                if p['observation']!=asdict(o) or p['quantity']!=qty:
                    raise ValueError('INVALID_QUERY_INDIVIDUAL_PLAN')
                if pp['status']=='PLANNED':
                    expected=('OPEN','PLANNED','PLANNED')
                elif _local_plan(plan,o,qty):
                    expected=('HELD',_LOCAL_UNREGISTERED,'LOCAL_HOLD')
                else:
                    expected=('HELD',pp['reason'],'HOLD')
                if (state,reason,outcome)!=expected:
                    raise ValueError('INVALID_QUERY_INDIVIDUAL_PLAN')
        was_local=prev is not None and prev[4]==_LOCAL_UNREGISTERED
        is_local=reason==_LOCAL_UNREGISTERED
        if was_local or is_local or outcome=='LOCAL_HOLD':
            # New marker semantics must be justified by the actual historical
            # occurrence and prior domain, not the current master or a reason
            # token. Other (legacy) outcomes retain their existing contract.
            previous_qty=old_alloc[item][3] if item in old_alloc else None
            decision=resolve_observation(o,_prior(prev_row) if prev_row is not None else None)
            if was_local and not _local_current(prev_row,previous_qty): raise ValueError
            if o.occurrence in old_occ and not replan:
                allowed=_local_replay(prev_row,o,decision,previous_qty,unfinished)
                if not was_local or not unchanged or outcome!=('LOCAL_HOLD' if allowed else 'HOLD'):
                    raise ValueError
            else:
                d=_confirmed_decision(prev_row,o,decision)
                if prev_row is not None and prev_row[4]=='HELD' and prev_row[5]!='UNCONFIRMED' and o.version<=_observation(prev_row[1]).version and not _local_retry(prev_row,o,d,previous_qty):
                    if not was_local or outcome!='HOLD' or sh[3:5]!=['HELD',d.reason] or sh[:3]!=prev[:3] or sh[5:]!=prev[5:] or items[item]!=old_items[item] or allocation!=old_alloc[item]:
                        raise ValueError
                elif d.action in ('REGISTER','UPDATE','KEEP'):
                    if (items[item][3:]!=[_canonical(asdict(o))]*2 or qty!=d.quantity or plan is None or sh[6:]!=[None,None,None]):
                        raise ValueError
                    p=json.loads(plan); pp=p['plan']; master=detail['master']
                    if (p['observation']!=asdict(o) or p['quantity']!=qty or
                            p['master']!={k:v for k,v in master.items() if k!='contract_id'} or p['contract']['contract_id']!=master['contract_id']):
                        raise ValueError
                    if is_local:
                        if outcome!='LOCAL_HOLD' or not _local_current(current_row,qty): raise ValueError
                    elif outcome=='PLANNED':
                        if pp['status']!='PLANNED': raise ValueError
                    elif (outcome!='HOLD' or state!='HELD' or
                          ((cycle or reason!='COHORT_LIMIT') and (pp['status']!='HELD' or pp['reason']!=reason or reason=='UNREGISTERED_CODE'))):
                        raise ValueError
                elif d.action=='EXCLUDE':
                    if is_local or outcome!='EXCLUDED' or reason!=d.reason or items[item][3:]!=[_canonical(asdict(o))]*2: raise ValueError
                else:
                    # Actual nonlocal/terminal observation withdraws the marker.
                    previous_o=_observation(prev_row[1])
                    newer=o.order_key==prev_row[0] and (o.version>previous_o.version or (o.facts==previous_o.facts and o.version>=previous_o.version))
                    if (is_local or outcome!='HOLD' or sh[3:5]!=['RECONCILE' if d.action=='RECONCILE' else 'HELD',d.reason] or
                            sh[:3]!=prev[:3] or sh[5:]!=prev[5:] or allocation!=old_alloc[item] or
                            items[item]!=old_items[item][:3]+[_canonical(asdict(o)) if newer else old_items[item][3],old_items[item][4]]):
                        raise ValueError
        if outcome=='LOCAL_HOLD':
            if not is_local or not _local_current(current_row,qty): raise ValueError
            continue
        if outcome=='PLANNED':
            if (prev_row is not None and prev_row[4]=='HELD' and prev_row[5]!='UNCONFIRMED' and not was_local and
                    o.version<=_observation(prev_row[1]).version): raise ValueError
            if state!='OPEN' or reason!='PLANNED' or plan is None or type(qty) is not int or qty<=0 or qty!=o.remaining_quantity:
                raise ValueError
            p=json.loads(plan); confirmed=_observation(items[item][4]); planned=Observation(**p['observation'])
            if (confirmed.facts!=o.facts or planned.facts!=o.facts or p['quantity']!=qty or
                    p['plan']['status']!='PLANNED' or p['plan']['box_count']<=0): raise ValueError
        elif outcome=='EXCLUDED':
            if state!='EXCLUDED' or qty!=0 or plan is not None or reason not in ('CANCELLED','UNPAID') or _observation(items[item][4]).facts!=o.facts: raise ValueError
        elif outcome=='HISTORY':
            if state!='MOCK_COMPLETED' or not unchanged: raise ValueError
        elif outcome=='FROZEN_UNCHANGED':
            if state!='FROZEN' or not unchanged: raise ValueError
        elif outcome=='HOLD':
            if state not in ('HELD','FROZEN_HELD','RECONCILE') and not (unchanged and (state=='MOCK_COMPLETED' or o.occurrence in old_occ)):
                raise ValueError
        else:
            raise ValueError


def _validate_attempt_transition(action,args,before,after,work):
    """Check only the existing PAUSE/RESUME lifecycle delta, for Q/P/F alike.

    No extra DB read or new authority. The same logical check is used by
    event encoding and chronological history validation. Initial Q may not
    have created its Session yet; pause/resume cannot create or close it.
    """
    from .identifiers import IdentifierKind, make_execution_code
    from .workflow_store import _token
    p=parse_identifier(work)
    if (p.kind is not IdentifierKind.WORK or len(before['work'])!=1 or
            before['work'][0][:5]!=[work,p.account_code,p.work_date.isoformat(),p.work_kind.value,p.work_no] or
            any(before[k]!=after[k] for k in ('session','run','revisions'))):
        raise ValueError('INVALID_ATTEMPT_TRANSITION')
    prior=before['work'][0]; attempts=before['attempts']
    if not attempts or len({r[0] for r in attempts})!=len(attempts):
        raise ValueError('INVALID_ATTEMPT_TRANSITION')
    for r in attempts:
        if (type(r[2]) is not int or r[2]<1 or r[:2]!=[make_execution_code(work,r[2]),work]):
            raise ValueError('INVALID_ATTEMPT_TRANSITION')
    # Numeric sequence, rather than lexicographic execution ID order (E100).
    last=max(attempts,key=lambda r:r[2]); expected_work=list(prior)
    if action=='RESUME':
        if (args['work']!=work or prior[6] not in ('FAILED','PARTIAL') or
                last[3:]!=prior[6:] or any(r[3]=='RUNNING' for r in attempts)):
            raise ValueError('INVALID_RESUME_TRANSITION')
        expected_work[6:]=['RUNNING',None]
        n=last[2]+1
        expected_attempts=attempts+[[make_execution_code(work,n),work,n,'RUNNING',None]]
    else:
        if (type(args['failed']) is not bool or prior[6:]!=['RUNNING',None] or
                last[0]!=args['execution'] or last[3:]!=['RUNNING',None] or
                sum(r[3]=='RUNNING' for r in attempts)!=1):
            raise ValueError('INVALID_PAUSE_TRANSITION')
        state='FAILED' if args['failed'] else 'PARTIAL'
        evidence=_token(args['evidence'],'EVIDENCE_')
        expected_work[6:]=[state,evidence]
        expected_attempts=[r[:3]+[state,evidence] if r[0]==last[0] else r for r in attempts]
    if after['work']!=[expected_work] or sorted(after['attempts'],key=lambda r:r[2])!=sorted(expected_attempts,key=lambda r:r[2]):
        raise ValueError('INVALID_ATTEMPT_TRANSITION')


def validate_transition(plan,before,after,work,*,coverage_order=None,initial=None,other_unresolved=False,prior_frozen=(),release_proofs=None,dispositions=None):
    """Connect the existing command intent to its domain projection delta.

    Verify the stored evidence rather than rerunning a historical master read.
    Called by the existing workflow history replay; no separate ledger.
    """
    old,new=before['order_domain'],after['order_domain']
    action=plan['action']; args=plan['args']; account=parse_identifier(work).account_code
    def rows(table,keys):
        def keyed(domain):
            result={tuple(r[i] for i in keys):r for r in domain[table]}
            if len(result)!=len(domain[table]): raise ValueError
            return result
        return keyed(old),keyed(new)
    def unchanged_except(allowed):
        if any(old[k]!=new[k] for k in ORDER_NAMES-allowed): raise ValueError
    if action=='CLOSE_PRIOR_SESSION':
        from copy import deepcopy
        expected=deepcopy(before)
        p=parse_identifier(work)
        if (args['work']!=work or p.work_kind.value!='Q' or p.work_no!=1 or
                len(before['session'])!=1 or before['session'][0][3]!='OPEN' or
                len(before['work'])!=1 or before['work'][0][5]!=before['session'][0][0]):
            raise ValueError('PRIOR_SESSION_NOT_ELIGIBLE')
        expected['session'][0][3]='CLOSED'; expected['session'][0][5]=args['evidence']
        if after!=expected: raise ValueError('INVALID_PRIOR_SESSION_DELTA')
        return
    if action=='HANDOFF_QUERY_SCOPE':
        from copy import deepcopy
        expected=deepcopy(before)
        if (args['work']!=work or len(before['work'])!=1 or before['work'][0][3]!='Q' or
                before['work'][0][6] not in ('FAILED','PARTIAL') or before['run'] or
                any(a[3]=='RUNNING' for a in before['attempts'])): raise ValueError('INVALID_QUERY_HANDOFF')
        expected['work'][0][6]='ROLLED_OVER'
        if after!=expected: raise ValueError('INVALID_QUERY_HANDOFF')
        return
    if action in ('BEGIN','PAUSE','RESUME'):
        unchanged_except(set())
        if action in ('PAUSE','RESUME'):
            _validate_attempt_transition(action,args,before,after,work)
        return
    if action=='DAY_START_SWITCH':
        from ._day_start_capture import _validate_switch_lifecycle
        _validate_switch_lifecycle(args,before,after,work)
    if action in ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'):
        unchanged_except(ORDER_NAMES-{'mock_box_tracking'})
        batch=args['batch']; config=args['config']
        obs={tuple(o[k] for k in ('account','response_ref','object_ref')):o for o in batch['observations']}
        if args['observed_count']!=len(obs) or any(o['account']!=account for o in obs.values()): raise ValueError
        a,b=rows('order_coverage',(0,1)); key=(account,args['execution'])
        if key in a or set(b)-set(a)!={key} or any(b[k]!=v for k,v in a.items()): raise ValueError
        c=b[key]; detail=json.loads(c[7])
        # Exact presence and value are tied to the command plan; prefix replay
        # independently binds that plan to the original APPLIED capture.
        if ('acquisition_day' in detail)!=('acquisition_day' in args) or (
                'acquisition_day' in detail and (action!='FINISH_DAY_START_QUERY' or
                detail['acquisition_day']!=args['acquisition_day'])):
            raise ValueError('CAPTURE_COVERAGE_DAY_MISMATCH')
        _coverage_acquisition_day(c,detail)
        checkpoint=max((r[4] for r in a.values()),default=0)
        if c[2:4]!=[batch['start_position'],batch['end_position']] or c[2]!=checkpoint or c[6]!=args['evidence'] or detail['expected']!=batch['expected_items'] or set(map(tuple,detail['occurrences']))!=set(obs): raise ValueError
        retirement=()
        if action=='FINISH_DAY_START_QUERY' and args.get('retirement_contract') in (1,2):
            from ._day_start_capture import _binding_shape, _terminal_retirement_candidates
            capture=_binding_shape(args,args['execution'])
            if not set(capture.expected_items)<=set(detail['expected']): raise ValueError('CAPTURE_SCOPE_CONFLICT')
            retirement=_terminal_retirement_candidates(account,old,capture.expected_items)
        if not _partial_scope_matches([json.loads(row[7]) for row in a.values() if row[2]==c[2] and row[5]=='PARTIAL'],detail['expected'],expand_scope=action=='FINISH_DAY_START_QUERY' and args.get('scope_union_contract')==1,retirement=retirement): raise ValueError
        if detail['master']['identity']!=config['identity'] or detail['master']['contract_id']!=config['contract_id']: raise ValueError
        if after['work'][0][6]!=('SUCCEEDED' if c[5]=='SUCCESS' else 'PARTIAL'): raise ValueError
        a,b=rows('order_observations',(0,1,2))
        if set(b)!=set(a)|set(obs) or any(b[k]!=v for k,v in a.items()): raise ValueError
        if any(b[k][4]!=_canonical(o) or b[k][3]!=o['item_key'] for k,o in obs.items()): raise ValueError
        expected=set(batch['expected_items'])
        a,b=rows('orders',(0,1))
        if not set(a)<=set(b) or any(k[1] not in {o['order_key'] for o in obs.values()} for k in set(b)-set(a)): raise ValueError
        a,b=rows('order_items',(0,1))
        if not set(a)<=set(b): raise ValueError
        for k,r in b.items():
            prior=a.get(k)
            if prior is not None and prior[:3]!=r[:3]: raise ValueError
            if r!=prior and k[1] not in expected: raise ValueError
        a,b=rows('shipments',(0,1))
        if not set(a)<=set(b): raise ValueError
        for k,r in b.items():
            prior=a.get(k)
            if r!=prior and r[2] not in expected: raise ValueError
            if prior is not None and (prior[:3]!=r[:3] or prior[6:]!=r[6:]): raise ValueError
            if prior is not None and prior[3]=='MOCK_COMPLETED' and r!=prior: raise ValueError
            if prior is not None and prior[6] is not None and (r[3] not in ('FROZEN','FROZEN_HELD','MOCK_COMPLETED') or r[5]!=prior[5]): raise ValueError
            if r[3]=='OPEN' and r!=prior:
                evidence=json.loads(r[5]); master=evidence['master']
                if master['identity']!=config['identity'] or master['revision_id']!=detail['master']['revision_id'] or evidence['contract']['contract_id']!=config['contract_id']: raise ValueError
        a,b=rows('shipment_items',(0,1))
        if not set(a)<=set(b): raise ValueError
        for k,r in b.items():
            prior=a.get(k)
            if prior is not None and prior[:3]!=r[:3]: raise ValueError
            if r!=prior and r[2] not in expected: raise ValueError
        if detail['delivery_digest']!=_delivery_digest(new['shipments'],new['shipment_items']): raise ValueError
        _validate_query_outcomes(old,new,account,detail,obs,c[2],cycle=action in ('FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH'),
                                 capture_reuse=action in ('FINISH_DAY_START_QUERY','DAY_START_SWITCH') and args.get('capture_reuse_contract')==1)
        return
    if action=='START_CLOSE':
        from .identifiers import IdentifierKind, WorkKind, make_session_code, make_execution_code
        from .workflow_store import _token
        p=parse_identifier(work); kind=p.work_kind.value; day=p.work_date.isoformat()
        targets=args['targets']; cfg=args['config']; ev=args['evidence']
        _token(ev,'EVIDENCE_')
        q=parse_identifier(args['coverage_execution'])
        if (p.kind is not IdentifierKind.WORK or kind not in ('P','F') or
                (args['account'],args['day'],args['kind'])!=(account,day,kind) or
                q.kind is not IdentifierKind.EXECUTION or q.work_kind is not WorkKind.Q or
                (q.account_code,q.work_date)!=(account,p.work_date) or
                type(targets) is not list or targets!=sorted(set(targets)) or
                any(_token(t,'TARGET_')!=t for t in targets) or _above_limit(len(targets),cfg['limits']['deliveries'])):
            raise ValueError('INVALID_START_CLOSE_INTENT')
        common_final=args.get('close_contract') in (2,3)
        start_context=None
        if coverage_order is not None:
            try:
                start_context=_start_close_cutoff(old,account,day,kind,targets,args['coverage_execution'],coverage_order,close_contract=common_final,
                    release_proofs=release_proofs if args.get('continuity_contract')==3 else None)
            except BoundaryError as exc:
                raise ValueError('INVALID_HISTORICAL_START_CLOSE_CUTOFF') from exc
        session=make_session_code(account,p.work_date); ex=make_execution_code(work,1)
        if (any(before[k] for k in ('work','attempts','run','revisions')) or len(before['session'])!=1 or
                before['session'][0][:4]!=[session,account,day,'OPEN']):
            raise ValueError('INVALID_START_CLOSE_BEFORE')
        status='RUNNING' if targets else 'SUCCEEDED'; evidence=None if targets else ev
        if (after['work']!=[[work,account,day,kind,p.work_no,session,status,evidence]] or
                after['attempts']!=[[ex,work,1,status,evidence]]):
            raise ValueError('INVALID_START_CLOSE_LIFECYCLE')
        expected_session=list(before['session'][0])
        if not targets and kind=='F':
            can_close=(after['session'][0][3]=='CLOSED' if coverage_order is None else
                       _session_close_eligible(old,account,day,args['coverage_execution'],coverage_order,initial=start_context,other_unresolved=other_unresolved,prior_frozen=prior_frozen,release_proofs=release_proofs if args.get('continuity_contract')==3 else None)) if common_final else True
            if can_close: expected_session[3]='CLOSED'; expected_session[5]=ev
        if after['session']!=[expected_session]: raise ValueError('INVALID_START_CLOSE_SESSION')
        if targets:
            scope=dict.fromkeys(targets,'ELIGIBLE')
            if (len(after['run'])!=1 or after['run'][0][:2]!=[work,session] or
                    type(after['run'][0][2]) is not int or after['run'][0][2]<1 or
                    after['run'][0][3:]!=['IN_PROGRESS',ev,None] or
                    after['revisions']!=[[work,1,_canonical(scope),ev]]):
                raise ValueError('INVALID_START_CLOSE_RUN')
        elif after['run'] or after['revisions']:
            raise ValueError('INVALID_START_CLOSE_ZERO')
        unchanged_except({'shipments'})
        a,b=rows('shipments',(0,1))
        if set(a)!=set(b) or {k for k in a if a[k]!=b[k]}!={(account,t) for t in targets}:
            raise ValueError('INVALID_START_CLOSE_SCOPE')
        items={r[1]:r for r in old['order_items']}; masters=set(); total=0
        for t in targets:
            x,y=a[(account,t)],b[(account,t)]; plan=json.loads(y[5]); m=plan['master']; pack=plan['plan']
            if (x[3]!='OPEN' or x[6:]!=[None,None,None] or y[:3]!=x[:3] or
                    y[3:5]!=['FROZEN','MOCK_FROZEN'] or y[6:]!=[work,1,None] or
                    plan['observation']!=json.loads(items[x[2]][4]) or
                    m['identity']!=cfg['identity'] or plan['contract']['contract_id']!=cfg['contract_id'] or
                    pack['status']!='PLANNED' or not _valid_box_count(pack['box_count'],cfg['limits']['boxes_per_delivery'])):
                raise ValueError('INVALID_START_CLOSE_PLAN')
            masters.add(_canonical(m)); total+=pack['box_count']
        if len(masters)>1 or total>=2**63 or _above_limit(total,cfg['limits']['boxes_per_cohort']):
            raise ValueError('INVALID_START_CLOSE_COHORT')
        return start_context
    if action=='FINISH_CLOSE_CYCLE':
        try:
            release_plans={r[1]:r[5] for r in new['shipments'] if args['resolutions'].get(r[1],{}).get('disposition')=='SAFE_UNSHIPPED'}
            expected=_cycle_close_projection(before,args,work,coverage_order,release_plans=release_plans,initial=initial,other_unresolved=other_unresolved,prior_frozen=prior_frozen,local_close=after['session'][0][3]=='CLOSED',release_proofs=release_proofs if args.get('close_contract')==3 or args.get('scope_contract')==1 else None,dispositions=dispositions)
        except BoundaryError as exc:
            raise ValueError('INVALID_CLOSE_CYCLE_HISTORY') from exc
        if expected!=after: raise ValueError('INVALID_CLOSE_CYCLE_HISTORY')
        return
    if action in ('FREEZE','REVISE','FINISH_CLOSE'):
        allowed={'shipments'}|({'mock_box_tracking'} if action=='FINISH_CLOSE' else set())
        unchanged_except(allowed)
        a,b=rows('shipments',(0,1)); changed={k for k in a if b.get(k)!=a[k]}
        if set(a)!=set(b): raise ValueError
        if action=='FREEZE':
            scope=args['scope']; cfg=args['config']
            if changed!={(account,t) for t in scope} or any(scope[t]!='ELIGIBLE' for t in scope): raise ValueError
            for k in changed:
                x,y=a[k],b[k]; p=json.loads(y[5])
                if x[:3]!=y[:3] or x[3]!='OPEN' or x[6] is not None or y[3]!='FROZEN' or y[6:]!=[work,1,None] or p['master']['identity']!=cfg['identity'] or p['contract']['contract_id']!=cfg['contract_id']: raise ValueError
        elif action=='REVISE':
            scope=args['scope']; rev=args['expected_revision']
            if changed!={(account,t) for t in scope} or set(scope.values())-{'ELIGIBLE','HELD'}: raise ValueError
            for k in changed:
                x,y=a[k],b[k]
                if x[:3]!=y[:3] or x[4:7]!=y[4:7] or x[6]!=work or x[7]!=rev or y[7]!=rev+1 or y[3]!=('FROZEN_HELD' if scope[k[1]]=='HELD' else 'FROZEN') or x[8]!=y[8]: raise ValueError
        else:
            boxes=args['mock_boxes']; expected={(account,o['target'],o['ordinal']):o for o in boxes}
            x,y=rows('mock_box_tracking',(0,1,4))
            if len(expected)!=len(boxes) or set(y)-set(x)!=set(expected) or any(y[k]!=v for k,v in x.items()): raise ValueError
            for k,o in expected.items():
                r=y[k]
                if o['account']!=account or o['work']!=work or r[2:]!=[work,o['scope_revision'],o['ordinal'],o['tracking_number'],str(int(o['tracking_number'])),args['evidence']]: raise ValueError
            if changed!={(account,o['target']) for o in boxes}: raise ValueError
            for k in changed:
                x,y=a[k],b[k]
                if x[:3]!=y[:3] or x[3]!='FROZEN' or y[3]!='MOCK_COMPLETED' or x[5:8]!=y[5:8] or y[6]!=work: raise ValueError
        return
    raise ValueError('UNSUPPORTED_ORDER_DOMAIN_TRANSITION')


def _apply_schema6_capture_rows(sql, config, account, capture, batch, groups, *, binding):
    """Candidate query input -> existing grouped row application.

    Validate the exact selected capture before touching rows. This is NOT a
    managed FINISH_QUERY, coverage commit, or proof that an API was complete.
    A valid empty selection result performs no domain writes; absent known
    items and outstanding partitions are handled by the future coverage path.
    Caller owns the transaction and supplies normalized delivery composition.
    """
    from ._day_start_capture import _exact_managed_batch
    from ._persistent_schema import _verify_ops_schema6_binding
    _verify_ops_schema6_binding(sql,binding)
    exact = _exact_managed_batch(capture,batch)
    if account != capture.account or not _one(sql,'SELECT 1 FROM seller_accounts WHERE account=?',(account,)):
        raise ValueError('CAPTURE_V2_ACCOUNT_MISMATCH')
    observations=_schema6_capture_selection(exact,groups)
    if not observations: return {}
    return _apply_schema6_grouped_rows(sql,config,account,observations,groups,binding=binding)


def _schema6_capture_selection(exact,groups):
    observations = tuple(Observation(**o) for o in exact['observations'])
    observed = {o.item_key for o in observations}
    if type(groups) is not tuple or any(type(g) is not DeliveryComposition or
            not observed.intersection(g.item_keys) for g in groups):
        raise ValueError('CAPTURE_V2_GROUP_OUTSIDE_SELECTION')
    return observations

def _schema6_coverage_prefix(sql, account, executions):
    """Read exactly the existing coverage rows in caller's applied order.

    Candidate caller order is not trusted authority. The managed integration
    must derive this sequence from verified _coverage_order / logical replay.
    No new history table or independent evidence store is used.
    """
    rows = {r[1]: r for r in _rows(sql,'SELECT * FROM order_coverage WHERE account=?',(account,))}
    if (type(executions) is not tuple or len(set(executions)) != len(executions) or set(executions) != set(rows)):
        raise BoundaryError('CAPTURE_V2_COVERAGE_PREFIX_MISMATCH')
    details=[]; checkpoint=0
    for execution in executions:
        row=rows[execution]; detail=json.loads(row[7])
        if (row[2]!=checkpoint or _canonical(detail)!=row[7] or detail.get('acquisition_contract') not in (2,3) or
                detail.get('account')!=account or detail.get('execution')!=execution or
                bool(detail['outstanding_ranges'] or detail['unresolved_items'])!=(row[5]=='PARTIAL')):
            raise BoundaryError('CAPTURE_V2_COVERAGE_PREFIX_MISMATCH')
        lifecycle=_one(sql,'SELECT e.state,e.evidence,w.account,w.kind FROM execution_attempts e JOIN work_executions w ON w.work=e.work WHERE e.execution=?',(execution,))
        if lifecycle!=('SUCCEEDED' if row[5]=='SUCCESS' else 'PARTIAL',row[6],account,'Q'):
            raise BoundaryError('CAPTURE_V2_COVERAGE_PREFIX_MISMATCH')
        checkpoint=row[4];details.append(detail)
    return tuple(details),checkpoint


_EXTERNAL_RECONCILED = 'EXTERNAL_SHIPMENT_RECONCILED'


def _schema6_terminal(ship):
    return (ship[4] in ('MOCK_COMPLETED','EXCLUDED') or
            tuple(ship[4:6]) == ('RECONCILE',_EXTERNAL_RECONCILED) and
            all(v is None for v in ship[6:10]))


def _schema6_external_lines(ship, alloc, items, history, current, saved):
    """Only exact, confirmed channel observations of the frozen delivery.

    SHIPPED here is a normalized synthetic observation, not proof of physical
    handover or of our own dispatch. No quantity, plan or tracking is invented.
    A changed positive line, unresolved claim, or conflicting history stays held.
    """
    result=[]; frozen=[]; positive=False
    for al in alloc:
        k=al[2]; item=items[k]; o=current[k]
        if (o.key!=(ship[0],k) or o.order_key!=ship[2] or item[2]!=ship[2] or al[4]!=ship[2] or
                not item[4] or item[3]!=item[4]): return None
        prior=_observation(item[4]); past=history[k]
        if (o not in past or any(x.version>o.version or (x.version==o.version and x.facts!=o.facts) for x in past) or
                o.version<prior.version or (o.version==prior.version and o.facts!=prior.facts)):
            return None
        frozen.append({'observation':asdict(prior),'quantity':al[3]})
        if al[3]==0:
            if o.facts!=prior.facts or resolve_observation(o).reason!='CANCELLED': return None
        else:
            if (type(al[3]) is not int or al[3]<=0 or o.status!='SHIPPED' or o.confirmation!='YES' or
                    o.claim not in ('NONE','PARTIAL_COMPLETED') or
                    (o.initial_quantity,o.remaining_quantity,o.claim,o.code,o.destination_ref)!=
                    (prior.initial_quantity,al[3],prior.claim,prior.code,prior.destination_ref) or
                    o.destination_ref is None or
                    any(x.status in ('CANCELLED','UNKNOWN','UNPAID') or x.claim in ('PENDING','FULL_COMPLETED','WITHDRAWN','EXCHANGE','UNKNOWN')
                        for x in past if x.version>prior.version)):
                return None
            positive=True
        result.append((o,al[3]))
    if not positive or saved.get('lines')!=frozen: return None
    return result


def _schema6_frozen_disposition(domain, ship, current, *, rollover=False,claim_context=None):
    """Classify a complete, observed owned delivery; no mutation or authority.

    Confirmed full cancellation or a quantity-changing safe replan is
    supported. A later-day synthetic rollover also admits unchanged frozen
    facts when fresh complete coverage is verified by the caller. The existing fact decision rules
    apply to every line, including prior cancellation and shipment evidence.
    """
    if (not (ship[4:6] == ['FROZEN_HELD','DELIVERY_FROZEN_FACT_CONFLICT'] or
             (rollover and ship[4:6] == ['FROZEN','MOCK_FROZEN'])) or
            ship[7] is None or ship[8:10]!=[1,None] or not ship[6] or
            any(b[1]==ship[1] for b in domain['mock_box_tracking'])):
        return None
    saved=json.loads(ship[6])
    if saved.get('delivery')!={'order_key':ship[2],'external_delivery_key':ship[3],'route':'HANJIN'}:
        return None
    alloc=sorted((r for r in domain['shipment_items'] if r[1]==ship[1]),key=lambda r:r[2])
    items={r[1]:r for r in domain['order_items']}; history=defaultdict(list)
    for r in domain['order_observations']:
        history[r[3]].append(_observation(r[4]))
    if not alloc or set(current)!={r[2] for r in alloc}: return None
    external=_schema6_external_lines(ship,alloc,items,history,current,saved)
    if external is not None: return 'EXTERNAL_RECONCILED',external
    from ._claim_stage_context import domain_context_index,same_claim_stage
    if claim_context is None: claim_context=domain_context_index(domain)
    decisions=[]; frozen_lines=[]
    for al in alloc:
        k=al[2]; item=items[k]; o=current[k]
        if (o.key!=(ship[0],k) or o.order_key!=ship[2] or item[2]!=ship[2] or al[4]!=ship[2] or
                item[3]!=item[4] or not item[4]): return None
        prior=_observation(item[4])
        if not same_claim_stage(o,prior,claim_context): return None
        d=_frozen_fact_decision(o,PriorDelivery(prior,'FROZEN'),claim_context=claim_context)
        past=history[k]
        if (o not in past or any(p.status=='SHIPPED' or p.version>o.version or
                (p.version==o.version and p.facts!=o.facts) for p in past)):
            return None
        # Re-evaluate the previous exact facts as well as the frozen baseline.
        for p in past:
            if p.version<o.version and (p.status=='CANCELLED' or p.claim in ('FULL_COMPLETED','PARTIAL_COMPLETED','PENDING','WITHDRAWN')):
                if _frozen_fact_decision(o,PriorDelivery(p,'FROZEN'),claim_context=claim_context).action=='HOLD': return None
        if (d.action,d.reason)!=('EXCLUDE','CANCELLED') and (d.action not in ('KEEP','UPDATE','REGISTER') or o.status!='PAID'):
            return None
        frozen_lines.append({'observation':asdict(prior),'quantity':al[3]})
        decisions.append((o,0 if d.action=='EXCLUDE' else d.quantity))
    if saved.get('lines')!=frozen_lines: return None
    if all(qty==0 for _,qty in decisions): return 'EXCLUDED',decisions
    if len({o.destination_ref for o,qty in decisions if qty})!=1: return None
    if any(qty!=al[3] for (_,qty),al in zip(decisions,alloc,strict=True)) or (
            rollover and ship[4]=='FROZEN' and all(o.facts==_observation(items[o.item_key][4]).facts for o,_ in decisions)):
        return 'SAFE_UNSHIPPED',decisions
    return None


def _schema6_query_outcomes(sql, account, observations, groups, result, *, claim_context=None):
    """Classify actual grouped results using the existing observation rules.

    A local product-mapping hold is not acquisition failure; only a complete
    group with exact confirmed quantities and consistent destination qualifies.
    Never turn a conflict or a missing member into a successful observation.
    """
    return _schema6_query_outcomes_from_domain(projection(sql,account,schema_version=6), observations, groups, result,claim_context=claim_context)


def _schema6_query_outcomes_from_domain(domain, observations, groups, result, *,claim_context=None):
    from ._claim_stage_context import same_claim_stage
    current={o.item_key:o for o in observations}
    ships={r[3]:r for r in domain['shipments']}
    items={r[1]:r for r in domain['order_items']}
    allocations={r[2]:r for r in domain['shipment_items']}
    members=defaultdict(set)
    for r in allocations.values(): members[r[1]].add(r[2])
    counts=Counter(k for g in groups for k in g.item_keys)
    outcomes={k:'HOLD' for k in current}
    for g in groups:
        ship=ships.get(g.external_delivery_key); state,reason=result[g.external_delivery_key]
        if (not ship or not g.complete or not set(g.item_keys)<=current.keys() or
                members[ship[1]]!=set(g.item_keys) or any(counts[k]!=1 for k in g.item_keys)):
            continue
        # Match current normalized facts to durable ownership and confirmation;
        # a prior completed row alone is not proof of a new external effect.
        exact=True; local=True
        for k in g.item_keys:
            o=current[k]; item=items[k]; al=allocations[k]
            latest=_observation(item[3]); confirmed=_observation(item[4]) if item[4] else None
            exact &= (latest.facts==o.facts and latest.version<=o.version and o.order_key==ship[2])
            decision=resolve_observation(o,claim_context=claim_context)
            local &= (confirmed is not None and confirmed.facts==o.facts and confirmed.version<=o.version and same_claim_stage(o,confirmed,claim_context) and
                      decision.action in ('REGISTER','EXCLUDE') and al[3]==(0 if decision.action=='EXCLUDE' else decision.quantity))
        outcome='HOLD'
        if exact and local and state=='OPEN' and reason=='PLANNED': outcome='PLANNED'
        elif exact and local and state=='EXCLUDED': outcome='EXCLUDED'
        elif exact and local and state=='HELD' and reason=='UNREGISTERED_CODE' and g.route=='HANJIN': outcome='LOCAL_HOLD'
        elif exact and local and state=='FROZEN' and g.route=='HANJIN': outcome='FROZEN_UNCHANGED'
        elif g.route=='HANJIN' and ship[4]=='FROZEN_HELD' and _schema6_frozen_disposition(domain,list(ship),{k:current[k] for k in g.item_keys},claim_context=claim_context): outcome=_FROZEN_OBSERVED
        elif state=='MOCK_COMPLETED' and all(resolve_observation(current[k],PriorDelivery(_observation(items[k][3]),'COMPLETED')).action=='HISTORY' for k in g.item_keys): outcome='HISTORY'
        elif state=='RECONCILE' and _schema6_terminal(ship) and g.route=='HANJIN':
            if all((current[k].status=='SHIPPED' if allocations[k][3] else resolve_observation(current[k]).reason=='CANCELLED') and
                   any(r[3]==k and (old:=_observation(r[4])).facts==current[k].facts and old.version<=current[k].version
                       for r in domain['order_observations']) for k in g.item_keys): outcome='HISTORY'
        for k in g.item_keys: outcomes[k]=outcome
    return outcomes


def _apply_schema6_query_coverage(sql, config, account, execution, evidence, capture, batch, groups, *, binding, prior_executions):
    """Existing coverage + grouped rows in the caller's candidate Q transaction.

    The existing full managed replay/authority path remains disabled. This
    persists the query outcome so PARTIAL vs SUCCESS and item protection can
    be exercised with real lifecycle rows; it is not an independently proven
    Ledger transition. Caller must roll back on any error.
    """
    from ._persistent_schema import _verify_ops_schema6_binding
    from ._day_start_capture import _exact_managed_batch,_coverage_progress_v2,_capture_scope_payload_v2,_query_unreflected_scopes_v2
    from .workflow_store import _token
    _verify_ops_schema6_binding(sql,binding)
    _token(evidence,'EVIDENCE_')
    if not _one(sql,'SELECT 1 FROM seller_accounts WHERE account=?',(account,)):
        raise BoundaryError('ORDER_ACCOUNT_NOT_FOUND')
    active=_one(sql,'SELECT e.state,w.state,w.account,w.kind FROM execution_attempts e JOIN work_executions w ON w.work=e.work WHERE e.execution=?',(execution,))
    if active!=('RUNNING','RUNNING',account,'Q') or _one(sql,'SELECT 1 FROM order_coverage WHERE account=? AND execution=?',(account,execution)):
        raise BoundaryError('CAPTURE_V2_QUERY_NOT_ACTIVE')
    prior,position=_schema6_coverage_prefix(sql,account,prior_executions)
    exact=_exact_managed_batch(capture,batch)
    if capture.account!=account or exact['start_position']!=position or position!=_checkpoint(sql,account):
        raise BoundaryError('ORDER_CHECKPOINT_CONFLICT')
    # An earlier root replay after another applied root is not established
    # as eligible by this candidate path. It cannot clear newer obligations.
    # The actual managed freshness/reuse contract remains to be connected.
    root=json.loads(capture.canonical)
    if root['acquisition_contract']==3:
        capture.validate_prior(projection(sql,account,schema_version=6),groups)
    if prior and any(d['capture_sha256']==capture.sha256 for d in prior):
        if prior[-1]['capture_sha256']!=capture.sha256:
            raise BoundaryError('CAPTURE_V2_PRIOR_ROOT_REUSE_UNCONFIRMED')
        for d in prior:
            if d['capture_sha256']==capture.sha256 and (d['request_plan']!=root['request_plan'] or d['partition_results']!=root['partition_results']):
                raise BoundaryError('CAPTURE_V2_COVERAGE_PREFIX_MISMATCH')
    # Same-checkpoint supplements carry earlier obligations instead of
    # demanding all successfully applied lines again. A new checkpoint must
    # not silently omit existing nonterminal deliveries from known scope.
    def read_empty():
        master=config.repository.read_codes((),contract_id=config.contract_id)
        if not master.ok: raise BoundaryError('COHORT_MASTER_READ_UNCONFIRMED')
        return master.value
    return _schema6_query_domain(sql,account,execution,evidence,capture,exact,groups,prior,position,
        contract_id=config.contract_id,read_empty=read_empty,
        start_scopes=_query_unreflected_scopes_v2(sql,account,execution.rsplit('-',1)[0]),
        planner=lambda lines,priors,groups,claim_context=None:plan_cohort(config.repository,account,lines,priors,
            contract_id=config.contract_id,limits=config.limits,delivery_groups=groups,claim_context=claim_context))


def _schema6_query_domain(sql,account,execution,evidence,capture,exact,groups,prior,position,*,contract_id,read_empty,planner,start_scopes=()):
    """One existing query mutation algorithm for live SQL and historical domain comparison."""
    from ._day_start_capture import _coverage_progress_v2,_capture_scope_payload_v2,_inherited_query_scope_v2
    root=json.loads(capture.canonical)
    required=()
    if not prior or not (prior[-1]['outstanding_ranges'] or prior[-1]['unresolved_items']):
        required=tuple(r[0] for r in _rows(sql,"SELECT a.item_key FROM shipment_items a JOIN shipments s USING(account,target) WHERE a.account=? AND s.state NOT IN ('MOCK_COMPLETED','EXCLUDED') AND NOT (s.state='RECONCILE' AND s.reason='EXTERNAL_SHIPMENT_RECONCILED' AND s.plan_json IS NULL AND s.run_work IS NULL AND s.scope_revision IS NULL AND s.representative IS NULL) ORDER BY a.item_key",(account,)))
    inherited,items=_inherited_query_scope_v2(start_scopes,account)
    required=tuple(sorted(set(required)|set(items)))
    observations=_schema6_capture_selection(exact,groups)
    from ._claim_stage_context import coverage_claim_context,context_index
    from ._channel_acquisition import _NV_CLAIM_CONTEXT_POLICY, _NV_RECONFIRM_POLICIES
    claim_context=(coverage_claim_context(capture,projection(sql,account,schema_version=6),prior)
                   if root.get('raw',{}).get('normalization_policy') in (_NV_CLAIM_CONTEXT_POLICY,*_NV_RECONFIRM_POLICIES) else None)
    contexts=context_index(prior,claim_context)
    if observations:
        result,snapshot=_apply_schema6_grouped_domain(sql,account,observations,groups,planner=planner,claim_context=contexts)
    else:
        result={}; snapshot=read_empty()
    if type(snapshot) is not MasterSnapshot or snapshot.packing is None or snapshot.packing.contract.contract_id!=contract_id:
        raise BoundaryError('COHORT_MASTER_READ_UNCONFIRMED')
    master_ref={'identity':snapshot.identity,'generation':snapshot.generation,'schema_version':snapshot.schema_version,
                'revision_id':snapshot.revision_id,'contract_id':contract_id}
    outcomes=_schema6_query_outcomes(sql,account,observations,groups,result,claim_context=contexts)
    outstanding,pending=_coverage_progress_v2(prior,capture,exact['selected_partition_ids'],outcomes,required_items=required,inherited_scopes=inherited)
    # Missing known items do not cancel or delete a delivery. Protect only
    # their affected durable delivery, keeping other normal plans untouched.
    # Resolved same-root items are not protected a second time.
    missing=set(pending)-set(outcomes)
    if missing:
        targets={r[1] for r in _rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,)) if r[2] in missing}
        for target in targets:
            sql.execute("UPDATE shipments SET state=CASE WHEN run_work IS NULL THEN 'HELD' ELSE 'FROZEN_HELD' END,reason='COVERAGE_MISSING' WHERE account=? AND target=? AND state NOT IN ('EXCLUDED','RECONCILE','MOCK_COMPLETED')",(account,target))
        # If a known missing line shares a delivery with a selected line,
        # that delivery is not a positive outcome after the protection.
        affected={r[2] for r in _rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,)) if r[1] in targets}
        for k in affected.intersection(outcomes):
            if outcomes[k] not in ('EXCLUDED','HISTORY'): outcomes[k]='HOLD'
        outstanding,pending=_coverage_progress_v2(prior,capture,exact['selected_partition_ids'],outcomes,required_items=required,inherited_scopes=inherited)
    digest=_delivery_digest_schema6(_rows(sql,'SELECT * FROM shipments WHERE account=?',(account,)),_rows(sql,'SELECT * FROM shipment_items WHERE account=?',(account,)))
    detail={'acquisition_contract':root['acquisition_contract'],'account':account,'execution':execution,'capture_sha256':capture.sha256,
            'acquisition_day':root['acquisition_day'],'request_plan':root['request_plan'],'partition_results':capture.coverage_results(outcomes) if root['acquisition_contract']==3 else root['partition_results'],
            'selected_partition_ids':exact['selected_partition_ids'],'expected':tuple(sorted(set(capture.expected_items)|set(required)|set(prior[-1]['unresolved_items'] if prior else ()))),
            'occurrences':[list(o.occurrence) for o in observations],'outcomes':outcomes,'unresolved_items':pending,
            'outstanding_ranges':[_capture_scope_payload_v2(s) for s in outstanding],'delivery_digest':digest,'master':master_ref}
    if claim_context is not None: detail['claim_stage_context']=claim_context
    success=not outstanding and not pending
    coverage=(account,execution,position,position+1,position+1 if success else position,'SUCCESS' if success else 'PARTIAL',evidence,_canonical(detail))
    sql.execute('INSERT INTO order_coverage VALUES(?,?,?,?,?,?,?,?)',coverage)
    if _one(sql,'SELECT * FROM order_coverage WHERE account=? AND execution=?',(account,execution))!=coverage:
        raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
    return _QueryEvidence(success,coverage,digest)


def _validate_schema6_query_coverage_transition(plan, before, after, work, prior, *, start_scopes=()):
    """Validate the schema6 Q coverage and lifecycle semantics in Ledger order.

    This is NOT full delivery mutation or historical MASTER verification.
    In particular a HOLD is not inferred to be unjustified from a row alone.
    Only the candidate query ledger may use this limited validation.
    """
    from copy import deepcopy
    from ._day_start_capture import (_decode_managed_capture, _exact_managed_batch,
        _coverage_progress_v2, _capture_scope_payload_v2, _inherited_query_scope_v2)
    from .identifiers import make_session_code
    from .workflow_store import _token
    def require(ok):
        if not ok: raise BoundaryError('SCHEMA6_QUERY_LEDGER_SEMANTICS')
    args=plan['args']; p=parse_identifier(work); account=p.account_code
    capture=_decode_managed_capture(args)
    batch=_exact_managed_batch(capture,args['batch'])
    observations=tuple(Observation(**o) for o in batch['observations'])
    groups=tuple(DeliveryComposition(**dict(g,item_keys=tuple(g['item_keys']))) for g in args['groups'])
    require(p.work_kind.value=='Q' and capture.account==account and args['observed_count']==len(observations) and json.loads(capture.canonical)['acquisition_day']==p.work_date.isoformat())
    require(type(prior) is tuple)
    require(all(g.account==account and type(g.complete) is bool and g.route in ('HANJIN','DIRECT','UNKNOWN') and
                g.item_keys and len(set(g.item_keys))==len(g.item_keys) for g in groups) and
            len({g.external_delivery_key for g in groups})==len(groups))
    for g in groups:
        for key in (g.order_key,g.external_delivery_key,*g.item_keys): _text(key)
    require(set(o.item_key for o in observations)<=set(k for g in groups for k in g.item_keys))
    old,new=before['order_domain'],after['order_domain']
    if 'capture_v3' in args:
        require(capture._data['raw']['execution']==args['execution'])
        capture.validate_prior(old,groups)
    previous={r[1]:r for r in old['order_coverage']}; current={r[1]:r for r in new['order_coverage']}
    require(len(previous)==len(prior) and tuple(previous[d['execution']][7] for d in prior)==tuple(_canonical(d) for d in prior))
    position=0
    for d in prior:
        row=previous[d['execution']]
        require(row[2]==position and row[4]==position+(row[5]=='SUCCESS'))
        position=row[4]
    execution=args['execution']; evidence=_token(args['evidence'],'EVIDENCE_')
    require(batch['start_position']==position and execution not in previous and set(current)==set(previous)|{execution})
    require(all(current[k]==v for k,v in previous.items()))
    row=current[execution]; detail=json.loads(row[7]); root=json.loads(capture.canonical)
    if prior and any(d['capture_sha256']==capture.sha256 for d in prior):
        require(prior[-1]['capture_sha256']==capture.sha256)
        require(all(d['request_plan']==root['request_plan'] and d['partition_results']==root['partition_results'] for d in prior if d['capture_sha256']==capture.sha256))
    # Check the exact stored coverage and independently rederive required items
    # from the BEFORE domain, not from the caller's selected observations.
    required=()
    if not prior or not (prior[-1]['outstanding_ranges'] or prior[-1]['unresolved_items']):
        active={r[1] for r in old['shipments'] if not _schema6_terminal(r)}
        required=tuple(sorted(r[2] for r in old['shipment_items'] if r[1] in active))
    inherited,items=_inherited_query_scope_v2(start_scopes,account)
    required=tuple(sorted(set(required)|set(items)))
    # Positive outcomes require matching normalized facts, durable membership,
    # quantity and delivery state. HOLD may be justified by earlier ownership
    # or historical conflicts; full grouped transition verification remains.
    ships={r[3]:r for r in new['shipments']}
    result={g.external_delivery_key:tuple(ships[g.external_delivery_key][4:6]) if g.external_delivery_key in ships else ('HELD','MISSING') for g in groups}
    from ._claim_stage_context import coverage_claim_context,context_index
    claim_context=coverage_claim_context(capture,old,prior)
    contexts=context_index(prior,claim_context)
    admissible=_schema6_query_outcomes_from_domain(new,observations,groups,result,claim_context=contexts)
    outcomes=detail['outcomes']
    require(all(v=='HOLD' or v==admissible.get(k) for k,v in outcomes.items()))
    outstanding,pending=_coverage_progress_v2(prior,capture,batch['selected_partition_ids'],outcomes,required_items=required,inherited_scopes=inherited)
    missing=set(pending)-set(outcomes)
    affected={r[1] for r in new['shipment_items'] if r[2] in missing}
    require(all(r[4] in ('EXCLUDED','RECONCILE','MOCK_COMPLETED') or (r[4] in ('HELD','FROZEN_HELD') and r[5]=='COVERAGE_MISSING') for r in new['shipments'] if r[1] in affected))
    digest=_delivery_digest_schema6(new['shipments'],new['shipment_items'])
    expected={'acquisition_contract':root['acquisition_contract'],'account':account,'execution':execution,'capture_sha256':capture.sha256,
        'acquisition_day':root['acquisition_day'],'request_plan':root['request_plan'],'partition_results':capture.coverage_results(outcomes) if root['acquisition_contract']==3 else root['partition_results'],
        'selected_partition_ids':batch['selected_partition_ids'],'expected':tuple(sorted(set(capture.expected_items)|set(required)|set(prior[-1]['unresolved_items'] if prior else ()))),
        'occurrences':[list(o.occurrence) for o in observations],'outcomes':outcomes,'unresolved_items':pending,
        'outstanding_ranges':[_capture_scope_payload_v2(s) for s in outstanding],'delivery_digest':digest}
    if claim_context is not None: expected['claim_stage_context']=claim_context
    if 'master' in detail:
        master=detail['master']; cfg=args['config']
        require(type(master) is dict and set(master)=={'identity','generation','schema_version','revision_id','contract_id'} and
            master['identity']==cfg['identity'] and type(master['generation']) is int and master['generation']==1 and
            type(master['schema_version']) is int and master['schema_version']==3 and
            type(master['revision_id']) is int and master['revision_id']>=0 and
            type(master['contract_id']) is int and master['contract_id']==cfg['contract_id'])
        expected['master']=master
    success=not outstanding and not pending
    require(row==[account,execution,position,position+1,position+1 if success else position,'SUCCESS' if success else 'PARTIAL',evidence,_canonical(expected)])
    # Preserve existing observations and require every new occurrence to be
    # drawn from the exact selected Capture. Query cannot create a box.
    old_obs={tuple(r[:3]):r for r in old['order_observations']}; new_obs={tuple(r[:3]):r for r in new['order_observations']}
    observed={o.occurrence:o for o in observations}
    require(all(new_obs.get(k)==v for k,v in old_obs.items()) and old['mock_box_tracking']==new['mock_box_tracking'])
    require(all(k in observed and new_obs[k][3:]==[observed[k].item_key,_canonical(asdict(observed[k]))] for k in new_obs.keys()-old_obs.keys()))
    require(all(k not in old_obs or old_obs[k][3:]==[o.item_key,_canonical(asdict(o))] for k,o in observed.items()))
    # A Q cannot delete an existing line or change its delivery ownership.
    # Other delivery mutations need a selected group or a missing member.
    old_items={r[1]:r for r in old['order_items']}; new_items={r[1]:r for r in new['order_items']}
    old_alloc={r[2]:r for r in old['shipment_items']}; new_alloc={r[2]:r for r in new['shipment_items']}
    old_ships={r[1]:r for r in old['shipments']}; new_ships={r[1]:r for r in new['shipments']}
    selected={o.item_key for o in observations}; group_items={k for g in groups for k in g.item_keys}
    require(old_items.keys()<=new_items.keys() and old_alloc.keys()<=new_alloc.keys() and old_ships.keys()<=new_ships.keys())
    require(set(new_items)==set(new_alloc) and set(old_items)==set(old_alloc))
    require(all(new_alloc[k][:3]==r[:3] and new_alloc[k][4]==r[4] for k,r in old_alloc.items()))
    require(all(new_items[k][:3]==r[:3] for k,r in old_items.items()))
    require(all(new_ships[k][:4]==r[:4] and new_ships[k][7:]==r[7:] for k,r in old_ships.items()))
    require(set(new_items)-set(old_items)<=selected and all(new_items[k]==r and new_alloc[k]==old_alloc[k] for k,r in old_items.items() if k not in selected))
    requested={g.external_delivery_key for g in groups}
    touched=affected|{r[1] for r in old_alloc.values() if r[2] in group_items}|{r[1] for r in new_ships.values() if r[3] in requested}
    require(all(new_ships[k]==r for k,r in old_ships.items() if k not in touched))
    require(all(new_ships[k][3] in requested for k in new_ships.keys()-old_ships.keys()))
    require(all(new_ships[k]==r for k,r in old_ships.items() if r[4] in ('MOCK_COMPLETED','RECONCILE')))
    # A query may reconcile an already known unowned shipment; the exact
    # prior allocation and complete fresh observations must prove it. A
    # forged terminal marker on an unknown/new/frozen target is not valid.
    for target,sh in new_ships.items():
        if sh[5]!=_EXTERNAL_RECONCILED or (target in old_ships and old_ships[target]==sh): continue
        prior_ship=old_ships.get(target)
        require(prior_ship is not None and prior_ship[4]=='OPEN' and prior_ship[6] and
                tuple(prior_ship[7:])==(None,None,None) and _schema6_terminal(sh))
        group=next((g for g in groups if g.external_delivery_key==prior_ship[3]),None)
        alloc=sorted((al for al in old_alloc.values() if al[1]==target),key=lambda r:r[2])
        keys={al[2] for al in alloc}; current_by_key={o.item_key:o for o in observations}
        require(group is not None and group.complete and group.route=='HANJIN' and
                group.order_key==prior_ship[2] and set(group.item_keys)==keys and keys<=current_by_key.keys() and
                all(sum(k in g.item_keys for g in groups)==1 and current_by_key[k].occurrence not in old_obs and
                    new_items[k]==old_items[k] and new_alloc[k]==old_alloc[k] for k in keys))
        saved=json.loads(prior_ship[6]); require(saved.get('delivery')=={'order_key':prior_ship[2],'external_delivery_key':prior_ship[3],'route':'HANJIN'})
        past=defaultdict(list)
        for r in new_obs.values():
            if r[3] in keys: past[r[3]].append(_observation(r[4]))
        require(_schema6_external_lines(prior_ship,alloc,old_items,past,{k:current_by_key[k] for k in keys},saved) is not None)

    require(all(new_ships[k][6:]==r[6:] and new_ships[k][4] in ('FROZEN','FROZEN_HELD') for k,r in old_ships.items() if r[4] in ('FROZEN','FROZEN_HELD')))
    require(all(new_items[k]==r and new_alloc[k]==old_alloc[k] for k,r in old_items.items() if old_ships[old_alloc[k][1]][4] in ('FROZEN','FROZEN_HELD')))
    require(all(new_obs.get(o.occurrence)==[account,o.response_ref,o.object_ref,k,_canonical(asdict(o))]
                for k,o in ((o.item_key,o) for o in observations) if k in old_items and o.order_key==old_items[k][2]
                and old_ships[old_alloc[k][1]][4] in ('FROZEN','FROZEN_HELD')))
    require({tuple(r) for r in old['orders']}<={tuple(r) for r in new['orders']}=={(r[0],r[2]) for r in new_items.values()})
    for k,item in new_items.items():
        al=new_alloc[k]; ship=new_ships[al[1]]
        require(item[2]==al[4]==ship[2] and al[0]==item[0]==account)
        for text in item[3:5]:
            if text is None: continue
            o=_observation(text)
            require(o.key==(account,k) and o.order_key==item[2] and new_obs.get(o.occurrence)==[account,o.response_ref,o.object_ref,k,text])
        if item[4] is None:
            require(al[3] is None)
        else:
            d=resolve_observation(_observation(item[4]),claim_context=contexts)
            require(d.action in ('REGISTER','EXCLUDE') and al[3]==(0 if d.action=='EXCLUDE' else d.quantity))
    # Exact Q finish lifecycle, including initial Session creation.
    expected_life=deepcopy({k:v for k,v in before.items() if k!='order_domain'})
    require(len(expected_life['work'])==1 and expected_life['work'][0][:5]==[work,account,p.work_date.isoformat(),'Q',p.work_no])
    w=expected_life['work'][0]; require(w[6:]==['RUNNING',None])
    attempts=expected_life['attempts']; running=[a for a in attempts if a[3]=='RUNNING']
    require(len(running)==1 and running[0][:2]==[execution,work] and running[0][4] is None and running[0]==attempts[-1])
    require(not expected_life['run'] and not expected_life['revisions'])
    session=make_session_code(account,p.work_date)
    if w[5] is None:
        require(p.work_no==1 and not expected_life['session'])
        expected_life['session']=[[session,account,p.work_date.isoformat(),'OPEN',evidence,None]]
        w[5]=session
    else:
        require(w[5]==session and len(expected_life['session'])==1 and expected_life['session'][0][:4]==[session,account,p.work_date.isoformat(),'OPEN'])
    state='SUCCEEDED' if success else 'PARTIAL'; w[6:]=[state,evidence]; running[0][3:]=[state,evidence]
    require(expected_life=={k:v for k,v in after.items() if k!='order_domain'})
    return detail


# Schema6 close adapter for the existing lifecycle and mock delivery functions.
# This is a same-day synthetic contract only, not external dispatch authority.
def _schema6_close_facts(domain, account, day, coverage_execution, coverage_order):
    covers={r[1]:r for r in domain['order_coverage']}
    if (not coverage_order or len(coverage_order)!=len(covers) or set(coverage_order)!=set(covers)
            or coverage_order[-1]!=coverage_execution
            or parse_identifier(coverage_execution).work_date.isoformat()!=day):
        raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    latest={}; first_seen={}; refs={tuple(r[:3]):r for r in domain['order_observations']}
    items={r[1]:r for r in domain['order_items']}; members=defaultdict(list)
    for r in domain['shipment_items']: members[r[1]].append(r)
    ships={r[1]:r for r in domain['shipments']}
    from ._claim_stage_context import context_index,same_claim_stage
    contexts=context_index(json.loads(covers[e][7]) for e in coverage_order)
    for e in coverage_order:
        d=json.loads(covers[e][7])
        for ref in d['occurrences']: first_seen.setdefault(tuple(ref),d['acquisition_day'])
        for k,outcome in d['outcomes'].items(): latest[k]=(d['acquisition_day'],outcome,d['occurrences'])
    def verified(sh,outcomes):
        lines=members[sh[1]]
        if not lines: return False
        for al in lines:
            k=al[2]; item=items[k]; info=latest.get(k)
            if (not info or info[0]!=day or info[1] not in outcomes or item[3]!=item[4] or not item[4]
                    or item[2]!=al[4] or al[4]!=sh[2]): return False
            o=_observation(item[4]); d=resolve_observation(o,claim_context=contexts)
            if d.action not in ('REGISTER','EXCLUDE') or al[3]!=(0 if d.action=='EXCLUDE' else d.quantity): return False
            if not any(first_seen.get(tuple(ref))==day and refs[tuple(ref)][3]==k and _observation(refs[tuple(ref)][4]).facts==o.facts and
                       _observation(refs[tuple(ref)][4]).version==o.version and
                       same_claim_stage(o,_observation(refs[tuple(ref)][4]),contexts) for ref in info[2] if tuple(ref) in refs): return False
        return True
    return covers[coverage_execution],ships,members,items,verified


def _schema6_prior_query_handoff_eligible(domain, work, history, works, request_rows, *, starts=None, raw_contract=None):
    """Retire a recorded prior PARTIAL Q only after its own gaps resolve.

    Reuse the existing scope subtraction and cumulative item obligations.
    An unrelated new failure need not keep the old lifecycle open. Raw-bearing
    failures require an explicit versioned contract, declared scopes, and
    verified STORED artifacts. Handoff transfers obligations, not external truth.
    """
    from ._day_start_capture import _scope_from_payload_v2,_remaining_capture_scopes_v2,_unapplied_query_scopes_v2,_decode_query_scope_v2,_COVERAGE_OK_V2
    p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
    if not history or request_rows is None: return False
    rows={r[1]:r for r in domain['order_coverage']}
    latest=rows[history[-1]]; actual=parse_identifier(history[-1]).work_date.isoformat()
    if actual<=day or json.loads(latest[7])['acquisition_day']!=actual: return False
    own=[r for r in works if r[0]==work]
    if len(own)!=1 or own[0][3]!='Q' or own[0][6] not in ('PARTIAL','FAILED'): return False
    if any(r[1]==account and (r[6]=='RUNNING' or r[2]>actual) for r in works): return False
    raw=tuple(r for r in request_rows if r[0].rsplit('-',1)[0]==work)
    if raw:
        if raw_contract!=3: return False
        for r in raw:
            # File/digest/identity are verified by existing owner and replay.
            # Every raw-bearing attempt must have an actual declared scope.
            if r[6]!='STORED' or not (starts or {}).get(r[0]): return False
            declared,_=_decode_query_scope_v2(starts[r[0]],account)
            if not declared: return False
    elif raw_contract is not None: return False
    previous=[rows[e] for e in history if e.rsplit('-',1)[0]==work]
    if previous and previous[-1][5]!='PARTIAL': return False
    scopes=_unapplied_query_scopes_v2(work,starts or {},history)
    if not previous and (not scopes or any(s is None for s in scopes)): return False
    old=json.loads(previous[-1][7]) if previous else {'outstanding_ranges':(), 'unresolved_items':()}
    current=json.loads(latest[7])
    remaining=tuple(_scope_from_payload_v2(r) for r in old['outstanding_ranges'])
    declared_items=set()
    # Previously recorded PARTIAL Q obligations still use their original
    # coverage rule. Unapplied explicit scopes require later actual success.
    extra=[]
    for value in scopes:
        if value is not None:
            required,items=_decode_query_scope_v2(value,account)
            extra.extend(required); declared_items.update(items)
    extra=tuple(extra); all_declared=set(declared_items)
    for e in history[history.index(previous[-1][1])+1:] if previous else history:
        d=json.loads(rows[e][7]); selected=set(d['selected_partition_ids'])
        complete=tuple(_scope_from_payload_v2(r['actual_scope']) for r in d['partition_results']
                       if r['partition_id'] in selected and r['state']=='SUCCESS')
        remaining=_remaining_capture_scopes_v2(remaining,(),complete)
        if parse_identifier(e).work_date.isoformat()>day:
            extra=_remaining_capture_scopes_v2(extra,(),complete)
            # The required identities need positive observations, not just
            # omission from the successor's pending set.
            declared_items.difference_update(k for k,outcome in d['outcomes'].items() if outcome in _COVERAGE_OK_V2)
    return not remaining and not extra and not declared_items and not (set(old['unresolved_items'])|all_declared).intersection(current['unresolved_items'])


def _schema6_prior_session_eligible(domain, account, day, history, works, sessions, revisions):
    """Prior Session transfer from existing coverage and lifecycle, candidate only.

    Unresolved prior Q/Run remains owned by the old Session. A later independent
    delivery is not an obligation of the old day. No shipment is rewritten.
    """
    if not history: return False
    actual=parse_identifier(history[-1]).work_date.isoformat()
    if actual<=day: return False
    sessions=[r for r in sessions if r[1]==account]
    if not any(r[2]==day and r[3]=='OPEN' for r in sessions) or not any(r[2]==actual and r[3]=='OPEN' for r in sessions): return False
    own=[r for r in works if r[1]==account and r[2]==day]
    if not own or any(r[6] not in ('SUCCEEDED','ROLLED_OVER') for r in own): return False
    if any(r[1]==account and (r[6]=='RUNNING' or r[2]>actual) for r in works): return False
    cutoff,ships,members,_,verified=_schema6_close_facts(domain,account,actual,history[-1],history)
    if json.loads(cutoff[7])['acquisition_day']!=actual: return False
    required=set()
    for r in domain['order_coverage']:
        if parse_identifier(r[1]).work_date.isoformat()==day:
            required.update(json.loads(r[7])['expected'])
    targets={r[1] for r in domain['shipment_items'] if r[2] in required}
    if required-{r[2] for r in domain['shipment_items']}: return False
    ids={r[0] for r in own}
    for r in revisions:
        if r[0] in ids: targets.update(json.loads(r[2]))
    for t in targets:
        sh=ships.get(t)
        if sh is None: return False
        if _schema6_terminal(sh): continue
        if sh[7] is not None: return False
        if sh[4:6]==['OPEN','PLANNED'] and verified(sh,('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED)): continue
        if sh[4:6]==['HELD','UNREGISTERED_CODE'] and verified(sh,('LOCAL_HOLD',)): continue
        return False
    return True


def _schema6_close_cutoff(domain,account,day,coverage_execution,coverage_order,targets,*,work=None):
    cutoff,ships,members,items,verified=_schema6_close_facts(domain,account,day,coverage_execution,coverage_order)
    if len(set(targets))!=len(targets): raise BoundaryError('ORDER_SCOPE_CONFLICT')
    for t in targets:
        sh=ships.get(t)
        if (sh is None or (sh[4],sh[7])!=(('OPEN',None) if work is None else ('FROZEN',work)) or
                not verified(sh,('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED) if work is None else ('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED))):
            raise BoundaryError('ORDER_CURRENT_FACTS_UNCONFIRMED')
    return cutoff,ships,members,items,verified


def _schema6_release_facts(domain,account,day,coverage_execution,coverage_order,target,work):
    _,ships,members,_,_=_schema6_close_facts(domain,account,day,coverage_execution,coverage_order)
    sh=ships.get(target)
    if sh is None or sh[7]!=work: return None
    keys={al[2] for al in members[target]}; details={r[1]:json.loads(r[7]) for r in domain['order_coverage']}
    latest={}; first_seen={}
    for e in coverage_order:
        detail=details[e]
        for ref in detail['occurrences']: first_seen.setdefault(tuple(ref),detail['acquisition_day'])
        for k in keys.intersection(detail['outcomes']): latest[k]=e
    if not keys or set(latest)!=keys or len(set(latest.values()))!=1: return None
    d=details[next(iter(latest.values()))]
    rollover=day>parse_identifier(work).work_date.isoformat()
    outcome='FROZEN_UNCHANGED' if rollover and sh[4]=='FROZEN' else _FROZEN_OBSERVED
    if d['acquisition_day']!=day or any(d['outcomes'][k]!=outcome for k in keys): return None
    refs={tuple(r[:3]):r for r in domain['order_observations']}; current={}
    for ref in d['occurrences']:
        record=refs.get(tuple(ref))
        if record is None or record[3] not in keys: continue
        if first_seen[tuple(ref)]!=day or record[3] in current: return None
        current[record[3]]=_observation(record[4])
    return _schema6_frozen_disposition(domain,list(sh),current,rollover=rollover)


def _schema6_session_close_eligible(domain,account,day,coverage_execution,coverage_order,*,other_unresolved,safe_released=()):
    cutoff,ships,_,_,verified=_schema6_close_facts(domain,account,day,coverage_execution,coverage_order)
    if other_unresolved or cutoff[5]!='SUCCESS': return False
    # Same-day initial increment: only terminal or positively confirmed local
    # unregistered holds. Other open/unknown owners are left for later work.
    return all(_schema6_terminal(sh) or
               (sh[4:6]==['HELD','UNREGISTERED_CODE'] and sh[7] is None and verified(sh,('LOCAL_HOLD',))) or
               (sh[1] in safe_released and sh[4:6]==['OPEN','PLANNED'] and sh[7] is None and verified(sh,(_FROZEN_OBSERVED,)))
               for sh in ships.values())


def _schema6_mock_residual(before,work,dispositions):
    if len(before['revisions'])!=1 or before['revisions'][0][1]!=1:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    scope=json.loads(before['revisions'][0][2]); ships={r[1]:r for r in before['order_domain']['shipments']}
    if not scope or set(scope.values())!={'ELIGIBLE'} or not set(dispositions)<=set(scope) or set(dispositions.values())-{'MOCK_COMPLETED','EXCLUDED','SAFE_UNSHIPPED','EXTERNAL_RECONCILED'}:
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    owned={t for t,sh in ships.items() if sh[7]==work}
    remaining=set(scope)-set(dispositions)
    done_mock={t for t,v in dispositions.items() if v=='MOCK_COMPLETED'}
    if (owned!=remaining|done_mock or any(ships[t][8]!=1 for t in owned) or
            any(ships[t][4]!='MOCK_COMPLETED' for t in done_mock) or
            any(ships[t][4] not in ('FROZEN','FROZEN_HELD') or ships[t][9] is not None for t in remaining) or
            {b[1] for b in before['order_domain']['mock_box_tracking'] if b[2]==work}!=done_mock):
        raise BoundaryError('ORDER_SCOPE_CONFLICT')
    return remaining


def _schema6_rollover_releases(before,work,history,dispositions,actual_day,*,allow_partial=False):
    """Existing residual/confirmed-release checks, scoped to a newer Q day.

    Candidate only: fresh unchanged, cancelled or safely replannable facts;
    ambiguous external effects stay owned.
    Never authorize mock dispatch of an old Run from a new day's capture.
    """
    p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
    if (not history or actual_day<=day or
            parse_identifier(history[-1]).work_date.isoformat()!=actual_day or
            len(before['session'])!=1 or before['session'][0][3]!='OPEN' or
            len(before['run'])!=1 or before['run'][0][3]!='IN_PROGRESS'):
        return ()
    residual=_schema6_mock_residual(before,work,dispositions)
    if not residual: return ()
    eligible=tuple(sorted(t for t in residual if _schema6_release_facts(before['order_domain'],account,actual_day,history[-1],history,t,work) is not None))
    return eligible if allow_partial or set(eligible)==residual else ()


def _schema6_mock_resume_facts(before,work,history,dispositions):
    p=parse_identifier(work); day=p.work_date.isoformat(); account=p.account_code
    residual=_schema6_mock_residual(before,work,dispositions)
    if not history or not residual: return False
    _,ships,_,_,verified=_schema6_close_facts(before['order_domain'],account,day,history[-1],history)
    return any((ships[t][4]=='FROZEN' and verified(ships[t],('PLANNED','FROZEN_UNCHANGED',_FROZEN_OBSERVED))) or
               _schema6_release_facts(before['order_domain'],account,day,history[-1],history,t,work) is not None for t in residual)


def _validate_schema6_close_transition(plan,before,after,work,coverage_order,*,other_unresolved=False,run_seq=None,dispositions=None):
    """Replay selected grouped rows and common mock result/lifecycle semantics.

    Historical MASTER correctness and real API facts are not established here.
    The caller must validate chronological admission and current tables too.
    """
    from copy import deepcopy
    from .identifiers import make_session_code, make_execution_code
    from .workflow_store import _token
    def require(ok):
        if not ok: raise BoundaryError('SCHEMA6_CLOSE_LEDGER_SEMANTICS')
    a=plan['args']; p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat(); kind=p.work_kind.value
    rollover=a.get('rollover_day'); fact_day=rollover or day
    ev=_token(a['evidence'],'EVIDENCE_'); session=make_session_code(account,p.work_date)
    cfg=a['config']; limits=cfg['limits']; expected=deepcopy(before); domain=expected['order_domain']
    require(kind in ('P','F') and len(before['session'])==1 and before['session'][0][:4]==[session,account,day,'OPEN'])
    if plan['action']=='START_CLOSE':
        targets=a['targets']; require(type(targets) is list and targets==sorted(set(targets)) and all(_token(t,'TARGET_')==t for t in targets))
        require(not _above_limit(len(targets),limits['deliveries']) and all(not before[k] for k in ('work','attempts','run','revisions')))
        _,ships,members,items,_=_schema6_close_cutoff(domain,account,day,a['coverage_execution'],coverage_order,targets)
        require(targets or not any(sh[4]=='OPEN' for sh in ships.values()))
        status='RUNNING' if targets else 'SUCCEEDED'; evidence=None if targets else ev
        expected['work']=[[work,account,day,kind,p.work_no,session,status,evidence]]
        expected['attempts']=[[make_execution_code(work,1),work,1,status,evidence]]
        if targets:
            require(type(run_seq) is int and run_seq>0)
            expected['run']=[[work,session,run_seq,'IN_PROGRESS',ev,None]]
            expected['revisions']=[[work,1,_canonical(dict.fromkeys(targets,'ELIGIBLE')),ev]]
            new={r[1]:r for r in after['order_domain']['shipments']}; total=0; masters=set()
            for t in targets:
                sh=ships[t]; n=new[t]; text=n[6]; packed=json.loads(text)
                lines=[{'observation':json.loads(items[al[2]][4]),'quantity':al[3]} for al in sorted(members[t],key=lambda al:al[2])]
                require(_canonical(packed)==text and packed['schema_version']==6 and packed['delivery']=={'order_key':sh[2],'external_delivery_key':sh[3],'route':'HANJIN'} and packed['lines']==lines)
                require(packed['master']['identity']==cfg['identity'] and packed['contract']['contract_id']==cfg['contract_id'] and packed['plan']['status']=='PLANNED' and _valid_box_count(packed['plan']['box_count'],limits['boxes_per_delivery']))
                total+=packed['plan']['box_count']; masters.add(_canonical(packed['master']))
                sh[4:]=['FROZEN','MOCK_FROZEN',text,work,1,None]
            require(len(masters)==1 and total<2**63 and not _above_limit(total,limits['boxes_per_cohort']))
        elif kind=='F' and _schema6_session_close_eligible(domain,account,day,a['coverage_execution'],coverage_order,other_unresolved=other_unresolved):
            expected['session'][0][3]='CLOSED'; expected['session'][0][5]=ev
    else:
        require(plan['action']=='FINISH_CLOSE_CYCLE' and len(before['run'])==1 and before['run'][0][3]=='IN_PROGRESS' and len(before['revisions'])==1)
        require(len(before['work'])==1 and before['work'][0][6]=='RUNNING' and before['attempts'][-1][:2]==[a['execution'],work] and before['attempts'][-1][3]=='RUNNING')
        residual=_schema6_mock_residual(before,work,dispositions or {}); targets=sorted(a['resolutions'])
        require(targets and set(targets)<=residual)
        mock_targets=[t for t in targets if a['resolutions'][t].get('disposition')=='MOCK_COMPLETED']
        if rollover is not None:
            require(not mock_targets and not a['mock_boxes'] and set(targets)<=set(_schema6_rollover_releases(before,work,coverage_order,dispositions or {},rollover,allow_partial=True)))
        _,ships,members,items,_=_schema6_close_cutoff(domain,account,fact_day,a['coverage_execution'],coverage_order,mock_targets,work=work)
        counts={}; safe_released={t for t,v in (dispositions or {}).items() if v=='SAFE_UNSHIPPED'}
        new_ships={r[1]:r for r in after['order_domain']['shipments']}

        for t in targets:
            sh=ships[t]; packed=json.loads(sh[6]); res=a['resolutions'][t]
            if t not in mock_targets:
                facts=_schema6_release_facts(before['order_domain'],account,fact_day,a['coverage_execution'],coverage_order,t,work)
                require(facts is not None)
                disposition,lines=facts
                require(res=={'disposition':disposition,'occurrences':[list(o.occurrence) for o,_ in lines]})
                if disposition=='EXTERNAL_RECONCILED':
                    sh[4:]=['RECONCILE',_EXTERNAL_RECONCILED,None,None,None,None]
                    continue
                if disposition=='EXCLUDED':
                    sh[4:]=['EXCLUDED','CANCELLED',None,None,None,None]
                else:
                    text=new_ships[t][6]; require(type(text) is str)
                    fresh=json.loads(text)
                    require(_canonical(fresh)==text and fresh['schema_version']==6 and fresh['delivery']==packed['delivery'] and
                        fresh['lines']==[{'observation':asdict(o),'quantity':qty} for o,qty in lines] and
                        fresh['master']['identity']==cfg['identity'] and fresh['master']['revision_id']>=packed['master']['revision_id'] and
                        fresh['contract']['contract_id']==cfg['contract_id'] and fresh['plan']['status']=='PLANNED' and
                        _valid_box_count(fresh['plan']['box_count'],limits['boxes_per_delivery']))
                    sh[4:]=['OPEN','PLANNED',text,None,None,None]; safe_released.add(t)
                for al,(o,qty) in zip(sorted(members[t],key=lambda r:r[2]),lines,strict=True):
                    items[al[2]][3:]=[_canonical(asdict(o)),_canonical(asdict(o))]; al[3]=qty
                continue
            # The resolution carries the complete line occurrence list, not one arbitrary item.
            occurrences=[list(_observation(items[al[2]][4]).occurrence) for al in sorted(members[t],key=lambda al:al[2])]
            require(res=={'disposition':'MOCK_COMPLETED','occurrences':occurrences} and sh[8:]==[1,None])
            require(packed['master']['identity']==cfg['identity'] and packed['contract']['contract_id']==cfg['contract_id'] and _valid_box_count(packed['plan']['box_count'],limits['boxes_per_delivery']))
            counts[t]=packed['plan']['box_count']
        boxes=a['mock_boxes']; total=sum(counts.values()); require(type(boxes) is list and total==len(boxes) and total<2**63 and not _above_limit(total,limits['boxes_per_cohort']))
        required={(t,i) for t,c in counts.items() for i in range(1,c+1)}; seen=set(); numbers={r[6] for r in domain['mock_box_tracking']}
        for b in boxes:
            require(type(b) is dict and set(b)=={'account','work','scope_revision','target','ordinal','tracking_number'} and b['account']==account and b['work']==work and type(b['scope_revision']) is int and b['scope_revision']==1 and type(b['ordinal']) is int)
            representative_tracking_number((b['tracking_number'],)); num=str(int(b['tracking_number'])); key=(b['target'],b['ordinal'])
            require(key in required and key not in seen and num not in numbers); seen.add(key); numbers.add(num)
            domain['mock_box_tracking'].append([account,b['target'],work,1,b['ordinal'],b['tracking_number'],num,ev])
        require(seen==required)
        domain['mock_box_tracking'].sort(key=lambda r:(r[0],r[1],r[4]))
        for t in mock_targets:
            ships[t][4:6]=['MOCK_COMPLETED','MOCK_RESULT_ONLY']; ships[t][9]=representative_tracking_number(tuple(b['tracking_number'] for b in boxes if b['target']==t))
        if residual-set(targets):
            expected['work'][0][6:]=['PARTIAL',ev]; expected['attempts'][-1][3:]=['PARTIAL',ev]
            require(expected==after); return
        expected['run'][0][3]='ROLLED_OVER' if rollover else 'COMPLETED'; expected['run'][0][5]=ev
        expected['work'][0][6:]=['ROLLED_OVER' if rollover else 'SUCCEEDED',ev]; expected['attempts'][-1][3:]=['SUCCEEDED',ev]
        if not rollover and kind=='F' and _schema6_session_close_eligible(domain,account,day,a['coverage_execution'],coverage_order,other_unresolved=other_unresolved,safe_released=safe_released):
            expected['session'][0][3]='CLOSED'; expected['session'][0][5]=ev
    require(expected==after)
