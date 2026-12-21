"""Private full-only managed work adapter for synthetic V2 pairs.

CLEAN open/close use the complete replay and terminal evidence.
Unclassified failures remain held; schema5 recovery requires a fresh verified lease.
"""
import uuid
import json
from . import _ledger_fence as lf, _ledger_replay as replay, _ledger_v2 as fmt
from . import _persistent_boundary as pb, _persistent_fence as pf
from ._ledger_publication import _LiveFence, _Invocation, _call_valid
from ._ledger_terminal import _ClosedPublication, _finish_apply
from ._ledger_outcome import _run_work_stage, _consume_reservation
from ._ledger_mutation import _inventory, _copy
from ._ledger_transaction import _physical_expected
from ._ledger_cross_evidence import _cross_evidence
from ._db_boundary import BoundaryError
from .database import DbResult, DbState
from .account_gate import AccountBusy
from .operation_store import _canonical, _now, _digest
from .workflow_store import _token, WorkflowReconciliation
from .workflow_runtime import _ManagedStore, RuntimeResult, _account, _inspect_dispatch
from . import _persistent_runtime as pr, _persistent_pair as pp
from ._persistent_schema import _MANAGED_OPS_BINDINGS


def _require(ok):
    if not ok:
        raise BoundaryError('DELTA_V2_MANAGED_WORK_UNCONFIRMED')


class _LedgerWorkOwner:
    def __init__(self, store, inv):
        _require(type(store) is _ManagedStore and type(inv) is pr._AttachedInventory and
                 type(inv.binding) in _MANAGED_OPS_BINDINGS and inv.role=='OPERATIONS' and
                 type(store._db._root) is pp._PairFile and store._db._root.inventory is inv and
                 store._persistent_binding is inv.binding and store._pending_command is None and
                 store._identity==inv.binding.logical_identity and
                 store._receipt_digest==inv.binding.descriptor_sha256 and
                 store._ready and not store.cleanup_blocked and
                 not hasattr(store,'_ledger_command_guard') and
                 getattr(store,'_persistent_command_guard',None) is None)
        _require(type(store._gate) is pr.AccountGate and
                 set(store._gate._roots)==set(inv.descriptor['accounts']) and
                 all(type(anchor) is pr._FixedAnchor and anchor.inv is inv and
                     anchor.db==inv.path/pp._account_name(account)
                     for account,anchor in store._gate._roots.items()))
        self.store=store; self.db=store._db; self.inv=inv
        self.accounts=tuple(inv.descriptor['accounts']); self.failed=False
        path=inv.path/pf._NAMES['OPERATIONS']; identity=pb._check(path,False,private=True)
        record=lf._check_record(pb._read_file(path,limit=lf._fence_limit(inv.binding)),inv.binding)
        pending=record['pending_intent']
        recovering=(inv.binding.business_schema_version in (5,6,7) and record['state']=='DIRTY' and
                    (pending is None or pending['stage']=='APPLY'))
        if recovering:
            inv._marker_change(b'\x01')
        else:
            inv._clean_marker()
            _require(record['state']=='CLEAN')
        self.fence=_LiveFence(inv,record,identity,_clean=not recovering,_recover=recovering)
        open_owner=uuid.uuid4().hex
        candidate=lf._candidate_recover(record,inv.binding,open_owner) if recovering else lf._candidate_open(record,inv.binding,open_owner)
        with self.fence.invocation('RECOVER' if recovering else 'OPEN',open_owner=open_owner) as deadline:
            def boundary():
                inv.validate(); self.fence._check_record(record,identity)
                _require(_call_valid(self.fence,deadline))
            def check(sql):
                boundary()
                key=pending['key'] if recovering and pending is not None else None
                physical,found=replay._full_replay(sql,inv.binding,self.accounts,
                            allow_unresolved_workflow=True,allow_unresolved_refs=False,key=key)
                rows=_inventory(sql,self.inv.binding)
                _require(_physical_expected(rows,inv.binding)==physical)
                self._verify_terminal(candidate,rows,physical)
                if key is not None:
                    expected=pending['expected']; reserve=pending['reserve_expected']
                    registry=list(rows['operation_registry'].values())
                    count,head=fmt._chain(registry,inv.binding)
                    prefix=[row for row in registry if row[2]!=key]
                    _require((count,head)==(expected['revision_or_count'],expected['head_sha256']) and
                             fmt._chain(prefix,inv.binding)==(reserve['revision_or_count'],reserve['head_sha256']) and
                             found is not None and found[0]==fmt._bytes(pending['intent']).decode('ascii') and
                             fmt._hash(found[1])==expected['terminal_reference']['logical_result_sha256'])
                art=_cross_evidence(inv,sql,expected_artifact=candidate['last_terminal']['artifact_sha256'],deadline=deadline)
                boundary()
                return rows,art
            try:
                checked=self.db._run(check,read_only=True)
                rows,art=pp._good(checked)
                boundary()
                _require(not self.db.cleanup_blocked and not inv._quarantine)
                if not recovering:
                    inv._activate_marker()
                boundary()
                if recovering:
                    self.fence._recovery_proof=(deadline,self.db,checked,record,identity,candidate)
                try:
                    self._publish(candidate,deadline)
                finally:
                    self.fence._recovery_proof=None
                self.rows=_copy(rows,self.inv.binding); self.artifacts=art
                store._ledger_command_guard=self
            except BaseException:
                self.fence.failed=self.failed=True
                raise

    def _verify_terminal(self,record,rows,physical):
        return lf._verify_terminal_rows(record,rows,physical,accounts=self.accounts,
            initial_digest=self.inv.ref.prepared.operations_digest,
            initial_artifact_digest=self.inv.ref.prepared.initial_artifact_sha256,
            business_schema_version=self.inv.binding.business_schema_version)

    def close(self):
        """Full normal close; keep last_terminal unchanged, no recovery."""
        f=self.fence
        try:
            with f.invocation('CLOSE') as deadline:
                self._check()
                _require(not self.store._gate._blocked and f._context is None and not self.inv._quarantine)
                # _verified_read checks the terminal against actual rows in this snapshot.
                self._verified_read(lambda sql,found: True,deadline=deadline)
                self._check()
                _require(not self.store._gate._blocked and not self.inv._quarantine)
                self._publish_close(lf._candidate_close(f.record,f.binding),deadline)
                self.inv.validate(); f._check_record(f.record,f.file_id)
                _require(_call_valid(f,deadline))
                self.inv._clear_marker()
                f._check_record(f.record,f.file_id)
                _require(_call_valid(f,deadline))
        except BaseException:
            self.failed=f.failed=self.store._integrity_hold=True
            raise

    def _publish_close(self,new,deadline):
        # A failed clean publication may already have replaced the target.
        # Never retry CLEAN. When the exact candidate and the original stage
        # identity are still observable, attempt only a defensive HOLD under
        # this same lease and deadline. No inferred business result or P.
        f=self.fence; pub=_ClosedPublication(f,new,deadline)
        try:
            identity=pub.publish()
        except BaseException:
            try:
                if pub.stage_id is not None and pub.phase>=3 and _call_valid(f,deadline):
                    self.inv.validate()
                    f._check_record(new,pub.stage_id)
                    old_owner=f.record['owner_instance']
                    f.record=lf._clone(new,binding=f.binding); f.file_id=pub.stage_id
                    hold=lf._candidate(new,f.binding,state='HOLD',owner_instance=old_owner,reason='UNCONFIRMED')
                    _ClosedPublication(f,hold,deadline).publish()
            except Exception:
                # Preserve whatever bytes exist; caller must treat close as
                # unconfirmed, not a successful release/recovery.
                pass
            raise
        f.record=lf._clone(new,binding=f.binding); f.file_id=identity
        f._owner=None; f._epoch=new['epoch']

    def _bind_order_config(self):
        """Attach the exact descriptor's existing MASTER repository/planner.

        The factory must call this before exposing order commands. Never
        infer a contract or replace a config.
        """
        self._check()
        _require(getattr(self.store,'_order_config',None) is None)
        from .order_workflow import OrderConfig
        from .order_resolution import PlanningLimits
        repo=pr._PersistentReadRepository(self.inv.ref,_ledger_owner=self)
        self.store._order_config=OrderConfig(repo,self.inv.descriptor['contract_id'],
                                               PlanningLimits(**self.inv.descriptor['limits']))

    def _publish(self,new,deadline):
        f=self.fence; self.inv.validate(); f._check_record(f.record,f.file_id)
        identity=_ClosedPublication(f,new,deadline).publish()
        f.record=lf._clone(new,binding=f.binding); f.file_id=identity
        f._owner=new['owner_instance']; f._epoch=new['epoch']

    def _check(self):
        _require(not self.failed and not self.fence.failed and not self.store.cleanup_blocked and
                 self.store._pending_command is None and self.fence.record['pending_intent'] is None and
                 self.fence.record['state']=='DIRTY')
        self.inv.validate(); self.fence._check_record(self.fence.record,self.fence.file_id)

    def _verified_read(self, materialize, *, deadline, key=None, capture_start=None, rollover=None):
        """One full snapshot for both evidence and the returned logical value.

        The exact prior fence and expected map remain fixed across SQL close;
        no read can grant a pending command's transition or refresh P.
        """
        f=self.fence
        contention=None
        try:
            self._check()
            record=lf._clone(f.record,binding=f.binding); identity=f.file_id
            prior=self.rows; artifacts=self.artifacts
            _require(record['state']=='DIRTY' and record['pending_intent'] is None
                     and f._context is None and _call_valid(f,deadline) and
                     (type(deadline) is not _Invocation or deadline.key==key or
                      deadline.kind=='ARTIFACT' and key is None))
            def boundary(*, in_read=False):
                if in_read:
                    # cleanup_blocked includes the currently active SQL call;
                    # it is not an integrity hold within our own read callback.
                    _require(self.db._busy and not self.db._blocked and not self.store._integrity_hold and
                             not self.failed and not f.failed and self.store._pending_command is None)
                    self.inv.validate()
                else:
                    self._check()
                _require(lf._same(f.record,record,binding=f.binding) and f.file_id==identity and
                         f._context is None and self.rows is prior and self.artifacts is artifacts and
                         _call_valid(f,deadline))
                f._check_record(record,identity)
            def read(sql):
                nonlocal contention
                _require(sql._conn.in_transaction)
                boundary(in_read=True)
                physical,found=replay._full_replay(sql,f.binding,self.accounts,
                             allow_unresolved_workflow=True,allow_unresolved_refs=False,key=key,capture_start=capture_start)
                p=record['last_terminal']
                rows=_inventory(sql,self.inv.binding)
                _require(physical==_physical_expected(prior,f.binding) and rows==prior and
                         physical[2]==p['content_sha256'])
                self._verify_terminal(record,rows,physical)
                try:
                    _cross_evidence(self.inv,sql,expected_artifact=p['artifact_sha256'],deadline=deadline,
                                    prior_artifacts=artifacts,rollover=rollover)
                except AccountBusy as exc:
                    # Retain the actual typed lease failure, not an error string.
                    contention=exc
                    raise
                value=materialize(sql,found)
                boundary(in_read=True)
                return value
            result=self.db._run(read,read_only=True)
            boundary()
            if contention is None:
                _require(result.ok)
                return result
            # No read value or authority is returned. Only a positively closed
            # read-only attempt with the original fence/P may be tried again.
            _require(self.db.last_result is result and result.state is DbState.NOT_APPLIED and
                     result.failure_stage=='WORK' and result.error==type(contention).__name__ and
                     result.nonapply_confirmed and not result.rollback_error and not result.cleanup_errors and
                     not self.store._gate._blocked and not self.inv._quarantine)
        except BaseException:
            self.failed=f.failed=self.store._integrity_hold=True
            raise
        raise contention

    def history(self,key):
        _token(key,'CMD_')
        with self.fence.invocation('READ',key=key) as call:
            return self._verified_read(lambda sql,found: None if found is None else found[1],deadline=call,key=key)

    def order_view(self,account):
        from .identifiers import parse_identifier, IdentifierKind
        from .order_workflow import projection
        if parse_identifier(account).kind is not IdentifierKind.ACCOUNT or account not in self.accounts:
            raise ValueError('INVALID_ORDER_VIEW_ACCOUNT')
        with self.store._gate.hold(account):
            with self.fence.invocation('READ',gate=self.store._gate,scope=account) as call:
                result=self._verified_read(lambda sql,found: projection(sql,account,schema_version=self.inv.binding.business_schema_version),deadline=call)
        self._check()
        return result

    def _handoff_plan_args(self,key,work,successor_command):
        from .identifiers import parse_identifier
        # Only this private managed synthetic pair owner selects the marker.
        # The immutable last terminal inventory selects the plan shape, not
        # admission: the verified preflight and APPLY recheck actual evidence.
        self._check()
        args=self.store._handoff_args(work,successor_command)
        existing=self.rows['workflow_dispatches'].get((key,))
        if existing and existing[1]==parse_identifier(work).account_code and existing[2]==_digest(_canonical({'action':'HANDOFF_QUERY_SCOPE','args':args})):
            return args
        executions={r[0] for r in self.rows['execution_attempts'].values() if r[1]==work}
        raw_bearing=any(r[0] in executions for r in self.rows['request_attempts'].values())
        return self.store._handoff_args(work,successor_command,raw_bearing=raw_bearing)

    def _day_start_view(self, account, *, capture_context=False, i5_context=False):
        """Verified account-wide observation, including Work without a Session.

        No command authorization or state change. Future Day Start orchestration
        must revalidate through the existing command path before any transition.
        """
        from .identifiers import parse_identifier, IdentifierKind
        if parse_identifier(account).kind is not IdentifierKind.ACCOUNT or account not in self.accounts:
            raise ValueError('INVALID_DAY_START_ACCOUNT')
        rollover={'account':account} if capture_context and i5_context and self.inv.binding.business_schema_version in (6,7) else None
        def materialize(sql, found):
            sessions = sql.execute('SELECT * FROM work_sessions WHERE account=? ORDER BY day', (account,))[0]
            works = sql.execute("SELECT * FROM work_executions WHERE account=? AND state IN ('RUNNING','PARTIAL','FAILED') ORDER BY day,work", (account,))[0]
            attempts = sql.execute("""SELECT e.* FROM execution_attempts e JOIN work_executions w ON e.work=w.work
                WHERE w.account=? AND w.state IN ('RUNNING','PARTIAL','FAILED') ORDER BY e.work,e.seq""", (account,))[0]
            result=dict(sessions=sessions, pending_works=works, attempts=attempts)
            if capture_context:
                from .order_workflow import projection, _coverage_order
                from ._day_start_capture import _applied_roots
                version=self.inv.binding.business_schema_version
                result.update(domain=projection(sql,account,schema_version=version), history=_coverage_order(sql,account),
                              roots=_applied_roots(sql,account,schema_version=version))
                if i5_context:
                    from ._day_start_capture import _require_handoff_root
                    full_roots=set()
                    active_resumes={}; last_pauses={}; resume_receipts={}; applied_order={}; applied_stamps={}
                    from .order_workflow import _verified_dispositions
                    dispositions={w[0]:_verified_dispositions(sql,w[0]) for w in works if w[3]!='Q'}
                    for work,key,text,event,audit_id,applied_at in sql.execute("""SELECT r.work_code,r.step_key,r.plan_json,r.result_json,a.audit_id,r.applied_at
                        FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id
                        WHERE r.state='APPLIED' AND a.reason IN (?,'RESUME','PAUSE') ORDER BY a.audit_id""",('FINISH_QUERY_CYCLE' if version in (6,7) else 'FINISH_DAY_START_QUERY',))[0]:
                        if parse_identifier(work).account_code!=account: continue
                        plan=json.loads(text); args=plan['args']
                        applied_order[key]=audit_id
                        applied_stamps[key]=applied_at
                        if plan['action'] in ('FINISH_DAY_START_QUERY','FINISH_QUERY_CYCLE'):
                            if version in (6,7):
                                root=result['roots'].get(key)
                                if (root is None or set(args['batch']['selected_partition_ids'])!={p.partition_id for p in root[0].request_plan} or root[0].acquisition_day!=parse_identifier(args['execution']).work_date): continue
                            else:
                                try: _require_handoff_root(args,parse_identifier(args['execution']).work_date.isoformat())
                                except ValueError: continue
                            full_roots.add(key)
                        elif any(w[0]==work and w[3]!='Q' for w in works):
                            from ._ledger_v2 import _event
                            destination=active_resumes if plan['action']=='RESUME' else last_pauses
                            destination[work]=(key,args,_event(event)['lifecycle_after'])
                            if plan['action']=='RESUME':
                                life=destination[work][2]
                                resume_receipts[life['attempts'][-1][0]]=destination[work]
                    raw_executions={r[0] for r in sql.execute("""SELECT r.execution FROM request_attempts r
                        JOIN execution_attempts e ON e.execution=r.execution JOIN work_executions w ON w.work=e.work
                        WHERE w.account=?""",(account,))[0]}
                    log_executions={r[0] for r in sql.execute("""SELECT l.execution FROM log_event_refs l
                        JOIN execution_attempts e ON e.execution=l.execution JOIN work_executions w ON w.work=e.work
                        WHERE w.account=?""",(account,))[0]}
                    raw_works={r[0] for r in sql.execute("""SELECT DISTINCT w.work FROM request_attempts r
                        JOIN execution_attempts e ON e.execution=r.execution JOIN work_executions w ON w.work=e.work
                        WHERE w.account=?""",(account,))[0]}
                    if version in (6,7):
                        from ._day_start_capture import (_query_start_scopes_v2,_unapplied_query_scopes_v2,_decode_query_scope_v2,
                            _query_unreflected_scopes_v2,_inherited_query_scope_v2,_scope_from_payload_v2,_QueryReadContextV2)
                        from .order_workflow import _schema6_coverage_prefix,_schema6_terminal
                        starts=_query_start_scopes_v2(sql,account); required=set(); work_scopes=[]
                        # This read-only eligibility describes no-response Qs;
                        # it does not establish that an in-flight owner is gone.
                        # Day Start also requires the inherited-owner snapshot.
                        raw_free_channel_queries=[]
                        for a in attempts:
                            value=starts.get(a[0]); work=a[1]
                            if (a[3]!='RUNNING' or work in raw_works or a[0] in log_executions
                                    or a[0] in result['history'] or not value or 'query_cutoff' not in value
                                    or not any(w[0]==work and w[3]=='Q' and w[6]=='RUNNING' for w in works)):
                                continue
                            scopes,_=_decode_query_scope_v2(value,account)
                            if scopes and all(s.query_basis.startswith('CHANNEL_READ_V3:') for s in scopes):
                                raw_free_channel_queries.append(a[0])
                        result['raw_free_channel_queries']=tuple(sorted(raw_free_channel_queries))
                        # Clean, fully stored read-only Qs with explicitly declared
                        # detail IDs have a complete retry obligation even if FINISH
                        # was never reached. Do not infer HTTP success or recover
                        # dynamic IDs from opaque raw attempt hashes. The existing
                        # verified snapshot already checks actual files/terminal.
                        from ._channel_acquisition import read_scope
                        stored_channel_queries=[]
                        raw_states=sql.execute("""SELECT r.execution,r.state FROM request_attempts r
                            JOIN execution_attempts e ON e.execution=r.execution JOIN work_executions w ON w.work=e.work
                            WHERE w.account=?""",(account,))[0]
                        for a in attempts:
                            work=a[1]; value=starts.get(a[0])
                            if (a[3]!='RUNNING' or work not in raw_works or a[0] in result['history']
                                    or not value or not any(w[0]==work and w[3]=='Q' and w[6]=='RUNNING' for w in works)):
                                continue
                            related=[(e,state) for e,state in raw_states if e.rsplit('-',1)[0]==work]
                            if (not related or any(state!='STORED' or not starts.get(e) for e,state in related)
                                    or any(e.rsplit('-',1)[0]==work for e in log_executions)):
                                continue
                            declarations=_unapplied_query_scopes_v2(work,starts,result['history'])
                            if not declarations or any(not d or 'query_cutoff' not in d or 'dynamic_detail_policy' in d for d in declarations):
                                continue
                            try:
                                complete=all(s.stream in ('CP_SHIPMENT_DETAIL','NV_DETAILS') and
                                    s==read_scope(account,s.stream,ids=s.requested_ids)
                                    for d in declarations for s in _decode_query_scope_v2(d,account)[0])
                            except ValueError:
                                complete=False
                            if complete: stored_channel_queries.append(a[0])
                        result['stored_detail_channel_queries']=tuple(sorted(stored_channel_queries))
                        for w in works:
                            if w[3]!='Q': continue
                            declared=[]
                            for scope in _unapplied_query_scopes_v2(w[0],starts,result['history']):
                                if scope is not None:
                                    scopes,items=_decode_query_scope_v2(scope,account)
                                    required.update(items); declared.extend(scopes)
                            if declared: work_scopes.append((w[0],tuple(dict.fromkeys(declared))))
                        result['unapplied_query_items']=tuple(sorted(required))
                        details,checkpoint=_schema6_coverage_prefix(sql,account,tuple(result['history']))
                        latest_detail=details[-1] if details else None
                        outstanding=tuple(_scope_from_payload_v2(r) for r in latest_detail['outstanding_ranges']) if latest_detail else ()
                        unreflected,unreflected_items=_inherited_query_scope_v2(_query_unreflected_scopes_v2(sql,account,None),account)
                        active={s[1] for s in result['domain']['shipments'] if not _schema6_terminal(s)}
                        known={r[2] for r in result['domain']['shipment_items'] if r[1] in active}
                        known.update(required); known.update(unreflected_items)
                        if latest_detail: known.update(latest_detail['unresolved_items'])
                        discovery_scopes=[]
                        if version==7 and account.startswith('NV'):
                            from ._channel_provenance import pending_naver_discoveries
                            from ._ledger_cross_evidence import _SnapshotArtifacts
                            discoveries=pending_naver_discoveries(sql,_SnapshotArtifacts(self.inv,sql))
                            for work,ids in discoveries.items():
                                if parse_identifier(work).account_code!=account: continue
                                known.update(ids)
                                scope=read_scope(account,'NV_DETAILS',ids=ids)
                                discovery_scopes.append(scope)
                                work_scopes.append((work,(scope,)))
                        if version==7 and account.startswith('CP'):
                            from ._channel_provenance import pending_coupang_discoveries
                            from ._channel_acquisition import _cp_known_ship_items
                            from ._ledger_cross_evidence import _SnapshotArtifacts
                            for work,(ids,scopes) in pending_coupang_discoveries(sql,_SnapshotArtifacts(self.inv,sql)).items():
                                if parse_identifier(work).account_code!=account: continue
                                known.update(ids)
                                unreflected=(*unreflected,*scopes)
                                derived=tuple(read_scope(account,'CP_SHIPMENT_DETAIL',ids=(ship,)) for ship in sorted(_cp_known_ship_items(ids)))
                                discovery_scopes.extend(derived)
                                work_scopes.append((work,tuple(dict.fromkeys(scopes+derived))))
                        result['query_read_context']=_QueryReadContextV2(account,checkpoint,tuple(sorted(known)),outstanding,unreflected,tuple(work_scopes),tuple(dict.fromkeys(discovery_scopes)))
                        if rollover is None or rollover['execution']!=(result['history'][-1] if result['history'] else None):
                            raise BoundaryError('SCHEMA6_ROLLOVER_SELECTION_MISMATCH')
                        result['rollover_preflight']=dict(rollover)
                    raw_handoff_eligible=[]
                    latest=sql.execute("""SELECT r.step_key FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id
                        JOIN work_executions w ON w.work=r.work_code WHERE w.account=? AND r.state='APPLIED'
                        AND a.reason IN ('FINISH_QUERY','FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY','DAY_START_SWITCH') ORDER BY a.audit_id DESC LIMIT 1""",(account,))[0]
                    if latest:
                        for w in works:
                            if w[3]!='Q' or w[6] not in ('FAILED','PARTIAL') or w[0] not in raw_works: continue
                            try: self.store._handoff_preflight(sql,w[0],latest[0][0],contract=3 if version in (6,7) else 2)
                            except BoundaryError as exc:
                                if str(exc) not in ('QUERY_HANDOFF_NOT_ELIGIBLE','QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED','QUERY_HANDOFF_SCOPE_UNCONFIRMED','QUERY_HANDOFF_ROOT_REQUIRED'): raise
                            else: raw_handoff_eligible.append(w[0])
                    result.update(raw_works=tuple(sorted(raw_works)),raw_handoff_eligible=tuple(sorted(raw_handoff_eligible)),full_roots=tuple(sorted(full_roots)),active_resumes=active_resumes,last_pauses=last_pauses,resume_receipts=resume_receipts,applied_order=applied_order,applied_stamps=applied_stamps,dispositions=dispositions,
                        log_executions=tuple(sorted(log_executions)),raw_executions=tuple(sorted(raw_executions)),
                        not_applied=tuple(r[0] for r in sql.execute("SELECT command_key FROM workflow_dispatches WHERE account=? AND state='NOT_APPLIED' ORDER BY command_key",(account,))[0]),
                        housekeeping_dispatches={r[0]:tuple(r[1:]) for r in sql.execute("SELECT command_key,plan_sha256,state,failure_code FROM workflow_dispatches WHERE account=? AND command_key LIKE 'CMD_DS_I5_%' ORDER BY command_key",(account,))[0]},
                        housekeeping_applied={key:_digest(text) for key,text,work in sql.execute("SELECT step_key,plan_json,work_code FROM operation_registry WHERE state='APPLIED' AND step_key LIKE 'CMD_DS_I5_%'")[0] if parse_identifier(work).account_code==account},
                        housekeeping_reserved={k:t for k,t in sql.execute("SELECT command_key,reserved_at FROM workflow_dispatches WHERE account=? AND command_key LIKE 'CMD_DS_I5_%'",(account,))[0]},
                        foreign_housekeeping_keys=tuple(r[0] for r in sql.execute("SELECT command_key FROM workflow_dispatches WHERE account!=? AND command_key LIKE 'CMD_DS_I5_%' ORDER BY command_key",(account,))[0]))
            return result
        with self.store._gate.hold(account):
            with self.fence.invocation('READ',gate=self.store._gate,scope=account) as call:
                result = self._verified_read(materialize,deadline=call,rollover=rollover)
        self._check()
        return result

    def _inspect(self, key, account, text, action, deadline, *, legacy_query=False):
        if legacy_query:
            import json
            _require(action=='FINISH_QUERY_CYCLE')
            args_for_legacy=json.loads(text)['args']
        import json
        capture=None
        if action=='CLOSE_PRIOR_SESSION':
            proposed=json.loads(text)
            capture=[proposed['args']['work'],proposed]
        def inspect(sql,found):
            try:
                plan=json.loads(text)
                selected_text, selected_action=text,action
                if legacy_query:
                    # Only an exact already-registered old intent can select
                    # the old query action. A fresh key always uses CYCLE.
                    old_text=_canonical({'action':'FINISH_QUERY','args':args_for_legacy})
                    rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                    if rows==[(account,_digest(old_text))]:
                        selected_text,selected_action=old_text,'FINISH_QUERY'
                if action in ('START_CLOSE','FINISH_CLOSE_CYCLE') and plan['args'].get('close_contract')==3:
                    # Only existing exact same-account dispatches may select a
                    # historical marker. New commands retain the original text.
                    plan['args']['close_contract']=2
                    old_text=_canonical(plan)
                    rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                    if rows==[(account,_digest(old_text))]: selected_text=old_text
                if action in ('START_CLOSE','RESUME','FINISH_CLOSE_CYCLE'):
                    if plan['args'].get('close_contract')==2:
                        old_args=dict(plan['args']); old_args.pop('close_contract')
                        old_text=_canonical({'action':action,'args':old_args})
                        rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                        if rows==[(account,_digest(old_text))]: selected_text=old_text
                if self.inv.binding.business_schema_version not in (6,7) and action in ('BEGIN','START_CLOSE','RESUME','FINISH_CLOSE_CYCLE'):
                    if plan['args'].get('continuity_contract') in (2,3) or plan['args'].get('cross_day_contract')==1:
                        variants=[]; old_args=dict(plan['args'])
                        if old_args.get('continuity_contract') in (2,3):
                            if action!='RESUME':
                                old_args['continuity_contract']=2; variants.append(dict(old_args))
                                old_args['continuity_contract']=1; variants.append(dict(old_args))
                            old_args.pop('continuity_contract')
                            variants.append(dict(old_args))
                        if 'cross_day_contract' in old_args: old_args.pop('cross_day_contract')
                        variants.append(dict(old_args))
                        if old_args.get('close_contract')==2:
                            old_args.pop('close_contract'); variants.append(dict(old_args))
                        rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                        for variant in variants:
                            old_text=_canonical({'action':action,'args':variant})
                            if rows==[(account,_digest(old_text))]: selected_text=old_text
                if action=='FINISH_DAY_START_QUERY' and plan['args'].get('retirement_contract')==2:
                    old_args=dict(plan['args']); old_args['retirement_contract']=1
                    old_text=_canonical({'action':action,'args':old_args})
                    rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                    if rows==[(account,_digest(old_text))]: selected_text=old_text
                if action=='DAY_START_SWITCH':
                    if plan['args'].get('switch_scope_contract')==1:
                        old_args=dict(plan['args']); old_args.pop('switch_scope_contract')
                        old_text=_canonical({'action':action,'args':old_args})
                        rows=sql.execute('SELECT account,plan_sha256 FROM workflow_dispatches WHERE command_key=?',(key,))[0]
                        if rows==[(account,_digest(old_text))]: selected_text=old_text
                # Historical candidates are used only for exact receipt lookup.
                plan=json.loads(text)
                result=_inspect_dispatch(sql,key,account,_digest(selected_text),selected_action,lambda:found)
                if result[0]=='EXISTING':
                    _require(found is not None and found[0]==selected_text)
                elif selected_text!=text:
                    _require(result[0]!='NEW')
                if result[0]=='NEW' and action in ('BEGIN','START_CLOSE') and plan['args'].get('continuity_contract') in (2,3):
                    try:
                        self.store._continuity_preflight(sql,plan['args'])
                    except BoundaryError as exc:
                        if str(exc) in ('PREVIOUS_SESSION_RECONCILIATION_REQUIRED','WORK_DATE_REGRESSION','ACCOUNT_WORK_RUNNING','INITIAL_QUERY_REQUIRED','INITIAL_QUERY_REQUIRES_RESUME','SESSION_CLOSED','EXISTING_WORK_REQUIRES_RESUME','EXISTING_RUN_REQUIRES_RESUME','ORDER_SCOPE_CONFLICT','ORDER_CURRENT_FACTS_UNCONFIRMED'):
                            return ('REJECT',str(exc))
                        raise
                if result[0]=='NEW' and action=='FINISH_QUERY_CYCLE' and self.inv.binding.business_schema_version in (6,7):
                    from ._day_start_capture import _decode_managed_capture,_require_query_start_scopes_v2,_query_start_scopes_v2
                    from .order_workflow import _coverage_order
                    args=plan['args']
                    try:
                        cap=_decode_managed_capture(args)
                        if self.inv.binding.business_schema_version==7 and account.startswith('NV'):
                            from .identifiers import parse_identifier
                            from ._channel_provenance import pending_naver_discoveries
                            from ._ledger_cross_evidence import _SnapshotArtifacts
                            discoveries=pending_naver_discoveries(sql,_SnapshotArtifacts(self.inv,sql))
                            required={i for w,ids in discoveries.items() if parse_identifier(w).account_code==account for i in ids}
                            if required and ('capture_v3' not in args or not required<=set(cap.known_items)):
                                raise ValueError('CHANNEL_DISCOVERY_SCOPE_UNCONFIRMED')
                        if self.inv.binding.business_schema_version==7 and account.startswith('CP'):
                            from ._channel_provenance import pending_coupang_discoveries,_require_coupang_discoveries
                            from ._ledger_cross_evidence import _SnapshotArtifacts
                            _require_coupang_discoveries(cap,account,pending_coupang_discoveries(sql,_SnapshotArtifacts(self.inv,sql)))
                        _require_query_start_scopes_v2(cap,args['execution'].rsplit('-',1)[0],_query_start_scopes_v2(sql,account),_coverage_order(sql,account))
                        if 'capture_v3' in args:
                            from ._channel_capture_v3 import verify_raw_capture
                            from ._ledger_cross_evidence import _SnapshotArtifacts
                            from .order_resolution import DeliveryComposition
                            from .order_workflow import projection
                            groups=tuple(DeliveryComposition(**dict(g,item_keys=tuple(g['item_keys']))) for g in args['groups'])
                            cap.validate_prior(projection(sql,account,schema_version=6),groups)
                            verify_raw_capture(sql,_SnapshotArtifacts(self.inv,sql),cap,args['execution'])
                    except ValueError as exc:
                        return ('REJECT',str(exc))
                if result[0]=='NEW' and action in ('FINISH_QUERY_CYCLE','FINISH_DAY_START_QUERY') and self.store._same_day_continuity():
                    args=plan['args']
                    try:
                        # No extra full projection for the ordinary existing Session Q.
                        initial=sql.execute("SELECT w.work FROM work_executions w JOIN execution_attempts e ON w.work=e.work WHERE e.execution=? AND w.session IS NULL",(args['execution'],))[0]
                        if initial or sql.execute("SELECT 1 FROM work_executions w JOIN execution_attempts e ON e.work=w.work WHERE e.execution=? AND EXISTS (SELECT 1 FROM work_executions q WHERE q.account=w.account AND q.day<w.day AND q.kind='Q' AND q.state IN ('FAILED','PARTIAL'))",(args['execution'],))[0]:
                            work,row,before=self.store._active(sql,args['execution'])
                            self.store._initial_query_continuity(sql,work,row[0],row[1],args,before)
                    except BoundaryError as exc:
                        if str(exc) in ('EXECUTION_NOT_ACTIVE','DAY_START_CAPTURE_INCOMPLETE','PREVIOUS_SESSION_RECONCILIATION_REQUIRED','QUERY_HANDOFF_ROOT_REQUIRED'):
                            return ('REJECT',str(exc))
                        raise
                if result[0]=='NEW' and action=='RESUME' and self.store._same_day_continuity():
                    args=plan['args']
                    try:
                        self.store._resume_continuity_preflight(sql,args)
                    except BoundaryError as exc:
                        if str(exc) in ('QUERY_REQUIRES_RESUME','NEWER_DAY_WORK_EXISTS','WORK_NOT_RESUMABLE','ACCOUNT_WORK_RUNNING'): return ('REJECT',str(exc))
                        raise
                if result[0]=='NEW' and action=='CLOSE_PRIOR_SESSION' and not capture[2]:
                    return ('REJECT','PRIOR_SESSION_NOT_ELIGIBLE')
                if result[0]=='NEW' and action=='HANDOFF_QUERY_SCOPE':
                    try: self.store._handoff_preflight(sql,plan['args']['work'],plan['args']['successor_command'],contract=plan['args'].get('handoff_contract'))
                    except BoundaryError as exc:
                        if str(exc) in ('QUERY_HANDOFF_NOT_ELIGIBLE','QUERY_HANDOFF_SUCCESSOR_NOT_APPLIED','QUERY_HANDOFF_SCOPE_UNCONFIRMED','QUERY_HANDOFF_ROOT_REQUIRED'): return ('REJECT',str(exc))
                        raise
                if result[0]=='NEW' and action=='FINISH_DAY_START_QUERY':
                    # Under the same verified read/account lease as dispatch
                    # inspection, reject an unusable capture before INTENT.
                    # It is an ordinary input/state mismatch, not DB damage.
                    from ._day_start_capture import _applied_roots,_validate_binding
                    from .order_workflow import projection,_coverage_order
                    roots=_applied_roots(sql,account)
                    domain=projection(sql,account)
                    history=_coverage_order(sql,account)
                    try:
                        _validate_binding(plan['args'],roots,domain,history)
                    except ValueError as exc:
                        return ('REJECT',str(exc))
                if result[0]=='NEW' and action=='DAY_START_SWITCH':
                    from ._day_start_capture import _switch_preflight
                    try:
                        _switch_preflight(sql,plan['args'])
                    except ValueError as exc:
                        return ('REJECT',str(exc))
                if result[0]=='NEW' and action=='FINISH_CLOSE_CYCLE':
                    args=plan['args']
                    if self.inv.binding.business_schema_version in (6,7) and 'rollover_day' in args:
                        from .order_workflow import _coverage_order,_verified_dispositions,_schema6_rollover_releases
                        try:
                            work,row,before=self.store._active(sql,args['execution'],schema_version=6)
                            valid=_schema6_rollover_releases(before,work,_coverage_order(sql,account),_verified_dispositions(sql,work),args['rollover_day'],allow_partial=True)
                            if not args['resolutions'] or not set(args['resolutions'])<=set(valid): return ('REJECT','ORDER_ROLLOVER_FACTS_REQUIRED')
                        except BoundaryError as exc:
                            if str(exc) in ('EXECUTION_NOT_ACTIVE','ORDER_SCOPE_UNRESOLVED','ORDER_SCOPE_CONFLICT','ORDER_CURRENT_FACTS_UNCONFIRMED'): return ('REJECT',str(exc))
                            raise
                    elif 'rollover_day' in args or args.get('scope_contract')==1:
                        from .order_workflow import _cycle_close_projection,_coverage_order,_verified_dispositions,_residual_scope
                        # Ordinary invalid/superseded facts must not reserve a
                        # command or leave an uncertain write. The same fact
                        # checks run in APPLY and chronological replay.
                        try:
                            work,row,before=self.store._active(sql,args['execution'])
                            if args.get('cross_day_contract')==1: self.store._cross_day_finish_binding(sql,work,args)
                            if not sql.execute("SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='START_CLOSE'",(work,))[0]:
                                return ('REJECT','ORDER_CYCLE_START_REQUIRED')
                            normalized=json.loads(_canonical(before))
                            done=_verified_dispositions(sql,work) if args.get('scope_contract')==1 else None
                            if 'rollover_day' in args:
                                _cycle_close_projection(normalized,args,work,_coverage_order(sql,account),_facts_only=True,dispositions=done)
                            elif not set(args['resolutions'])<=_residual_scope(normalized,work,done):
                                return ('REJECT','ORDER_SCOPE_CONFLICT')
                        except BoundaryError as exc:
                            if str(exc) in ('EXECUTION_NOT_ACTIVE','ORDER_SCOPE_UNRESOLVED','ORDER_SCOPE_CONFLICT','ORDER_CURRENT_FACTS_UNCONFIRMED','ORDER_CANCELLATION_UNCONFIRMED','ORDER_SAFE_UNSHIPPED_UNCONFIRMED','ORDER_ROLLOVER_FACTS_REQUIRED','ORDER_CLOSE_COVERAGE_INVALID','ORDER_CLOSE_DISPOSITION_UNSUPPORTED'):
                                return ('REJECT',str(exc))
                            raise
                return result
            except BoundaryError as exc:
                if str(exc) in ('WORKFLOW_COMMAND_CONFLICT','DISPATCH_NOT_APPLIED_TERMINAL','UNRESOLVED_RAW_REFERENCE'):
                    return ('REJECT',str(exc))
                raise
        return self._verified_read(inspect,deadline=deadline,key=key,capture_start=capture).value

    def execute(self, key, action, args, transition, *, verify_final=None, legacy_query=False):
        try:
            self._check()
        except BaseException:
            self.failed=self.fence.failed=self.store._integrity_hold=True
            raise
        _token(key,'CMD_')
        if self.inv.binding.business_schema_version in (6,7):
            supported=(action in ('BEGIN','RESUME','START_CLOSE','FINISH_CLOSE_CYCLE','FINISH_QUERY_CYCLE','PAUSE','HANDOFF_QUERY_SCOPE','CLOSE_PRIOR_SESSION') and
                       (action not in ('RESUME','FINISH_CLOSE_CYCLE') or 'rollover_day' not in args or args.get('grouped_close_contract')==1) and (action!='BEGIN' or args.get('kind')=='Q') and
                       (action!='FINISH_QUERY_CYCLE' or 'capture_v2' in args or 'capture_v3' in args))
            if not supported: raise ValueError('SCHEMA6_COMMAND_NOT_INTEGRATED')
        pr._OpsGuard.validate(self,action,args)
        account=_account(args); _require(account in self.accounts)
        text=_canonical({'action':action,'args':args}); f=self.fence
        intent_attempted=False; resource_failure=None
        try:
            with self.store._gate.hold(account):
                with f.invocation('WORK',gate=self.store._gate,key=key,action=action,scope=account) as deadline:
                    mode,value=self._inspect(key,account,text,action,deadline,**({'legacy_query':True} if legacy_query else {}))
                    if mode=='EXISTING':
                        return RuntimeResult(DbState.APPLIED,value,existing=True,observation_only=True)
                    if mode=='REJECT':
                        return DbResult(DbState.NOT_APPLIED,failure_stage='WORK',error=value,nonapply_confirmed=True)
                    # A new V2 close must use the atomic/common contract. Prior
                    # exact receipts (above) remain observations, not new writes.
                    if (getattr(self.store,'_order_config',None) is not None and
                            (action in ('FREEZE','FINISH_CLOSE','REVISE','FINISH_QUERY') or
                             (action=='BEGIN' and args['kind'] in ('P','F')))):
                        return DbResult(DbState.NOT_APPLIED,failure_stage='WORK',
                                        error='ORDER_CYCLE_COMMAND_REQUIRED',nonapply_confirmed=True)
                    replay._validate_plan_fields({'action':action,'args':args},f.binding.input_limit_version,new=True,business_schema_version=f.binding.business_schema_version)
                    # A failed publication may already have replaced the fence.
                    # From this point onward never classify an exception as a
                    # harmless pre-intent lease conflict.
                    prior_bytes=pb._canonical(f.record,limit=lf._fence_limit(f.binding)); prior_id=f.file_id
                    prior_rows=self.rows; prior_artifacts=self.artifacts
                    try:
                        candidate=lf._candidate_intent(f.record,f.binding,key=key,action=action,scope=account,canonical_intent=text)
                    except MemoryError as exc:
                        # No publication was invoked. Re-observe the original key
                        # and exact prior under the same gate; never infer NOT_APPLIED.
                        self._check()
                        _require(f._context is None and f.file_id==prior_id and
                                 pb._read_bytes(f.path,limit=lf._fence_limit(f.binding),expected=prior_id)==prior_bytes and
                                 self.rows is prior_rows and self.artifacts is prior_artifacts and
                                 not self.store._gate._blocked and not self.inv._quarantine)
                        mode2,_=self._inspect(key,account,text,action,deadline,**({'legacy_query':True} if legacy_query else {}))
                        _require(mode2=='NEW' and f.file_id==prior_id and
                                 pb._read_bytes(f.path,limit=lf._fence_limit(f.binding),expected=prior_id)==prior_bytes and
                                 self.rows is prior_rows and self.artifacts is prior_artifacts and
                                 not self.db.cleanup_blocked and not self.inv._quarantine)
                        resource_failure=BoundaryError('PERSISTENT_COMMAND_RESOURCE_UNAVAILABLE')
                        raise resource_failure from exc
                    intent_attempted=True
                    self._publish(candidate,deadline)
                    reserve=_run_work_stage(f,self.db,self.rows,stage='RESERVE',deadline=deadline,stamp=_now(),
                                            prior_artifacts=self.artifacts,managed_store=self.store)
                    prior=_consume_reservation(f,self.db,reserve,deadline=deadline,prior_artifacts=self.artifacts)
                    outcome=_run_work_stage(f,self.db,prior,stage='APPLY',deadline=deadline,stamp=_now(),
                                            transition=transition,verify_final=verify_final,
                                            prior_artifacts=self.artifacts,managed_store=self.store)
                    if outcome.outcome in ('ROLLBACK_OBSERVED','PRE_APPLY_OBSERVED'):
                        from ._ledger_nonapply import _finish_nonapply
                        from .workflow_runtime import _runtime_result
                        terminal,failure=_finish_nonapply(f,self.db,outcome,deadline=deadline,prior_artifacts=self.artifacts)
                        rec=(WorkflowReconciliation(DbState.NOT_APPLIED,outcome.write_result,outcome.observation)
                             if terminal.observation_only else None)
                        result=_runtime_result(failure,reconciliation=rec)
                    else:
                        terminal=_finish_apply(f,self.db,outcome,deadline=deadline,prior_artifacts=self.artifacts)
                        if terminal.observation_only:
                            logical=terminal.logical_body
                            rec=WorkflowReconciliation(DbState.APPLIED,outcome.write_result,outcome.observation,logical)
                            result=RuntimeResult(DbState.APPLIED,logical,observation_only=True,reconciliation=rec)
                        else:
                            result=RuntimeResult(DbState.APPLIED,terminal.logical_body)
                    self.rows=_copy(terminal.rows,self.inv.binding)
            self._check()
            return result
        except BaseException as exc:
            if exc is resource_failure and not intent_attempted:
                try:
                    self._check()
                    _require(not self.store._gate._blocked and not self.inv._quarantine and f._context is None)
                except BaseException:
                    self.failed=f.failed=self.store._integrity_hold=True
                    raise
                raise
            if isinstance(exc,AccountBusy) and not intent_attempted:
                try:
                    self._check()
                    _require(f._context is None and not self.store._gate._blocked and not self.inv._quarantine)
                except BaseException:
                    self.failed=f.failed=self.store._integrity_hold=True
                    raise
                # This invocation made no reservation, but the key could have
                # been applied earlier. Report contention, not a business
                # terminal result. The next request uses the full preflight.
                raise
            self.failed=f.failed=self.store._integrity_hold=True
            if not isinstance(exc,Exception):
                raise
            return DbResult(DbState.UNKNOWN,error='DELTA_V2_MANAGED_WORK_UNCONFIRMED')


    def _artifact_context(self,artifact):
        context=getattr(self,'_artifact_call',None)
        _require(context is not None and artifact is self.store._artifacts and
                 not self.failed and not self.fence.failed and not self.store.cleanup_blocked and
                 not self.store._gate._blocked and _call_valid(self.fence,context['deadline'],kinds=('ARTIFACT',)) and
                 context['scope'] in self.store._gate._active)
        return context

    def artifact_sql(self,artifact,action,*,write):
        from ._ledger_outcome import (_read_artifact_prefile,_run_artifact_prefile,
                                     _read_artifact_file,_run_artifact_stored)
        c=self._artifact_context(artifact); f=self.fence; deadline=c['deadline']
        p=f.record['pending_intent']
        if p is None:
            if not write:
                return self._verified_read(lambda sql,found:action(sql),deadline=deadline).value
            # A duplicate is verified/read only; never publish a new intent
            # for a previously stored ref. Existing callbacks choose the write.
            _require(c['new'] and not c['started'])
            self._check()
            candidate=lf._candidate_intent(f.record,f.binding,key=c['key'],action=c['action'],scope=c['scope'],canonical_intent=c['text'])
            c['started']=True
            self._publish(candidate,deadline)
            p=f.record['pending_intent']
        _require(c['started'] and (p['key'],p['action'],p['scope'])==(c['key'],c['action'],c['scope']))
        stage=p['stage']
        if not write:
            if stage in ('RAW_FILE','LOG_FILE'):
                return _read_artifact_file(self,action,deadline=deadline)
            return _read_artifact_prefile(self,action,deadline=deadline)
        for next_stage, predecessor in lf._PREFILE.items():
            if (p['action'],stage)==predecessor:
                return _run_artifact_prefile(self,next_stage,action,deadline=deadline)
        for next_stage, predecessor in lf._STORED.items():
            if (p['action'],stage)==predecessor:
                return _run_artifact_stored(self,next_stage,action,deadline=deadline)
        raise BoundaryError('DELTA_V2_ARTIFACT_STAGE_INVALID')

    def artifact_file(self,artifact,plan,ref,body,*,append,writer):
        from ._ledger_outcome import _run_artifact_file
        c=self._artifact_context(artifact)
        _require(c['started'] and _canonical(plan)==c['text'])
        return _run_artifact_file(self,plan,ref,body,append=append,writer=writer,deadline=c['deadline'])

    def execute_artifact(self,action,key,scope,plan,perform):
        """Reuse typed Artifact callbacks, lazily publishing INTENT on new write.

        The original callback returns only inside this owner; final publication
        and strict read recheck precede public success. No duplicate mutation.
        """
        from ._ledger_terminal import _finish_artifact
        self._check(); f=self.fence
        _require(getattr(self,'_artifact_call',None) is None and scope in self.accounts and action not in lf._WORK)
        with f.invocation('ARTIFACT',gate=self.store._gate,key=key,action=action,scope=scope) as deadline:
            text=_canonical(dict(action=action,args=plan))
            # Validate the complete identity/typed intent without recording it.
            lf._candidate_intent(f.record,f.binding,key=key,action=action,scope=scope,canonical_intent=text)
            parts=tuple(key.split(':'))
            if f.binding.business_schema_version in (6,7):
                from .identifiers import parse_identifier
                from ._day_start_capture import _query_start_scopes_v2,_decode_query_scope_v2
                if action!='ARTIFACT_RAW' or parse_identifier(parts[0]).work_kind.value!='Q':
                    raise ValueError('SCHEMA6_ARTIFACT_NOT_INTEGRATED')
                def declared(sql,found):
                    value=_query_start_scopes_v2(sql,scope).get(parts[0])
                    if value is None: return False
                    _decode_query_scope_v2(value,scope)
                    if f.binding.business_schema_version==7:
                        from ._channel_provenance import _decode
                        d,_,_=_decode(_canonical(plan['provenance']))
                        if d['declaration_sha256']!=fmt._hash(value): return False
                    return True
                if not self._verified_read(declared,deadline=deadline).value:
                    raise ValueError('SCHEMA6_RAW_QUERY_DECLARATION_REQUIRED')
            if action=='ARTIFACT_RAW':
                existing=[r for r in self.rows['request_attempts'].values() if r[:3]==parts]
                _require(not existing or len(existing)==1 and existing[0][6]=='STORED' and (f.binding.business_schema_version!=7 or existing[0][12]==_canonical(plan['provenance'])))
            else:
                _require(action=='ARTIFACT_LOG')
                row=self.rows['log_event_refs'].get(parts)
                _require(row is None or row[4]=='STORED')
                existing=[] if row is None else [row]
            c=dict(action=action,key=key,scope=scope,text=text,deadline=deadline,new=not existing,started=False)
            self._artifact_call=c
            try:
                result=perform()
                _require(not self.store._gate._active and not self.store._gate._blocked)
                if c['started']:
                    _require(c['new'])
                    rows,artifacts=_finish_artifact(self,deadline=deadline)
                    self.rows=_copy(rows,self.inv.binding); self.artifacts=artifacts
                else:
                    _require(not c['new'])
                # Recheck the published terminal and actual files, also for a
                # read-only duplicate whose original callback read file bytes.
                self._verified_read(lambda sql,found: True,deadline=deadline)
                self._check()
                return result
            except BaseException:
                if c['started'] or f.failed or self.store.cleanup_blocked:
                    self.failed=f.failed=self.store._integrity_hold=True
                raise
            finally:
                self._artifact_call=None
