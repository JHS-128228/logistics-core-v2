"""R4-C1/B2 fixed mutation expectations, private transaction component.

No owner, lease, fence, COMMIT, restart or authority publication. The enclosing
boundary must supply an independently trusted prior inventory and verify it in
this transaction. Never seed expected rows from post-write SQL observations.
"""
from . import _ledger_v2 as fmt
from ._db_boundary import BoundaryError

# Exact statements from existing lifecycle/order/dispatch and V2 ledger calls.
# Explicit row values and predicates; not a SQL parser or arbitrary write API.
# Parameter positions are zero-based; constants are plain values.
class _Arg:
    def __init__(self, index): self.index=index


def _a(*indexes): return tuple(_Arg(i) for i in indexes)


def _value(spec, params): return params[spec.index] if type(spec) is _Arg else spec


_INSERT = {
    'INSERT OR IGNORE INTO seller_accounts VALUES(?)': ('seller_accounts', _a(0), True),
    'INSERT OR IGNORE INTO business_days VALUES(?)': ('business_days', _a(0), True),
    "INSERT INTO work_executions VALUES(?,?,?,?,?,?,'RUNNING',NULL)": ('work_executions', (*_a(0,1,2,3,4,5),'RUNNING',None), False),
    "INSERT INTO execution_attempts VALUES(?,?,1,'RUNNING',NULL)": ('execution_attempts', (*_a(0,1),1,'RUNNING',None), False),
    "INSERT INTO execution_attempts VALUES(?,?,?,'RUNNING',NULL)": ('execution_attempts', (*_a(0,1,2),'RUNNING',None), False),
    "INSERT INTO work_sessions VALUES(?,?,?,'OPEN',?,NULL)": ('work_sessions', (*_a(0,1,2),'OPEN',*_a(3),None), False),
    "INSERT INTO close_runs VALUES(?,?,?,'IN_PROGRESS',?,NULL)": ('close_runs', (*_a(0,1,2),'IN_PROGRESS',*_a(3),None), False),
    'INSERT INTO run_scope_revisions VALUES(?,1,?,?)': ('run_scope_revisions', (*_a(0),1,*_a(1,2)), False),
    'INSERT INTO run_scope_revisions VALUES(?,?,?,?)': ('run_scope_revisions', _a(0,1,2,3), False),
    'INSERT OR IGNORE INTO orders VALUES(?,?)': ('orders', _a(0,1), True),
    'INSERT INTO order_items VALUES(?,?,?,?,NULL)': ('order_items', (*_a(0,1,2,3),None), False),
    "INSERT INTO shipments VALUES(?,?,?,'HELD','UNCONFIRMED',NULL,NULL,NULL,NULL)": ('shipments', (*_a(0,1,2),'HELD','UNCONFIRMED',None,None,None,None), False),
    'INSERT INTO shipment_items VALUES(?,?,?,NULL)': ('shipment_items', (*_a(0,1,2),None), False),
    'INSERT OR IGNORE INTO order_observations VALUES(?,?,?,?,?)': ('order_observations', _a(0,1,2,3,4), True),
    'INSERT INTO order_coverage VALUES(?,?,?,?,?,?,?,?)': ('order_coverage', _a(*range(8)), False),
    'INSERT INTO mock_box_tracking VALUES(?,?,?,?,?,?,?,?)': ('mock_box_tracking', _a(*range(8)), False),
    "INSERT INTO workflow_dispatches VALUES(?,?,?,?,'RESERVED',NULL)": ('workflow_dispatches', (*_a(0,1,2,3),'RESERVED',None), False),
    "INSERT INTO operation_registry VALUES(?,?,?,?,'WORKFLOW_TRANSITION',1,?,?,'APPLIED',?,?,?,?)": ('operation_registry', (*_a(0,1,2,3),'WORKFLOW_TRANSITION',1,*_a(4,5),'APPLIED',*_a(6,7,8,9)),False),
    "INSERT INTO audit_trail VALUES(?,?,1,'WORKFLOW',?,?,?,?,?,?)": ('audit_trail', (*_a(0,1),1,'WORKFLOW',*_a(2,3,4,5,6,7)),False),
}


_ARTIFACT_INSERT = {
    "INSERT INTO request_attempts VALUES(?,?,?,?,?,?,'RESERVED',NULL,NULL,NULL,NULL,NULL)": ('request_attempts', (*_a(0,1,2,3,4,5),'RESERVED',None,None,None,None,None), False),
    "INSERT INTO log_event_refs VALUES(?,?,?,?,'PENDING',?,NULL,NULL)": ('log_event_refs', (*_a(0,1,2,3),'PENDING',_Arg(4),None,None), False),
}


def _fields(names, *indexes): return dict(zip(names.split(),_a(*indexes),strict=True))


# table, exact primary key argument indices, required old field values, updates.
_UPDATE = {
    'UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=? AND receipt_sha256=? AND last_effect_json IS ?': ('workflow_runtime_scope',(1,),_fields('receipt_sha256 last_effect_json',2,3),_fields('last_effect_json',0)),
    "UPDATE execution_attempts SET state=?,evidence=? WHERE execution=? AND work=? AND state='RUNNING'": ('execution_attempts',(2,),dict(work=_Arg(3),state='RUNNING'),_fields('state evidence',0,1)),
    "UPDATE work_executions SET state=?,evidence=? WHERE work=? AND state='RUNNING'": ('work_executions',(2,),dict(state='RUNNING'),_fields('state evidence',0,1)),
    'UPDATE work_executions SET session=? WHERE work=?': ('work_executions',(1,),{},_fields('session',0)),
    "UPDATE work_executions SET state='ROLLED_OVER' WHERE work=? AND account=? AND kind='Q' AND state=?": ('work_executions',(0,),dict(account=_Arg(1),kind='Q',state=_Arg(2)),dict(state='ROLLED_OVER')),
    "UPDATE work_executions SET state='RUNNING',evidence=NULL WHERE work=?": ('work_executions',(0,),{},dict(state='RUNNING',evidence=None)),
    "UPDATE close_runs SET state='COMPLETED',close_evidence=? WHERE work=?": ('close_runs',(1,),{},dict(state='COMPLETED',close_evidence=_Arg(0))),
    "UPDATE close_runs SET state='ROLLED_OVER',close_evidence=? WHERE work=? AND state='IN_PROGRESS'": ('close_runs',(1,),dict(state='IN_PROGRESS'),dict(state='ROLLED_OVER',close_evidence=_Arg(0))),
    "UPDATE work_sessions SET state='CLOSED',close_evidence=? WHERE session=? AND state='OPEN'": ('work_sessions',(1,),dict(state='OPEN'),dict(state='CLOSED',close_evidence=_Arg(0))),
    'UPDATE shipments SET state=?,reason=?,plan_json=? WHERE account=? AND target=?': ('shipments',(3,4),{},_fields('state reason plan_json',0,1,2)),
    'UPDATE shipments SET state=?,reason=? WHERE account=? AND target=?': ('shipments',(2,3),{},_fields('state reason',0,1)),
    'UPDATE shipment_items SET quantity=? WHERE account=? AND target=?': ('shipment_items',(1,2),{},_fields('quantity',0)),
    'UPDATE order_items SET latest_json=? WHERE account=? AND item_key=?': ('order_items',(1,2),{},_fields('latest_json',0)),
    'UPDATE order_items SET confirmed_json=? WHERE account=? AND item_key=?': ('order_items',(1,2),{},_fields('confirmed_json',0)),
    "UPDATE shipments SET state='FROZEN',reason='MOCK_FROZEN',plan_json=?,run_work=?,scope_revision=1 WHERE account=? AND target=? AND state='OPEN' AND run_work IS NULL": ('shipments',(2,3),dict(state='OPEN',run_work=None),dict(state='FROZEN',reason='MOCK_FROZEN',plan_json=_Arg(0),run_work=_Arg(1),scope_revision=1)),
    "UPDATE shipments SET state='EXCLUDED',reason='CANCELLED',plan_json=NULL,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?": ('shipments',(0,1),dict(state='FROZEN_HELD',reason='FROZEN_OBSERVED'),dict(state='EXCLUDED',reason='CANCELLED',plan_json=None,run_work=None,scope_revision=None)),
    'UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?': ('shipments',(3,4),{},dict(run_work=None,scope_revision=None,**_fields('state reason plan_json',0,1,2))),
    'UPDATE shipments SET state=?,scope_revision=? WHERE account=? AND target=?': ('shipments',(2,3),{},_fields('state scope_revision',0,1)),
    "UPDATE shipments SET state='MOCK_COMPLETED',reason='MOCK_RESULT_ONLY',representative=? WHERE account=? AND target=?": ('shipments',(1,2),{},dict(state='MOCK_COMPLETED',reason='MOCK_RESULT_ONLY',representative=_Arg(0))),
    "UPDATE workflow_dispatches SET state='NOT_APPLIED',failure_code=? WHERE command_key=? AND state='RESERVED'": ('workflow_dispatches',(1,),dict(state='RESERVED'),dict(state='NOT_APPLIED',failure_code=_Arg(0))),
}


# Schema6 extends the existing expected-row contract. Shared statements keep
# their old exact predicates; single-line shipment statements are not admitted.
_INSERT6 = dict(_INSERT)
for _statement in ("INSERT INTO shipments VALUES(?,?,?,'HELD','UNCONFIRMED',NULL,NULL,NULL,NULL)",
                   'INSERT INTO shipment_items VALUES(?,?,?,NULL)'):
    del _INSERT6[_statement]
_INSERT6.update({
    "INSERT INTO shipments VALUES(?,?,?,?,'HELD','UNCONFIRMED',NULL,NULL,NULL,NULL)": ('shipments',(*_a(0,1,2,3),'HELD','UNCONFIRMED',None,None,None,None),False),
    'INSERT INTO shipment_items VALUES(?,?,?,NULL,?)': ('shipment_items',(*_a(0,1,2),None,_Arg(3)),False),
})
_UPDATE6 = dict(_UPDATE)
for _statement in ('UPDATE shipment_items SET quantity=? WHERE account=? AND target=?',
                   "UPDATE shipments SET state='EXCLUDED',reason='CANCELLED',plan_json=NULL,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?",
                   'UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=?'):
    del _UPDATE6[_statement]
_MISSING_COVERAGE6 = "UPDATE shipments SET state=CASE WHEN run_work IS NULL THEN 'HELD' ELSE 'FROZEN_HELD' END,reason='COVERAGE_MISSING' WHERE account=? AND target=? AND state NOT IN ('EXCLUDED','RECONCILE','MOCK_COMPLETED')"
_RELEASE6 = "UPDATE shipments SET state=?,reason=?,plan_json=?,run_work=NULL,scope_revision=NULL WHERE account=? AND target=? AND run_work=? AND (state='FROZEN_HELD' OR (? AND state='FROZEN'))"
_UPDATE6.update({
    'UPDATE shipment_items SET quantity=? WHERE account=? AND target=? AND item_key=?': ('shipment_items',(1,2,3),{},_fields('quantity',0)),
    'UPDATE order_items SET latest_json=?,confirmed_json=? WHERE account=? AND item_key=?': ('order_items',(2,3),{},_fields('latest_json confirmed_json',0,1)),
    _MISSING_COVERAGE6: ('shipments',(0,1),{},dict(state=None,reason='COVERAGE_MISSING')),
    _RELEASE6: ('shipments',(3,4),dict(run_work=_Arg(5)),dict(run_work=None,scope_revision=None,**_fields('state reason plan_json',0,1,2))),
})


def _mutation_specs(binding=None):
    return (_INSERT6,_UPDATE6) if binding is not None and binding.business_schema_version in (6,7) else (_INSERT,_UPDATE)


def _table_specs(binding=None):
    return (fmt._TABLES_SCHEMA7 if binding is not None and binding.business_schema_version==7 else
            fmt._TABLES_SCHEMA6 if binding is not None and binding.business_schema_version==6 else fmt._TABLES)


_ARTIFACT_UPDATE = {
    "UPDATE request_attempts SET state='PENDING',sha256=?,byte_count=?,disposition=?,ref=? WHERE attempt_code=? AND state='RESERVED'": ('request_attempts',(4,),dict(state='RESERVED'),dict(state='PENDING',**_fields('sha256 byte_count disposition ref',0,1,2,3))),
    "UPDATE request_attempts SET state='STORED',file_identity=? WHERE attempt_code=? AND state='PENDING'": ('request_attempts',(1,),dict(state='PENDING'),dict(state='STORED',file_identity=_Arg(0))),
    "UPDATE log_event_refs SET state='STORED',line_sha256=?,file_identity=? WHERE execution=? AND event_key=? AND state='PENDING'": ('log_event_refs',(2,3),dict(state='PENDING'),dict(state='STORED',**_fields('line_sha256 file_identity',0,1))),
}
# One existing callback mutation per stage; file-only stages use no SQL adapter.
_EFFECT_SQL = 'UPDATE workflow_runtime_scope SET last_effect_json=? WHERE singleton=? AND receipt_sha256=? AND last_effect_json IS ?'
_ARTIFACT_STAGES = {
    'RAW_RESERVE': "INSERT INTO request_attempts VALUES(?,?,?,?,?,?,'RESERVED',NULL,NULL,NULL,NULL,NULL)",
    'RAW_PENDING': "UPDATE request_attempts SET state='PENDING',sha256=?,byte_count=?,disposition=?,ref=? WHERE attempt_code=? AND state='RESERVED'",
    'RAW_STORED': "UPDATE request_attempts SET state='STORED',file_identity=? WHERE attempt_code=? AND state='PENDING'",
    'LOG_PENDING': "INSERT INTO log_event_refs VALUES(?,?,?,?,'PENDING',?,NULL,NULL)",
    'LOG_STORED': "UPDATE log_event_refs SET state='STORED',line_sha256=?,file_identity=? WHERE execution=? AND event_key=? AND state='PENDING'",
}


_RAW_RESERVE7 = "INSERT INTO request_attempts VALUES(?,?,?,?,?,?,'RESERVED',NULL,NULL,NULL,NULL,NULL,?)"
_ARTIFACT_INSERT7 = dict(_ARTIFACT_INSERT)
del _ARTIFACT_INSERT7[_ARTIFACT_STAGES['RAW_RESERVE']]
_ARTIFACT_INSERT7[_RAW_RESERVE7] = ('request_attempts', (*_a(0,1,2,3,4,5),'RESERVED',None,None,None,None,None,_Arg(6)),False)


def _inventory(sql,binding=None):
    """All actual rows; observation, not a source of trust by itself."""
    result={}
    for name,(cols,pk) in _table_specs(binding).items():
        rows=sql.execute('SELECT * FROM '+name+' ORDER BY '+','.join(k+' COLLATE BINARY' for k in pk))[0]
        table={}
        for row in rows:
            key=fmt._row_key(name,row,schema_version=4 if binding is None else binding.business_schema_version)
            fmt._require(key not in table,'DELTA_V2_DUPLICATE_ROW')
            table[key]=tuple(row)
        result[name]=table
    return result


def _copy(prior,binding=None):
    fmt._require(type(prior) is dict and set(prior)==set(_table_specs(binding)))
    result={}
    for name,table in prior.items():
        fmt._require(type(table) is dict)
        result[name]={}
        for key,row in table.items():
            fmt._require(type(key) is tuple and type(row) is tuple and fmt._row_key(name,row,schema_version=4 if binding is None else binding.business_schema_version)==key)
            result[name][key]=row
    return result


class _ExpectedSql:
    """Scoped adapter for registered mutations only; never exposes SQL externally.

    Full inventory comparison at transaction boundaries and ordinary paths.
    The fixed managed initial replay may use a single read-only scope. B2 limits
    selected checks to exact relevant rows inside a managed profile2 APPLY
    transition. Unknown reads and no-op writes retain full verification. No
    optimistic result adoption and no cross-transaction cache.
    """
    def __init__(self,sql,binding,prior,*,artifact_stage=None):
        # Internal stage-local SQL validation only; the eventual owner must
        # bind intent, file proof, publication and COMMIT before using results.
        fmt._require(artifact_stage is None or artifact_stage in _ARTIFACT_STAGES,
                     'DELTA_V2_ARTIFACT_STAGE_INVALID')
        self._artifact_statement=None if artifact_stage is None else (
            _RAW_RESERVE7 if artifact_stage=='RAW_RESERVE' and binding.business_schema_version==7 else _ARTIFACT_STAGES[artifact_stage])
        self._artifact_written=False
        self._sql=sql; self._binding=binding; self._rows=_copy(prior,binding)
        self._inserts,self._updates=_mutation_specs(binding)
        self._tables=_table_specs(binding)
        self._version=binding.business_schema_version
        self._failed=False; self._sealed=False
        self._initial_read=False; self._initial_used=False
        self._business_gate=None
        self._verify()

    def _verify(self):
        sql=self._sql
        if self._business_gate is not None:
            from ._ledger_business_scope import _VerifiedReads
            sql=_VerifiedReads(self._business_gate)
        fmt._verify_schema(sql,self._binding)
        fmt._require(_inventory(sql,self._binding)==self._rows,'DELTA_V2_EXPECTED_ROWS_MISMATCH')

    def _initial_replay(self,accounts,expected,*,capture_start=None,artifact_stage=None):
        """Fixed initial replay only; caller establishes managed-stage provenance."""
        from ._ledger_live_journal import _JournalWitness
        from ._ledger_replay import _full_replay
        try:
            fmt._require(type(self._sql) is _JournalWitness and not self._artifact_written
                         and not self._initial_used and not self._initial_read
                         and not self._failed and not self._sealed
                         and self._sql._active and not self._sql._failed and not self._sql._sealed,
                         'DELTA_V2_MUTATION_BLOCKED')
            if self._artifact_statement is not None:
                from ._ledger_publication import _LivePublication, _Invocation, _call_valid
                from ._ledger_fence import _PREFILE, _STORED
                c=self._sql._publication
                fmt._require(type(c) is _LivePublication and c.witness is self._sql
                             and c.binding is self._binding and c.fence._context is c and c.active
                             and c.phase==0 and not c.attempted and not c.published
                             and type(c.invocation) is _Invocation and _call_valid(c.fence,c.invocation,kinds=('ARTIFACT',))
                             and c.invocation.scope in c.invocation.gate._active
                             and c.old['pending_intent'] is not None and artifact_stage in self._sql._artifact_stages
                             and self._artifact_statement==self._sql._artifact_stages[artifact_stage]
                             and (c.old['pending_intent']['action'],c.old['pending_intent']['stage'])=={**_PREFILE,**_STORED}.get(artifact_stage)
                             and (c.old['pending_intent']['key'],c.old['pending_intent']['action'],c.old['pending_intent']['scope'])==
                                 (c.invocation.key,c.invocation.action,c.invocation.scope)
                             and capture_start is None,'DELTA_V2_MUTATION_BLOCKED')
            else:
                fmt._require(artifact_stage is None,'DELTA_V2_MUTATION_BLOCKED')
            self._initial_used=True
            self._initial_read=True
            try:
                physical,_=_full_replay(self,self._binding,accounts,allow_unresolved_workflow=True,
                                        allow_unresolved_refs=True,**({'capture_start':capture_start} if capture_start is not None else {}))
                fmt._require(physical==expected,'DELTA_V2_EXPECTED_PHYSICAL_MISMATCH')
            finally:
                self._initial_read=False
            self._verify()
            fmt._require(not self._failed and not self._sealed and self._sql._active
                         and not self._sql._failed and not self._sql._sealed,
                         'DELTA_V2_MUTATION_BLOCKED')
        except BaseException:
            self._failed=True
            raise

    def _verified_close_start(self,work):
        # Produced inside the same protected APPLY's existing initial replay.
        # Not a cache, caller-supplied proof, or new source of authority.
        capture=getattr(self,'_close_start_capture',None)
        fmt._require(type(capture) is list and len(capture) in (2,3) and capture[0]==work and type(capture[1]) is dict,
                     'ORDER_CYCLE_START_REQUIRED')
        return capture[1]

    def _verified_close_scope(self,work):
        capture=getattr(self,'_close_start_capture',None)
        fmt._require(type(capture) is list and len(capture)==3 and capture[0]==work,
                     'ORDER_CLOSURE_SCOPE_REQUIRED')
        return capture[2]

    def _apply(self,statement,params):
        inserts=self._inserts if self._artifact_statement is None else (
            _ARTIFACT_INSERT7 if self._version==7 else _ARTIFACT_INSERT)
        updates=self._updates if self._artifact_statement is None or getattr(self,'_artifact_anchor_write',False) else _ARTIFACT_UPDATE
        if statement in inserts:
            name,spec,ignore=inserts[statement]
            row=tuple(_value(s,params) for s in spec); key=fmt._row_key(name,row,schema_version=self._version)
            table=self._rows[name]
            if key in table:
                fmt._require(ignore and table[key]==row,'DELTA_V2_EXPECTED_INSERT_CONFLICT')
                return 0
            table[key]=row
            return 1
        if statement in updates:
            name,indexes,guards,assign=updates[statement]
            key=tuple(params[i] for i in indexes); table=self._rows[name]
            cols={c[0]:i for i,c in enumerate(self._tables[name][0])}
            old=table.get(key)
            fmt._require(old is not None and all(old[cols[k]]==_value(v,params) for k,v in guards.items()),'DELTA_V2_EXPECTED_UPDATE_PREDICATE')
            row=list(old)
            if statement==_MISSING_COVERAGE6:
                if old[cols['state']] in ('EXCLUDED','RECONCILE','MOCK_COMPLETED'):
                    return 0
                row[cols['state']]='HELD' if old[cols['run_work']] is None else 'FROZEN_HELD'
                row[cols['reason']]='COVERAGE_MISSING'
            else:
                if statement==_RELEASE6:
                    fmt._require(type(params[6]) is int and params[6] in (0,1) and
                                 (old[cols['state']]=='FROZEN_HELD' or (params[6]==1 and old[cols['state']]=='FROZEN')),
                                 'DELTA_V2_EXPECTED_UPDATE_PREDICATE')
                for k,v in assign.items(): row[cols[k]]=_value(v,params)
            row=tuple(row);fmt._require(fmt._row_key(name,row,schema_version=self._version)==key)
            table[key]=row
            return 1
        raise BoundaryError('DELTA_V2_UNREGISTERED_MUTATION')

    def execute(self,statement,parameters=()):
        fmt._require(not self._failed and not self._sealed,'DELTA_V2_MUTATION_BLOCKED')
        try:
            if self._business_gate is not None:
                return self._business_execute(statement,parameters)
            is_artifact=statement in _ARTIFACT_INSERT or statement in _ARTIFACT_INSERT7 or statement in _ARTIFACT_UPDATE
            if self._initial_read:
                fmt._require(statement not in self._inserts and statement not in self._updates and not is_artifact
                             and (statement.lstrip().upper().startswith('SELECT ') or statement in (
                                 'PRAGMA encoding','PRAGMA integrity_check','PRAGMA foreign_key_check',
                                 'PRAGMA quick_check','PRAGMA foreign_keys')),
                             'DELTA_V2_UNREGISTERED_MUTATION')
                return self._sql.execute(statement,parameters)
            if statement in self._inserts or statement in self._updates or is_artifact:
                fmt._require((not is_artifact and (self._artifact_statement is None or
                              (getattr(self,'_artifact_anchor_write',False) and statement==_EFFECT_SQL))) or
                             (is_artifact and statement==self._artifact_statement and not self._artifact_written),
                             'DELTA_V2_ARTIFACT_MUTATION_SCOPE')
                fmt._require(type(parameters) is tuple and statement.count('?')==len(parameters))
                # Detect unexpected changes before computing a new mutation.
                self._verify()
                count=self._apply(statement,parameters)
                rows,actual=self._sql.execute(statement,parameters)
                fmt._require(not rows and actual==count,'DELTA_V2_EXPECTED_ROWCOUNT_MISMATCH')
                if is_artifact:self._artifact_written=True
                return rows,actual
            # Existing internal SELECT queries. Reject write CTE, PRAGMA writes,
            # multi-statement and DDL; no generic caller-provided SQL capability.
            if not (statement.lstrip().upper().startswith('SELECT ') or statement in (
                'PRAGMA encoding','PRAGMA integrity_check','PRAGMA foreign_key_check',
                'PRAGMA quick_check','PRAGMA foreign_keys')):
                raise BoundaryError('DELTA_V2_UNREGISTERED_MUTATION')
            self._verify()
            return self._sql.execute(statement,parameters)
        except BaseException:
            self._failed=True
            raise

    def _business_transition(self,transition):
        from ._ledger_business_scope import _BusinessGate
        from ._ledger_live_journal import _JournalWitness
        fmt._require(type(self._sql) is _JournalWitness and self._initial_used
                     and not self._initial_read and self._artifact_statement is None
                     and not self._failed and not self._sealed and self._business_gate is None
                     and self._sql._sql._business_gate is None and self._sql._active
                     and not self._sql._failed and not self._sql._sealed,
                     'B2_SCOPE_BLOCKED')
        gate=_BusinessGate(self._sql)
        self._business_gate=gate
        gate.sql._business_gate=gate
        try:
            gate.install()
            result=transition(self)
            fmt._require(not self._failed and not gate.failed and not self._sql._failed,'B2_SCOPE_BLOCKED')
            return result
        finally:
            self._business_gate=None
            # Removal failure latches witness and enters existing executor cleanup.
            gate.close()

    def _business_execute(self,s,p):
        from ._ledger_business_scope import _parameters
        gate=self._business_gate
        fmt._require(type(s) is str and _parameters(p) and s.count('?')==len(p),'B2_PARAMETERS')
        if s in self._inserts or s in self._updates:
            if s in self._inserts:
                name,spec,_=self._inserts[s]
                key=fmt._row_key(name,tuple(_value(v,p) for v in spec),schema_version=self._version)
            else:
                name,indexes,_,_=self._updates[s]
                key=tuple(p[i] for i in indexes)
            before=self._rows[name].get(key)
            self._target(name,key,before)
            count=self._apply(s,p)
            after=self._rows[name].get(key)
            rows,actual=gate.run(s,p)
            fmt._require(type(rows) is list and not rows and type(actual) is int and actual==count,
                         'DELTA_V2_EXPECTED_ROWCOUNT_MISMATCH')
            self._target(name,key,after)
            if before==after: self._verify()
            return rows,actual
        expected=_business_read_expected(self._rows,s,p) if self._version not in (6,7) or s not in (_GET,_FREEZE) else _MISSING
        if expected is _MISSING:
            fmt._require(s.lstrip().upper().startswith('SELECT ') or s in _READ_STATEMENTS,
                         'DELTA_V2_UNREGISTERED_MUTATION')
            self._verify()
            return gate.run(s,p)
        actual,count=gate.run(s,p)
        fmt._require(type(count) is int and count==-1 and _exact_rows(actual,expected),'B2_READ_MISMATCH')
        return actual,count

    def _target(self,name,key,expected):
        q='SELECT * FROM '+name+' WHERE '+' AND '.join(k+'=?' for k in self._tables[name][1])
        actual,count=self._business_gate.run(q,key)
        fmt._require(type(count) is int and count==-1 and _exact_rows(actual,[] if expected is None else [expected]),'B2_TARGET_MISMATCH')
        if actual: fmt._require(fmt._row_key(name,actual[0],schema_version=self._version)==key,'B2_TARGET_MISMATCH')

    def _set_artifact_anchor(self,text):
        # Only the enclosing STORED adapter invokes this after the callback.
        fmt._require(self._artifact_statement in (_ARTIFACT_STAGES['RAW_STORED'],_ARTIFACT_STAGES['LOG_STORED']) and
                     self._artifact_written and not getattr(self,'_artifact_anchor_done',False))
        self._artifact_anchor_done=True
        self._artifact_anchor_write=True
        try:
            old=self._rows['workflow_runtime_scope'][(1,)][2]
            self.execute(_EFFECT_SQL,(text,1,self._binding.descriptor_sha256,old))
        finally:
            self._artifact_anchor_write=False

    def seal(self):
        if self._initial_read or self._business_gate is not None:
            self._failed=True
            raise BoundaryError('DELTA_V2_MUTATION_BLOCKED')
        fmt._require(not self._failed and not self._sealed,'DELTA_V2_MUTATION_BLOCKED')
        try:
            fmt._require(self._artifact_statement is None or self._artifact_written,
                         'DELTA_V2_ARTIFACT_STAGE_EMPTY')
            self._verify()
            self._sealed=True
            return _copy(self._rows,self._binding)
        except BaseException:
            self._failed=True
            raise


# Fixed selected reads from order_workflow; all other reads retain full verification.
_GET='''SELECT i.order_key,i.latest_json,i.confirmed_json,s.target,s.state,s.reason,s.plan_json,s.run_work,s.scope_revision
                       FROM order_items i JOIN shipments s USING(account,item_key) WHERE i.account=? AND i.item_key=?'''
_OBS='SELECT observation_json FROM order_observations WHERE account=? AND response_ref=? AND object_ref=?'
_FREEZE='SELECT item_key,state,run_work FROM shipments WHERE account=? AND target=?'
_TRACK='SELECT 1 FROM mock_box_tracking WHERE numeric_number=?'
_READ_STATEMENTS=('PRAGMA encoding','PRAGMA integrity_check','PRAGMA foreign_key_check','PRAGMA quick_check','PRAGMA foreign_keys')
_MISSING=object()


def _exact_rows(actual,expected):
    return type(actual) is list and len(actual)==len(expected) and all(
        type(a) is tuple and len(a)==len(e) and all(type(x) is type(y) and x==y for x,y in zip(a,e))
        for a,e in zip(actual,expected))


def _business_read_expected(rows,s,p):
    if s not in (_GET,_OBS,_FREEZE,_TRACK): return _MISSING
    fmt._require(len(p)=={_GET:2,_OBS:3,_FREEZE:2,_TRACK:1}[s] and all(fmt._text(v) for v in p),'B2_READ_PARAMETERS')
    if s==_GET:
        i=rows['order_items'].get(p)
        return [] if i is None else [(*i[2:5],sh[1],*sh[3:8]) for sh in rows['shipments'].values() if sh[0]==p[0] and sh[2]==p[1]]
    if s==_OBS:
        r=rows['order_observations'].get(p)
        return [] if r is None else [(r[4],)]
    if s==_FREEZE:
        r=rows['shipments'].get(p);return [] if r is None else [(r[2],r[3],r[6])]
    return [(1,) for r in rows['mock_box_tracking'].values() if r[6]==p[0]]
