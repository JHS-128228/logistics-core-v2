"""D5-A: synthetic, normalized order resolution and read-only planning.

Not an API adapter, persistence layer, Run freeze, shipment importer or dispatch
permission. No operational account mapping or external freshness inference.
One ordinary Naver product order is one delivery candidate; a cohort is one
account. The caller must eventually supply durable prior state/evidence.
"""
from collections import Counter
from dataclasses import dataclass

from .identifiers import IdentifierKind, parse_identifier
from .product_master import ProductMasterRepository, MasterSnapshot, _TEST_BATCH, _int, _text
from .product_packing import DeliveryPlan, plan_delivery
from ._db_boundary import BoundaryError


@dataclass(frozen=True, slots=True)
class Observation:
    account: str
    order_key: str
    item_key: str
    response_ref: str
    object_ref: str
    version: int  # synthetic trusted observation ordering, not an API field
    status: str  # PAID, UNPAID, CANCELLED, SHIPPED, UNKNOWN
    confirmation: str  # YES, NO, UNKNOWN
    claim: str  # NONE, PENDING, FULL_COMPLETED, PARTIAL_COMPLETED, WITHDRAWN, EXCHANGE, UNKNOWN
    initial_quantity: int | None
    remaining_quantity: int | None  # already verified dispatch-relevant quantity
    code: str | None  # exact selected code; no adapter fallback here
    destination_ref: str | None  # synthetic verified grouping reference, not PII

    @property
    def key(self):
        return self.account, self.item_key

    @property
    def occurrence(self):
        return self.account, self.response_ref, self.object_ref

    @property
    def facts(self):
        return (self.order_key, self.item_key, self.status, self.confirmation,
                self.claim, self.initial_quantity, self.remaining_quantity,
                self.code, self.destination_ref)


@dataclass(frozen=True, slots=True)
class PriorDelivery:
    observation: Observation
    progress: str  # OPEN, FROZEN, ISSUED, SENT, UNKNOWN, COMPLETED


@dataclass(frozen=True, slots=True)
class Decision:
    observation: Observation
    action: str  # REGISTER, UPDATE, KEEP, EXCLUDE, HOLD, RECONCILE, HISTORY
    reason: str
    quantity: int | None = None
    important: bool = False
    # A quantity is a *current candidate*, never a delta or new packing task.


@dataclass(frozen=True, slots=True)
class PlanningLimits:
    deliveries: int | None
    boxes_per_delivery: int | None
    boxes_per_cohort: int | None


def _validate_limit_contract(limits, version):
    """Validate a profile selected by the caller's trusted descriptor.

    Never infer a durable profile from a payload's None fields. This data
    validator grants no authority to create or open a pair.
    """
    if type(limits) is not PlanningLimits or type(version) is not int:
        raise ValueError('INVALID_PERSISTENT_LIMITS')
    values=(limits.deliveries,limits.boxes_per_delivery,limits.boxes_per_cohort)
    if version==2 and all(v is None for v in values):
        return limits
    if version==1 and all(type(v) is int and 1<=v<=maximum
                          for v,maximum in zip(values,(_TEST_BATCH,4096,4096))):
        return limits
    raise ValueError('INVALID_PERSISTENT_LIMITS')


@dataclass(frozen=True, slots=True)
class DeliveryCandidate:
    decision: Decision
    packing: DeliveryPlan | None


@dataclass(frozen=True, slots=True)
class DeliveryComposition:
    """Explicit normalized candidate scope, not proof of API completeness.

    The upstream schema6 acquisition/ownership boundary must establish the
    complete item set (including known zero lines) and route. No inference from
    order number, package number, or box count. No dispatch authority.
    """
    account: str
    order_key: str
    external_delivery_key: str
    item_keys: tuple[str, ...]
    complete: bool
    route: str  # HANJIN, DIRECT, UNKNOWN


@dataclass(frozen=True, slots=True)
class GroupedDeliveryCandidate:
    composition: DeliveryComposition
    decisions: tuple[Decision, ...]
    status: str  # PLANNED, HELD, EXCLUDED, DIRECT (route only)
    reason: str | None
    packing: DeliveryPlan | None


@dataclass(frozen=True, slots=True)
class CohortPlan:
    status: str  # CANDIDATES or HELD_COHORT_LIMIT; neither means dispatchable
    snapshot: MasterSnapshot | None
    candidates: tuple[DeliveryCandidate | GroupedDeliveryCandidate, ...]
    box_count: int
    checklist: tuple[tuple[int, int, str, int], ...]  # item, pack qty, name, count


def _validate_observation(o):
    if type(o) is not Observation or parse_identifier(o.account).kind is not IdentifierKind.ACCOUNT:
        raise ValueError('INVALID_OBSERVATION')
    for value in (o.order_key, o.item_key, o.response_ref, o.object_ref):
        _text(value)
    _int(o.version)
    if (o.status not in ('PAID', 'UNPAID', 'CANCELLED', 'SHIPPED', 'UNKNOWN') or
            o.confirmation not in ('YES', 'NO', 'UNKNOWN') or
            o.claim not in ('NONE', 'PENDING', 'FULL_COMPLETED', 'PARTIAL_COMPLETED',
                            'WITHDRAWN', 'EXCHANGE', 'UNKNOWN')):
        raise ValueError('INVALID_NORMALIZED_STATE')
    for value in (o.initial_quantity, o.remaining_quantity):
        if value is not None:
            _int(value, 0)
    if o.code is not None and type(o.code) is not str:
        raise ValueError('INVALID_NORMALIZED_CODE')
    if o.destination_ref is not None:
        _text(o.destination_ref)


def _validate_prior(prior):
    if type(prior) is not PriorDelivery or prior.progress not in (
            'OPEN', 'FROZEN', 'ISSUED', 'SENT', 'UNKNOWN', 'COMPLETED'):
        raise ValueError('INVALID_PRIOR_DELIVERY')
    _validate_observation(prior.observation)


def resolve_observation(observation, prior=None, *, claim_context=None):
    """Pure decision on one trusted normalized synthetic observation.

    Unobserved orders are not passed to this function; absence is not cancel.
    A HOLD never replaces prior confirmed facts. No release/rollover authority.
    """
    return _resolve_observation(observation, prior, protect=True, claim_context=claim_context)


def _frozen_fact_decision(observation, prior, *, claim_context=None):
    """Read-only fact decision. Never changes the prior progress or authorizes release."""
    _validate_prior(prior)
    if prior.progress != 'FROZEN':
        raise ValueError('FROZEN_PRIOR_REQUIRED')
    return _resolve_observation(observation, prior, protect=False, claim_context=claim_context)


def _resolve_observation(observation, prior, *, protect, claim_context=None):
    o = observation
    _validate_observation(o)
    p = None
    if prior is not None:
        _validate_prior(prior)
        p = prior.observation

    def result(action, reason, qty=None, important=False):
        return Decision(o, action, reason, qty, important)

    def hold(reason, important=True):
        return result('HOLD', reason, important=important)

    if p is not None:
        if p.key != o.key or p.order_key != o.order_key:
            return hold('IDENTITY_OR_PARENT_CONFLICT')
        if p.occurrence == o.occurrence and p != o:
            return hold('OCCURRENCE_CONFLICT')
        if o.version < p.version or (o.version == p.version and o.facts != p.facts):
            return hold('OBSERVATION_ORDER_UNCONFIRMED')
    if prior is not None and prior.progress == 'COMPLETED':
        return result('HISTORY', 'COMPLETED_HISTORY_ONLY')
    from ._claim_stage_context import current_dispatch_conflict
    if current_dispatch_conflict(o,claim_context):
        return hold('CURRENT_DISPATCH_CONFLICT')
    if o.status == 'SHIPPED':
        return result('RECONCILE', 'EXTERNAL_SHIPMENT_OBSERVED')
    if p is not None and p.status == 'SHIPPED':
        return hold('PREVIOUS_SHIPMENT_EVIDENCE')
    if protect and prior is not None and prior.progress != 'OPEN':
        return hold('PRIOR_WORK_PROTECTED')
    if o.status == 'UNKNOWN' or o.confirmation == 'UNKNOWN' or o.claim == 'UNKNOWN':
        return hold('STATE_UNCONFIRMED')
    if o.claim == 'EXCHANGE':
        return hold('EXCHANGE_OUT_OF_SCOPE')
    if o.claim == 'WITHDRAWN' or (p is not None and p.claim in ('PENDING', 'WITHDRAWN') and o.claim == 'NONE'):
        return hold('CLAIM_RELEASE_OUT_OF_SCOPE')
    if o.confirmation == 'YES' and (o.claim != 'NONE' or o.status == 'CANCELLED'):
        from ._claim_stage_context import allows_historical_partial
        if not allows_historical_partial(o,claim_context):
            return hold('CONFIRMED_ORDER_CLAIM')
    from ._claim_stage_context import protects_released_partial
    if protects_released_partial(o,claim_context):
        return hold('CONFIRMED_ORDER_CLAIM')
    if o.claim == 'PENDING':
        return hold('CLAIM_PENDING', False)
    if o.status == 'CANCELLED' or o.claim == 'FULL_COMPLETED':
        if o.remaining_quantity != 0 or o.claim == 'PARTIAL_COMPLETED':
            return hold('CANCELLATION_QUANTITY_UNCONFIRMED')
        return result('EXCLUDE', 'CANCELLED')
    if o.status == 'UNPAID':
        if o.claim != 'NONE' or (p is not None and p.status != 'UNPAID'):
            return hold('PAYMENT_STATE_CONFLICT')
        return result('EXCLUDE', 'UNPAID')
    if p is not None and (p.status == 'CANCELLED' or p.claim == 'FULL_COMPLETED'):
        return hold('CANCELLED_ORDER_REAPPEARED')
    initial, remaining = o.initial_quantity, o.remaining_quantity
    if initial is None or remaining is None or not 0 < remaining <= initial:
        return hold('QUANTITY_UNCONFIRMED')
    if o.claim == 'PARTIAL_COMPLETED':
        if remaining >= initial:
            return hold('PARTIAL_QUANTITY_CONFLICT')
    elif remaining != initial:
        # No assumption about withdrawn claims or previous partial-claim API semantics.
        return hold('QUANTITY_CLAIM_UNCONFIRMED')
    if p is not None and p.initial_quantity is not None and p.initial_quantity != initial:
        return hold('INITIAL_QUANTITY_CHANGED')
    if p is not None and p.claim == 'PARTIAL_COMPLETED' and (
            p.remaining_quantity is None or remaining > p.remaining_quantity):
        return hold('REMAINING_QUANTITY_REGRESSION')
    if o.destination_ref is None:
        return hold('DESTINATION_UNCONFIRMED')
    try:
        _text(o.code)
    except (ValueError, UnicodeError):
        return hold('CODE_UNCONFIRMED')
    if p is None:
        return result('REGISTER', 'PAID_CANDIDATE', remaining)
    if p.facts == o.facts:
        return result('KEEP', 'UNCHANGED', remaining)
    # Confirmation-only changes do not create additional demand; packing
    # is still a current snapshot. Other verified safe changes replace it.
    return result('UPDATE', 'VERIFIED_CURRENT_OBSERVATION', remaining)


def _group_decisions(account, groups, decisions):
    """Validate explicit candidate membership; isolate ambiguous deliveries.

    Group completeness is an input assertion for this pure planning function,
    not a capture/coverage result. Durable prior membership and authority must
    be checked by the future schema6 workflow before accepting a plan.
    """
    if type(groups) is not tuple or not groups:
        raise ValueError('INVALID_DELIVERY_GROUPS')
    by_item = {d.observation.item_key: d for d in decisions}
    membership = Counter()
    seen = set()
    for g in groups:
        if type(g) is not DeliveryComposition or g.account != account:
            raise ValueError('INVALID_DELIVERY_GROUP_ACCOUNT')
        _text(g.order_key)
        _text(g.external_delivery_key)
        if (g.external_delivery_key in seen or type(g.complete) is not bool or
                g.route not in ('HANJIN', 'DIRECT', 'UNKNOWN') or
                type(g.item_keys) is not tuple or not g.item_keys):
            raise ValueError('INVALID_DELIVERY_GROUP')
        for key in g.item_keys:
            _text(key)
        if len(set(g.item_keys)) != len(g.item_keys):
            raise ValueError('DUPLICATE_DELIVERY_GROUP_ITEM')
        seen.add(g.external_delivery_key)
        membership.update(g.item_keys)
    if not set(by_item) <= membership.keys():
        raise ValueError('UNASSIGNED_COHORT_OBSERVATION')
    result = []
    for g in groups:
        lines = tuple(by_item[k] for k in sorted(g.item_keys) if k in by_item)
        positive = tuple(d for d in lines if d.quantity is not None)
        status, reason = 'PLANNED', None
        if not g.complete or len(lines) != len(g.item_keys):
            status, reason = 'HELD', 'DELIVERY_COMPOSITION_UNCONFIRMED'
        elif any(membership[k] != 1 for k in g.item_keys):
            status, reason = 'HELD', 'DELIVERY_ITEM_OWNERSHIP_CONFLICT'
        elif (parse_identifier(account).prefix == 'NV' and
              g.item_keys != (g.external_delivery_key,)):
            status, reason = 'HELD', 'NAVER_PRODUCT_ORDER_DELIVERY_REQUIRED'
        elif any(d.observation.order_key != g.order_key for d in lines):
            status, reason = 'HELD', 'DELIVERY_PARENT_CONFLICT'
        elif any(d.action not in ('REGISTER', 'UPDATE', 'KEEP', 'EXCLUDE') for d in lines):
            status, reason = 'HELD', 'DELIVERY_LINE_PROTECTED'
        elif not positive:
            status, reason = 'EXCLUDED', 'NO_ELIGIBLE_LINES'
        elif any(d.action == 'EXCLUDE' and d.reason != 'CANCELLED' for d in lines):
            status, reason = 'HELD', 'DELIVERY_LINE_STATE_CONFLICT'
        elif len({d.observation.destination_ref for d in positive}) != 1:
            status, reason = 'HELD', 'DELIVERY_DESTINATION_CONFLICT'
        elif g.route == 'UNKNOWN':
            status, reason = 'HELD', 'DELIVERY_ROUTE_UNCONFIRMED'
        elif g.route == 'DIRECT':
            status, reason = 'DIRECT', 'DIRECT_EXISTING_WORKFLOW_REQUIRED'
        result.append(GroupedDeliveryCandidate(g, lines, status, reason, None))
    return tuple(result)


def plan_cohort(repository, account, observations, priors, *, contract_id, limits,
                delivery_groups=None, claim_context=None):
    """One actual repository read, then one existing planner per delivery.

    A cohort is an explicit set of observations, not proof of complete query
    coverage. Results are read-only candidates; no checkpoint or Run mutation.
    No persistent occurrence registry: only conflicts in supplied inputs.
    """
    from ._persistent_runtime import _PersistentReadRepository
    if type(repository) not in (ProductMasterRepository,_PersistentReadRepository):
        raise TypeError('SYNTHETIC_REPOSITORY_REQUIRED')
    if parse_identifier(account).kind is not IdentifierKind.ACCOUNT or type(limits) is not PlanningLimits:
        raise ValueError('INVALID_COHORT')
    _int(contract_id)
    bounds = (limits.deliveries, limits.boxes_per_delivery, limits.boxes_per_cohort)
    unbounded = all(bound is None for bound in bounds)
    if unbounded:
        if type(repository) is _PersistentReadRepository:
            if repository._input_limit_version!=2:
                raise ValueError('INVALID_PERSISTENT_LIMITS')
        elif getattr(repository._owner,'_persistent_binding',None) is not None:
            raise ValueError('UNBOUNDED_PERSISTENT_PROFILE_NOT_ENABLED')
    else:
        if type(repository) is _PersistentReadRepository and repository._input_limit_version!=1:
            raise ValueError('INVALID_PERSISTENT_LIMITS')
        for bound in bounds:
            _int(bound)
        if limits.deliveries > _TEST_BATCH:
            raise ValueError('SYNTHETIC_DELIVERY_LIMIT')
    def read_snapshot(codes):
        read=repository.read_codes(codes,contract_id=contract_id)
        if not read.ok: raise BoundaryError('COHORT_MASTER_READ_UNCONFIRMED')
        return read.value
    return _plan_cohort_from_reader(account,observations,priors,limits=limits,
        delivery_groups=delivery_groups,read_snapshot=read_snapshot,claim_context=claim_context)


def _plan_cohort_from_reader(account,observations,priors,*,limits,delivery_groups,read_snapshot,claim_context=None):
    """Shared calculation for an already validated live or historical MASTER reader.

    No repository capability, identity validation or business authority is granted.
    The live entry above and the historical authority verifier bind their readers.
    """
    unbounded=all(v is None for v in (limits.deliveries,limits.boxes_per_delivery,limits.boxes_per_cohort))
    if delivery_groups is not None and (type(delivery_groups) is not tuple or not delivery_groups):
        raise ValueError('INVALID_DELIVERY_GROUPS')
    count = len(delivery_groups) if delivery_groups is not None else (
        len(observations) if type(observations) is tuple else 0)
    if (type(observations) is not tuple or type(priors) is not tuple or
            (not observations and delivery_groups is None) or
            (not unbounded and (count>limits.deliveries or len(priors)>_TEST_BATCH))):
        raise ValueError('INVALID_COHORT_SIZE')
    previous, occurrences, current = {}, {}, {}

    def bind(o):
        if o.account != account:
            raise ValueError('COHORT_ACCOUNT_MISMATCH')
        old = occurrences.setdefault(o.occurrence, o)
        if old != o:
            raise ValueError('OCCURRENCE_CONFLICT')

    for prior in priors:
        _validate_prior(prior)
        o = prior.observation
        bind(o)
        if o.key in previous:
            raise ValueError('DUPLICATE_PRIOR')
        previous[o.key] = prior
    for o in observations:
        _validate_observation(o)
        bind(o)
        old = current.setdefault(o.key, o)
        if old != o:
            raise ValueError('MULTIPLE_OBSERVATIONS_FOR_TARGET')
    decisions = tuple(resolve_observation(o, previous.get(o.key),claim_context=claim_context) for o in current.values())
    grouped = None if delivery_groups is None else _group_decisions(account, delivery_groups, decisions)
    eligible = decisions if grouped is None else tuple(
        d for g in grouped if g.status == 'PLANNED' for d in g.decisions)
    codes = tuple(dict.fromkeys(d.observation.code for d in eligible if d.quantity is not None))
    # Always check the real owner and contract, even if no delivery is eligible.
    # Never accept a caller-cached MasterSnapshot as a new cohort authority.
    snapshot = read_snapshot(codes)
    if type(snapshot) is not MasterSnapshot or snapshot.packing is None:
        raise BoundaryError('COHORT_MASTER_READ_UNCONFIRMED')
    candidates, checklist, boxes = [], Counter(), 0
    work = decisions if grouped is None else grouped
    for d in work:
        p = None
        if grouped is None:
            lines = ((d.observation.code, d.quantity),) if d.quantity is not None else ()
        else:
            lines = tuple((line.observation.code, line.quantity) for line in d.decisions
                          if line.quantity is not None) if d.status == 'PLANNED' else ()
        if lines:
            p = plan_delivery(snapshot, lines, max_boxes=limits.boxes_per_delivery)
            if p.status == 'PLANNED':
                boxes += p.box_count
                if unbounded:
                    try: _int(boxes)
                    except ValueError as exc: raise BoundaryError('COHORT_QUANTITY_OVERFLOW') from exc
                for run in p.runs:
                    key=(run.item_id, run.pack_qty, run.checklist_name)
                    checklist[key] += run.count
                    if unbounded:
                        try: _int(checklist[key])
                        except ValueError as exc: raise BoundaryError('COHORT_QUANTITY_OVERFLOW') from exc
        if grouped is None:
            candidates.append(DeliveryCandidate(d, p))
        else:
            candidates.append(GroupedDeliveryCandidate(d.composition, d.decisions,
                p.status if p is not None else d.status,
                p.reason if p is not None else d.reason, p))
    if limits.boxes_per_cohort is not None and boxes > limits.boxes_per_cohort:
        # Keep individual compressed evidence for diagnosis, never emit an
        # actionable checklist/box materialization for an over-limit cohort.
        return CohortPlan('HELD_COHORT_LIMIT', snapshot, tuple(candidates), boxes, ())
    return CohortPlan('CANDIDATES', snapshot, tuple(candidates), boxes,
                      tuple((*key, count) for key, count in sorted(checklist.items())))


def representative_tracking_number(tracking_numbers):
    """Adapted from legacy coupang_phase6.py:197–214 (numeric maximum).

    Pure selection ONLY; the caller must establish full box matching, scope,
    cross-delivery uniqueness and evidence before use in any actual workflow.
    A tuple is required for this synthetic API; never consumes an
    arbitrary iterable. Does not imply issuance or registration.
    """
    if type(tracking_numbers) is not tuple or not tracking_numbers:
        raise ValueError('TRACKING_NUMBERS_REQUIRED')
    indexed = []
    for number in tracking_numbers:
        if type(number) is not str or not number.isascii() or not number.isdecimal() or len(number) not in (10, 12):
            raise ValueError('INVALID_HANJIN_TRACKING_NUMBER')
        indexed.append((int(number), number))
    if len({item[0] for item in indexed}) != len(indexed):
        raise ValueError('DUPLICATE_TRACKING_NUMBER')
    return max(indexed, key=lambda item: item[0])[1]
