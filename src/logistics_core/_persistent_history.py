"""Cross-DB evidence verification against validated historical master rows.

The existing master authority replay and exact lookup/packing query are reused.
An in-memory projection is a read-only derived comparison, not a new authority,
registration engine, or reconstruction of business command results.
"""
from collections import defaultdict
from dataclasses import asdict
import json
import sqlite3

from ._db_boundary import BoundaryError
from .database import _Sql
from .operation_store import _canonical
from .product_master import _schema_statements, _read_codes_snapshot, _full_authority
from .product_packing import plan_delivery
from .order_workflow import _LOCAL_UNREGISTERED, _prior
from .order_resolution import Observation, resolve_observation


def _local_cohort_reference(plan,result):
    """Derive the cohort limit check for new local transitions from history.

    No extra persisted evidence: the command intent, prior projection and
    validated historical MASTER revision already identify the inputs.
    """
    # The new cycle treats the plan per delivery; historical MASTER
    # still verifies each individual plan. Legacy queries retain cohort proof.
    if plan['action'] != 'FINISH_QUERY': return None
    old,new=(result[k]['order_domain'] for k in ('before','after'))
    batch=plan['args']['batch']; execution=plan['args']['execution']
    coverage=next(r for r in new['order_coverage'] if r[1]==execution)
    detail=json.loads(coverage[7]); master=detail['master']
    previous={r[2]:r for r in old['shipments']}; current={r[2]:r for r in new['shipments']}
    items={r[1]:r for r in old['order_items']}
    old_occ={tuple(r[:3]) for r in old['order_observations']}
    observations={o['item_key']:Observation(**o) for o in batch['observations']}
    checks=set()
    for item,o in observations.items():
        x=previous.get(item); y=current[item]
        if o.occurrence in old_occ or (x is None or x[4]!=_LOCAL_UNREGISTERED) and y[4]!=_LOCAL_UNREGISTERED:
            continue
        # Only freshly computed plans (not preserved prior plans on HOLD).
        if y[5] is not None and json.loads(y[5])['observation']==asdict(o):
            checks.add(y[4]=='COHORT_LIMIT')
    if not checks: return None
    if len(checks)!=1: raise ValueError('LOCAL_COHORT_CONFLICT')
    lines=[]
    for item,o in observations.items():
        sh=previous.get(item); i=items.get(item)
        prior=None if sh is None else _prior((i[2],i[3],i[4],sh[1],*sh[3:8]))
        d=resolve_observation(o,prior)
        if d.quantity is not None: lines.append((o.code,d.quantity))
    return master,('LOCAL_COHORT',tuple(lines),next(iter(checks)))


class _ReferenceCollector:
    """Replay-local accumulation only; not a validated authority result."""
    def __init__(self,config,*,schema_version=4,require_query_semantics=False):
        if type(schema_version) is not int or schema_version not in (4,5,6):
            raise BoundaryError('PERSISTENT_HISTORICAL_SCHEMA_UNSUPPORTED')
        self.schema_version=schema_version
        self.require_query_semantics=require_query_semantics
        self.query_history=defaultdict(list)
        self.pending_query_scopes=defaultdict(list)
        self.config=config
        self.refs=defaultdict(set)
        self.seen_plans=set()
        self.seen_coverage=set()

    def _reference(self,master,contract,plan):
        config=self.config
        if (type(master) is not dict or master.get('identity')!=config.intent['identity'] or
                type(master.get('generation')) is not int or master['generation']!=1 or
                type(master.get('schema_version')) is not int or master['schema_version']!=3 or
                type(master.get('revision_id')) is not int or master['revision_id']<0 or
                contract!=config.contract_id):
            raise BoundaryError('PERSISTENT_HISTORICAL_MASTER_MISMATCH')
        self.refs[master['revision_id']].add(plan)

    def add(self,plan_text,result_text):
        config=self.config
        try:
            plan=json.loads(plan_text); result=json.loads(result_text)
            if 'config' in plan['args'] and _canonical(plan['args']['config'])!=_canonical(config.intent):
                raise BoundaryError('PERSISTENT_HISTORICAL_CONFIG_MISMATCH')
            cohort=_local_cohort_reference(plan,result) if self.schema_version!=6 else None
            if cohort is not None:
                master,check=cohort
                if getattr(config,'input_limit_version',1)==2 and check[2]:
                    raise BoundaryError('PERSISTENT_HISTORICAL_COHORT_MISMATCH')
                self._reference(master,master['contract_id'],check)
            if self.schema_version==6 and self.require_query_semantics and plan['action'] in ('BEGIN','RESUME') and plan['args'].get('query_scope_v2') is not None:
                from .identifiers import parse_identifier
                work=result['work']; self.pending_query_scopes[parse_identifier(work).account_code].append((work,plan['args']['query_scope_v2']))
            if self.schema_version==6 and self.require_query_semantics and plan['action']=='FINISH_QUERY_CYCLE':
                args=plan['args']; execution=args['execution']
                detail=json.loads(next(r[7] for r in result['after']['order_domain']['order_coverage'] if r[1]==execution))
                prior=self.query_history[detail['account']]
                if 'master' not in detail:
                    raise BoundaryError('SCHEMA6_QUERY_MASTER_REFERENCE_MISSING')
                self._reference(detail['master'],detail['master']['contract_id'],
                    ('SCHEMA6_QUERY',plan_text,result_text,_canonical(prior),_canonical([v for w,v in self.pending_query_scopes[detail['account']] if w!=result['work']])))
                self.pending_query_scopes[detail['account']].clear()
                prior.append(detail)
            # All historic projections, including overwritten plans.
            for which in ('before','after'):
                domain=result[which]['order_domain']
                if self.schema_version==6:
                    members=defaultdict(list)
                    for allocation in domain['shipment_items']:
                        members[tuple(allocation[:2])].append(allocation)
                    items={(r[0],r[1]):r for r in domain['order_items']}
                for row in domain['shipments']:
                    text=row[6] if self.schema_version==6 else row[5]
                    reason=row[5] if self.schema_version==6 else row[4]
                    if getattr(config,'input_limit_version',1)==2 and reason in ('COHORT_LIMIT','SYNTHETIC_BOX_LIMIT'):
                        raise BoundaryError('PERSISTENT_HISTORICAL_COHORT_MISMATCH')
                    if self.schema_version==6 and text is not None:
                        # A correct packing result for the wrong line or delivery
                        # is not valid historical evidence. Bind every saved plan
                        # to the durable confirmed rows, even when deduplicating.
                        grouped=json.loads(text)
                        lines=[{'observation':json.loads(items[(r[0],r[2])][4]),'quantity':r[3]}
                               for r in sorted(members[tuple(row[:2])],key=lambda r:r[2])]
                        if (not lines or grouped['delivery']!={'order_key':row[2],
                                'external_delivery_key':row[3],'route':'HANJIN'} or
                                grouped['lines']!=lines or
                                any(line['observation']['account']!=row[0] for line in lines)):
                            raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_BINDING_MISMATCH')
                    if text is not None and text not in self.seen_plans:
                        p=json.loads(text)
                        if (self.schema_version==6)!=(p.get('schema_version')==6):
                            raise BoundaryError('PERSISTENT_HISTORICAL_SCHEMA_UNSUPPORTED')
                        if getattr(config,'input_limit_version',1)==2 and p['plan']['reason']=='SYNTHETIC_BOX_LIMIT':
                            raise BoundaryError('PERSISTENT_HISTORICAL_COHORT_MISMATCH')
                        reference=text
                        if self.schema_version==6 and any((line['observation']['status'],line['observation']['confirmation'],line['observation']['claim'])==('PAID','YES','PARTIAL_COMPLETED') for line in p['lines']):
                            from ._claim_stage_context import domain_context_index
                            contexts=domain_context_index(domain)
                            entries=[contexts[o.occurrence] for line in p['lines'] if (o:=Observation(**line['observation'])).occurrence in contexts]
                            reference=('SCHEMA6_CLAIM_PLAN',text,_canonical(entries))
                        self._reference(p['master'],p['contract']['contract_id'],reference)
                        self.seen_plans.add(text)
                for row in domain['order_coverage']:
                    text=row[7]
                    if text not in self.seen_coverage:
                        coverage=json.loads(text)
                        if self.schema_version==6:
                            # The legacy candidate-only collector retains its
                            # stored-plan contract. Strict transaction replay
                            # checks complete Q effects above, including its
                            # explicitly recorded MASTER revision.
                            if coverage.get('acquisition_contract') not in (2,3):
                                raise BoundaryError('PERSISTENT_HISTORICAL_SCHEMA_UNSUPPORTED')
                        else:
                            master=coverage['master']
                            self._reference(master,master['contract_id'],None)
                        self.seen_coverage.add(text)
        except (KeyError,IndexError,TypeError,ValueError,StopIteration) as exc:
            raise BoundaryError('PERSISTENT_HISTORICAL_REFERENCE_INVALID') from exc


def _collect(sql,config,*,logical_records=None,schema_version=4):
    """Collect unique master references from the existing immutable ledger."""
    collector=_ReferenceCollector(config,schema_version=schema_version)
    try:
        records = (sql.execute('SELECT plan_json,result_json FROM operation_registry ORDER BY operation_id')[0]
                   if logical_records is None else ((row[6],row[11]) for row,_ in logical_records))
        for plan_text,result_text in records:
            collector.add(plan_text,result_text)
    except (KeyError,IndexError,TypeError,ValueError) as exc:
        raise BoundaryError('PERSISTENT_HISTORICAL_REFERENCE_INVALID') from exc
    return collector.refs


def _grouped_history_lines(p,*,claim_context=None):
    """Exact positive lines for the existing planner; cancelled zero lines stay in evidence."""
    from .order_resolution import _validate_observation
    if (set(p)!={'schema_version','master','delivery','lines','lookup','contract','item_packing','plan'} or
            type(p['schema_version']) is not int or p['schema_version']!=6 or
            set(p['delivery'])!={'order_key','external_delivery_key','route'} or
            p['delivery']['route']!='HANJIN' or type(p['lines']) is not list or not p['lines']):
        raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_INVALID')
    positive=[]; keys=[]; accounts=set(); destinations=set()
    for line in p['lines']:
        if set(line)!={'observation','quantity'} or type(line['quantity']) is not int:
            raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_INVALID')
        try:
            o=Observation(**line['observation']); _validate_observation(o)
            d=resolve_observation(o,claim_context=claim_context)
        except (TypeError,ValueError,AttributeError) as exc:
            raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_INVALID') from exc
        qty=line['quantity']
        keys.append(o.item_key); accounts.add(o.account)
        if (o.order_key!=p['delivery']['order_key'] or
                not ((d.action=='EXCLUDE' and d.reason=='CANCELLED' and qty==0) or
                     (d.action=='REGISTER' and d.quantity==qty and qty>0))):
            raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_INVALID')
        if qty:
            positive.append((o.code,qty)); destinations.add(o.destination_ref)
    if (not positive or keys!=sorted(set(keys)) or len(accounts)!=1 or len(destinations)!=1 or
            (next(iter(accounts)).startswith('NV') and keys!=[p['delivery']['external_delivery_key']])):
        raise BoundaryError('PERSISTENT_HISTORICAL_GROUPED_PLAN_INVALID')
    return tuple(positive)


def _verify_projection(owner,revision,projection,components,plans,config,*,rollover=None):
    # Compile existing table definitions only. No triggers or writer APIs:
    # the rows have already been validated by the canonical history replay.
    conn=sqlite3.connect(':memory:')
    errors=[]; sql=_Sql(conn,errors)
    try:
        for ddl in _schema_statements():
            if ddl.startswith('CREATE TABLE '): sql.execute(ddl)
        for table,rows in projection.items():
            for row in rows.values():
                columns=tuple(row)
                sql.execute(f'INSERT INTO {table}({",".join(columns)}) VALUES({",".join("?" for _ in columns)})',tuple(row.values()))
        for pid,composition in components.items():
            for iid,qty in composition:
                sql.execute('INSERT INTO sales_product_components VALUES(?,?,?)',(pid,iid,qty))
        sql.execute('PRAGMA query_only=ON')
        if sql.execute('PRAGMA query_only')[0]!=[(1,)]:
            raise BoundaryError('PERSISTENT_HISTORY_QUERY_ONLY_UNCONFIRMED')
        bounded=getattr(config,'input_limit_version',1)!=2
        for text in plans:
            if text is None:
                # Coverage with no eligible delivery still requires the
                # historical freight contract to have existed at this revision.
                _read_codes_snapshot(sql,owner._identity,(),config.contract_id,revision=revision,bounded=bounded)
                continue
            if type(text) is tuple and text[0]=='SCHEMA6_QUERY':
                _verify_schema6_query_domain(sql,owner,revision,config,text,rollover=rollover)
                continue
            if type(text) is tuple and text[0]=='LOCAL_COHORT':
                _,lines,over_limit=text
                snap=_read_codes_snapshot(sql,owner._identity,tuple(dict.fromkeys(code for code,_ in lines)),config.contract_id,revision=revision,bounded=bounded)
                boxes=sum(plan_delivery(snap,((code,qty),),max_boxes=config.limits.boxes_per_delivery).box_count for code,qty in lines)
                if boxes>=2**63 or (config.limits.boxes_per_cohort is not None and boxes>config.limits.boxes_per_cohort)!=over_limit:
                    raise BoundaryError('PERSISTENT_HISTORICAL_COHORT_MISMATCH')
                continue
            contexts=None
            if type(text) is tuple and text[0]=='SCHEMA6_CLAIM_PLAN':
                from ._claim_stage_context import context_index
                _,text,entries=text
                contexts=context_index((),json.loads(entries))
            p=json.loads(text)
            if p.get('schema_version')==6:
                lines=_grouped_history_lines(p,claim_context=contexts)
                codes=tuple(sorted({code for code,_ in lines}))
            else:
                code=p['observation']['code']; lines=((code,p['quantity']),); codes=(code,)
            snap=_read_codes_snapshot(sql,owner._identity,codes,config.contract_id,revision=revision,bounded=bounded)
            if (_canonical([asdict(r) for r in snap.results])!=_canonical(p['lookup']) or
                    _canonical(asdict(snap.packing.contract))!=_canonical(p['contract']) or
                    _canonical([asdict(i) for i in snap.packing.items])!=_canonical(p['item_packing'])):
                raise BoundaryError('PERSISTENT_HISTORICAL_PROJECTION_MISMATCH')
            expected=plan_delivery(snap,lines,max_boxes=config.limits.boxes_per_delivery)
            if _canonical(asdict(expected))!=_canonical(p['plan']):
                raise BoundaryError('PERSISTENT_HISTORICAL_PACKING_MISMATCH')
    finally:
        conn.close()
    if errors:
        raise BoundaryError('PERSISTENT_HISTORICAL_PROJECTION_CLOSE_FAILED')


def _verify_schema6_query_domain(master_sql,owner,revision,config,reference,*,rollover=None):
    """Compare exact Q domain effects against the already replayed MASTER revision.

    In-memory rows are a derived historical comparison, not a new DB owner or
    business entry. The enclosing logical replay validates lifecycle, FKs and
    the exact before/after chain; this projection contains domain rows only.
    """
    from .order_workflow import ORDER_DDL_SCHEMA6,ORDER_TABLES_SCHEMA6,_schema6_query_domain,projection
    from .order_resolution import DeliveryComposition,_plan_cohort_from_reader
    from ._day_start_capture import _decode_managed_capture,_exact_managed_batch
    _,plan_text,result_text,prior_text,*scope_text=reference
    start_scopes=tuple(json.loads(scope_text[0])) if scope_text else ()
    plan=json.loads(plan_text); result=json.loads(result_text); args=plan['args']; prior=tuple(json.loads(prior_text))
    before=result['before']['order_domain']; after=result['after']['order_domain']
    capture=_decode_managed_capture(args)
    batch=_exact_managed_batch(capture,args['batch']); account=capture.account
    groups=tuple(DeliveryComposition(**dict(g,item_keys=tuple(g['item_keys']))) for g in args['groups'])
    conn=sqlite3.connect(':memory:'); errors=[]; sql=_Sql(conn,errors)
    try:
        # Domain comparison only. Lifecycle tables and their foreign keys
        # are validated by the actual enclosing replay, not fabricated here.
        for ddl in ORDER_DDL_SCHEMA6[1:]: sql.execute(ddl)
        for name,_ in ORDER_TABLES_SCHEMA6:
            for row in before[name]:
                sql.execute('INSERT INTO '+name+' VALUES('+','.join('?' for _ in row)+')',tuple(row))
        def read(codes):
            return _read_codes_snapshot(master_sql,owner._identity,codes,config.contract_id,revision=revision,bounded=False)
        _schema6_query_domain(sql,account,args['execution'],args['evidence'],capture,batch,groups,prior,batch['start_position'],
            contract_id=config.contract_id,read_empty=lambda:read(()),start_scopes=start_scopes,
            planner=lambda lines,priors,groups,claim_context=None:_plan_cohort_from_reader(account,lines,priors,limits=config.limits,delivery_groups=groups,read_snapshot=read,claim_context=claim_context))
        if _canonical(projection(sql,account,schema_version=6))!=_canonical(after):
            raise BoundaryError('SCHEMA6_HISTORICAL_QUERY_MISMATCH')
        # Retain the historic selection for provenance; it is not current
        # eligibility. The verified live MASTER snapshot is read separately.
        if rollover is not None and args['execution']==rollover['execution']:
            if 'ready_targets' in rollover or account!=rollover['account']:
                raise BoundaryError('SCHEMA6_ROLLOVER_SELECTION_MISMATCH')
            history=tuple(d['execution'] for d in prior)+(args['execution'],)
            rollover['ready_targets']=_schema6_rollover_ready(config,account,after,history,read)
    finally:
        conn.close()
    if errors: raise BoundaryError('PERSISTENT_HISTORICAL_PROJECTION_CLOSE_FAILED')


def _schema6_rollover_ready(config,account,domain,history,read):
    """Plan only confirmed residual unshipped deliveries in a verified snapshot."""
    from .identifiers import parse_identifier
    from .order_workflow import _schema6_release_facts
    from .order_resolution import _plan_cohort_from_reader
    from .workflow_store import WorkflowStore
    if not history: return ()
    execution=history[-1]; day=parse_identifier(execution).work_date.isoformat()
    by_work=defaultdict(list)
    for sh in domain['shipments']:
        work=sh[7]
        if work is None or sh[4] not in ('FROZEN','FROZEN_HELD') or parse_identifier(work).work_date.isoformat()>=day:
            continue
        facts=_schema6_release_facts(domain,account,day,execution,history,sh[1],work)
        if facts is not None and facts[0]=='SAFE_UNSHIPPED':
            by_work[work].append(sh[1])
    ready=set()
    for work,targets in by_work.items():
        plans=WorkflowStore._schema6_release_plans(config,account,domain,day,execution,history,work,tuple(sorted(targets)),
            planner=lambda lines,groups,claim_context=None:_plan_cohort_from_reader(account,lines,(),limits=config.limits,delivery_groups=groups,read_snapshot=read,claim_context=claim_context),
            allow_partial=True)
        if plans is not None: ready.update(plans)
    return tuple(sorted(ready))


def _verify_master_history(ops_sql,config,owner,master_sql,*,ops_binding=None,accounts=None,rollover=None):
    if ops_binding is None:
        refs=_collect(ops_sql,config)
    else:
        # Explicit private V2 path, on the same caller-owned SQL snapshot.
        from ._ledger_replay import _full_replay
        from ._persistent_schema import _Binding,_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate
        master_binding=owner._persistent_binding
        if (type(ops_binding) not in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate) or type(master_binding) is not _Binding or
                master_binding.role!='MASTER' or
                (master_binding.pair_id,master_binding.descriptor_sha256)!=(ops_binding.pair_id,ops_binding.descriptor_sha256) or
                master_binding.logical_identity!=config.intent['identity'] or
                master_binding.input_limit_version!=ops_binding.input_limit_version or
                getattr(config,'input_limit_version',1)!=ops_binding.input_limit_version):
            raise BoundaryError('PERSISTENT_HISTORICAL_MASTER_MISMATCH')
        _,_,refs=_full_replay(ops_sql,ops_binding,accounts,allow_unresolved_workflow=True,
                               allow_unresolved_refs=True,_master_config=config,
                               **({'_schema6_transaction':True} if type(ops_binding) is _OpsBindingSchema6Candidate else {}))
    if rollover is not None:
        from .order_workflow import _coverage_order
        if ops_binding is None or ops_binding.business_schema_version not in (6,7) or set(rollover)!={'account'} or rollover['account'] not in accounts:
            raise BoundaryError('SCHEMA6_ROLLOVER_SELECTION_MISMATCH')
        history=_coverage_order(ops_sql,rollover['account'])
        rollover['execution']=history[-1] if history else None
        if not history: rollover['ready_targets']=()
    evidence=_verify_references(owner,master_sql,refs,config,binding=owner._persistent_binding,rollover=rollover)
    if rollover is not None:
        if 'ready_targets' not in rollover:
            raise BoundaryError('SCHEMA6_ROLLOVER_SELECTION_MISMATCH')
        # The same caller-owned, fully verified MASTER and OPS snapshots are
        # still open. Reuse the existing exact code/packing reader; no cached
        # historical verdict can grant a new FINISH's current eligibility.
        from .order_workflow import projection
        account=rollover['account']
        def read(codes):
            return _read_codes_snapshot(master_sql,owner._identity,codes,config.contract_id,
                revision=evidence.revision,bounded=False)
        rollover['current_ready_targets']=_schema6_rollover_ready(config,account,
            projection(ops_sql,account,schema_version=6),history,read)
    return evidence


def _verify_references(owner,master_sql,refs,config,*,binding,rollover=None):
    seen=set()
    def visit(revision,projection,components):
        if revision in refs:
            _verify_projection(owner,revision,projection,components,refs[revision],config,rollover=rollover)
            seen.add(revision)
    evidence=_full_authority(owner,master_sql,binding=binding,visit_revision=visit)
    if seen!=set(refs):
        raise BoundaryError('PERSISTENT_HISTORICAL_REVISION_MISSING')
    return evidence


def _verify_schema6_candidate_history(ops_sql,config,owner,master_sql,*,ops_binding,accounts):
    """Historical stored packing evidence for an isolated candidate only.

    Does not certify unplanned coverage, external state, terminal evidence or
    a persistent pair. The existing managed authority entry remains unchanged.
    """
    from ._persistent_schema import _OpsBindingSchema6Candidate
    from .product_master import SyntheticProductMaster
    from ._ledger_replay import _schema6_query_ledger_prefix
    from .database import DisposableDatabase
    from ._db_boundary import OwnedRoot
    if (type(ops_binding) is not _OpsBindingSchema6Candidate or
            type(owner) is not SyntheticProductMaster or type(owner._db) is not DisposableDatabase or
            type(owner._db._root) is not OwnedRoot or getattr(owner,'_persistent_binding',None) is not None or
            config.intent['identity']!=owner._identity or getattr(config,'input_limit_version',1)!=2):
        raise BoundaryError('PERSISTENT_HISTORICAL_MASTER_MISMATCH')
    _,refs=_schema6_query_ledger_prefix(ops_sql,ops_binding,accounts,_master_config=config)
    return _verify_references(owner,master_sql,refs,config,binding=None)


def _history_config(descriptor):
    """Derived comparison contract only; no repository/management capability."""
    from types import SimpleNamespace
    from .order_resolution import PlanningLimits
    from ._persistent_pair import _validate_config
    try:
        version=descriptor['input_limit_version']
        schema=descriptor['descriptor_version']
        limits=PlanningLimits(**descriptor['limits'])
        accounts=tuple(descriptor['accounts'])
        if type(schema) is not int or schema not in (1,2) or (version==2 and schema!=2):
            raise ValueError('INVALID_HISTORY_PROFILE')
        if _validate_config(accounts,descriptor['contract_id'],limits,input_limit_version=version,operations_schema_version=descriptor['operations']['business_schema_version'])!=accounts:
            raise ValueError('INVALID_HISTORY_PROFILE')
        return SimpleNamespace(contract_id=descriptor['contract_id'],limits=limits,
                               input_limit_version=version,
                               intent={'identity':descriptor['master']['identity'],
                                       'contract_id':descriptor['contract_id'],
                                       'limits':asdict(limits)})
    except (KeyError,TypeError,ValueError) as exc:
        raise BoundaryError('PERSISTENT_HISTORICAL_CONFIG_MISMATCH') from exc
