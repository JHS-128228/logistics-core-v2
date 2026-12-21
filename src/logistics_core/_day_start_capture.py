"""§151-I1a/I1b-1: finite synthetic capture and same-day ledger binding.

The trusted synthetic provider supplies an independent expected dataset. These
helpers neither prove an external API's completeness nor authorize a write.
Durable provenance uses the existing command ledger. Earlier Work may retain
its identity while recording the actual later acquisition day.
"""
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
import json

from .identifiers import IdentifierKind, parse_identifier
from .operation_store import _canonical, _digest
from .order_resolution import Observation, _validate_observation
from .order_workflow import QueryBatch
from .product_master import _int, _text

_KST = timezone(timedelta(hours=9))


def _aware(value):
    if type(value) is not datetime or value.utcoffset() is None:
        raise ValueError('CAPTURE_AWARE_TIME_REQUIRED')
    return value


def _items(values):
    if type(values) is not tuple:
        raise ValueError('CAPTURE_SCOPE_REQUIRED')
    for value in values:
        _text(value)
    if len(set(values)) != len(values):
        raise ValueError('CAPTURE_DUPLICATE_EXPECTED_ITEM')
    return tuple(sorted(values))


@dataclass(frozen=True, slots=True)
class _FiniteCapture:
    account: str
    capture_id: str
    acquired_at: datetime
    expected_items: tuple[str, ...]
    observations: tuple[Observation, ...]

    def __post_init__(self):
        if parse_identifier(self.account).kind is not IdentifierKind.ACCOUNT:
            raise ValueError('CAPTURE_ACCOUNT_REQUIRED')
        _text(self.capture_id)
        _aware(self.acquired_at)
        if _items(self.expected_items) != self.expected_items:
            raise ValueError('CAPTURE_NONCANONICAL_SCOPE')
        if type(self.observations) is not tuple:
            raise ValueError('CAPTURE_OBSERVATIONS_REQUIRED')
        expected = set(self.expected_items)
        items, occurrences = set(), set()
        for observation in self.observations:
            _validate_observation(observation)
            if observation.account != self.account or observation.item_key not in expected:
                raise ValueError('CAPTURE_ACCOUNT_OR_SCOPE_MISMATCH')
            if observation.item_key in items or observation.occurrence in occurrences:
                raise ValueError('CAPTURE_DUPLICATE_OR_CONFLICTING_OBSERVATION')
            items.add(observation.item_key)
            occurrences.add(observation.occurrence)
            if len(_canonical(asdict(observation)).encode('utf-8')) > 32 * 1024:
                raise ValueError('PERSISTENT_OBSERVATION_LIMIT')
        if tuple(sorted(self.observations, key=lambda o: o.occurrence)) != self.observations:
            raise ValueError('CAPTURE_NONCANONICAL_OBSERVATIONS')

    @property
    def acquisition_day(self):
        return self.acquired_at.astimezone(_KST).date()

    @property
    def canonical(self):
        return _canonical(dict(account=self.account, capture_id=self.capture_id,
            acquired_at=self.acquired_at.isoformat(), acquisition_day=self.acquisition_day.isoformat(),
            expected_items=self.expected_items, observations=[asdict(o) for o in self.observations]))

    @property
    def sha256(self):
        return _digest(self.canonical)

    @property
    def missing_items(self):
        observed = {o.item_key for o in self.observations}
        return tuple(i for i in self.expected_items if i not in observed)

    def require_current_day(self, account, work_day, *, as_of):
        """Check acquisition time, not freshness against subsequent DB facts."""
        _aware(as_of)
        if (account != self.account or type(work_day) is not date or
                work_day != as_of.astimezone(_KST).date() or self.acquisition_day != work_day or
                self.acquired_at > as_of):
            raise ValueError('CAPTURE_DAY_OR_ACCOUNT_MISMATCH')

    def batch_for(self, expected_items, start_position):
        """Select exact identities, retaining missing items; no new occurrence IDs.

        The caller must supply a scope derived from verified current history.
        This function does not authorize using the batch in a different Work.
        """
        scope = _items(expected_items)
        _int(start_position, 0)
        _int(start_position + 1)
        wanted = set(scope)
        return QueryBatch(start_position, start_position + 1, scope,
                          tuple(o for o in self.observations if o.item_key in wanted))

    def full_batch(self, known_items, start_position):
        """Union independent provider scope and known unresolved identities."""
        known = _items(known_items)
        return self.batch_for(tuple(set(self.expected_items).union(known)), start_position)


def _make_capture(account, capture_id, acquired_at, expected_items, observations):
    """Construct canonical capture from an independent finite synthetic source."""
    if type(observations) is not tuple:
        raise ValueError('CAPTURE_OBSERVATIONS_REQUIRED')
    for observation in observations:
        _validate_observation(observation)
    return _FiniteCapture(account, capture_id, acquired_at, _items(expected_items),
                          tuple(sorted(observations, key=lambda o: o.occurrence)))


def _decode_capture(text, sha256):
    """Validate exact persisted bytes when the caller has verified their authority.

    A matching digest alone does not prove that a capture was actually acquired,
    applied, current, or independent. Do not use it as permission to execute.
    """
    if type(text) is not str or type(sha256) is not str or _digest(text) != sha256:
        raise ValueError('CAPTURE_DIGEST_MISMATCH')
    data = json.loads(text)
    if type(data) is not dict or set(data) != {'account','capture_id','acquired_at',
            'acquisition_day','expected_items','observations'}:
        raise ValueError('CAPTURE_FIELDS_INVALID')
    if (type(data['acquired_at']) is not str or type(data['expected_items']) is not list or
            type(data['observations']) is not list):
        raise ValueError('CAPTURE_FIELDS_INVALID')
    capture = _FiniteCapture(data['account'], data['capture_id'],
        datetime.fromisoformat(data['acquired_at']), tuple(data['expected_items']),
        tuple(Observation(**o) for o in data['observations']))
    if capture.canonical != text:
        raise ValueError('CAPTURE_NONCANONICAL_OR_DAY_MISMATCH')
    return capture


# Existing command ledger binding; an explicit later acquisition day is
# recorded only for cross-day application, preserving old command bytes.
def _capture_from_payload(payload, digest):
    if type(payload) is not dict:
        raise ValueError('CAPTURE_FIELDS_INVALID')
    return _decode_capture(_canonical(payload), digest)


def _binding_day(args, execution):
    p = parse_identifier(execution)
    if "acquisition_day" not in args:
        return p.work_date
    text = args["acquisition_day"]
    if type(text) is not str:
        raise ValueError("CAPTURE_DAY_OR_ACCOUNT_MISMATCH")
    day = date.fromisoformat(text)
    if day.isoformat() != text or day <= p.work_date:
        raise ValueError("CAPTURE_DAY_OR_ACCOUNT_MISMATCH")
    return day


def _binding_shape(args, execution):
    """Validate the exact persisted wire shape, without granting authority."""
    from .workflow_store import _token
    p = parse_identifier(execution)
    if p.kind is not IdentifierKind.EXECUTION or p.work_kind.value != 'Q':
        raise ValueError('CAPTURE_QUERY_REQUIRED')
    acquisition_day = _binding_day(args, execution)
    if 'scope_union_contract' in args and (type(args['scope_union_contract']) is not int or
            args['scope_union_contract'] != 1):
        raise ValueError('CAPTURE_SCOPE_CONTRACT_INVALID')
    if 'prior_scope_contract' in args and (type(args['prior_scope_contract']) is not int or
            args['prior_scope_contract'] != 1 or acquisition_day <= p.work_date or
            args.get('scope_union_contract') != 1):
        raise ValueError('CAPTURE_PRIOR_SCOPE_CONTRACT_INVALID')
    raw, ref, digest = (args[k] for k in ('capture','capture_command','capture_sha256'))
    if 'retirement_contract' in args and (type(args['retirement_contract']) is not int or
            args['retirement_contract'] not in (1,2) or args.get('scope_union_contract') != 1 or
            'prior_scope_contract' in args or ref is not None):
        raise ValueError('CAPTURE_RETIREMENT_CONTRACT_INVALID')
    if 'capture_reuse_contract' in args and (type(args['capture_reuse_contract']) is not int or
            args['capture_reuse_contract']!=1 or ref is None):
        raise ValueError('CAPTURE_REUSE_REFERENCE_REQUIRED')
    if (raw is None) == (ref is None):
        raise ValueError('CAPTURE_ROOT_OR_REFERENCE_REQUIRED')
    if type(digest) is not str or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('CAPTURE_DIGEST_MISMATCH')
    if ref is not None:
        _token(ref,'CMD_')
        return None
    capture = _capture_from_payload(raw,digest)
    if capture.account != p.account_code or capture.acquisition_day != acquisition_day:
        raise ValueError('CAPTURE_DAY_OR_ACCOUNT_MISMATCH')
    _exact_batch(capture,args['batch'])
    return capture


def _exact_batch(capture,batch):
    if type(batch) is not dict or set(batch) != {'start_position','end_position','expected_items','observations'}:
        raise ValueError('CAPTURE_BATCH_MISMATCH')
    if type(batch['expected_items']) is not list:
        raise ValueError('CAPTURE_BATCH_MISMATCH')
    expected = capture.batch_for(tuple(batch['expected_items']),batch['start_position'])
    if _canonical(asdict(expected)) != _canonical(batch):
        raise ValueError('CAPTURE_BATCH_MISMATCH')


def _scope_context(account,domain,history,position):
    rows={r[1]:r for r in domain['order_coverage'] if r[0]==account}
    if len(history)!=len(rows) or set(history)!=set(rows):
        raise ValueError('CAPTURE_COVERAGE_HISTORY_MISMATCH')
    if position!=max((r[4] for r in rows.values()),default=0):
        raise ValueError('ORDER_CHECKPOINT_CONFLICT')
    details=[(rows[e],json.loads(rows[e][7])) for e in history]
    partials=[set(d['expected']) for r,d in details if r[2]==position and r[5]=='PARTIAL']
    # Prior attempts remain immutable. Only the verified capture contract
    # may grow the active checkpoint scope, never discard an earlier item.
    previous=set().union(*partials)
    latest={}
    for _,d in details:
        latest.update(d['outcomes'])
    shipments={r[2]:r[3] for r in domain['shipments'] if r[0]==account}
    known={i for i,state in shipments.items() if state not in ('MOCK_COMPLETED','EXCLUDED')}
    known.update(i for i,outcome in latest.items() if outcome=='MISSING' and shipments.get(i) not in ('MOCK_COMPLETED','EXCLUDED'))
    return previous, known, bool(partials)


def _required_scope(capture,domain,history,position,*,expand_scope=False,prior_only=False):
    previous,known,has_partial=_scope_context(capture.account,domain,history,position)
    if prior_only:
        return previous|known
    if has_partial and not expand_scope:
        return previous
    return set(capture.expected_items)|known|previous


def _terminal_retirement_candidates(account,domain,source_items):
    """Only positively terminal core deliveries, never unpaid or external HOLD.

    The caller uses the verified projection; a completed mock dispatch must
    have its recorded tracking, and a cancellation its confirmed observation.
    Current provider expected identities are never retired.
    """
    source=set(source_items)
    items={r[1]:r for r in domain['order_items'] if r[0]==account}
    tracked={r[1] for r in domain['mock_box_tracking'] if r[0]==account}
    result=set()
    for row in domain['shipments']:
        if row[0]!=account or row[2] in source or row[2] not in items:
            continue
        if row[3:5] in (['MOCK_COMPLETED','MOCK_RESULT_ONLY'],('MOCK_COMPLETED','MOCK_RESULT_ONLY')) and row[1] in tracked and row[8] is not None:
            result.add(row[2])
        elif tuple(row[3:5])==('EXCLUDED','CANCELLED') and row[6] is None:
            item=items[row[2]]
            if item[4] is None: continue
            o=Observation(**json.loads(item[4]))
            if (o.account==account and o.item_key==row[2] and o.order_key==item[2] and
                    o.remaining_quantity==0 and (o.status=='CANCELLED' or o.claim=='FULL_COMPLETED')):
                result.add(row[2])
    return result


def _retirement_step(deferred,row,omitted,*,contract):
    if contract==2 and row[5]=='SUCCESS':
        outcomes=json.loads(row[7])['outcomes']
        deferred.difference_update(i for i,outcome in outcomes.items()
                                   if outcome not in ('HOLD','MISSING'))
    deferred.update(omitted)


def _deferred_retirement_items(account, rows, history, roots, *, contract):
    """Compute only source-only obligations; never rewrite coverage history.

    History is the verified APPLIED coverage order. A successful later query
    discharges the identities it actually covered, not the entire root.
    Add omissions at their own execution so a later deferral is not erased by
    an earlier success. PARTIAL, missing and HOLD cannot discharge an item.
    Contract 1 retains its historical union semantics for exact replay.
    """
    by_execution={}
    for source,execution in roots.values():
        if source.account==account:
            by_execution.setdefault(execution,set()).update(
                set(source.expected_items)-set(json.loads(rows[execution][7])['expected']))
    deferred=set()
    for execution in history:
        row=rows[execution]
        _retirement_step(deferred,row,by_execution.get(execution,()),contract=contract)
    return deferred


def _retirement_scope(capture,domain,history,position,roots,*,contract=1):
    previous,known,_=_scope_context(capture.account,domain,history,position)
    rows={r[1]:r for r in domain['order_coverage'] if r[0]==capture.account}
    latest={}
    for e in history: latest.update(json.loads(rows[e][7])['outcomes'])
    deferred=_deferred_retirement_items(capture.account,rows,history,roots,contract=contract)
    candidates=_terminal_retirement_candidates(capture.account,domain,capture.expected_items)
    retired={i for i in candidates if latest.get(i) not in (None,'HOLD','MISSING')}
    return set(capture.expected_items)|((previous|known|deferred)-retired)


def _require_handoff_root(args,day):
    """A new date with pending prior Q needs a current full root."""
    if (args.get('capture') is None or args.get('capture_command') is not None or
            args.get('scope_union_contract')!=1 or args.get('retirement_contract')!=2 or
            'prior_scope_contract' in args or 'capture_reuse_contract' in args or
            _binding_day(args,args['execution']).isoformat()!=day):
        raise ValueError('QUERY_HANDOFF_ROOT_REQUIRED')


def _handoff_facts(before,work,successor_plan,successor_index,old_index,history,works,raw_rows,*,contract=None,begin_index=None,query_events=()):
    """Only verified prefix coverage can retire a paused Q lifecycle.

    Raw-bearing contract 2 supersedes the lifecycle from a verified
    independent synthetic prefix, not from historical response bytes.
    """
    old=before['work']; p=parse_identifier(work)
    if (len(old)!=1 or old[0][0]!=work or old[0][3]!='Q' or
            old[0][6] not in ('FAILED','PARTIAL') or before['run'] or
            not before['attempts'] or any(a[3]=='RUNNING' for a in before['attempts']) or
            any(w[6]=='RUNNING' for w in works)):
        raise ValueError('QUERY_HANDOFF_NOT_ELIGIBLE')
    if successor_plan is None or successor_plan['action']!='FINISH_DAY_START_QUERY' or successor_index<=old_index:
        raise ValueError('QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED')
    args=successor_plan['args']; e=parse_identifier(args['execution']); day=e.work_date.isoformat()
    if (e.account_code!=p.account_code or e.work_date<=p.work_date or
            not history or history[-1]!=args['execution'] or day!=max(w[2] for w in works)):
        raise ValueError('QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED')
    _require_handoff_root(args,day)
    # These attempts were already terminal at this prefix; the artifact
    # writer cannot register a new raw on a terminal execution.
    executions={a[0] for a in before['attempts']}
    raw=[r for r in raw_rows if r[0] in executions] if raw_rows is not None else None
    if raw is None:
        raise ValueError('QUERY_HANDOFF_SCOPE_UNCONFIRMED')
    if not raw:
        if contract is not None: raise ValueError('QUERY_HANDOFF_SCOPE_UNCONFIRMED')
        return
    if type(contract) is not int or contract!=2 or any(r[6]!='STORED' for r in raw):
        raise ValueError('QUERY_HANDOFF_SCOPE_UNCONFIRMED')
    _raw_handoff_prefix(p.account_code,begin_index,old_index,successor_index,history,query_events)


def _raw_handoff_prefix(account,begin_index,old_index,successor_index,history,events):
    """Use only chronological query events already verified by CORE replay.

    A is the checkpoint immediately before BEGIN. Failed/partial predecessor
    attempts cannot advance A. The replacement chain must consist of actual
    independent full roots after J, with no checkpoint gap or stale capture.
    Replay has already verified each root's historical retirement/union scope.
    No claim about historical raw contents or external API completeness.
    """
    def require(ok):
        if not ok: raise ValueError('QUERY_HANDOFF_SCOPE_UNCONFIRMED')
    require(type(begin_index) is int and 0<begin_index<=old_index<successor_index)
    require(bool(events) and [r[2][1] for r in events]==list(history) and events[-1][0]==successor_index)
    from .order_workflow import _coverage_acquisition_day
    position=0; anchor=None; last_index=0; last_capture=None
    for index,plan,row in events:
        args=plan['args']; execution=args['execution']
        require(last_index<index and row[0]==account and row[1]==execution and
                parse_identifier(execution).account_code==account and
                row[2]==position and row[3]==position+1 and
                args['batch']['start_position']==position and args['batch']['end_position']==position+1 and
                row[5] in ('PARTIAL','SUCCESS') and row[4]==position+(row[5]=='SUCCESS'))
        if index>=begin_index and anchor is None: anchor=position
        if begin_index<=index<=old_index: require(row[4]==anchor)
        if index>old_index:
            require(plan['action']=='FINISH_DAY_START_QUERY')
            day=parse_identifier(execution).work_date.isoformat()
            _require_handoff_root(args,day)
            c=_binding_shape(args,execution)
            require(c is not None and c.account==account and c.acquisition_day.isoformat()==day==_coverage_acquisition_day(row))
            if last_capture is not None: require(c.acquired_at>=last_capture)
            if row[5]=='SUCCESS':
                detail=json.loads(row[7]); require(not c.missing_items and not any(o in ('MISSING','HOLD') for o in detail['outcomes'].values()))
        if plan['action']=='FINISH_DAY_START_QUERY' and args.get('capture_command') is None:
            c=_binding_shape(args,execution)
            last_capture=c.acquired_at if last_capture is None else max(last_capture,c.acquired_at)
        position=row[4]; last_index=index
    require(anchor is not None and events[-1][2][5]=='SUCCESS')


def _handoff_query_prefix(sql,account,work,domain):
    """Live counterpart of replay's prefix. Caller has verified the ledger."""
    rows={r[1]:r for r in domain['order_coverage'] if r[0]==account}
    begin=None; events=[]
    for index,code,text in sql.execute("""SELECT a.audit_id,r.work_code,r.plan_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.state='APPLIED'
        AND a.reason IN ('BEGIN','FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH') ORDER BY a.audit_id""")[0]:
        if parse_identifier(code).account_code!=account: continue
        plan=json.loads(text)
        if plan['action']=='BEGIN':
            if code==work and begin is None: begin=index
        else: events.append((index,plan,rows[plan['args']['execution']]))
    return begin,events


def _validate_binding(args,roots,domain,history):
    """One current/prefix check shared by live APPLY and chronological replay.

    roots maps only validated, earlier APPLIED root keys to (capture, execution).
    It is local to the caller's SQL transaction/replay, never a durable cache.
    """
    execution=args['execution']; p=parse_identifier(execution)
    capture=_binding_shape(args,execution)
    ref=args['capture_command']
    if capture is not None:
        if any(c.account==capture.account and c.capture_id==capture.capture_id for c,_ in roots.values()):
            raise ValueError('CAPTURE_ROOT_ALREADY_RECORDED')
    else:
        entry=roots.get(ref)
        if entry is None:
            raise ValueError('CAPTURE_ROOT_NOT_APPLIED')
        capture,root_execution=entry
        if (capture.sha256!=args['capture_sha256'] or capture.account!=p.account_code or
                capture.acquisition_day!=_binding_day(args,execution) or root_execution not in history):
            raise ValueError('CAPTURE_ROOT_MISMATCH')
        _exact_batch(capture,args['batch'])
        # A later observation or missing outcome supersedes the captured
        # occurrence for that item. Do not turn a historical read into a
        # fresh observation by wrapping it in a later local execution.
        scope=set(args['batch']['expected_items'])
        source={o.item_key:o for o in capture.observations}
        observed={tuple(r[:3]):r for r in domain['order_observations']}
        coverage={r[1]:r for r in domain['order_coverage']}
        for e in history[history.index(root_execution)+1:]:
            detail=json.loads(coverage[e][7])
            for item in scope.intersection(detail['outcomes']):
                o=source.get(item)
                refs=[observed[tuple(k)] for k in detail['occurrences'] if observed[tuple(k)][3]==item]
                if (o is None or detail['outcomes'][item]=='MISSING' or not refs or
                        any(tuple(r[:3])!=o.occurrence or r[4]!=_canonical(asdict(o)) for r in refs)):
                    raise ValueError('CAPTURE_REFERENCE_SUPERSEDED')
        # Existing current facts may be newer even if the root covered a
        # different subset. The common resolver remains responsible for the
        # business outcome; this check only rejects reuse of stale evidence.
        for r in domain['order_items']:
            if r[0]==capture.account and r[1] in scope and r[1] in source:
                current=Observation(**json.loads(r[3])); o=source[r[1]]
                if current.version>o.version or (current.version==o.version and current.facts!=o.facts):
                    raise ValueError('CAPTURE_REFERENCE_SUPERSEDED')
    # A later acquired capture cannot be replaced with an older day by
    # resuming the same historical Work. Ordinary Q semantics are unchanged.
    from .order_workflow import _coverage_acquisition_day
    if any(_coverage_acquisition_day(row) > capture.acquisition_day.isoformat()
           for row in domain['order_coverage'] if row[0]==capture.account):
        raise ValueError('CAPTURE_DAY_REGRESSION')
    pos=args['batch']['start_position']
    required=(_retirement_scope(capture,domain,history,pos,roots,contract=args['retirement_contract']) if args.get('retirement_contract') in (1,2) else
              _required_scope(capture,domain,history,pos,expand_scope=args.get('scope_union_contract')==1,prior_only=args.get('prior_scope_contract')==1))
    if set(args['batch']['expected_items'])!=required:
        raise ValueError('CAPTURE_SCOPE_CONFLICT')
    return capture


def _applied_roots(sql,account,*,schema_version=4):
    # Existing ledger has already passed full replay in this managed APPLY.
    # Read only root plans (including their actual ledger order), never infer
    # authority from an uncommitted dispatch or an arbitrary supplied hash.
    rows=sql.execute("""SELECT r.step_key,r.plan_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id
        WHERE r.state='APPLIED' AND a.reason=?
        ORDER BY a.audit_id""",('FINISH_QUERY_CYCLE' if schema_version in (6,7) else 'FINISH_DAY_START_QUERY',))[0]
    roots={}
    for key,text in rows:
        args=json.loads(text)['args']; p=parse_identifier(args['execution'])
        if p.account_code!=account: continue
        if schema_version in (6,7):
            if 'capture_v2' in args or 'capture_v3' in args:
                roots[key]=(_decode_managed_capture(args),args['execution'])
        elif args['capture_command'] is None:
            roots[key]=(_binding_shape(args,args['execution']),args['execution'])
    return roots


def _deferred_source_items(account, prior_day, domain, roots):
    """Source-only identities for the still-open prior business day.

    Use only validated APPLIED roots and their actual coverage, scoped to the
    account and prior Work date (which can span several acquisition days).
    Terminal shipments have already been disposed by the common engine.
    """
    covered = {r[1]: set(json.loads(r[7])['expected'])
               for r in domain['order_coverage'] if r[0] == account}
    deferred = set()
    for source, execution in roots.values():
        p = parse_identifier(execution)
        if (source.account == account and p.account_code == account and
                p.work_date.isoformat() == prior_day and source.acquisition_day > p.work_date):
            deferred.update(set(source.expected_items) - covered[execution])
    terminal = {r[2] for r in domain['shipments'] if r[0] == account and
                r[3] in ('MOCK_COMPLETED', 'EXCLUDED')}
    return deferred - terminal


def _validate_switch_scope(args, capture, domain, roots):
    # Unmarked historical switches retain their original contract. Every new
    # managed switch is marked at admission, not selected by the caller.
    if args.get('switch_scope_contract') == 1:
        p = parse_identifier(args['previous_session'])
        required = _deferred_source_items(p.account_code, p.work_date.isoformat(), domain, roots)
        if required - {o.item_key for o in capture.observations}:
            raise ValueError('DAY_START_CAPTURE_INCOMPLETE')


def _validate_switch_prior(args,capture,domain,history,prior,works,runs,today_rows):
    """Read-only prior eligibility on the verified current/prefix projection.

    This is the narrow normal switch. Pending Q/Run ownership remains unchanged
    until I3/DS-S02. Existing confirmed terminal history is never synthesized.
    """
    from .order_workflow import _close_cutoff_facts, _coverage_acquisition_day, _local_current
    from ._db_boundary import BoundaryError
    p=parse_identifier(args['execution']); today=p.work_date.isoformat()
    old=parse_identifier(args['previous_session']); old_day=old.work_date.isoformat()
    if (p.kind is not IdentifierKind.EXECUTION or p.work_kind.value!='Q' or p.work_no!=1 or p.execution_no!=1 or
            old.kind is not IdentifierKind.SESSION or old.account_code!=p.account_code or old_day>=today or
            len(prior)!=1 or tuple(prior[0][:4])!=(args['previous_session'],p.account_code,old_day,'OPEN') or today_rows or
            any(w[2]>=today or w[6] not in ('SUCCEEDED','ROLLED_OVER') for w in works) or
            any(r[3]=='IN_PROGRESS' for r in runs)):
        raise ValueError('DAY_START_PRIOR_UNRESOLVED')
    if capture.acquisition_day!=p.work_date or capture.missing_items or not history:
        raise ValueError('DAY_START_CAPTURE_INCOMPLETE')
    try:
        cutoff,ships,verified,local_hold,latest=_close_cutoff_facts(domain,p.account_code,old_day,history[-1],history,fact_day=today)
    except BoundaryError as exc:
        if str(exc)=='ORDER_CURRENT_FACTS_UNCONFIRMED':
            raise ValueError('DAY_START_PRIOR_FACTS_REQUIRED') from exc
        raise
    if _coverage_acquisition_day(cutoff)!=today:
        raise ValueError('DAY_START_PRIOR_FACTS_REQUIRED')
    states={r[2]:r[3] for r in ships.values()}
    if any(info[1]=='MISSING' and states.get(item) not in ('MOCK_COMPLETED','EXCLUDED') for item,info in latest.items()):
        raise ValueError('DAY_START_PRIOR_FACTS_REQUIRED')
    source={o.item_key:o for o in capture.observations}; items={r[1]:r for r in domain['order_items']}
    allocations={r[1]:r[3] for r in domain['shipment_items']}
    for r in ships.values():
        if r[3] in ('MOCK_COMPLETED','EXCLUDED'): continue
        item=items[r[2]]; o=source.get(r[2]); info=latest.get(r[2]);
        if (o is None or info is None or list(o.occurrence) not in info[2] or item[4] is None or
                _canonical(asdict(o))!=item[4]):
            raise ValueError('DAY_START_PRIOR_FACTS_REQUIRED')
        # ROLLED_OVER was independently replayed by the existing common close
        # transition. Its current confirmed row may retain a frozen outcome in
        # coverage until the first query of the new Session.
        if r[3]=='OPEN' and any(verified(r,outcome) for outcome in ('PLANNED','FROZEN_UNCHANGED','FROZEN_OBSERVED')):
            continue
        if r[3]=='HELD' and (local_hold(r) or (
                _local_current((item[2],item[3],item[4],r[1],*r[3:8]),allocations[r[1]]) and
                any(verified(r,outcome) for outcome in ('FROZEN_UNCHANGED','FROZEN_OBSERVED')))):
            continue
        raise ValueError('DAY_START_PRIOR_FACTS_REQUIRED')


def _switch_preflight(sql,args):
    """Same precondition in pre-intent verified read and actual transaction."""
    from .order_workflow import projection,_coverage_order
    p=parse_identifier(args['execution']); account=p.account_code
    # This old atomic command closes exactly one prior Session. I3 can
    # retain more than one OPEN; use the independent path, not a partial
    # execution of the legacy switch. Match the existing prefix check.
    opens=sql.execute("SELECT session FROM work_sessions WHERE account=? AND state='OPEN'",(account,))[0]
    if opens!=[(args['previous_session'],)]:
        raise ValueError('DAY_START_PRIOR_UNRESOLVED')
    domain=projection(sql,account); history=_coverage_order(sql,account)
    roots=_applied_roots(sql,account)
    capture=_validate_binding(args,roots,domain,history)
    _validate_switch_scope(args,capture,domain,roots)
    prior=sql.execute('SELECT * FROM work_sessions WHERE session=?',(args['previous_session'],))[0]
    works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
    runs=sql.execute('SELECT r.* FROM close_runs r JOIN work_sessions s ON r.session=s.session WHERE s.account=?',(account,))[0]
    today=sql.execute('SELECT * FROM work_sessions WHERE account=? AND day=?',(account,p.work_date.isoformat()))[0]
    # Normalize tuple rows for the shared prefix predicate.
    _validate_switch_prior(args,capture,json.loads(_canonical(domain)),history,[list(r) for r in prior],works,runs,today)
    return prior


def _validate_switch_lifecycle(args,before,after,work):
    from .identifiers import make_session_code,make_work_code,make_execution_code,WorkKind
    p=parse_identifier(work); day=p.work_date.isoformat(); account=p.account_code
    session=make_session_code(account,p.work_date); evidence=args['evidence']
    prev=before['previous_session']; old=parse_identifier(args['previous_session'])
    if (p.work_kind is not WorkKind.Q or p.work_no!=1 or work!=make_work_code(session,WorkKind.Q,1) or
            args['execution']!=make_execution_code(work,1) or old.kind is not IdentifierKind.SESSION or
            old.account_code!=account or old.work_date>=p.work_date or
            any(before[k] for k in ('session','work','attempts','run','revisions')) or
            len(prev)!=1 or prev[0][:4]!=[args['previous_session'],account,old.work_date.isoformat(),'OPEN'] or prev[0][5] is not None):
        raise ValueError('DAY_START_SWITCH_LIFECYCLE')
    expected=list(prev[0]); expected[3]='CLOSED'; expected[5]=evidence
    if after['previous_session']!=[expected] or after['session']!=[[session,account,day,'OPEN',evidence,None]] or after['run'] or after['revisions']:
        raise ValueError('DAY_START_SWITCH_LIFECYCLE')
    matching=[r for r in after['order_domain']['order_coverage'] if r[1]==args['execution']]
    if len(matching)!=1: raise ValueError('DAY_START_SWITCH_LIFECYCLE')
    c=matching[0]
    state='SUCCEEDED' if c[5]=='SUCCESS' else 'PARTIAL'
    if after['work']!=[[work,account,day,'Q',1,session,state,evidence]] or after['attempts']!=[[args['execution'],work,1,state,evidence]]:
        raise ValueError('DAY_START_SWITCH_LIFECYCLE')


# B3-1: Capture v2 scope arithmetic. This is not yet bound to _FiniteCapture,
# _exact_batch, the command ledger or workflow checkpoint/hand-off paths.
# Only previously validated and committed terminal scopes may be subtracted.
@dataclass(frozen=True, slots=True)
class _CaptureScopeV2:
    account: str
    stream: str
    endpoint: str
    query_basis: str
    lower: datetime | None
    upper: datetime | None
    status_mode: str  # ALL, SET, EMPTY; explicit, never inferred from []
    status_filter: tuple[str, ...]
    id_mode: str
    requested_ids: tuple[str, ...]

    def __post_init__(self):
        if parse_identifier(self.account).kind is not IdentifierKind.ACCOUNT:
            raise ValueError('CAPTURE_ACCOUNT_REQUIRED')
        for text in (self.stream, self.endpoint, self.query_basis):
            _text(text)
        for mode, values in ((self.status_mode, self.status_filter),
                             (self.id_mode, self.requested_ids)):
            if (mode not in ('ALL', 'SET', 'EMPTY') or _items(values) != values or
                    bool(values) != (mode == 'SET')):
                raise ValueError('CAPTURE_V2_SCOPE_FILTER_INVALID')
        if self.lower is None or self.upper is None:
            if self.lower is not None or self.upper is not None or self.id_mode != 'SET':
                raise ValueError('CAPTURE_V2_SCOPE_BOUNDS_INVALID')
        elif (_aware(self.lower).utcoffset() != timedelta(0) or
              _aware(self.upper).utcoffset() != timedelta(0) or self.lower >= self.upper):
            raise ValueError('CAPTURE_V2_SCOPE_BOUNDS_INVALID')

    @property
    def comparison_key(self):
        # Do not infer equivalence across endpoints, filters or streams. In
        # particular ALL does not imply SET without a channel contract.
        return (self.account, self.stream, self.endpoint, self.query_basis,
                self.status_mode, self.status_filter, self.id_mode)


def _subtract_capture_scope_v2(required, completed):
    """Subtract one trusted completed scope from one outstanding scope.

    Pure interval/ID set arithmetic. No completion or freshness assertion is
    made here. Temporal intervals are UTC half-open [lower, upper).
    """
    from dataclasses import replace
    if type(required) is not _CaptureScopeV2 or type(completed) is not _CaptureScopeV2:
        raise ValueError('CAPTURE_V2_SCOPE_REQUIRED')
    if required.comparison_key != completed.comparison_key:
        return (required,)
    if (required.lower is None) != (completed.lower is None):
        return (required,)
    ids = set(required.requested_ids)
    matched_ids = ids.intersection(completed.requested_ids)
    if required.id_mode == 'SET' and not matched_ids:
        return (required,)
    leftover_ids = tuple(sorted(ids - matched_ids))
    if required.lower is None:
        return (replace(required, requested_ids=leftover_ids),) if leftover_ids else ()
    lower = max(required.lower, completed.lower)
    upper = min(required.upper, completed.upper)
    if lower >= upper:
        return (required,)
    remaining = []
    if required.lower < lower:
        remaining.append(replace(required, upper=lower))
    if leftover_ids:
        remaining.append(replace(required, lower=lower, upper=upper, requested_ids=leftover_ids))
    if upper < required.upper:
        remaining.append(replace(required, lower=upper))
    return tuple(remaining)


def _remaining_capture_scopes_v2(prior, required, applied_success):
    """Keep earlier obligations and all root partitions, not just selection.

    A selected subset, an empty result or a later timestamp is NOT evidence of
    completion. The caller must provide only independently validated terminal
    scopes whose application is recorded in the existing authoritative history.
    Return value is outstanding scope, not checkpoint/Run/Session permission.
    """
    for group in (prior, required, applied_success):
        if type(group) is not tuple or any(type(scope) is not _CaptureScopeV2 for scope in group):
            raise ValueError('CAPTURE_V2_SCOPE_REQUIRED')
    remaining = tuple(dict.fromkeys(prior + required))
    for completed in dict.fromkeys(applied_success):
        remaining = tuple(dict.fromkeys(piece for scope in remaining
            for piece in _subtract_capture_scope_v2(scope, completed)))
    return remaining


# B3-4A: normalized acquisition contract. Page evidence is supplied by an
# endpoint-specific reader; this layer checks its consistency, not the API.
# Neither a canonical digest nor a successful partition authorizes a write.
@dataclass(frozen=True, slots=True)
class _CapturePartitionV2:
    partition_id: str
    scope: _CaptureScopeV2
    boundary_conversion: str

    def __post_init__(self):
        _text(self.partition_id)
        _text(self.boundary_conversion)
        if type(self.scope) is not _CaptureScopeV2:
            raise ValueError('CAPTURE_V2_SCOPE_REQUIRED')


@dataclass(frozen=True, slots=True)
class _CapturePageV2:
    # None is the initial request or terminal response, respectively. Opaque
    # cursors are represented by canonical SHA-256 digests, never raw tokens.
    request_cursor: str | None
    next_cursor: str | None
    occurrence_refs: tuple[tuple[str, str, str], ...]
    returned_ids: tuple[str, ...]

    def __post_init__(self):
        for cursor in (self.request_cursor, self.next_cursor):
            if cursor is not None and (type(cursor) is not str or len(cursor) != 64 or
                    any(c not in '0123456789abcdef' for c in cursor)):
                raise ValueError('CAPTURE_V2_CURSOR_INVALID')
        if _items(self.returned_ids) != self.returned_ids:
            raise ValueError('CAPTURE_V2_NONCANONICAL_IDS')
        if type(self.occurrence_refs) is not tuple:
            raise ValueError('CAPTURE_V2_OCCURRENCES_INVALID')
        for ref in self.occurrence_refs:
            if type(ref) is not tuple or len(ref) != 3:
                raise ValueError('CAPTURE_V2_OCCURRENCES_INVALID')
            for part in ref:
                _text(part)
        if tuple(sorted(set(self.occurrence_refs))) != self.occurrence_refs:
            raise ValueError('CAPTURE_V2_OCCURRENCES_INVALID')


@dataclass(frozen=True, slots=True)
class _CapturePartitionResultV2:
    partition_id: str
    actual_scope: _CaptureScopeV2
    boundary_conversion: str
    pages: tuple[_CapturePageV2, ...]
    terminal_reason: str  # TERMINAL or explicit incomplete reason

    def __post_init__(self):
        _text(self.partition_id)
        _text(self.boundary_conversion)
        if type(self.actual_scope) is not _CaptureScopeV2 or type(self.pages) is not tuple:
            raise ValueError('CAPTURE_V2_RESULT_INVALID')
        if self.terminal_reason not in ('TERMINAL','TRANSPORT_ERROR','API_ERROR',
                'CURSOR_ERROR','METADATA_MISSING','INCOMPLETE_RANGE','NOT_ATTEMPTED'):
            raise ValueError('CAPTURE_V2_TERMINAL_INVALID')
        expected = None
        seen = set()
        for index, page in enumerate(self.pages):
            if type(page) is not _CapturePageV2 or page.request_cursor != expected or (
                    index and expected is None) or page.request_cursor in seen:
                raise ValueError('CAPTURE_V2_PAGE_CHAIN_INVALID')
            seen.add(page.request_cursor)
            if page.next_cursor is not None and page.next_cursor in seen:
                raise ValueError('CAPTURE_V2_PAGE_CHAIN_INVALID')
            expected = page.next_cursor
        if self.terminal_reason == 'TERMINAL' and (not self.pages or expected is not None):
            raise ValueError('CAPTURE_V2_TERMINAL_UNCONFIRMED')
        if self.terminal_reason == 'NOT_ATTEMPTED' and self.pages:
            raise ValueError('CAPTURE_V2_RESULT_INVALID')

    @property
    def returned_ids(self):
        return tuple(sorted({i for p in self.pages for i in p.returned_ids}))

    @property
    def occurrence_refs(self):
        return tuple(sorted({r for p in self.pages for r in p.occurrence_refs}))

    @property
    def state(self):
        # Explicit requested detail identities must all be reconciled before a
        # detail partition is successful. A missing detail isn't cancellation.
        if (self.terminal_reason != 'TERMINAL' or
                (self.actual_scope.id_mode == 'SET' and
                 self.returned_ids != self.actual_scope.requested_ids)):
            return 'PARTIAL'
        return 'SUCCESS'


def _capture_scope_payload_v2(scope):
    data = asdict(scope)
    for key in ('lower','upper'):
        value = data[key]
        data[key] = value.isoformat() if value is not None else None
    return data


def _partition_payload_v2(part):
    return dict(partition_id=part.partition_id, scope=_capture_scope_payload_v2(part.scope),
                boundary_conversion=part.boundary_conversion)


def _partition_result_payload_v2(result):
    return dict(partition_id=result.partition_id, actual_scope=_capture_scope_payload_v2(result.actual_scope),
                boundary_conversion=result.boundary_conversion, pages=[asdict(p) for p in result.pages],
                terminal_reason=result.terminal_reason, state=result.state, page_count=len(result.pages))


@dataclass(frozen=True, slots=True)
class _CaptureV2:
    account: str
    capture_id: str
    acquired_at: datetime
    known_items: tuple[str, ...]
    observations: tuple[Observation, ...]
    request_plan: tuple[_CapturePartitionV2, ...]
    partition_results: tuple[_CapturePartitionResultV2, ...]

    def __post_init__(self):
        if _items(self.known_items) != self.known_items:
            raise ValueError('CAPTURE_V2_KNOWN_SCOPE_INVALID')
        # Reuse v1 observation validation and canonical occurrence rules, not
        # its independent expected-universe assumption.
        _FiniteCapture(self.account,self.capture_id,self.acquired_at,self.expected_items,self.observations)
        if (type(self.request_plan) is not tuple or not self.request_plan or
                type(self.partition_results) is not tuple or
                any(type(p) is not _CapturePartitionV2 for p in self.request_plan) or
                any(type(p) is not _CapturePartitionResultV2 for p in self.partition_results)):
            raise ValueError('CAPTURE_V2_PARTITIONS_REQUIRED')
        # Real-reader declarations must be consumed by the future raw-backed
        # contract, never discharged by a synthetic v2 SUCCESS assertion.
        if any(p.scope.query_basis.startswith('CHANNEL_READ_V3:') for p in self.request_plan):
            raise ValueError('RAW_BACKED_CAPTURE_V3_REQUIRED')
        plan_ids = tuple(p.partition_id for p in self.request_plan)
        result_ids = tuple(r.partition_id for r in self.partition_results)
        if _items(plan_ids) != plan_ids or result_ids != plan_ids:
            raise ValueError('CAPTURE_V2_PARTITION_SET_MISMATCH')
        known_refs = {o.occurrence: o for o in self.observations}
        used = set()
        for plan, result in zip(self.request_plan,self.partition_results):
            if (plan.scope.account != self.account or result.actual_scope != plan.scope or
                    result.boundary_conversion != plan.boundary_conversion):
                raise ValueError('CAPTURE_V2_REQUEST_SCOPE_MISMATCH')
            for page in result.pages:
                if not set(page.occurrence_refs) <= known_refs.keys():
                    raise ValueError('CAPTURE_V2_UNKNOWN_OCCURRENCE')
                if any(known_refs[ref].item_key not in page.returned_ids for ref in page.occurrence_refs):
                    raise ValueError('CAPTURE_V2_RETURNED_ID_MISMATCH')
                if plan.scope.id_mode == 'SET' and not set(page.returned_ids) <= set(plan.scope.requested_ids):
                    raise ValueError('CAPTURE_V2_UNREQUESTED_ID')
                if (plan.scope.id_mode == 'EMPTY' or plan.scope.status_mode == 'EMPTY') and page.returned_ids:
                    raise ValueError('CAPTURE_V2_EMPTY_SCOPE_MISMATCH')
                used.update(page.occurrence_refs)
            # A returned item without a normalized observation cannot be a
            # silently successful order partition. Raw claim streams need a
            # future channel-specific normalization contract.
            observed = {known_refs[ref].item_key for ref in result.occurrence_refs}
            if result.state == 'SUCCESS' and observed != set(result.returned_ids):
                raise ValueError('CAPTURE_V2_UNNORMALIZED_RETURN')
        if used != known_refs.keys():
            raise ValueError('CAPTURE_V2_UNBOUND_OCCURRENCE')

    @property
    def acquisition_day(self):
        return self.acquired_at.astimezone(_KST).date()

    def require_current_day(self,account,work_day,*,as_of):
        return _FiniteCapture.require_current_day(self,account,work_day,as_of=as_of)

    @property
    def discovered_items(self):
        return tuple(sorted({o.item_key for o in self.observations}))

    @property
    def expected_items(self):
        return tuple(sorted(set(self.known_items).union(self.discovered_items)))

    @property
    def missing_items(self):
        return tuple(sorted(set(self.known_items)-set(self.discovered_items)))

    @property
    def canonical(self):
        return _canonical(dict(acquisition_contract=2,account=self.account,capture_id=self.capture_id,
            acquired_at=self.acquired_at.isoformat(),acquisition_day=self.acquired_at.astimezone(_KST).date().isoformat(),
            known_items=self.known_items,discovered_items=self.discovered_items,expected_items=self.expected_items,
            observations=[asdict(o) for o in self.observations],request_plan=[_partition_payload_v2(p) for p in self.request_plan],
            partition_results=[_partition_result_payload_v2(r) for r in self.partition_results]))

    @property
    def sha256(self):
        return _digest(self.canonical)

    def batch_for(self, selected_partition_ids, start_position):
        selected = _items(selected_partition_ids)
        if not selected or not set(selected) <= {p.partition_id for p in self.request_plan}:
            raise ValueError('CAPTURE_V2_SELECTION_INVALID')
        _int(start_position,0); _int(start_position+1)
        refs = {ref for r in self.partition_results if r.partition_id in selected for ref in r.occurrence_refs}
        observed = tuple(o for o in self.observations if o.occurrence in refs)
        # Retain all known obligations at root. A subset does not assert that
        # unselected known identities are absent from the external system.
        expected = tuple(sorted(set(self.known_items).union(o.item_key for o in observed)))
        return dict(acquisition_contract=2,capture_sha256=self.sha256,selected_partition_ids=selected,
                    start_position=start_position,end_position=start_position+1,expected_items=expected,
                    observations=[asdict(o) for o in observed])

    def remaining_after(self, prior, selected_partition_ids, *, previously_applied_partition_ids=()):
        """Candidate remaining ranges IF this exact subset is applied successfully.

        Not authoritative: the managed caller must verify durable application
        and also reconcile known items, local outcomes and lifecycle conditions.
        """
        selected = self.batch_for(selected_partition_ids,0)['selected_partition_ids']
        earlier = _items(previously_applied_partition_ids)
        if earlier != previously_applied_partition_ids or not set(earlier) <= {p.partition_id for p in self.request_plan}:
            raise ValueError('CAPTURE_V2_PRIOR_SELECTION_INVALID')
        # Same-root supplement: callers must establish earlier applied IDs from
        # authoritative history for THIS capture hash; never infer from selection.
        selected = set(selected).union(earlier)
        complete = tuple(r.actual_scope for r in self.partition_results
                         if r.partition_id in selected and r.state == 'SUCCESS')
        return _remaining_capture_scopes_v2(prior,tuple(p.scope for p in self.request_plan),complete)


def _exact_batch_v2(capture, batch):
    if type(capture) is not _CaptureV2 or type(batch) is not dict:
        raise ValueError('CAPTURE_V2_BATCH_INVALID')
    try:
        if type(batch['selected_partition_ids']) not in (tuple,list):
            raise ValueError('CAPTURE_V2_BATCH_INVALID')
        expected = capture.batch_for(tuple(batch['selected_partition_ids']),batch['start_position'])
        if _canonical(batch) != _canonical(expected):
            raise ValueError('CAPTURE_V2_BATCH_MISMATCH')
    except (KeyError,TypeError) as exc:
        raise ValueError('CAPTURE_V2_BATCH_INVALID') from exc
    return expected


def _scope_from_payload_v2(value):
    value = dict(value)
    for key in ('lower','upper'):
        if value[key] is not None:
            value[key] = datetime.fromisoformat(value[key])
    for key in ('status_filter','requested_ids'):
        value[key] = tuple(value[key])
    return _CaptureScopeV2(**value)


def _decode_capture_v2(text, sha256):
    """Strict round-trip validation; no v1 fallback or authority promotion."""
    if type(text) is not str or type(sha256) is not str or _digest(text) != sha256:
        raise ValueError('CAPTURE_DIGEST_MISMATCH')
    try:
        d = json.loads(text)
        if type(d) is not dict or type(d.get('acquisition_contract')) is not int or d['acquisition_contract'] != 2:
            raise ValueError('CAPTURE_V2_VERSION_REQUIRED')
        plans = tuple(_CapturePartitionV2(p['partition_id'],_scope_from_payload_v2(p['scope']),p['boundary_conversion']) for p in d['request_plan'])
        results = tuple(_CapturePartitionResultV2(r['partition_id'],_scope_from_payload_v2(r['actual_scope']),r['boundary_conversion'],
            tuple(_CapturePageV2(p['request_cursor'],p['next_cursor'],tuple(tuple(x) for x in p['occurrence_refs']),tuple(p['returned_ids'])) for p in r['pages']),r['terminal_reason']) for r in d['partition_results'])
        capture = _CaptureV2(d['account'],d['capture_id'],datetime.fromisoformat(d['acquired_at']),
            tuple(d['known_items']),tuple(Observation(**o) for o in d['observations']),plans,results)
        if capture.canonical != text:
            raise ValueError('CAPTURE_V2_NONCANONICAL')
    except (KeyError,TypeError,AttributeError,OverflowError) as exc:
        raise ValueError('CAPTURE_V2_FIELDS_INVALID') from exc
    return capture


def _query_scope_v2(capture):
    """The acquired root's mandatory request scope, without response bodies."""
    return json.loads(_canonical(dict(request_plan=[_partition_payload_v2(p) for p in capture.request_plan],
                                      expected_items=capture.expected_items)))


def _decode_query_scope_v2(value,account):
    if type(value) is not dict or set(value) not in ({'request_plan','expected_items'},{'request_plan','expected_items','query_cutoff'},{'request_plan','expected_items','query_cutoff','normalization_policy'},{'request_plan','expected_items','query_cutoff','normalization_policy','dynamic_detail_policy'},{'request_plan','expected_items','query_cutoff','dynamic_detail_policy'}) or type(value['request_plan']) is not list or not value['request_plan'] or type(value['expected_items']) is not list:
        raise ValueError('QUERY_SCOPE_V2_INVALID')
    try:
        parts=tuple(_CapturePartitionV2(p['partition_id'],_scope_from_payload_v2(p['scope']),p['boundary_conversion']) for p in value['request_plan'])
        ids=tuple(p.partition_id for p in parts); items=tuple(value['expected_items'])
        expected=dict(request_plan=[_partition_payload_v2(p) for p in parts],expected_items=items)
        if 'query_cutoff' in value:
            from .channel_reads import _aware as aware_utc
            cutoff=aware_utc(datetime.fromisoformat(value['query_cutoff']))
            if any(not p.scope.query_basis.startswith('CHANNEL_READ_V3:') for p in parts): raise ValueError('QUERY_SCOPE_V2_INVALID')
            expected['query_cutoff']=cutoff.isoformat()
        if 'normalization_policy' in value:
            from ._channel_acquisition import _valid_normalization
            if 'query_cutoff' not in value or not _valid_normalization(value['normalization_policy'],account):
                raise ValueError('QUERY_SCOPE_V2_INVALID')
            expected['normalization_policy']=value['normalization_policy']
        if 'dynamic_detail_policy' in value:
            from ._channel_acquisition import _valid_dynamic
            if not _valid_dynamic(value['dynamic_detail_policy'],value.get('normalization_policy'),account,parts):
                raise ValueError('QUERY_SCOPE_V2_INVALID')
            expected['dynamic_detail_policy']=value['dynamic_detail_policy']
        if ids!=_items(ids) or items!=_items(items) or any(p.scope.account!=account for p in parts) or _canonical(value)!=_canonical(expected):
            raise ValueError('QUERY_SCOPE_V2_INVALID')
    except (KeyError,TypeError,AttributeError,OverflowError) as exc:
        raise ValueError('QUERY_SCOPE_V2_INVALID') from exc
    return tuple(p.scope for p in parts),items


def _query_start_scopes_v2(sql,account):
    """Read existing, already verified APPLIED lifecycle receipts in audit order."""
    from ._ledger_v2 import _event
    result={}
    for work,plan_text,event_text in sql.execute("""SELECT r.work_code,r.plan_json,r.result_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id
        WHERE r.state='APPLIED' AND a.reason IN ('BEGIN','RESUME') ORDER BY a.audit_id""")[0]:
        parts=parse_identifier(work)
        if parts.account_code!=account or parts.work_kind.value!='Q': continue
        execution=_event(event_text,schema_version=6)['lifecycle_after']['attempts'][-1][0]
        result[execution]=json.loads(plan_text)['args'].get('query_scope_v2')
    return result


def _query_unreflected_scopes_v2(sql,account,work):
    """Other Q declarations since the last applied account coverage."""
    pending=[]
    for w,text in sql.execute("""SELECT r.work_code,r.plan_json FROM operation_registry r
        JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.state='APPLIED'
        AND a.reason IN ('BEGIN','RESUME','FINISH_QUERY_CYCLE') ORDER BY a.audit_id""")[0]:
        p=parse_identifier(w)
        if p.account_code!=account or p.work_kind.value!='Q': continue
        plan=json.loads(text)
        if plan['action']=='FINISH_QUERY_CYCLE': pending.clear()
        elif plan['args'].get('query_scope_v2') is not None: pending.append((w,plan['args']['query_scope_v2']))
    return tuple(v for w,v in pending if w!=work)


def _inherited_query_scope_v2(values,account):
    scopes=[]; items=set()
    for value in values:
        required,expected=_decode_query_scope_v2(value,account)
        scopes.extend(required); items.update(expected)
    return tuple(scopes),tuple(sorted(items))


def _unapplied_query_scopes_v2(work,starts,history):
    """Earlier applied Q coverage already carries its own outstanding ranges."""
    last=max((parse_identifier(e).execution_no for e in history if e.rsplit('-',1)[0]==work),default=0)
    return tuple(scope for e,scope in starts.items() if e.rsplit('-',1)[0]==work and parse_identifier(e).execution_no>last)


@dataclass(frozen=True, slots=True)
class _QueryReadContextV2:
    """Read-only existing obligations; not permission to send or apply a query.

    Coverage checkpoint is the internal ledger position, not an API timestamp.
    Distinguish account-wide outstanding obligations from declarations already
    represented in coverage but still needed to resume a particular work.
    """
    account: str
    checkpoint: int
    known_items: tuple[str, ...]
    outstanding_scopes: tuple[_CaptureScopeV2, ...]
    unreflected_scopes: tuple[_CaptureScopeV2, ...]
    pending_work_scopes: tuple[tuple[str, tuple[_CaptureScopeV2, ...]], ...]
    # These are derived from verified discovered item identities, not prior
    # actual requested ranges. They can be satisfied by a current eligible
    # item observation. The original requested scopes still require exact
    # scope completion and are never removed by this optimization.
    discovery_scopes: tuple[_CaptureScopeV2, ...] = ()

    @property
    def required_scopes(self):
        return _remaining_capture_scopes_v2(self.outstanding_scopes,self.unreflected_scopes+self.discovery_scopes,())


def _require_query_start_scopes_v2(capture,work,starts,history):
    """A new Q application cannot silently drop a recorded, unapplied request."""
    planned=tuple(p.scope for p in capture.request_plan)
    for value in _unapplied_query_scopes_v2(work,starts,history):
        if value is None: continue # legacy unrecorded scope is not invented
        required,items=_decode_query_scope_v2(value,capture.account)
        if _remaining_capture_scopes_v2(required,(),planned) or not set(items)<=set(capture.expected_items):
            raise ValueError('QUERY_START_SCOPE_UNCONFIRMED')


_COVERAGE_OK_V2 = frozenset(('PLANNED','EXCLUDED','LOCAL_HOLD','FROZEN_UNCHANGED','HISTORY','FROZEN_OBSERVED'))


def _coverage_progress_v2(prior, capture, selected, outcomes, *, required_items=(), inherited_scopes=()):
    """Carry applied scope/item obligations, not external truth or authority.

    The enclosing transaction must establish the prior applied Ledger order.
    Only a trailing same-root prefix is a supplement; earlier roots must not
    erase later failures. A new root retains all earlier unresolved items.
    """
    if type(prior) is not tuple or type(outcomes) is not dict:
        raise ValueError('CAPTURE_V2_COVERAGE_INPUT_INVALID')
    batch = capture.batch_for(selected, 0)
    observed = {o['item_key'] for o in batch['observations']}
    if set(outcomes) != observed or any(v not in _COVERAGE_OK_V2 | {'HOLD'} for v in outcomes.values()):
        raise ValueError('CAPTURE_V2_COVERAGE_OUTCOME_INVALID')
    earlier = set(); resolved = set(); seen = set()
    for detail in reversed(prior):
        if detail['capture_sha256'] != capture.sha256:
            break
        earlier.update(detail['selected_partition_ids'])
        for key, value in detail['outcomes'].items():
            if key not in seen and value in _COVERAGE_OK_V2:
                resolved.add(key)
            seen.add(key)
    previous = prior[-1] if prior else None
    outstanding = tuple(_scope_from_payload_v2(r) for r in previous['outstanding_ranges']) if previous else ()
    if any(r.account != capture.account for r in outstanding):
        raise ValueError('CAPTURE_V2_COVERAGE_ACCOUNT_MISMATCH')
    # Prior gaps from different roots may only be discharged by a currently
    # selected terminal result. Already applied same-root success covers only
    # that root's own requirements (not later failures from another root).
    complete = tuple(r.actual_scope for r in capture.partition_results
                     if r.partition_id in selected and r.state == 'SUCCESS')
    if type(capture) is _CaptureV2:
        root_remaining = capture.remaining_after((),selected,previously_applied_partition_ids=tuple(sorted(earlier)))
    else:
        if earlier: raise ValueError('CAPTURE_V3_ROOT_REUSE_UNSUPPORTED')
        complete=capture.completed_scopes(outcomes)
        root_remaining=_remaining_capture_scopes_v2((),tuple(p.scope for p in capture.request_plan),complete)
    outstanding = _remaining_capture_scopes_v2(outstanding+tuple(inherited_scopes),root_remaining,complete)
    pending = set(previous['unresolved_items']) if previous else set()
    pending.update((set(capture.expected_items) | set(required_items)) - resolved)
    for key, value in outcomes.items():
        if value in _COVERAGE_OK_V2:
            pending.discard(key)
        else:
            pending.add(key)
    return tuple(outstanding), tuple(sorted(pending))


def _decode_managed_capture(args):
    if 'capture_v3' in args:
        if 'capture_v2' in args: raise ValueError('CAPTURE_VERSION_CONFLICT')
        from ._channel_capture_v3 import decode_capture_v3
        return decode_capture_v3(_canonical(args['capture_v3']),args['capture_sha256'])
    return _decode_capture_v2(_canonical(args['capture_v2']),args['capture_sha256'])

def _exact_managed_batch(capture,batch):
    if type(capture) is _CaptureV2: return _exact_batch_v2(capture,batch)
    from ._channel_capture_v3 import CaptureV3
    if type(capture) is not CaptureV3 or type(batch) is not dict: raise ValueError('CAPTURE_V3_BATCH_INVALID')
    expected=capture.batch_for(tuple(batch['selected_partition_ids']),batch['start_position'])
    if _canonical(batch)!=_canonical(expected): raise ValueError('CAPTURE_V3_BATCH_MISMATCH')
    return expected
