"""CORE-09 internal lifecycle increment; exclusively new disposable SQLite.

Fixed synthetic transitions only. No external API, restart attach, automatic
retry, backup activation or arbitrary SQL entrypoint. Each command commits lifecycle,
number allocation, existing-format registry and audit evidence together.
"""
from dataclasses import dataclass, asdict
from datetime import date
import json
import re
import threading
import uuid

from ._db_boundary import BoundaryError
from .database import DisposableDatabase, DbResult, DbState
from .identifiers import (IdentifierKind, WorkKind, parse_identifier,
                          make_session_code, make_work_code, make_execution_code)
from .operation_store import _SCHEMA, _canonical, _digest, _now


_SCHEMA_WORKFLOW = (
    "CREATE TABLE business_days(day TEXT PRIMARY KEY) STRICT",
    "CREATE TABLE seller_accounts(account TEXT PRIMARY KEY) STRICT",
    """CREATE TABLE work_sessions(session TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES seller_accounts,
        day TEXT NOT NULL REFERENCES business_days, state TEXT NOT NULL CHECK(state IN ('OPEN','CLOSED')),
        initial_evidence TEXT NOT NULL, close_evidence TEXT, UNIQUE(account,day), UNIQUE(session,account,day),
        CHECK((state='OPEN' AND close_evidence IS NULL) OR (state='CLOSED' AND close_evidence IS NOT NULL))) STRICT""",
    "CREATE UNIQUE INDEX one_open_session ON work_sessions(account) WHERE state='OPEN'",
    """CREATE TABLE work_executions(work TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES seller_accounts,
        day TEXT NOT NULL REFERENCES business_days, kind TEXT NOT NULL CHECK(kind IN ('Q','P','F')),
        seq INTEGER NOT NULL CHECK(seq>0), session TEXT REFERENCES work_sessions,
        state TEXT NOT NULL CHECK(state IN ('RUNNING','SUCCEEDED','FAILED','PARTIAL','ROLLED_OVER')),
        evidence TEXT, UNIQUE(account,day,kind,seq), UNIQUE(work,session),
        FOREIGN KEY(session,account,day) REFERENCES work_sessions(session,account,day)) STRICT""",
    "CREATE UNIQUE INDEX one_running_work ON work_executions(account) WHERE state='RUNNING'",
    """CREATE TABLE execution_attempts(execution TEXT PRIMARY KEY, work TEXT NOT NULL REFERENCES work_executions,
        seq INTEGER NOT NULL CHECK(seq>0), state TEXT NOT NULL CHECK(state IN ('RUNNING','SUCCEEDED','FAILED','PARTIAL')),
        evidence TEXT, UNIQUE(work,seq)) STRICT""",
    "CREATE UNIQUE INDEX one_active_attempt ON execution_attempts(work) WHERE state='RUNNING'",
    """CREATE TABLE close_runs(work TEXT PRIMARY KEY REFERENCES work_executions, session TEXT NOT NULL REFERENCES work_sessions,
        seq INTEGER NOT NULL CHECK(seq>0), state TEXT NOT NULL CHECK(state IN ('IN_PROGRESS','COMPLETED','ROLLED_OVER')),
        freeze_evidence TEXT NOT NULL, close_evidence TEXT, UNIQUE(session,seq),
        FOREIGN KEY(work,session) REFERENCES work_executions(work,session),
        CHECK((state='IN_PROGRESS' AND close_evidence IS NULL) OR (state IN ('COMPLETED','ROLLED_OVER') AND close_evidence IS NOT NULL))) STRICT""",
    "CREATE UNIQUE INDEX one_active_run ON close_runs(session) WHERE state='IN_PROGRESS'",
    """CREATE TABLE run_scope_revisions(work TEXT NOT NULL REFERENCES close_runs, revision INTEGER NOT NULL CHECK(revision>0),
        scope_json TEXT NOT NULL, evidence TEXT NOT NULL, PRIMARY KEY(work,revision)) STRICT""",
    # One command key per disposable workflow store. No second operation ledger.
    "CREATE UNIQUE INDEX workflow_command_key ON operation_registry(step_key) WHERE operation_kind='WORKFLOW_TRANSITION'",
)


def _workflow_ddl():
    """The original Workflow declarations, shared with schema verification."""
    if not any("CHECK(operation_kind='SYNTHETIC_SET')" in ddl for ddl in _SCHEMA) or not any(
            "CHECK(target_kind='SYNTHETIC_ITEM')" in ddl for ddl in _SCHEMA):
        raise BoundaryError('WORKFLOW_SCHEMA_BASELINE_MISMATCH')
    return tuple(ddl.replace("CHECK(operation_kind='SYNTHETIC_SET')", "CHECK(operation_kind IN ('SYNTHETIC_SET','WORKFLOW_TRANSITION'))")
                 .replace("CHECK(target_kind='SYNTHETIC_ITEM')", "CHECK(target_kind IN ('SYNTHETIC_ITEM','WORKFLOW'))")
                 for ddl in _SCHEMA) + _SCHEMA_WORKFLOW


def _token(value, prefix):
    if type(value) is not str or not re.fullmatch(prefix+r'[A-Z0-9_]{1,48}', value):
        raise ValueError('INVALID_SYNTHETIC_TOKEN')
    return value


def _one(sql, query, args=()):
    rows = sql.execute(query, args)[0]
    if len(rows) > 1:
        raise BoundaryError('WORKFLOW_MULTIPLE_ROWS')
    return rows[0] if rows else None


def _same_day_run_admission(account,day,kind,session,current,works,runs):
    """Admission only. Caller owns the verified account projection/prefix.

    Every paused P/F must be backed by its existing active Run. Current
    shipment ownership and exact scopes are already verified by the common
    projection/replay, and selected OPEN/unowned facts by the close cutoff.
    This does not establish independence of any real external API effects.
    """
    if any(w[2]>day for w in works):
        raise BoundaryError('WORK_DATE_REGRESSION')
    if any(w[6]=='RUNNING' for w in works):
        raise BoundaryError('ACCOUNT_WORK_RUNNING')
    pending=[w for w in works if w[6] in ('FAILED','PARTIAL')]
    active=[r for r in runs if r[3]=='IN_PROGRESS']
    if not current:
        if kind!='Q': raise BoundaryError('INITIAL_QUERY_REQUIRED')
        if pending or active or any(w[2]==day for w in works):
            raise BoundaryError('INITIAL_QUERY_REQUIRES_RESUME')
        return
    if current[0]!='OPEN': raise BoundaryError('SESSION_CLOSED')
    if any(w[1:3]!=[account,day] or w[5]!=session for w in map(list,pending)):
        raise BoundaryError('EXISTING_WORK_REQUIRES_RESUME')
    q=[w for w in pending if w[3]=='Q']
    if len(q)>1 or (q and kind=='Q'):
        raise BoundaryError('EXISTING_WORK_REQUIRES_RESUME')
    close={w[0] for w in pending if w[3] in ('P','F')}
    if (any(r[1]!=session for r in active) or {r[0] for r in active}!=close or
            len(active)!=len(close)):
        raise BoundaryError('EXISTING_RUN_REQUIRES_RESUME')


def _cross_day_run_admission(account,day,kind,session,current,works,runs,open_sessions,*,continuity=2):
    """Retain old Run owners; contract 3 separates prior paused Q lifecycle."""
    if any(w[2]>day for w in works):
        raise BoundaryError('WORK_DATE_REGRESSION')
    if any(w[6]=='RUNNING' for w in works):
        raise BoundaryError('ACCOUNT_WORK_RUNNING')
    prior=[w for w in works if w[2]<day]
    paused=[w for w in prior if w[6] in ('FAILED','PARTIAL') and not (continuity==3 and w[3]=='Q' and w[1]==account)]
    active=[r for r in runs if r[3]=='IN_PROGRESS' and r[1]!=session]
    if any(w[3]=='Q' or w[5] not in open_sessions or w[1]!=account for w in paused):
        raise BoundaryError('EXISTING_WORK_REQUIRES_RESUME')
    owners={w[0]:w[5] for w in paused}
    if len(active)!=len(owners) or {r[0]:r[1] for r in active}!=owners:
        raise BoundaryError('EXISTING_RUN_REQUIRES_RESUME')
    _same_day_run_admission(account,day,kind,session,current,
                           [w for w in works if w[2]==day], [r for r in runs if r[1]==session])


def _cross_day_query_scope(account,day,expected,domain,roots,prior_days):
    from ._day_start_capture import _deferred_source_items
    required=set()
    for prior_day in prior_days:
        required.update(_deferred_source_items(account,prior_day,domain,roots))
    if required-set(expected):
        raise BoundaryError('DAY_START_CAPTURE_INCOMPLETE')


def _cross_day_resume_facts(before,work,history,works,actual_day,*,close_contract,continuity=2,dispositions=None):
    from .order_workflow import _independent_partial_resume
    p=parse_identifier(work); day=p.work_date.isoformat()
    pending=[w for w in works if w[3]=='Q' and w[6] not in ('SUCCEEDED','ROLLED_OVER') and not (continuity==3 and actual_day is not None and w[2]<actual_day and w[6] in ('FAILED','PARTIAL'))]
    return (actual_day is not None and actual_day>day and max(w[2] for w in works)==actual_day and
            not any(w[6]=='RUNNING' for w in works) and len(pending)<=1 and
            all(w[2]==actual_day and w[6] in ('FAILED','PARTIAL') for w in pending) and
            bool(history) and parse_identifier(history[-1]).work_date.isoformat()==actual_day and
            _independent_partial_resume(before,work,history,close_contract=close_contract,rollover_day=actual_day,require_fresh_occurrence=True,dispositions=dispositions))


def _same_day_resume_facts(before,work,history,works,*,atomic_start,close_contract,rollover_day=None,continuity=2,release_proofs=None,dispositions=None):
    """Shared admission for a paused common close while Q obligations remain."""
    from .order_workflow import _independent_partial_resume
    day=parse_identifier(work).work_date.isoformat()
    pending=[w for w in works if w[3]=='Q' and w[6] not in ('SUCCEEDED','ROLLED_OVER')]
    prior_q=continuity==3 and any(w[2]<day and w[6] in ('FAILED','PARTIAL') for w in pending)
    if prior_q:
        pending=[w for w in pending if not (w[2]<day and w[6] in ('FAILED','PARTIAL'))]
    if not (pending or prior_q or rollover_day is not None): return True
    return (atomic_start and ((prior_q and not pending) or (len(pending)==1 and
            pending[0][2]==day and pending[0][5]==before['work'][0][5] and pending[0][6] in ('FAILED','PARTIAL'))) and
            _independent_partial_resume(before,work,history,close_contract=close_contract,rollover_day=rollover_day,release_proofs=release_proofs if continuity==3 else None,dispositions=dispositions))


@dataclass(frozen=True)
class WorkflowReconciliation:
    state: DbState
    prior: DbResult
    observation: DbResult
    value: object = None


class WorkflowStore:
    """Owner-only, isolated lifecycle. A failed/unknown command is never retried automatically."""
    def __init__(self):
        self._db = DisposableDatabase()
        self._identity = uuid.uuid4().hex
        self._ready = False
        self._init_attempted = False
        self._integrity_hold = False
        self._pending_command = None

    @property
    def path(self):
        return self._db.path

    @property
    def cleanup_blocked(self):
        """Boundary hold indicator; cleanup also checks unresolved SQL rows."""
        return self._integrity_hold or self._db.cleanup_blocked

    def initialize(self):
        if self._init_attempted:
            raise BoundaryError('INITIALIZATION_ALREADY_ATTEMPTED')
        self._init_attempted = True
        def action(sql):
            for ddl in _workflow_ddl():
                sql.execute(ddl)
            sql.execute('INSERT INTO db_identity VALUES(1,?,1)', (self._identity,))
        result = self._db._run(action)
        self._ready = result.ok
        return result

    def _check(self, sql):
        if sql.execute('SELECT singleton,identity,generation FROM db_identity')[0] != [(1,self._identity,1)]:
            self._integrity_hold = True
            raise BoundaryError('DB_IDENTITY_MISMATCH')

    def _guard(self):
        if not self._ready or self._integrity_hold:
            raise BoundaryError('WORKFLOW_STORE_BLOCKED')

    @staticmethod
    def _snapshot(sql, account, day, work, *, schema_version=4):
        snapshot = {
            'session': sql.execute('SELECT * FROM work_sessions WHERE account=? AND day=?',(account,day))[0],
            'work': sql.execute('SELECT * FROM work_executions WHERE work=?',(work,))[0],
            'attempts': sql.execute('SELECT * FROM execution_attempts WHERE work=? ORDER BY seq',(work,))[0],
            'run': sql.execute('SELECT * FROM close_runs WHERE work=?',(work,))[0],
            'revisions': sql.execute('SELECT * FROM run_scope_revisions WHERE work=? ORDER BY revision',(work,))[0],
        }
        from .order_workflow import schema_present, projection
        if schema_present(sql):
            snapshot['order_domain'] = projection(sql, account, schema_version=schema_version)
        return snapshot

    def _historical(self, sql, key):
        row = _one(sql, '''SELECT operation_id,work_code,sequence_no,plan_json,plan_sha256,state,
                          result_json,result_sha256,applied_at FROM operation_registry
                          WHERE operation_kind='WORKFLOW_TRANSITION' AND step_key=?''',(key,))
        if row is None:
            return None
        op, work, seq, text, digest, state, result, result_digest, recorded = row
        audit = sql.execute('''SELECT event_no,target_kind,target_ref,before_json,after_json,reason,evidence_ref,recorded_at
                              FROM audit_trail WHERE operation_id=?''',(op,))[0]
        try:
            plan = json.loads(text); body = json.loads(result)
            if (state != 'APPLIED' or _canonical(plan)!=text or _digest(text)!=digest or
                    _canonical(body)!=result or _digest(result)!=result_digest or op!=f'{work}-D{seq:03d}' or
                    body['work']!=work or body['operation_id']!=op or len(audit)!=1 or not recorded):
                raise ValueError
            a = audit[0]
            if a != (1,'WORKFLOW',work,_canonical(body['before']),_canonical(body['after']),
                     plan['action'],key,recorded):
                raise ValueError
        except (ValueError, TypeError, KeyError, IndexError):
            self._integrity_hold = True
            raise BoundaryError('WORKFLOW_EVIDENCE_MISMATCH') from None
        return text, body

    def history(self, key):
        self._guard(); _token(key,'CMD_')
        def action(sql):
            self._check(sql)
            found = self._historical(sql,key)
            return None if found is None else found[1]
        return self._db._run(action,read_only=True)

    def _command(self, key, action_name, args, transition, *, verify_final=None):
        self._guard(); _token(key,'CMD_')
        text = _canonical({'action':action_name,'args':args})
        existing = False
        order_mode = getattr(self, '_order_config', None) is not None
        def action(sql):
            nonlocal existing
            self._check(sql)
            if order_mode:
                # Recheck after reservation, under the actual write transaction.
                from .workflow_recovery import _validate_history
                _validate_history(self,sql)
            old = self._historical(sql,key)
            if old:
                if old[0]!=text:
                    raise BoundaryError('WORKFLOW_COMMAND_CONFLICT')
                existing = True
                return old[1]
            work, before = transition(sql)
            parts = parse_identifier(work)
            after = self._snapshot(sql,parts.account_code,parts.work_date.isoformat(),work)
            if 'previous' in before:
                previous = before['previous']['session'][0]
                after['previous'] = self._day_snapshot(sql, previous[1], previous[2])
            if 'order_domain' in after and not order_mode:
                from .order_workflow import validate_transition, validate_projection
                try:
                    validate_projection(sql)
                    validate_transition(json.loads(text), json.loads(_canonical(before)), json.loads(_canonical(after)), work)
                except (ValueError,TypeError,KeyError,IndexError,AttributeError) as exc:
                    raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH') from exc
            seq = sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
            op = f'{work}-D{seq:03d}'
            body = {'operation_id':op,'work':work,'before':before,'after':after}
            result = _canonical(body); now = _now()
            sql.execute('''INSERT INTO operation_registry(operation_id,work_code,step_key,sequence_no,operation_kind,plan_version,
                        plan_json,plan_sha256,state,registered_at,applied_at,result_json,result_sha256)
                        VALUES(?,?,?,?,'WORKFLOW_TRANSITION',1,?,?,'APPLIED',?,?,?,?)''',
                        (op,work,key,seq,text,_digest(text),now,now,result,_digest(result)))
            sql.execute('''INSERT INTO audit_trail(operation_id,event_no,target_kind,target_ref,before_json,after_json,reason,evidence_ref,recorded_at)
                        VALUES(?,1,'WORKFLOW',?,?,?,?,?,?)''',(op,work,_canonical(before),_canonical(after),action_name,key,now))
            if order_mode:
                # The existing global replay verifies ALL accounts, including
                # unchanged accounts, against the command ledger before COMMIT.
                _validate_history(self,sql)
            if verify_final is not None:
                verify_final(sql)
            return json.loads(result)
        result = self._db._run(action)
        if order_mode:
            from .workflow_recovery import _hold_confirmed_integrity
            _hold_confirmed_integrity(self,result.error)
        if result.state is DbState.UNKNOWN and self._db._commit_ticket is not None:
            self._pending_command=(key,text,self._db._commit_ticket,existing)
        return result

    def reconcile_command(self,key):
        """Single-use observation of an eligible COMMIT ACK loss; never replay.

        This is same-owner recovery only. It does not open an arbitrary path,
        grant restart authority or refresh an automatic write budget.
        """
        self._guard(); _token(key,'CMD_')
        pending=self._pending_command
        if (threading.get_ident()!=self._db._thread or pending is None or
                pending[0]!=key or pending[2] is not self._db._commit_ticket):
            raise BoundaryError('WORKFLOW_RECONCILIATION_BLOCKED')
        _,text,ticket,existing=pending
        prior,expected,rolled_back=ticket
        self._pending_command=None
        def observe(sql):
            self._check(sql)
            if sql.execute('PRAGMA quick_check')[0]!=[('ok',)] or sql.execute('PRAGMA foreign_key_check')[0]:
                raise BoundaryError('DB_INTEGRITY_CHECK_FAILED')
            if getattr(self,'_order_config',None) is not None:
                from .workflow_recovery import _validate_history
                _validate_history(self,sql)
            found=self._historical(sql,key)
            parts=parse_identifier(expected['work'])
            def snapshot(which):
                actual=self._snapshot(sql,parts.account_code,parts.work_date.isoformat(),expected['work'])
                if 'previous' in expected[which]:
                    previous=expected[which]['previous']['session'][0]
                    actual['previous']=self._day_snapshot(sql,previous[1],previous[2])
                return _canonical(actual)==_canonical(expected[which])
            if found==(text,expected) and (existing or (not rolled_back and snapshot('after'))):
                return ('APPLIED',expected)
            if found is None and rolled_back and not existing and snapshot('before'):
                return ('NOT_APPLIED',None)
            raise BoundaryError('RECONCILIATION_EVIDENCE_UNCONFIRMED')
        observation=self._db._run(observe,_reconcile_ticket=ticket)
        if not observation.ok:
            return WorkflowReconciliation(DbState.UNKNOWN,prior,observation)
        outcome,value=observation.value
        self._db._accept_reconciliation(observation)
        return WorkflowReconciliation(DbState(outcome),prior,observation,value)

    def _managed_schema6(self):
        from ._persistent_schema import _OpsBindingSchema6,_OpsBindingSchema7
        binding=getattr(self,'_persistent_binding',None)
        return type(binding) in (_OpsBindingSchema6,_OpsBindingSchema7) and self._ledger_owner() is not None

    def _same_day_continuity(self):
        return (getattr(getattr(self,'_persistent_binding',None),'business_schema_version',None)==5 and
                getattr(self,'_order_config',None) is not None and self._ledger_owner() is not None)

    @staticmethod
    def _continuity_admission(sql,account,day,kind,session,*,continuity=3):
        current=_one(sql,'SELECT state FROM work_sessions WHERE session=?',(session,))
        opens={r[0] for r in sql.execute("SELECT session FROM work_sessions WHERE account=? AND state='OPEN'",(account,))[0]}
        works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        runs=sql.execute('SELECT r.* FROM close_runs r JOIN work_executions w ON r.work=w.work WHERE w.account=?',(account,))[0]
        _cross_day_run_admission(account,day,kind,session,current,works,runs,opens,continuity=continuity)

    def _continuity_preflight(self,sql,args):
        account,day,kind=args['account'],args['day'],args['kind']
        session=make_session_code(account,date.fromisoformat(day))
        self._continuity_admission(sql,account,day,kind,session,continuity=args['continuity_contract'])
        if 'targets' in args and self._managed_schema6():
            from .order_workflow import projection,_schema6_close_cutoff,_coverage_order
            _schema6_close_cutoff(json.loads(_canonical(projection(sql,account,schema_version=6))),account,day,args['coverage_execution'],tuple(_coverage_order(sql,account)),args['targets'])
        elif 'targets' in args:
            from .order_workflow import projection,_start_close_cutoff,_coverage_order,_verified_safe_releases
            _start_close_cutoff(projection(sql,account),account,day,kind,args['targets'],args['coverage_execution'],_coverage_order(sql,account),close_contract=args.get('close_contract') in (2,3),
                release_proofs=_verified_safe_releases(sql,account) if args.get('continuity_contract')==3 else None)

    def begin(self, key, account, work_date, kind, *, query_scope_v2=None):
        if parse_identifier(account).kind is not IdentifierKind.ACCOUNT or type(work_date) is not date or not isinstance(kind,WorkKind):
            raise ValueError('INVALID_WORK_INPUT')
        day = work_date.isoformat(); session = make_session_code(account,work_date)
        grouped=self._managed_schema6()
        if grouped and kind is not WorkKind.Q: raise ValueError('ORDER_CYCLE_COMMAND_REQUIRED')
        if query_scope_v2 is not None:
            if not grouped or kind is not WorkKind.Q: raise ValueError('QUERY_SCOPE_V2_INVALID')
            from ._day_start_capture import _decode_query_scope_v2
            _decode_query_scope_v2(query_scope_v2,account)
        continuity=kind is WorkKind.Q and (self._same_day_continuity() or grouped)
        def transition(sql):
            return self._begin_transition(sql,account,day,kind,session,continuity=continuity,schema_version=6 if grouped else 4)
        return self._command(key,'BEGIN',{'account':account,'day':day,'kind':kind.value,**({'continuity_contract':3} if continuity else {}),**({'query_scope_v2':query_scope_v2} if query_scope_v2 is not None else {})},transition)

    def _begin_transition(self,sql,account,day,kind,session,*,close_contract=False,continuity=False,schema_version=4):
        if continuity:
            self._continuity_admission(sql,account,day,kind.value,session)
            current=_one(sql,'SELECT state FROM work_sessions WHERE session=?',(session,))
        else:
            if sql.execute('SELECT work FROM work_executions WHERE account=? AND day>?',(account,day))[0]:
                raise BoundaryError('WORK_DATE_REGRESSION')
            current = _one(sql,'SELECT state FROM work_sessions WHERE session=?',(session,))
            prior = _one(sql,"SELECT session FROM work_sessions WHERE account=? AND state='OPEN' AND session!=?",(account,session))
            if prior:
                raise BoundaryError('PREVIOUS_SESSION_RECONCILIATION_REQUIRED')
            if current and current[0]=='CLOSED':
                raise BoundaryError('SESSION_CLOSED')
            if kind is not WorkKind.Q and not current:
                raise BoundaryError('INITIAL_QUERY_REQUIRED')
            if _one(sql,"SELECT work FROM work_executions WHERE account=? AND state='RUNNING'",(account,)):
                raise BoundaryError('ACCOUNT_WORK_RUNNING')
            pending = sql.execute("SELECT work,kind,session FROM work_executions WHERE account=? AND state IN ('FAILED','PARTIAL')",(account,))[0]
            active_run = _one(sql,"SELECT work FROM close_runs WHERE session=? AND state='IN_PROGRESS'",(session,))
            # Internal Q only writes its own execution and never changes a Run.
            # Actual query/merge safety must be validated later by the adapter.
            independent_query = (kind is WorkKind.Q and current and active_run and
                                 pending == [(active_run[0],parse_identifier(active_run[0]).work_kind.value,session)])
            independent_partial = (getattr(self,'_order_config',None) is not None and (kind is WorkKind.P or (kind is WorkKind.F and close_contract))
                                   and current and not active_run and len(pending)==1
                                   and pending[0][1:] == ('Q',session))
            if pending and not (independent_query or independent_partial):
                raise BoundaryError('EXISTING_WORK_REQUIRES_RESUME')
            if active_run and not independent_query:
                raise BoundaryError('EXISTING_RUN_REQUIRES_RESUME')
        seq = sql.execute('SELECT COALESCE(MAX(seq),0)+1 FROM work_executions WHERE account=? AND day=? AND kind=?',(account,day,kind.value))[0][0][0]
        if not current and (kind is not WorkKind.Q or seq!=1):
            raise BoundaryError('INITIAL_QUERY_REQUIRES_RESUME')
        work = make_work_code(session,kind,seq)
        before = self._snapshot(sql,account,day,work,schema_version=schema_version)
        sql.execute('INSERT OR IGNORE INTO seller_accounts VALUES(?)',(account,))
        sql.execute('INSERT OR IGNORE INTO business_days VALUES(?)',(day,))
        sql.execute("INSERT INTO work_executions VALUES(?,?,?,?,?,?,'RUNNING',NULL)",(work,account,day,kind.value,seq,session if current else None))
        sql.execute("INSERT INTO execution_attempts VALUES(?,?,1,'RUNNING',NULL)",(make_execution_code(work,1),work))
        return work,before

    def _active(self,sql,execution,*,schema_version=4):
        parts = parse_identifier(execution)
        if parts.kind is not IdentifierKind.EXECUTION:
            raise ValueError('INVALID_EXECUTION')
        work = make_work_code(make_session_code(parts.account_code,parts.work_date),parts.work_kind,parts.work_no)
        row = _one(sql,'SELECT account,day,kind,session,state FROM work_executions WHERE work=?',(work,))
        attempt = _one(sql,'SELECT state FROM execution_attempts WHERE execution=? AND work=?',(execution,work))
        if not row or row[4]!='RUNNING' or attempt!=('RUNNING',):
            raise BoundaryError('EXECUTION_NOT_ACTIVE')
        return work,row,self._snapshot(sql,row[0],row[1],work,schema_version=schema_version)

    @staticmethod
    def _finish(sql, work, execution, state, evidence, *, work_state=None):
        if sql.execute("UPDATE execution_attempts SET state=?,evidence=? WHERE execution=? AND work=? AND state='RUNNING'",(state,evidence,execution,work))[1]!=1:
            raise BoundaryError('EXECUTION_NOT_ACTIVE')
        if sql.execute("UPDATE work_executions SET state=?,evidence=? WHERE work=? AND state='RUNNING'",(work_state if work_state is not None else state,evidence,work))[1]!=1:
            raise BoundaryError('WORK_NOT_ACTIVE')

    def _finish_schema6_query_candidate(self,sql,config,execution,evidence,capture,batch,groups,*,binding,prior_executions):
        """Shared schema6 Q row transition; no independent authority publication.

        Used by isolated candidate tests and by the existing managed command
        transaction. The caller owns the transaction and authority boundary.
        """
        from ._persistent_schema import _verify_ops_schema6_binding
        from .order_workflow import _apply_schema6_query_coverage
        _verify_ops_schema6_binding(sql,binding)
        _token(evidence,'EVIDENCE_')
        work,row,before=self._active(sql,execution,schema_version=6)
        account,day,kind,session,_=row
        if kind!='Q' or capture.account!=account or json.loads(capture.canonical)['acquisition_day']!=day:
            raise BoundaryError('NOT_QUERY')
        if session is None:
            if parse_identifier(work).work_no!=1:
                raise BoundaryError('INITIAL_QUERY_MISMATCH')
            session=make_session_code(account,date.fromisoformat(day))
            sql.execute("INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)",(session,account,day,evidence))
            sql.execute('UPDATE work_executions SET session=? WHERE work=?',(session,work))
        elif _one(sql,'SELECT state FROM work_sessions WHERE session=?',(session,))!=('OPEN',):
            raise BoundaryError('SESSION_CLOSED')
        expected=_apply_schema6_query_coverage(sql,config,account,execution,evidence,capture,batch,groups,
                                               binding=binding,prior_executions=prior_executions)
        self._finish(sql,work,execution,'SUCCEEDED' if expected.success else 'PARTIAL',evidence)
        return work,before,expected

    def _schema6_query_lifecycle_candidate(self,sql,action,*,binding,accounts,key,account=None,day=None,work=None,rollover_day=None):
        """Reuse normal Q BEGIN/RESUME in the isolated schema6 ledger.

        No production guard, authority or external calls. Caller rolls back
        the whole transaction on any failure.
        """
        from ._ledger_replay import _schema6_query_ledger_prefix,_append_event
        from .order_workflow import _schema6_coverage_prefix
        _token(key,'CMD_')
        if _one(sql,'SELECT 1 FROM operation_registry WHERE step_key=?',(key,)):
            raise BoundaryError('SCHEMA6_QUERY_LEDGER_DUPLICATE_KEY')
        prefix=_schema6_query_ledger_prefix(sql,binding,accounts)
        if rollover_day is not None and action!='RESUME': raise BoundaryError('ORDER_ROLLOVER_FACTS_REQUIRED')
        if action=='BEGIN':
            if account not in accounts or type(day) is not date:
                raise ValueError('INVALID_WORK_INPUT')
            day=day.isoformat(); args={'account':account,'day':day,'kind':'Q','continuity_contract':3}
            work,before=self._begin_transition(sql,account,day,WorkKind.Q,make_session_code(account,date.fromisoformat(day)),continuity=True,schema_version=6)
        elif action=='RESUME':
            p=parse_identifier(work)
            if p.kind is not IdentifierKind.WORK or p.work_kind not in (WorkKind.Q,WorkKind.P,WorkKind.F) or p.account_code not in accounts:
                raise ValueError('INVALID_WORK')
            account=p.account_code; day=p.work_date.isoformat(); args={'work':work,'continuity_contract':3}
            if p.work_kind is not WorkKind.Q:
                args['grouped_close_contract']=1
            if rollover_day is not None:
                if p.work_kind is WorkKind.Q or type(rollover_day) is not date or rollover_day<=p.work_date:
                    raise BoundaryError('ORDER_ROLLOVER_FACTS_REQUIRED')
                args['rollover_day']=rollover_day.isoformat()
            work,before=self._resume_transition(sql,work,args,schema_version=6)
        else:
            raise ValueError('SCHEMA6_QUERY_LEDGER_CONTRACT')
        details,_=_schema6_coverage_prefix(sql,account,prefix[account])
        after=self._snapshot(sql,account,day,work,schema_version=6)
        seq=sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
        body=_append_event(sql,binding,accounts,op=f'{work}-D{seq:03d}',work=work,key=key,seq=seq,
            plan_text=_canonical({'action':action,'args':args}),before=before,after=after,stamp=_now(),coverage_prior=details)
        _schema6_query_ledger_prefix(sql,binding,accounts)
        return body

    def _finish_schema6_query_ledger_candidate(self,sql,config,execution,evidence,capture,batch,groups,*,binding,accounts,key):
        """Candidate Q completion with existing registry/audit in one transaction.

        Caller owns rollback. Prior coverage order is derived from the actual
        Ledger, not supplied by the caller. No public command guard, terminal
        publication, authority, or backup/restore eligibility is conferred.
        """
        from dataclasses import asdict
        from ._ledger_replay import _schema6_query_ledger_prefix,_append_event
        from ._day_start_capture import _exact_batch_v2
        from .order_workflow import _schema6_coverage_prefix
        _token(key,'CMD_')
        if config.input_limit_version!=2:
            raise BoundaryError('SCHEMA6_QUERY_LEDGER_PROFILE_REQUIRED')
        if _one(sql,'SELECT 1 FROM operation_registry WHERE step_key=?',(key,)):
            raise BoundaryError('SCHEMA6_QUERY_LEDGER_DUPLICATE_KEY')
        work,row,_=self._active(sql,execution,schema_version=6)
        account,day,_,_,_=row
        prior=_schema6_query_ledger_prefix(sql,binding,accounts)[account]
        details,_=_schema6_coverage_prefix(sql,account,prior)
        exact=_exact_batch_v2(capture,batch)
        args={'execution':execution,'evidence':evidence,'observed_count':len(exact['observations']),
              'batch':exact,'config':config.intent,'capture_v2':json.loads(capture.canonical),
              'capture_sha256':capture.sha256,'groups':[asdict(g) for g in groups]}
        plan_text=_canonical({'action':'FINISH_QUERY_CYCLE','args':args})
        work,before,result=self._finish_schema6_query_candidate(sql,config,execution,evidence,capture,batch,groups,binding=binding,prior_executions=prior)
        after=self._snapshot(sql,account,day,work,schema_version=6)
        seq=sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
        body=_append_event(sql,binding,accounts,op=f'{work}-D{seq:03d}',work=work,key=key,seq=seq,
            plan_text=plan_text,before=before,after=after,stamp=_now(),coverage_prior=details)
        if _schema6_query_ledger_prefix(sql,binding,accounts)[account]!=prior+(execution,):
            raise BoundaryError('SCHEMA6_QUERY_LEDGER_CURRENT_MISMATCH')
        self._schema6_rollover_prior_candidates(sql,config,account,day,execution,evidence,binding=binding,accounts=accounts,key=key,history=prior+(execution,))
        self._schema6_close_prior_candidates(sql,account,day,execution,evidence,binding=binding,accounts=accounts,key=key,history=prior+(execution,))
        return body,result

    def _schema6_rollover_prior_candidates(self,sql,config,account,day,execution,evidence,*,binding,accounts,key,history):
        """Automatically dispose only fully confirmed prior mock Run residuals.

        No new lookup/capture, no external writes. Unknown or unsupported
        releases stay owned. The caller owns the entire Q transaction.
        """
        from .order_workflow import _schema6_rollover_releases,_verified_dispositions,_schema6_release_facts
        rows=sql.execute("SELECT work,day FROM work_executions WHERE account=? AND day<? AND kind IN ('P','F') AND state IN ('PARTIAL','FAILED') ORDER BY day,work",(account,day))[0]
        for work,old in rows:
            before=json.loads(_canonical(self._snapshot(sql,account,old,work,schema_version=6)))
            targets=_schema6_rollover_releases(before,work,history,_verified_dispositions(sql,work),day)
            if not targets: continue
            # Preflight the existing planner, not a new packing algorithm.
            # An unsupported replan must not prevent today's Q from finishing.
            if self._schema6_release_plans(config,account,before['order_domain'],day,execution,history,work,targets) is None: continue
            resumed=self._schema6_query_lifecycle_candidate(sql,'RESUME',binding=binding,accounts=accounts,
                key='CMD_DR6_'+_digest(_canonical([key,work]))[:40].upper(),work=work,rollover_day=date.fromisoformat(day))
            self._finish_schema6_close_ledger_candidate(sql,config,resumed['after']['attempts'][-1][0],evidence,(),execution,
                binding=binding,accounts=accounts,key='CMD_DF6_'+_digest(_canonical([key,work]))[:40].upper(),release_targets=targets,rollover_day=date.fromisoformat(day))

    def _schema6_close_prior_candidates(self,sql,account,day,execution,evidence,*,binding,accounts,key,history):
        # Existing CLOSE_PRIOR_SESSION lifecycle, automatically after the
        # current Q. No separate employee command; caller owns transaction.
        from .order_workflow import projection,_schema6_prior_session_eligible,_schema6_prior_query_handoff_eligible,_schema6_coverage_prefix
        from ._ledger_replay import _append_event,_schema6_query_ledger_prefix
        sessions=sql.execute('SELECT * FROM work_sessions WHERE account=? ORDER BY day',(account,))[0]
        works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        revisions=sql.execute('SELECT r.* FROM run_scope_revisions r JOIN work_executions w ON r.work=w.work WHERE w.account=?',(account,))[0]
        domain=json.loads(_canonical(projection(sql,account,schema_version=6)))
        details,_=_schema6_coverage_prefix(sql,account,history)
        changed=False
        requests=sql.execute('SELECT * FROM request_attempts')[0]
        for row in works:
            work=row[0]; old=row[2]
            if old>=day or not _schema6_prior_query_handoff_eligible(domain,work,history,works,requests): continue
            before=self._snapshot(sql,account,old,work,schema_version=6)
            if sql.execute("UPDATE work_executions SET state='ROLLED_OVER' WHERE work=? AND state='PARTIAL'",(work,))[1]!=1:
                raise BoundaryError('QUERY_HANDOFF_NOT_ELIGIBLE')
            after=self._snapshot(sql,account,old,work,schema_version=6)
            seq=sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
            auto_key='CMD_DSQ6_'+_digest(_canonical([key,work]))[:40].upper()
            _append_event(sql,binding,accounts,op=f'{work}-D{seq:03d}',work=work,key=auto_key,seq=seq,
                plan_text=_canonical({'action':'HANDOFF_QUERY_SCOPE','args':self._handoff_args(work,key)}),before=before,after=after,stamp=_now(),coverage_prior=details)
            changed=True
        if changed: works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        for session in sessions:
            old=session[2]
            if old>=day or not _schema6_prior_session_eligible(domain,account,old,history,works,sessions,revisions): continue
            work=make_work_code(session[0],WorkKind.Q,1)
            before=self._snapshot(sql,account,old,work,schema_version=6)
            if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,session[0]))[1]!=1:
                raise BoundaryError('PRIOR_SESSION_NOT_ELIGIBLE')
            after=self._snapshot(sql,account,old,work,schema_version=6)
            seq=sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
            auto_key='CMD_DS6_'+_digest(_canonical([key,work]))[:40].upper()
            _append_event(sql,binding,accounts,op=f'{work}-D{seq:03d}',work=work,key=auto_key,seq=seq,
                plan_text=_canonical({'action':'CLOSE_PRIOR_SESSION','args':self._close_prior_args(work,execution,evidence)}),before=before,after=after,stamp=_now(),coverage_prior=details)
            changed=True
        if changed: _schema6_query_ledger_prefix(sql,binding,accounts)

    def finish_query(self,key,execution,evidence,observed_count,*,batch=None):
        if getattr(self,'_ledger_owner',lambda:None)() is not None:
            return self._finish_query(key,execution,evidence,observed_count,batch=batch,cycle=True,legacy_query=True)
        return self._finish_query(key,execution,evidence,observed_count,batch=batch,cycle=False)

    def finish_query_cycle(self,key,execution,evidence,observed_count,*,batch=None,capture_v2=None,capture_v3=None,capture_sha256=None,groups=None):
        # Explicit new wire action; keep old receipts and semantics intact.
        if getattr(self,'_ledger_command_guard',None) is None or getattr(self,'_order_config',None) is None:
            raise BoundaryError('ORDER_CYCLE_V2_REQUIRED')
        if self._managed_schema6():
            from dataclasses import asdict
            from ._day_start_capture import _decode_managed_capture,_exact_managed_batch
            from .order_resolution import DeliveryComposition
            from .order_workflow import _coverage_order
            if (capture_v2 is None)==(capture_v3 is None) or type(capture_v2 if capture_v3 is None else capture_v3) is not dict or type(groups) is not tuple or any(type(g) is not DeliveryComposition for g in groups):
                raise ValueError('SCHEMA6_QUERY_LEDGER_CONTRACT')
            field='capture_v3' if capture_v3 is not None else 'capture_v2'
            capture=_decode_managed_capture({field:capture_v3 if capture_v3 is not None else capture_v2,'capture_sha256':capture_sha256})
            _exact_managed_batch(capture,batch)
            if type(observed_count) is not int or observed_count!=len(batch['observations']):
                raise ValueError('INVALID_OBSERVED_COUNT')
            account=parse_identifier(execution).account_code
            config=self._order_config; binding=self._persistent_binding
            args=dict(execution=execution,evidence=evidence,observed_count=observed_count,batch=batch,config=config.intent,
                      capture_sha256=capture.sha256,groups=json.loads(_canonical([asdict(g) for g in groups])))
            args[field]=json.loads(capture.canonical)
            def transition(sql):
                from ._day_start_capture import _query_start_scopes_v2,_require_query_start_scopes_v2
                try:
                    _require_query_start_scopes_v2(capture,execution.rsplit('-',1)[0],_query_start_scopes_v2(sql,account),tuple(_coverage_order(sql,account)))
                except ValueError as exc: raise BoundaryError(str(exc)) from exc
                work,before,_=self._finish_schema6_query_candidate(sql,config,execution,evidence,capture,batch,groups,binding=binding,prior_executions=tuple(_coverage_order(sql,account)))
                return work,before
            return self._command(key,'FINISH_QUERY_CYCLE',args,transition)
        if capture_v2 is not None or capture_v3 is not None or capture_sha256 is not None or groups is not None: raise ValueError('SCHEMA6_QUERY_LEDGER_CONTRACT')
        return self._finish_query(key,execution,evidence,observed_count,batch=batch,cycle=True)

    def finish_day_start_query(self,key,execution,evidence,observed_count,*,batch,capture,capture_sha256,as_of,capture_command=None,reuse_confirmed=False,expand_scope=False,prior_scope=False,retire_scope=False):
        """Private synthetic Profile2 capture-bound query with actual acquisition day."""
        from datetime import datetime
        from ._day_start_capture import _capture_from_payload, _exact_batch
        config=getattr(self,'_order_config',None)
        if (getattr(self,'_ledger_command_guard',None) is None or config is None or config.input_limit_version!=2):
            raise BoundaryError('DAY_START_PROFILE2_REQUIRED')
        c=_capture_from_payload(capture,capture_sha256)
        p=parse_identifier(execution)
        c.require_current_day(p.account_code,c.acquisition_day,as_of=datetime.fromisoformat(as_of))
        if c.acquisition_day < p.work_date:
            raise ValueError("CAPTURE_DAY_OR_ACCOUNT_MISMATCH")
        from .order_workflow import batch_payload
        extra=batch_payload(config,batch,p.account_code)
        _exact_batch(c,json.loads(_canonical(extra['batch'])))
        if capture_command is not None: _token(capture_command,'CMD_')
        if type(reuse_confirmed) is not bool or (reuse_confirmed and capture_command is None):
            raise ValueError('CAPTURE_REUSE_REFERENCE_REQUIRED')
        if type(expand_scope) is not bool:
            raise ValueError('CAPTURE_SCOPE_CONTRACT_INVALID')
        if type(prior_scope) is not bool or (prior_scope and (not expand_scope or c.acquisition_day<=p.work_date)):
            raise ValueError('CAPTURE_PRIOR_SCOPE_CONTRACT_INVALID')
        if type(retire_scope) is not bool or (retire_scope and (not self._same_day_continuity() or
                not expand_scope or prior_scope or capture_command is not None)):
            raise ValueError('CAPTURE_RETIREMENT_CONTRACT_INVALID')
        return self._finish_query(key,execution,evidence,observed_count,batch=batch,cycle=True,
            capture_binding=dict(capture=capture if capture_command is None else None,
                                 capture_sha256=capture_sha256,capture_command=capture_command,
                                 **({"capture_reuse_contract":1} if reuse_confirmed else {}),
                                 **({"scope_union_contract":1} if expand_scope else {}),
                                 **({"prior_scope_contract":1} if prior_scope else {}),
                                 **({"retirement_contract":2} if retire_scope else {}),
                                 **({"acquisition_day":c.acquisition_day.isoformat()} if c.acquisition_day != p.work_date else {})))

    def day_start_switch(self,key,account,work_date,previous_session,evidence,*,batch,capture,capture_sha256,as_of,capture_command):
        """Profile2 atomic normal prior closure + today Q01, same capture.

        Only a previously applied actual-current capture may be referenced.
        No automatic external dispatch or alteration of unresolved Run ownership.
        """
        from datetime import datetime
        from ._day_start_capture import _capture_from_payload,_exact_batch,_switch_preflight
        from .order_workflow import batch_payload,apply_query,verify_query_evidence
        config=getattr(self,'_order_config',None)
        if config is None or config.input_limit_version!=2 or getattr(self,'_ledger_owner',lambda:None)() is None:
            raise BoundaryError('DAY_START_PROFILE2_REQUIRED')
        c=_capture_from_payload(capture,capture_sha256)
        c.require_current_day(account,work_date,as_of=datetime.fromisoformat(as_of))
        _token(evidence,'EVIDENCE_'); _token(capture_command,'CMD_')
        session=make_session_code(account,work_date); day=work_date.isoformat()
        prior=parse_identifier(previous_session)
        if prior.kind is not IdentifierKind.SESSION or prior.account_code!=account or prior.work_date>=work_date:
            raise ValueError('DAY_START_SWITCH_IDENTITY')
        work=make_work_code(session,WorkKind.Q,1); execution=make_execution_code(work,1)
        extra=batch_payload(config,batch,account)
        _exact_batch(c,json.loads(_canonical(extra['batch'])))
        args=dict(execution=execution,previous_session=previous_session,evidence=evidence,
                  observed_count=len(set(batch.observations)),**extra,capture=None,capture_sha256=capture_sha256,
                  capture_command=capture_command,capture_reuse_contract=1,switch_scope_contract=1)
        expected=None
        def transition(sql):
            nonlocal expected
            old=_switch_preflight(sql,json.loads(_canonical(args)))
            before=self._snapshot(sql,account,day,work); before['previous_session']=old
            if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,previous_session))[1]!=1:
                raise BoundaryError('DAY_START_PRIOR_UNRESOLVED')
            actual,_=self._begin_transition(sql,account,day,WorkKind.Q,session)
            if actual!=work: raise BoundaryError('DAY_START_SWITCH_IDENTITY')
            sql.execute("INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)",(session,account,day,evidence))
            sql.execute('UPDATE work_executions SET session=? WHERE work=?',(session,work))
            expected=apply_query(sql,config,account,execution,evidence,batch,cycle=True,capture_reuse=True)
            self._finish(sql,work,execution,'SUCCEEDED' if expected.success else 'PARTIAL',evidence)
            return work,before
        def verify(sql):
            verify_query_evidence(sql,account,execution,expected)
        return self._command(key,'DAY_START_SWITCH',args,transition,verify_final=verify)

    def _initial_query_continuity(self,sql,work,account,day,args,before):
        if before['session'] and not self._same_day_continuity(): return
        marker=sql.execute("SELECT json_extract(plan_json,'$.args.continuity_contract') FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='BEGIN'",(work,))[0]
        marker=marker[0][0] if marker else None
        prior_q=sql.execute("SELECT work FROM work_executions WHERE account=? AND day<? AND kind='Q' AND state IN ('FAILED','PARTIAL')",(account,day))[0]
        if marker==3 and prior_q:
            from ._day_start_capture import _require_handoff_root
            try: _require_handoff_root(args,day)
            except ValueError as exc: raise BoundaryError(str(exc)) from exc
            return
        if before['session']: return
        prior=sql.execute("SELECT day FROM work_sessions WHERE account=? AND state='OPEN' AND day!=?",(account,day))[0]
        if not prior: return
        if (not self._same_day_continuity() or any(r[0]>=day for r in prior) or
                not sql.execute("SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='BEGIN' AND json_extract(plan_json,'$.args.continuity_contract') IN (2,3)",(work,))[0]):
            raise BoundaryError('PREVIOUS_SESSION_RECONCILIATION_REQUIRED')
        from ._day_start_capture import _applied_roots
        _cross_day_query_scope(account,day,args['batch']['expected_items'],before['order_domain'],_applied_roots(sql,account),[r[0] for r in prior])

    def _finish_query(self,key,execution,evidence,observed_count,*,batch,cycle,legacy_query=False,capture_binding=None):
        _token(evidence,'EVIDENCE_')
        if type(observed_count) is not int or not 0<=observed_count<2**63:
            raise ValueError('INVALID_SYNTHETIC_COUNT')
        config = getattr(self,'_order_config',None)
        extra = {}
        if config is not None:
            from .order_workflow import batch_payload, apply_query, verify_query_evidence
            extra = batch_payload(config,batch,parse_identifier(execution).account_code)
            if observed_count != len(set(batch.observations)):
                raise ValueError('ORDER_OBSERVED_COUNT_MISMATCH')
        elif batch is not None:
            raise ValueError('ORDER_CONFIG_REQUIRED')
        if capture_binding is not None:
            extra.update(capture_binding)
        args={'execution':execution,'evidence':evidence,'observed_count':observed_count,**extra}
        expected = None
        def transition(sql):
            nonlocal expected
            work,row,before = self._active(sql,execution)
            account,day,kind,session,_ = row
            if kind!='Q':
                raise BoundaryError('NOT_QUERY')
            if capture_binding is not None:
                from ._day_start_capture import _applied_roots,_validate_binding
                from .order_workflow import _coverage_order
                try:
                    _validate_binding(json.loads(_canonical(args)),_applied_roots(sql,account),
                                      before['order_domain'],_coverage_order(sql,account))
                except ValueError as exc:
                    raise BoundaryError(str(exc)) from exc
            self._initial_query_continuity(sql,work,account,day,args,before)
            if session is None:
                if parse_identifier(work).work_no!=1:
                    raise BoundaryError('INITIAL_QUERY_MISMATCH')
                session = make_session_code(account,date.fromisoformat(day))
                sql.execute("INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)",(session,account,day,evidence))
                sql.execute('UPDATE work_executions SET session=? WHERE work=?',(session,work))
            if config is not None:
                retirement=()
                if args.get('retirement_contract') in (1,2):
                    from ._day_start_capture import _terminal_retirement_candidates
                    retirement=_terminal_retirement_candidates(account,before['order_domain'],args['capture']['expected_items'])
                expected = apply_query(sql,config,account,execution,evidence,batch,cycle=cycle,retirement=retirement,
                                       acquisition_day=(capture_binding or {}).get("acquisition_day"),
                                       capture_reuse=(capture_binding or {}).get("capture_reuse_contract")==1,
                                       expand_scope=(capture_binding or {}).get("scope_union_contract")==1)
            success = expected.success if expected is not None else True
            self._finish(sql,work,execution,'SUCCEEDED' if success else 'PARTIAL',evidence)
            return work,before
        def verify_final(sql):
            verify_query_evidence(sql,parse_identifier(execution).account_code,execution,expected)
        return self._command(key,'FINISH_DAY_START_QUERY' if capture_binding is not None else ('FINISH_QUERY_CYCLE' if cycle else 'FINISH_QUERY'),args,transition,
                             verify_final=verify_final if config is not None else None,
                             **({'legacy_query':True} if legacy_query else {}))

    def _handoff_preflight(self,sql,work,successor_command,*,contract=None):
        from ._day_start_capture import _handoff_facts,_handoff_query_prefix
        from .order_workflow import _coverage_order
        p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
        if self._managed_schema6():
            from .order_workflow import _schema6_prior_query_handoff_eligible
            from ._day_start_capture import _query_start_scopes_v2
            before=self._snapshot(sql,account,day,work,schema_version=6)
            history=_coverage_order(sql,account)
            if self._persistent_binding.business_schema_version==7 and account.startswith('NV'):
                from ._channel_provenance import pending_naver_discoveries
                if pending_naver_discoveries(sql,self._artifacts).get(work):
                    raise BoundaryError('QUERY_HANDOFF_NOT_ELIGIBLE')
            if self._persistent_binding.business_schema_version==7 and account.startswith('CP'):
                from ._channel_provenance import pending_coupang_discoveries
                if pending_coupang_discoveries(sql,self._artifacts).get(work):
                    raise BoundaryError('QUERY_HANDOFF_NOT_ELIGIBLE')
            latest=sql.execute("SELECT r.step_key FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.state='APPLIED' AND r.work_code=? AND a.reason='FINISH_QUERY_CYCLE' ORDER BY a.audit_id DESC LIMIT 1",(history[-1].rsplit('-',1)[0],))[0] if history else []
            if latest!=[(successor_command,)] or not _schema6_prior_query_handoff_eligible(json.loads(_canonical(before['order_domain'])),work,history,sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0],sql.execute('SELECT * FROM request_attempts')[0],starts=_query_start_scopes_v2(sql,account),raw_contract=contract):
                raise BoundaryError('QUERY_HANDOFF_NOT_ELIGIBLE')
            return before
        before=self._snapshot(sql,account,day,work)
        successor=sql.execute("SELECT r.plan_json,a.audit_id FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.step_key=? AND r.state='APPLIED'",(successor_command,))[0]
        old_index=sql.execute("SELECT COALESCE(MAX(a.audit_id),0) FROM operation_registry r JOIN audit_trail a ON a.operation_id=r.operation_id WHERE r.work_code=?",(work,))[0][0][0]
        works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        raws=sql.execute('SELECT r.* FROM request_attempts r JOIN execution_attempts e ON e.execution=r.execution WHERE e.work=?',(work,))[0]
        try:
            begin,events=_handoff_query_prefix(sql,account,work,before['order_domain']) if contract==2 else (None,())
            _handoff_facts(before,work,json.loads(successor[0][0]) if successor else None,
                successor[0][1] if successor else 0,old_index,_coverage_order(sql,account),works,raws,
                contract=contract,begin_index=begin,query_events=events)
        except ValueError as exc: raise BoundaryError(str(exc)) from exc
        return before

    def _handoff_args(self,work,successor_command,*,raw_bearing=False):
        args={'work':work,'successor_command':successor_command}
        if raw_bearing: args['handoff_contract']=3 if self._managed_schema6() else 2
        return args

    @staticmethod
    def _close_prior_args(work,coverage_execution,evidence):
        return {'work':work,'coverage_execution':coverage_execution,'evidence':evidence,'continuity_contract':3}

    @staticmethod
    def _pause_args(execution,evidence,*,failed=False):
        return {'execution':execution,'evidence':evidence,'failed':failed}

    def _housekeeping_plan(self,action,*args,**kwargs):
        # Pure plan creation, not admission or a write path. The actual
        # managed command uses these same builders and repeats admission.
        builders={'resume':self._resume_args,'finish_close_cycle':self._finish_close_cycle_args,
                  'handoff_query_scope':self._handoff_args,'close_prior_session':self._close_prior_args,
                  'pause':self._pause_args}
        return _canonical({'action':action.upper(),'args':builders[action](*args,**kwargs)})

    def handoff_query_scope(self,key,work,successor_command):
        if not (self._same_day_continuity() or self._managed_schema6()): raise ValueError('QUERY_HANDOFF_SCHEMA5_REQUIRED')
        if parse_identifier(work).kind is not IdentifierKind.WORK: raise ValueError('INVALID_WORK')
        _token(successor_command,'CMD_')
        args=self._ledger_owner()._handoff_plan_args(key,work,successor_command)
        def transition(sql):
            before=self._handoff_preflight(sql,work,successor_command,contract=args.get('handoff_contract'))
            row=before['work'][0]
            if sql.execute("UPDATE work_executions SET state='ROLLED_OVER' WHERE work=? AND account=? AND kind='Q' AND state=?",(work,row[1],row[6]))[1]!=1:
                raise BoundaryError('QUERY_HANDOFF_NOT_ELIGIBLE')
            return work,before
        return self._command(key,'HANDOFF_QUERY_SCOPE',args,transition)

    def close_prior_session(self,key,work,coverage_execution,evidence):
        """Close only an existing, independently resolved prior Session."""
        if not (self._same_day_continuity() or self._managed_schema6()): raise ValueError('QUERY_HANDOFF_SCHEMA5_REQUIRED')
        p=parse_identifier(work); q=parse_identifier(coverage_execution)
        if p.kind is not IdentifierKind.WORK or q.kind is not IdentifierKind.EXECUTION:
            raise ValueError('INVALID_WORK')
        _token(evidence,'EVIDENCE_')
        args=self._close_prior_args(work,coverage_execution,evidence)
        def transition(sql):
            before=self._snapshot(sql,p.account_code,p.work_date.isoformat(),work,schema_version=6 if self._managed_schema6() else 4)
            if sql._verified_close_scope(work) is not True: raise BoundaryError('PRIOR_SESSION_NOT_ELIGIBLE')
            if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",
                           (evidence,before['session'][0][0]))[1]!=1:
                raise BoundaryError('PRIOR_SESSION_NOT_ELIGIBLE')
            return work,before
        return self._command(key,'CLOSE_PRIOR_SESSION',args,transition)

    def pause(self,key,execution,evidence,*,failed=False):
        _token(evidence,'EVIDENCE_')
        if type(failed) is not bool:
            raise ValueError('INVALID_FAILURE_FLAG')
        def transition(sql):
            work,row,before = self._active(sql,execution,schema_version=6 if self._managed_schema6() else 4)
            self._finish(sql,work,execution,'FAILED' if failed else 'PARTIAL',evidence)
            return work,before
        return self._command(key,'PAUSE',self._pause_args(execution,evidence,failed=failed),transition)

    def _cross_day_resume_preflight(self,sql,work,actual_day,*,close_contract,continuity=2,scope_contract=False):
        p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
        works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        if not any(w[2]>day for w in works): return False
        if actual_day is None: raise BoundaryError('NEWER_DAY_WORK_EXISTS')
        from .order_workflow import _coverage_order,_verified_dispositions
        before=json.loads(_canonical(self._snapshot(sql,account,day,work)))
        if (not sql.execute("SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='START_CLOSE'",(work,))[0] or
                not _cross_day_resume_facts(before,work,_coverage_order(sql,account),works,actual_day,close_contract=close_contract,continuity=continuity,dispositions=_verified_dispositions(sql,work) if scope_contract else None)):
            raise BoundaryError('QUERY_REQUIRES_RESUME')
        return True

    def _resume_continuity_preflight(self,sql,args):
        work=args['work']; p=parse_identifier(work); account=p.account_code; day=p.work_date.isoformat()
        actual_day=args.get('rollover_day'); close_contract=args.get('close_contract')==2
        marker=args.get('continuity_contract',2)
        scope_contract=args.get("scope_contract")==1
        cross=self._cross_day_resume_preflight(sql,work,actual_day,close_contract=close_contract,continuity=marker,scope_contract=scope_contract)
        if marker!=3: return
        works=sql.execute('SELECT * FROM work_executions WHERE account=?',(account,))[0]
        row=next((w for w in works if w[0]==work),None)
        if row is None or row[6] not in ('FAILED','PARTIAL'): raise BoundaryError('WORK_NOT_RESUMABLE')
        if any(w[6]=='RUNNING' for w in works): raise BoundaryError('ACCOUNT_WORK_RUNNING')
        if cross or p.work_kind is WorkKind.Q: return
        if not (actual_day is not None or any(w[3]=='Q' and w[6] not in ('SUCCEEDED','ROLLED_OVER') for w in works)): return
        from .order_workflow import _coverage_order,_verified_safe_releases,_verified_dispositions
        before=json.loads(_canonical(self._snapshot(sql,account,day,work)))
        atomic_start=bool(sql.execute("SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='START_CLOSE'",(work,))[0])
        if not _same_day_resume_facts(before,work,_coverage_order(sql,account),works,atomic_start=atomic_start,
                close_contract=close_contract,rollover_day=actual_day,continuity=marker,release_proofs=_verified_safe_releases(sql,account) if marker==3 else None,dispositions=_verified_dispositions(sql,work) if scope_contract and atomic_start else None):
            raise BoundaryError('QUERY_REQUIRES_RESUME')

    def _resume_args(self,work,*,rollover_day=None,query_scope_v2=None):
        if self._managed_schema6():
            p=parse_identifier(work)
            if p.kind is not IdentifierKind.WORK or (rollover_day is not None and (type(rollover_day) is not date or rollover_day<=p.work_date or p.work_kind is WorkKind.Q)):
                raise ValueError('SCHEMA6_RESUME_CONTRACT')
            if query_scope_v2 is not None:
                if p.work_kind is not WorkKind.Q: raise ValueError('QUERY_SCOPE_V2_INVALID')
                from ._day_start_capture import _decode_query_scope_v2
                _decode_query_scope_v2(query_scope_v2,p.account_code)
            return dict(work=work,continuity_contract=3,**({'query_scope_v2':query_scope_v2} if query_scope_v2 is not None else {}),**({'grouped_close_contract':1} if p.work_kind is not WorkKind.Q else {}),**({'rollover_day':rollover_day.isoformat()} if rollover_day is not None else {}))
        if query_scope_v2 is not None: raise ValueError('QUERY_SCOPE_V2_INVALID')
        if parse_identifier(work).kind is not IdentifierKind.WORK:
            raise ValueError('INVALID_WORK')
        config=getattr(self,'_order_config',None)
        common_final=(parse_identifier(work).work_kind is WorkKind.F and config is not None and config.input_limit_version==2 and getattr(self,'_ledger_owner',lambda:None)() is not None)
        if rollover_day is not None:
            p=parse_identifier(work)
            if (type(rollover_day) is not date or rollover_day<=p.work_date or p.work_kind not in (WorkKind.P,WorkKind.F) or
                    config is None or config.input_limit_version!=2 or getattr(self,'_ledger_owner',lambda:None)() is None):
                raise ValueError('ORDER_ROLLOVER_FACTS_REQUIRED')
        actual_day=None if rollover_day is None else rollover_day.isoformat()
        continuity=3 if self._same_day_continuity() else 2
        cross=actual_day is not None and self._same_day_continuity()
        scope_contract=continuity==3 and config.input_limit_version==2 and parse_identifier(work).work_kind in (WorkKind.P,WorkKind.F)
        return {'work':work,**({'close_contract':2} if common_final else {}),**({'rollover_day':actual_day} if actual_day is not None else {}),**({'cross_day_contract':1} if cross else {}),**({'continuity_contract':3} if continuity==3 else {}),**({'scope_contract':1} if scope_contract else {})}

    def resume(self,key,work,*,rollover_day=None,query_scope_v2=None):
        if self._managed_schema6():
            args=self._resume_args(work,rollover_day=rollover_day,query_scope_v2=query_scope_v2)
            return self._command(key,'RESUME',args,lambda sql:self._resume_transition(sql,work,args,schema_version=6))
        args=self._resume_args(work,rollover_day=rollover_day,query_scope_v2=query_scope_v2)
        return self._command(key,'RESUME',args,lambda sql:self._resume_transition(sql,work,args))

    def _resume_transition(self,sql,work,args,*,schema_version=4):
        common_final=args.get("close_contract")==2
        actual_day=args.get("rollover_day")
        continuity=args.get("continuity_contract",2)
        cross=args.get("cross_day_contract")==1
        scope_contract=args.get("scope_contract")==1
        row = _one(sql,'SELECT account,day,state FROM work_executions WHERE work=?',(work,))
        if not row or row[2] not in ('FAILED','PARTIAL'):
            raise BoundaryError('WORK_NOT_RESUMABLE')
        newer=bool(sql.execute('SELECT work FROM work_executions WHERE account=? AND day>?',(row[0],row[1]))[0])
        cross_resume=cross and self._cross_day_resume_preflight(sql,work,actual_day,close_contract=common_final,continuity=continuity,scope_contract=scope_contract)
        if schema_version==6 and actual_day is not None:
            cross_resume=(newer and not sql.execute('SELECT work FROM work_executions WHERE account=? AND day>?',(row[0],actual_day))[0])
        if newer and not cross_resume:
            raise BoundaryError('NEWER_DAY_WORK_EXISTS')
        if _one(sql,"SELECT work FROM work_executions WHERE account=? AND state='RUNNING'",(row[0],)):
            raise BoundaryError('ACCOUNT_WORK_RUNNING')
        before = self._snapshot(sql,row[0],row[1],work,schema_version=schema_version)
        if schema_version==6 and parse_identifier(work).work_kind is not WorkKind.Q:
            from .order_workflow import _coverage_order,_verified_dispositions,_schema6_mock_resume_facts,_schema6_rollover_releases
            history=_coverage_order(sql,row[0]); done=_verified_dispositions(sql,work)
            eligible=(_schema6_rollover_releases(before,work,history,done,actual_day,allow_partial=self._managed_schema6()) if actual_day is not None and cross_resume else
                      _schema6_mock_resume_facts(before,work,history,done) if actual_day is None else False)
            if not eligible:
                raise BoundaryError('ORDER_SCOPE_UNRESOLVED')
        elif not cross_resume and parse_identifier(work).work_kind is not WorkKind.Q:
            from .order_workflow import _coverage_order,_verified_safe_releases,_verified_dispositions
            works=sql.execute('SELECT * FROM work_executions WHERE account=?',(row[0],))[0]
            pending=any(w[3]=='Q' and w[6] not in ('SUCCEEDED','ROLLED_OVER') for w in works)
            if pending or actual_day is not None:
                atomic_start=(getattr(self,'_ledger_owner',lambda:None)() is not None and
                    bool(sql.execute("SELECT 1 FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='START_CLOSE'",(work,))[0]))
                if not atomic_start or not _same_day_resume_facts(json.loads(_canonical(before)),work,_coverage_order(sql,row[0]),works,
                        atomic_start=atomic_start,close_contract=common_final,rollover_day=actual_day,continuity=continuity,release_proofs=_verified_safe_releases(sql,row[0]) if continuity==3 else None,dispositions=_verified_dispositions(sql,work) if scope_contract and atomic_start else None):
                    raise BoundaryError('QUERY_REQUIRES_RESUME')
        seq = sql.execute('SELECT MAX(seq)+1 FROM execution_attempts WHERE work=?',(work,))[0][0][0]
        sql.execute("UPDATE work_executions SET state='RUNNING',evidence=NULL WHERE work=?",(work,))
        sql.execute("INSERT INTO execution_attempts VALUES(?,?,?,'RUNNING',NULL)",(make_execution_code(work,seq),work,seq))
        return work,before

    def freeze(self,key,execution,targets,evidence):
        _token(evidence,'EVIDENCE_')
        if type(targets) not in (tuple,list) or not targets or len(set(targets))!=len(targets):
            raise ValueError('INVALID_SYNTHETIC_SCOPE')
        scope = { _token(t,'TARGET_'):'ELIGIBLE' for t in targets }
        config = getattr(self,'_order_config',None)
        def transition(sql):
            return self._freeze_transition(sql,execution,scope,evidence,config)
        return self._command(key,'FREEZE',{'execution':execution,'scope':scope,'evidence':evidence,**({'config':config.intent} if config is not None else {})},transition)

    def _freeze_transition(self,sql,execution,scope,evidence,config,*,binding=None):
        work,row,before = self._active(sql,execution,schema_version=6 if binding is not None else 4)
        if row[2] not in ('P','F') or not row[3] or before['run']:
            raise BoundaryError('FREEZE_NOT_ALLOWED')
        seq = sql.execute('SELECT COALESCE(MAX(seq),0)+1 FROM close_runs WHERE session=?',(row[3],))[0][0][0]
        sql.execute("INSERT INTO close_runs VALUES(?,?,?,'IN_PROGRESS',?,NULL)",(work,row[3],seq,evidence))
        sql.execute('INSERT INTO run_scope_revisions VALUES(?,1,?,?)',(work,_canonical(scope),evidence))
        if config is not None:
            from .order_workflow import freeze_orders
            freeze_orders(sql,config,row[0],work,scope,**({'binding':binding} if binding is not None else {}))
        return work,before

    def start_close(self,key,account,work_date,kind,targets,coverage_execution,evidence):
        """B1: one synthetic V2 managed APPLY for P/F start and freeze.

        No real dispatch. New V2 close entry uses this atomic command.
        """
        if getattr(self,'_ledger_owner',lambda:None)() is None:
            raise ValueError('V2_START_CLOSE_REQUIRED')
        if (parse_identifier(account).kind is not IdentifierKind.ACCOUNT or type(work_date) is not date
                or type(kind) is not WorkKind or kind not in (WorkKind.P,WorkKind.F)):
            raise ValueError('INVALID_WORK_INPUT')
        _token(evidence,'EVIDENCE_')
        from .order_workflow import _start_close_cutoff, _coverage_order, _session_close_eligible, _verified_safe_releases
        p=parse_identifier(coverage_execution)
        if p.kind is not IdentifierKind.EXECUTION or p.work_kind is not WorkKind.Q or p.account_code!=account or p.work_date!=work_date:
            raise ValueError('INVALID_CLOSE_COVERAGE')
        if type(targets) not in (tuple,list) or any(type(t) is not str for t in targets) or len(set(targets))!=len(targets):
            raise ValueError('INVALID_SYNTHETIC_SCOPE')
        targets=tuple(sorted(_token(t,'TARGET_') for t in targets))
        scope=dict.fromkeys(targets,'ELIGIBLE')
        day=work_date.isoformat(); session=make_session_code(account,work_date)
        config=self._order_config
        if self._managed_schema6():
            from .order_workflow import _coverage_order
            args=dict(account=account,day=day,kind=kind.value,targets=list(targets),coverage_execution=coverage_execution,evidence=evidence,config=config.intent,continuity_contract=3,grouped_close_contract=1)
            return self._command(key,'START_CLOSE',args,lambda sql:self._start_schema6_close_transition(sql,config,account,work_date,kind,targets,coverage_execution,evidence,binding=self._persistent_binding,prefix=tuple(_coverage_order(sql,account))))
        common_final=kind is WorkKind.F and config.input_limit_version==2
        continuity=self._same_day_continuity()
        scoped=common_final and continuity
        def transition(sql):
            from .order_workflow import projection
            domain=projection(sql,account)
            if config.limits.deliveries is not None and len(targets)>config.limits.deliveries:
                raise BoundaryError('ORDER_SCOPE_LIMIT')
            history=_coverage_order(sql,account)
            initial=_start_close_cutoff(domain,account,day,kind.value,targets,coverage_execution,history,close_contract=common_final,
                release_proofs=_verified_safe_releases(sql,account) if continuity else None)
            work,before=self._begin_transition(sql,account,day,kind,session,close_contract=common_final,continuity=continuity)
            execution=make_execution_code(work,1)
            if targets:
                self._freeze_transition(sql,execution,scope,evidence,config)
            else:
                # No shipment is dispatched. Existing account rows are kept.
                blocked,frozen=False,()
                if scoped: blocked,frozen=sql._verified_close_scope(None)
                elif common_final: blocked=bool(sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,work))[0])
                if kind is WorkKind.F and (not common_final or _session_close_eligible(json.loads(_canonical(domain)),account,day,coverage_execution,history,initial=initial,other_unresolved=blocked,prior_frozen=frozen,release_proofs=_verified_safe_releases(sql,account) if scoped else None)):
                    if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,session))[1]!=1:
                        raise BoundaryError('SESSION_NOT_OPEN')
                self._finish(sql,work,execution,'SUCCEEDED',evidence)
            return work,before
        return self._command(key,'START_CLOSE',{'account':account,'day':day,'kind':kind.value,
            'targets':list(targets),'coverage_execution':coverage_execution,'evidence':evidence,'config':config.intent,**({'close_contract':3 if scoped else 2} if common_final else {}),**({'continuity_contract':3} if continuity else {})},transition)

    def revise(self,key,execution,expected_revision,scope,evidence):
        _token(evidence,'EVIDENCE_')
        if type(expected_revision) is not int or expected_revision<1 or type(scope) is not dict or not scope:
            raise ValueError('INVALID_SCOPE_REVISION')
        scope = dict(scope)
        for target,state in scope.items():
            _token(target,'TARGET_')
            if state not in ('ELIGIBLE','HELD','EXCLUDED'):
                raise ValueError('INVALID_SCOPE_STATE')
        def transition(sql):
            work,row,before = self._active(sql,execution)
            if not before['run'] or before['run'][0][3]!='IN_PROGRESS':
                raise BoundaryError('RUN_NOT_ACTIVE')
            revisions = before['revisions']
            if revisions[-1][1]!=expected_revision or set(json.loads(revisions[0][2]))!=set(scope):
                raise BoundaryError('SCOPE_REVISION_CONFLICT')
            sql.execute('INSERT INTO run_scope_revisions VALUES(?,?,?,?)',(work,expected_revision+1,_canonical(scope),evidence))
            if getattr(self,'_order_config',None) is not None:
                from .order_workflow import revise_orders
                revise_orders(sql,row[0],work,expected_revision,scope)
            return work,before
        return self._command(key,'REVISE',{'execution':execution,'expected_revision':expected_revision,'scope':scope,'evidence':evidence},transition)

    def finish_close(self,key,execution,evidence,*,empty=False,mock_boxes=None):
        _token(evidence,'EVIDENCE_')
        if type(empty) is not bool:
            raise ValueError('INVALID_EMPTY_FLAG')
        config = getattr(self,'_order_config',None)
        extra = {}
        if config is not None:
            from .order_workflow import box_payload, close_orders
            parts = parse_identifier(execution)
            work = make_work_code(make_session_code(parts.account_code,parts.work_date),parts.work_kind,parts.work_no)
            extra = {'mock_boxes':box_payload(config,mock_boxes,parts.account_code,work)}
        elif mock_boxes is not None:
            raise ValueError('ORDER_CONFIG_REQUIRED')
        def transition(sql):
            work,row,before = self._active(sql,execution)
            account,day,kind,session,_ = row
            if kind not in ('P','F') or not session:
                raise BoundaryError('NOT_CLOSE')
            run = before['run']
            if empty:
                if run:
                    raise BoundaryError('EXISTING_RUN_CANNOT_BE_EMPTY')
            else:
                if not run or run[0][3]!='IN_PROGRESS':
                    raise BoundaryError('RUN_NOT_ACTIVE')
                if 'HELD' in json.loads(before['revisions'][-1][2]).values():
                    raise BoundaryError('UNRESOLVED_SCOPE')
                sql.execute("UPDATE close_runs SET state='COMPLETED',close_evidence=? WHERE work=?",(evidence,work))
            if config is not None:
                close_orders(sql,config,account,work,kind,evidence,mock_boxes,empty)
            if kind=='F':
                if sql.execute("SELECT work FROM close_runs WHERE session=? AND state='IN_PROGRESS'",(session,))[0] or sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,work))[0]:
                    raise BoundaryError('UNRESOLVED_WORK')
                if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,session))[1]!=1:
                    raise BoundaryError('SESSION_NOT_OPEN')
            self._finish(sql,work,execution,'SUCCEEDED',evidence)
            return work,before
        return self._command(key,'FINISH_CLOSE',{'execution':execution,'evidence':evidence,'empty':empty,**extra},transition)

    @staticmethod
    def _cross_day_finish_binding(sql,work,args):
        rows=sql.execute("SELECT plan_json FROM operation_registry WHERE work_code=? AND json_extract(plan_json,'$.action')='RESUME' ORDER BY sequence_no DESC LIMIT 1",(work,))[0]
        previous=json.loads(rows[0][0])['args'] if rows else {}
        if previous.get('cross_day_contract')!=1 or previous.get('rollover_day')!=args['rollover_day']:
            raise BoundaryError('ORDER_ROLLOVER_FACTS_REQUIRED')

    def _finish_close_cycle_args(self,execution,evidence,*,mock_boxes,resolutions,coverage_execution,rollover_day=None):
        if self._managed_schema6():
            from .order_workflow import box_payload
            p=parse_identifier(execution); account=p.account_code
            work=make_work_code(make_session_code(account,p.work_date),p.work_kind,p.work_no)
            if type(resolutions) is not dict or (rollover_day is not None and (type(rollover_day) is not date or rollover_day<=p.work_date)):
                raise ValueError('SCHEMA6_CLOSE_LEDGER_CONTRACT')
            return dict(execution=execution,evidence=evidence,mock_boxes=box_payload(self._order_config,mock_boxes,account,work),resolutions=resolutions,coverage_execution=coverage_execution,config=self._order_config.intent,grouped_close_contract=1,**({'rollover_day':rollover_day.isoformat()} if rollover_day is not None else {}))
        """B2a synthetic dispositions. No actual shipping or external no-effect claim."""
        if getattr(self,'_ledger_owner',lambda:None)() is None:
            raise ValueError('ORDER_CYCLE_V2_REQUIRED')
        _token(evidence,'EVIDENCE_')
        from .order_workflow import box_payload
        p=parse_identifier(execution)
        if p.kind is not IdentifierKind.EXECUTION or p.work_kind not in (WorkKind.P,WorkKind.F):
            raise ValueError('INVALID_EXECUTION')
        work=make_work_code(make_session_code(p.account_code,p.work_date),p.work_kind,p.work_no)
        config=self._order_config
        q=parse_identifier(coverage_execution)
        cross=(self._same_day_continuity() and type(rollover_day) is date and rollover_day>p.work_date and q.work_date==rollover_day)
        if q.kind is not IdentifierKind.EXECUTION or q.work_kind is not WorkKind.Q or q.account_code!=p.account_code or (q.work_date!=p.work_date and not cross):
            raise ValueError('ORDER_CLOSE_COVERAGE_INVALID')
        if type(resolutions) is not dict or not resolutions or (config.limits.deliveries is not None and len(resolutions)>config.limits.deliveries):
            raise ValueError('INVALID_CLOSE_RESOLUTION')
        for target,res in resolutions.items():
            _token(target,'TARGET_')
            if (type(res) is not dict or set(res)!={'disposition','occurrence'} or
                    res['disposition'] not in ('MOCK_COMPLETED','EXCLUDED','SAFE_UNSHIPPED') or
                    type(res['occurrence']) is not list or len(res['occurrence'])!=3 or
                    any(type(v) is not str or not v for v in res['occurrence']) or res['occurrence'][0]!=p.account_code):
                raise ValueError('INVALID_CLOSE_RESOLUTION')
        args={'execution':execution,'evidence':evidence,'mock_boxes':box_payload(config,mock_boxes,p.account_code,work),
              'resolutions':resolutions,'coverage_execution':coverage_execution,'config':config.intent}
        if rollover_day is not None:
            if (config.input_limit_version!=2 or type(rollover_day) is not date or rollover_day<=p.work_date or
                    args['mock_boxes'] or any(r['disposition'] not in ('EXCLUDED','SAFE_UNSHIPPED') for r in resolutions.values())):
                raise ValueError('ORDER_ROLLOVER_FACTS_REQUIRED')
            args['rollover_day']=rollover_day.isoformat()
        if cross: args['cross_day_contract']=1
        common_final=p.work_kind is WorkKind.F and config.input_limit_version==2
        scoped=common_final and rollover_day is None and self._same_day_continuity()
        if common_final: args['close_contract']=3 if scoped else 2
        if self._same_day_continuity() and config.input_limit_version==2: args['scope_contract']=1
        return args

    def _finish_close_lifecycle(self,sql,current,execution,evidence,account,session,*,partial,close_session,rollover_day=None,scoped=False,other_unresolved=False):
        if partial:
            self._finish(sql,current,execution,'PARTIAL',evidence)
            return
        if rollover_day is not None:
            if sql.execute("UPDATE close_runs SET state='ROLLED_OVER',close_evidence=? WHERE work=? AND state='IN_PROGRESS'",(evidence,current))[1]!=1:
                raise BoundaryError('RUN_NOT_ACTIVE')
        else:
            sql.execute("UPDATE close_runs SET state='COMPLETED',close_evidence=? WHERE work=?",(evidence,current))
        if close_session:
            if sql.execute("SELECT work FROM close_runs WHERE session=? AND state='IN_PROGRESS'",(session,))[0] or (other_unresolved if scoped else sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,current))[0]):
                raise BoundaryError('UNRESOLVED_WORK')
            if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,session))[1]!=1:
                raise BoundaryError('SESSION_NOT_OPEN')
        self._finish(sql,current,execution,'SUCCEEDED',evidence,work_state='ROLLED_OVER' if rollover_day is not None else None)

    def _start_schema6_close_transition(self,sql,config,account,day,kind,targets,coverage_execution,evidence,*,binding,prefix):
        """Shared START_CLOSE row transition; caller owns command validation and transaction."""
        from .order_workflow import projection,_schema6_close_cutoff,_schema6_session_close_eligible
        day_text=day.isoformat()
        domain=json.loads(_canonical(projection(sql,account,schema_version=6)))
        _,ships,_,_,_=_schema6_close_cutoff(domain,account,day_text,coverage_execution,prefix,targets)
        if not targets and any(sh[4]=='OPEN' for sh in ships.values()): raise BoundaryError('ORDER_SCOPE_CONFLICT')
        work,before=self._begin_transition(sql,account,day_text,kind,make_session_code(account,day),continuity=True,schema_version=6)
        execution=make_execution_code(work,1)
        if targets:
            self._freeze_transition(sql,execution,dict.fromkeys(targets,'ELIGIBLE'),evidence,config,binding=binding)
        else:
            blocked=bool(sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,work))[0])
            if kind is WorkKind.F and _schema6_session_close_eligible(domain,account,day_text,coverage_execution,prefix,other_unresolved=blocked):
                if sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'",(evidence,make_session_code(account,day)))[1]!=1: raise BoundaryError('SESSION_NOT_OPEN')
            self._finish(sql,work,execution,'SUCCEEDED',evidence)
        return work,before

    def _start_schema6_close_ledger_candidate(self,sql,config,account,day,kind,targets,coverage_execution,evidence,*,binding,accounts,key):
        """Same-day candidate START_CLOSE; no production guard or authority."""
        from ._ledger_replay import _schema6_query_ledger_prefix,_append_event
        from .order_workflow import projection,_schema6_close_cutoff,_schema6_session_close_eligible,_schema6_coverage_prefix
        _token(key,'CMD_'); _token(evidence,'EVIDENCE_')
        if config.input_limit_version!=2 or account not in accounts or type(day) is not date or kind not in (WorkKind.P,WorkKind.F):
            raise ValueError('INVALID_WORK_INPUT')
        if type(targets) not in (tuple,list) or len(set(targets))!=len(targets): raise ValueError('INVALID_SYNTHETIC_SCOPE')
        targets=tuple(sorted(_token(t,'TARGET_') for t in targets)); day_text=day.isoformat()
        if config.limits.deliveries is not None and len(targets)>config.limits.deliveries: raise BoundaryError('ORDER_SCOPE_LIMIT')
        if _one(sql,'SELECT 1 FROM operation_registry WHERE step_key=?',(key,)): raise BoundaryError('SCHEMA6_QUERY_LEDGER_DUPLICATE_KEY')
        prefix=_schema6_query_ledger_prefix(sql,binding,accounts)[account]
        work,before=self._start_schema6_close_transition(sql,config,account,day,kind,targets,coverage_execution,evidence,binding=binding,prefix=prefix)
        args={'account':account,'day':day_text,'kind':kind.value,'targets':list(targets),'coverage_execution':coverage_execution,'evidence':evidence,'config':config.intent,'continuity_contract':3,'grouped_close_contract':1}
        details,_=_schema6_coverage_prefix(sql,account,prefix)
        after=self._snapshot(sql,account,day_text,work,schema_version=6)
        body=_append_event(sql,binding,accounts,op=f'{work}-D001',work=work,key=key,seq=1,plan_text=_canonical({'action':'START_CLOSE','args':args}),before=before,after=after,stamp=_now(),coverage_prior=details)
        _schema6_query_ledger_prefix(sql,binding,accounts)
        return body

    @staticmethod
    def _schema6_release_plans(config,account,domain,day,coverage_execution,prefix,work,targets,*,planner=None,allow_partial=False):
        from .order_workflow import _schema6_release_facts,_grouped_plan_evidence,plan_cohort,DeliveryComposition
        ships={r[1]:r for r in domain['shipments']}; replan=[]; groups=[]; observations=[]
        for t in sorted(targets):
            facts=_schema6_release_facts(domain,account,day,coverage_execution,prefix,t,work)
            if facts is None: return None
            disposition,lines=facts
            if disposition=='SAFE_UNSHIPPED':
                sh=ships[t]; replan.append(t); observations.extend(o for o,_ in lines)
                groups.append(DeliveryComposition(account,sh[2],sh[3],tuple(o.item_key for o,_ in lines),True,'HANJIN'))
        if not replan: return {}
        # Live FINISH still requires every selected target to plan successfully.
        # The existing verified historical read may preselect individual eligible
        # targets, without granting mutation authority or relaxing the live check.
        from ._claim_stage_context import domain_context_index
        contexts=domain_context_index(domain)
        cohort=(plan_cohort(config.repository,account,tuple(observations),(),contract_id=config.contract_id,limits=config.limits,delivery_groups=tuple(groups),claim_context=contexts)
                if planner is None else planner(tuple(observations),tuple(groups),claim_context=contexts) if contexts else planner(tuple(observations),tuple(groups)))
        if cohort.status!='CANDIDATES': return None
        plans={}
        for t,c in zip(replan,cohort.candidates,strict=True):
            if c.status!='PLANNED' or c.packing is None:
                if allow_partial: continue
                return None
            packed=_grouped_plan_evidence(cohort,c)
            if json.loads(packed)['master']['revision_id']<json.loads(ships[t][6])['master']['revision_id']:
                if allow_partial: continue
                return None
            plans[t]=packed
        return plans

    def _finish_schema6_close_transition(self,sql,config,execution,evidence,boxes,coverage_execution,*,binding,prefix,release_targets=(),rollover_day=None):
        """Shared FINISH_CLOSE_CYCLE row transition; exact resolutions returned for intent comparison."""
        from .order_workflow import projection,_schema6_close_cutoff,_schema6_session_close_eligible,_complete_schema6_mock_rows,_observation,box_payload,_schema6_mock_residual,_verified_dispositions,_schema6_release_facts,_schema6_rollover_releases
        work,row,before=self._active(sql,execution,schema_version=6); account,day,kind,session,_=row
        if kind not in ('P','F') or not before['run'] or not before['revisions']: raise BoundaryError('RUN_NOT_ACTIVE')
        prior_dispositions=_verified_dispositions(sql,work)
        residual=_schema6_mock_residual(before,work,prior_dispositions)
        fact_day=day if rollover_day is None else rollover_day.isoformat()
        if rollover_day is not None:
            eligible=_schema6_rollover_releases(before,work,prefix,prior_dispositions,fact_day,allow_partial=self._managed_schema6())
            if boxes or not release_targets or not set(release_targets)<=set(eligible) or (not self._managed_schema6() and tuple(sorted(release_targets))!=eligible):
                raise BoundaryError('ORDER_ROLLOVER_FACTS_REQUIRED')
        payload=box_payload(config,boxes,account,work)
        targets=tuple(sorted({b.target for b in boxes}))
        if (type(release_targets) is not tuple or len(set(release_targets))!=len(release_targets) or
                set(targets)&set(release_targets) or not (set(targets)|set(release_targets)) or
                not (set(targets)|set(release_targets))<=residual): raise BoundaryError('ORDER_SCOPE_CONFLICT')
        _,ships,members,items,_=_schema6_close_cutoff(before['order_domain'],account,fact_day,coverage_execution,prefix,targets,work=work)
        resolutions={t:{'disposition':'MOCK_COMPLETED','occurrences':[list(_observation(items[al[2]][4]).occurrence) for al in sorted(members[t],key=lambda al:al[2])]} for t in targets}
        releases={}
        for t in sorted(release_targets):
            facts=_schema6_release_facts(before['order_domain'],account,fact_day,coverage_execution,prefix,t,work)
            if facts is None: raise BoundaryError('ORDER_SAFE_RELEASE_UNCONFIRMED')
            disposition,lines=facts; releases[t]=(disposition,lines)
            resolutions[t]={'disposition':disposition,'occurrences':[list(o.occurrence) for o,_ in lines]}
        plans=self._schema6_release_plans(config,account,before['order_domain'],fact_day,coverage_execution,prefix,work,release_targets)
        if plans is None: raise BoundaryError('ORDER_SAFE_UNSHIPPED_PLAN_UNSUPPORTED')
        if targets: _complete_schema6_mock_rows(sql,config,account,work,evidence,boxes,targets,binding=binding)
        for t,(disposition,lines) in releases.items():
            if disposition=='EXTERNAL_RECONCILED':
                from .order_workflow import _EXTERNAL_RECONCILED
                state,reason,packed='RECONCILE',_EXTERNAL_RECONCILED,None
                if sql.execute("UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=? AND run_work=? AND (state='FROZEN_HELD' OR (? AND state='FROZEN'))",(state,reason,packed,account,t,work,int(rollover_day is not None)))[1]!=1:
                    raise BoundaryError('ORDER_SCOPE_CONFLICT')
                continue
            for o,qty in lines:
                text=_canonical(asdict(o))
                sql.execute('UPDATE order_items SET latest_json=?,confirmed_json=? WHERE account=? AND item_key=?',(text,text,account,o.item_key))
                sql.execute('UPDATE shipment_items SET quantity=? WHERE account=? AND target=? AND item_key=?',(qty,account,t,o.item_key))
            state,reason,packed=('EXCLUDED','CANCELLED',None) if disposition=='EXCLUDED' else ('OPEN','PLANNED',plans[t])
            if sql.execute("UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=? AND run_work=? AND (state='FROZEN_HELD' OR (? AND state='FROZEN'))",(state,reason,packed,account,t,work,int(rollover_day is not None)))[1]!=1:
                raise BoundaryError('ORDER_SCOPE_CONFLICT')
        blocked=bool(sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,work))[0])
        domain=json.loads(_canonical(projection(sql,account,schema_version=6)))
        partial=bool(residual-set(resolutions))
        safe_released={t for t,v in prior_dispositions.items() if v=='SAFE_UNSHIPPED'}|set(plans)
        can_close=rollover_day is None and not partial and kind=='F' and _schema6_session_close_eligible(domain,account,day,coverage_execution,prefix,other_unresolved=blocked,safe_released=safe_released)
        self._finish_close_lifecycle(sql,work,execution,evidence,account,session,partial=partial,close_session=can_close,rollover_day=rollover_day)
        args={'execution':execution,'evidence':evidence,'mock_boxes':payload,'resolutions':resolutions,'coverage_execution':coverage_execution,'config':config.intent,'grouped_close_contract':1}
        if rollover_day is not None: args['rollover_day']=fact_day
        return work,before,args

    def _finish_schema6_close_ledger_candidate(self,sql,config,execution,evidence,boxes,coverage_execution,*,binding,accounts,key,release_targets=(),rollover_day=None):
        """Same-day selected mock dispositions; residual stays in the original Run."""
        from ._ledger_replay import _schema6_query_ledger_prefix,_append_event
        from .order_workflow import projection,_schema6_close_cutoff,_schema6_session_close_eligible,_schema6_coverage_prefix,_complete_schema6_mock_rows,_observation,box_payload,_schema6_mock_residual,_verified_dispositions,_schema6_release_facts,_schema6_rollover_releases
        _token(key,'CMD_'); _token(evidence,'EVIDENCE_')
        if config.input_limit_version!=2: raise BoundaryError('SCHEMA6_QUERY_LEDGER_PROFILE_REQUIRED')
        if _one(sql,'SELECT 1 FROM operation_registry WHERE step_key=?',(key,)): raise BoundaryError('SCHEMA6_QUERY_LEDGER_DUPLICATE_KEY')
        work,row,before=self._active(sql,execution,schema_version=6); account,day,kind,session,_=row
        prefix=_schema6_query_ledger_prefix(sql,binding,accounts)[account]
        work,before,args=self._finish_schema6_close_transition(sql,config,execution,evidence,boxes,coverage_execution,binding=binding,prefix=prefix,release_targets=release_targets,rollover_day=rollover_day)
        details,_=_schema6_coverage_prefix(sql,account,prefix)
        after=self._snapshot(sql,account,day,work,schema_version=6)
        seq=sql.execute('SELECT COALESCE(MAX(sequence_no),0)+1 FROM operation_registry WHERE work_code=?',(work,))[0][0][0]
        body=_append_event(sql,binding,accounts,op=f'{work}-D{seq:03d}',work=work,key=key,seq=seq,plan_text=_canonical({'action':'FINISH_CLOSE_CYCLE','args':args}),before=before,after=after,stamp=_now(),coverage_prior=details)
        _schema6_query_ledger_prefix(sql,binding,accounts)
        return body

    def finish_close_cycle(self,key,execution,evidence,*,mock_boxes,resolutions,coverage_execution,rollover_day=None):
        if self._managed_schema6():
            from .order_workflow import box_payload,_coverage_order
            p=parse_identifier(execution); account=p.account_code
            work=make_work_code(make_session_code(account,p.work_date),p.work_kind,p.work_no)
            config=self._order_config
            args=self._finish_close_cycle_args(execution,evidence,mock_boxes=mock_boxes,resolutions=resolutions,coverage_execution=coverage_execution,rollover_day=rollover_day)
            release_targets=tuple(sorted(t for t,r in resolutions.items() if r['disposition'] in ('EXCLUDED','SAFE_UNSHIPPED','EXTERNAL_RECONCILED')))
            def transition(sql):
                current,before,actual=self._finish_schema6_close_transition(sql,config,execution,evidence,mock_boxes,coverage_execution,binding=self._persistent_binding,prefix=tuple(_coverage_order(sql,account)),release_targets=release_targets,rollover_day=rollover_day)
                if _canonical(actual)!=_canonical(args): raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
                return current,before
            return self._command(key,'FINISH_CLOSE_CYCLE',args,transition)
        from .order_workflow import close_orders_cycle,_verified_safe_releases
        args=self._finish_close_cycle_args(execution,evidence,mock_boxes=mock_boxes,resolutions=resolutions,coverage_execution=coverage_execution,rollover_day=rollover_day)
        p=parse_identifier(execution)
        work=make_work_code(make_session_code(p.account_code,p.work_date),p.work_kind,p.work_no)
        config=self._order_config
        cross=args.get("cross_day_contract")==1
        common_final=args.get("close_contract") in (2,3)
        scoped=args.get("close_contract")==3
        expected=None
        def transition(sql):
            nonlocal expected
            current,row,before=self._active(sql,execution)
            account,day,kind,session,_=row
            if cross: self._cross_day_finish_binding(sql,current,args)
            initial=None; other_unresolved=False; frozen=()
            if common_final:
                initial=sql._verified_close_start(current)
                if scoped: other_unresolved,frozen=sql._verified_close_scope(current)
                else: other_unresolved=bool(sql.execute("SELECT work FROM work_executions WHERE account=? AND work!=? AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,current))[0])
            expected=close_orders_cycle(sql,config,account,current,before,args,initial=initial,other_unresolved=other_unresolved,prior_frozen=frozen,release_proofs=_verified_safe_releases(sql,account) if scoped or args.get('scope_contract')==1 else None)
            self._finish_close_lifecycle(sql,current,execution,evidence,account,session,
                partial=expected['work'][0][6]=='PARTIAL',close_session=expected['session'][0][3]=='CLOSED',
                rollover_day=rollover_day,scoped=scoped,other_unresolved=other_unresolved)
            return current,before
        def verify(sql):
            if json.loads(_canonical(self._snapshot(sql,p.account_code,p.work_date.isoformat(),work)))!=expected:
                raise BoundaryError('ORDER_DOMAIN_EVIDENCE_MISMATCH')
        return self._command(key,'FINISH_CLOSE_CYCLE',args,transition,verify_final=verify)

    @classmethod
    def _day_snapshot(cls, sql, account, day):
        session = sql.execute('SELECT * FROM work_sessions WHERE account=? AND day=?',(account,day))[0]
        works = sql.execute('SELECT work FROM work_executions WHERE account=? AND day=? ORDER BY work',(account,day))[0]
        return {'session': session, 'works': {w: cls._snapshot(sql,account,day,w) for w, in works}}

    def rollover_view(self, account):
        """Read-only prior-day scope and digest for the synthetic evidence provider."""
        self._guard()
        if parse_identifier(account).kind is not IdentifierKind.ACCOUNT:
            raise ValueError('INVALID_ACCOUNT')
        def action(sql):
            self._check(sql)
            previous = _one(sql,"SELECT day FROM work_sessions WHERE account=? AND state='OPEN'",(account,))
            if previous is None:
                raise BoundaryError('PREVIOUS_SESSION_REQUIRED')
            snapshot = self._day_snapshot(sql,account,previous[0])
            return {'snapshot':snapshot,'digest':_digest(_canonical(snapshot))}
        return self._db._run(action,read_only=True)

    def begin_rollover(self,key,account,work_date):
        """Allocate today's Q01 without prematurely closing yesterday's Session."""
        if parse_identifier(account).kind is not IdentifierKind.ACCOUNT or type(work_date) is not date:
            raise ValueError('INVALID_WORK_INPUT')
        day=work_date.isoformat(); work=make_work_code(make_session_code(account,work_date),WorkKind.Q,1)
        def transition(sql):
            prior = _one(sql,"SELECT day FROM work_sessions WHERE account=? AND state='OPEN'",(account,))
            if prior is None or prior[0]>=day:
                raise BoundaryError('PREVIOUS_SESSION_REQUIRED')
            if sql.execute("SELECT work FROM work_executions WHERE account=? AND (state='RUNNING' OR day>=?)",(account,day))[0]:
                raise BoundaryError('EXISTING_WORK_REQUIRES_RESUME')
            # Old paused/failed work may exist; no active execution may be displaced.
            before=self._snapshot(sql,account,day,work)
            sql.execute('INSERT OR IGNORE INTO business_days VALUES(?)',(day,))
            sql.execute("INSERT INTO work_executions VALUES(?,?,?,'Q',1,NULL,'RUNNING',NULL)",(work,account,day))
            sql.execute("INSERT INTO execution_attempts VALUES(?,?,1,'RUNNING',NULL)",(make_execution_code(work,1),work))
            return work,before
        return self._command(key,'BEGIN_ROLLOVER',{'account':account,'day':day},transition)

    def finish_rollover(self,key,execution,previous_digest,reconciliation_evidence,initial_evidence,observed_count,resolutions):
        """Apply confirmed synthetic reconciliation plus today's initial query atomically.

        No real channel semantics. A resolution contains an evidence token and
        exact per-target outcomes for each unresolved prior work; no inference
        from a missing row, status or count. The caller is trusted synthetic code.
        """
        _token(reconciliation_evidence,'EVIDENCE_'); _token(initial_evidence,'EVIDENCE_')
        if type(previous_digest) is not str or not re.fullmatch(r'[a-f0-9]{64}',previous_digest):
            raise ValueError('INVALID_PREVIOUS_DIGEST')
        if type(observed_count) is not int or not 0<=observed_count<2**63 or type(resolutions) is not dict:
            raise ValueError('INVALID_ROLLOVER_INPUT')
        clean={}
        for w,r in resolutions.items():
            if parse_identifier(w).kind is not IdentifierKind.WORK or type(r) is not dict or set(r)!={'evidence','targets'} or type(r['targets']) is not dict:
                raise ValueError('INVALID_RESOLUTION')
            _token(r['evidence'],'EVIDENCE_')
            for target,outcome in r['targets'].items():
                _token(target,'TARGET_')
                if outcome not in ('EXCLUDED','CARRIED_FORWARD','EXTERNALLY_RESOLVED'):
                    raise ValueError('INVALID_TARGET_OUTCOME')
            clean[w]={'evidence':r['evidence'],'targets':dict(r['targets'])}
        def transition(sql):
            work,row,before=self._active(sql,execution)
            account,day,kind,session,_=row
            if kind!='Q' or session is not None or parse_identifier(work).work_no!=1:
                raise BoundaryError('ROLLOVER_REQUIRES_INITIAL_QUERY')
            prior=_one(sql,"SELECT session,day FROM work_sessions WHERE account=? AND state='OPEN'",(account,))
            if prior is None or prior[1]>=day:
                raise BoundaryError('PREVIOUS_SESSION_REQUIRED')
            snapshot=self._day_snapshot(sql,account,prior[1])
            if _digest(_canonical(snapshot))!=previous_digest:
                raise BoundaryError('PREVIOUS_SCOPE_CHANGED')
            pending={w:s for w,s in snapshot['works'].items() if s['work'][0][6]!='SUCCEEDED'}
            if set(pending)!=set(clean) or any(s['work'][0][6] not in ('FAILED','PARTIAL') for s in pending.values()):
                raise BoundaryError('UNRESOLVED_PREVIOUS_WORK')
            # Do not bypass an unresolved work from a different day.
            if sql.execute("SELECT work FROM work_executions WHERE account=? AND day NOT IN (?,?) AND state NOT IN ('SUCCEEDED','ROLLED_OVER')",(account,prior[1],day))[0]:
                raise BoundaryError('UNRESOLVED_PREVIOUS_WORK')
            before['previous']=snapshot
            for w,s in pending.items():
                r=clean[w]
                expected=set(json.loads(s['revisions'][-1][2])) if s['revisions'] else set()
                if set(r['targets'])!=expected or (s['run'] and s['run'][0][3]!='IN_PROGRESS'):
                    raise BoundaryError('UNRESOLVED_PREVIOUS_SCOPE')
                if s['run']:
                    sql.execute("UPDATE close_runs SET state='ROLLED_OVER',close_evidence=? WHERE work=?",(r['evidence'],w))
                sql.execute("UPDATE work_executions SET state='ROLLED_OVER',evidence=? WHERE work=?",(r['evidence'],w))
            if sql.execute("SELECT work FROM close_runs WHERE session=? AND state='IN_PROGRESS'",(prior[0],))[0]:
                raise BoundaryError('UNRESOLVED_PREVIOUS_SCOPE')
            sql.execute("UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=?",(reconciliation_evidence,prior[0]))
            session=make_session_code(account,date.fromisoformat(day))
            sql.execute("INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)",(session,account,day,initial_evidence))
            sql.execute('UPDATE work_executions SET session=? WHERE work=?',(session,work))
            self._finish(sql,work,execution,'SUCCEEDED',initial_evidence)
            return work,before
        return self._command(key,'FINISH_ROLLOVER',{'execution':execution,'previous_digest':previous_digest,
             'reconciliation_evidence':reconciliation_evidence,'initial_evidence':initial_evidence,
             'observed_count':observed_count,'resolutions':clean},transition)

    def state(self):
        self._guard()
        def action(sql):
            self._check(sql)
            return {table:sql.execute('SELECT * FROM '+table+' ORDER BY '+order)[0] for table,order in (
                ('business_days','day'),('seller_accounts','account'),('work_sessions','session'),
                ('work_executions','work'),('execution_attempts','execution'),('close_runs','work'),
                ('run_scope_revisions','work,revision'),('operation_registry','operation_id'),('audit_trail','audit_id'))}
        return self._db._run(action,read_only=True)

    def cleanup(self):
        self._guard()
        # Validate the registry/audit/projection immediately at the deletion
        # boundary, including callers outside WorkflowRuntime. An ordinary
        # unfinished workflow is not corruption and may still be resumed.
        from .workflow_recovery import _validate_history
        def inspect(sql):
            _validate_history(self,sql)
            return (sql.execute("SELECT work FROM work_executions WHERE state NOT IN ('SUCCEEDED','ROLLED_OVER')")[0],
                    sql.execute("SELECT work FROM close_runs WHERE state='IN_PROGRESS'")[0])
        result = self._db._run(inspect,read_only=True)
        if not result.ok:
            self._integrity_hold = True
            raise BoundaryError(result.error or 'WORKFLOW_CLEANUP_BLOCKED')
        if any(result.value):
            raise BoundaryError('WORKFLOW_CLEANUP_BLOCKED')
        self._db.cleanup()
