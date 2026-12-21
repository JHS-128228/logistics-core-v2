"""Private DELTA_V2 physical storage primitives (R4-A).

Call only inside the caller-owned SQLite transaction. No path input, authority,
OPEN, READY, migration, replay or business command entry. Physical evidence is
not semantic authority: R4-B/C must validate logical replay and transaction proof.
"""
import hashlib
import json
import re

from ._db_boundary import BoundaryError
from ._persistent_schema import (_OpsBindingV2, _MANAGED_OPS_BINDINGS, OPS_V2_BINDING_DDL,
                                 _verify_ops_v2_binding, OPS_SCHEMA5_BINDING_DDL,
                                 _OpsBindingSchema6Candidate, OPS_SCHEMA6_BINDING_DDL,
                                 _verify_ops_schema6_candidate, _OpsBindingSchema7Candidate,
                                 OPS_SCHEMA7_BINDING_DDL, _verify_ops_schema7_candidate)
from ._ledger_schema4_inventory import SCHEMA_OBJECTS, TABLES
from ._ledger_schema6_inventory import TABLES as TABLES_SCHEMA6
from ._ledger_schema7_inventory import TABLES as TABLES_SCHEMA7
from .operation_store import _canonical
from ._persistent_boundary import _object, _constant
from .order_workflow import ORDER_TABLES

_MAX = 2**63 - 1
_MIN = -2**63
_COUNT_NAMES = ('synthetic_item','operation_registry','audit_trail','business_days',
                'seller_accounts','work_sessions','work_executions','execution_attempts',
                'close_runs','run_scope_revisions','workflow_runtime_scope','workflow_dispatches',
                'request_attempts','log_event_refs', *sorted(n for n,_ in ORDER_TABLES),
                'persistent_binding')
_TABLES = {name:(columns,pk) for name,columns,pk in TABLES}
_TABLES_SCHEMA6 = {name:(columns,pk) for name,columns,pk in TABLES_SCHEMA6}
_TABLES_SCHEMA7 = {name:(columns,pk) for name,columns,pk in TABLES_SCHEMA7}
_ORDER_RANK = {name:i for i,(name,_) in enumerate(ORDER_TABLES)}
_EVENT_KEYS = frozenset(('format','ordinal','operation_id','work','account','command_key',
                         'plan_sha256','prev_event_sha256','lifecycle_before','lifecycle_after',
                         'changes','logical_result_sha256'))
_LIFECYCLE_KEYS = frozenset(('session','work','attempts','run','revisions'))


def _require(condition, code='DELTA_V2_FORMAT_INVALID'):
    if not condition:
        raise BoundaryError(code)


def _integer(value):
    return type(value) is int and _MIN <= value <= _MAX


_SURROGATE = re.compile(r'[\ud800-\udfff]')


def _text(value):
    # Exactly the original scalar predicate: no surrogate code points, exact
    # str type. ASCII cannot contain a surrogate; scan other text in C.
    return type(value) is str and (value.isascii() or _SURROGATE.search(value) is None)


def _hex(value):
    return type(value) is str and re.fullmatch(r'[a-f0-9]{64}',value) is not None


def _scalars(value):
    # Preserve existing JSON scalar semantics (including finite floats in the
    # pre-existing business JSON contracts); typed SQL rows are stricter below.
    if type(value) is str:
        _require(_text(value))
    elif type(value) is dict:
        for k,v in value.items():
            _require(_text(k)); _scalars(v)
    elif type(value) in (list,tuple):
        for item in value: _scalars(item)
    elif type(value) is int:
        _require(_integer(value))
    else:
        _require(value is None or type(value) in (bool,float))


def _bytes(value):
    try:
        _scalars(value)
        return _canonical(value).encode('utf-8')
    except (ValueError,TypeError,UnicodeError,RecursionError) as exc:
        raise BoundaryError('DELTA_V2_FORMAT_INVALID') from exc


def _hash(value):
    return hashlib.sha256(_bytes(value)).hexdigest()


def _parse(raw):
    _require(type(raw) is bytes)
    try:
        value=json.loads(raw.decode('utf-8'),object_pairs_hook=_object,parse_constant=_constant)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise BoundaryError('DELTA_V2_FORMAT_INVALID') from exc
    _require(_bytes(value)==raw,'DELTA_V2_NOT_CANONICAL')
    return value


def _frame(value):
    raw=_bytes(value)
    return len(raw).to_bytes(8,'big')+raw


def _genesis(binding):
    _require(type(binding) in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate,_OpsBindingSchema7Candidate))
    return _hash(['GENESIS','OPS_DELTA_V2',binding.pair_id,binding.descriptor_sha256,
                  binding.logical_identity,1,binding.business_schema_version])


def _schema_objects(schema_version):
    _require(type(schema_version) is int and schema_version in (4,5,6,7))
    if schema_version==4:
        return SCHEMA_OBJECTS
    if schema_version==7:
        from ._ledger_schema7_inventory import SCHEMA_OBJECTS as schema7
        return schema7
    if schema_version==6:
        from ._ledger_schema6_inventory import SCHEMA_OBJECTS as schema6
        return schema6
    from ._ledger_schema5_inventory import SCHEMA_OBJECTS as schema5
    return schema5


def _ledger_ddl(schema_version=4):
    # Reuse the actual shared business DDL; immutable frozen inventory below is
    # the independent comparison target, not generated from this function.
    from .workflow_store import _workflow_ddl
    from .workflow_runtime import _SCOPE_DDL,_DISPATCH_DDL
    from .workflow_artifacts import ARTIFACT_DDL
    from .order_workflow import ORDER_DDL, ORDER_DDL_SCHEMA6
    immutable=tuple(s[3] for s in SCHEMA_OBJECTS if s[0]=='trigger' and
                    s[1].startswith(('operation_registry_v2_','audit_trail_v2_')))
    scope_ddl=_SCOPE_DDL.replace("receipt_sha256 TEXT NOT NULL)", "receipt_sha256 TEXT NOT NULL, last_effect_json TEXT)")
    _require(type(schema_version) is int and schema_version in (4,5,6,7))
    workflow=_workflow_ddl()
    if schema_version in (5,6,7):
        # Distinct access indexes, not relaxed verification of schema4.
        workflow=tuple(
            "CREATE INDEX active_runs_by_session ON close_runs(session) WHERE state='IN_PROGRESS'"
            if ddl=="CREATE UNIQUE INDEX one_active_run ON close_runs(session) WHERE state='IN_PROGRESS'" else
            "CREATE INDEX open_sessions_by_account ON work_sessions(account) WHERE state='OPEN'"
            if ddl=="CREATE UNIQUE INDEX one_open_session ON work_sessions(account) WHERE state='OPEN'" else ddl
            for ddl in workflow)
    order_ddl=ORDER_DDL_SCHEMA6 if schema_version in (6,7) else ORDER_DDL
    artifact_ddl=ARTIFACT_DDL
    if schema_version==7:
        from .workflow_artifacts import ARTIFACT_DDL_SCHEMA7
        artifact_ddl=ARTIFACT_DDL_SCHEMA7
    binding_ddl={4:OPS_V2_BINDING_DDL,5:OPS_SCHEMA5_BINDING_DDL,6:OPS_SCHEMA6_BINDING_DDL,7:OPS_SCHEMA7_BINDING_DDL}[schema_version]
    return (*workflow,scope_ddl,_DISPATCH_DDL,*artifact_ddl,*order_ddl,*binding_ddl,*immutable)


def _verify_schema(sql, binding=None):
    # Default retained for legacy schema4-only private validation callers.
    _require(binding is None or type(binding) in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate,_OpsBindingSchema7Candidate))
    objects=_schema_objects(4 if binding is None else binding.business_schema_version)
    _require(sql.execute('PRAGMA encoding')[0]==[('UTF-8',)],'DELTA_V2_ENCODING')
    _require(sql.execute('SELECT * FROM sqlite_temp_master')[0]==[],'DELTA_V2_TEMP_SCHEMA')
    actual=tuple(sql.execute('SELECT type,name,tbl_name,sql FROM sqlite_master '
                             'ORDER BY type COLLATE BINARY,name COLLATE BINARY')[0])
    _require(actual==objects,'DELTA_V2_SCHEMA_MISMATCH')


def _initialize_empty(sql,binding):
    """Fresh empty schema only; no implicit upgrade or public creation path."""
    _require(type(binding) in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate,_OpsBindingSchema7Candidate))
    _require(sql.execute('SELECT * FROM sqlite_master')[0]==[],'DELTA_V2_NOT_EMPTY')
    _require(sql.execute('SELECT * FROM sqlite_temp_master')[0]==[],'DELTA_V2_TEMP_SCHEMA')
    _require(sql.execute('PRAGMA foreign_keys')[0]==[(1,)],'DELTA_V2_FOREIGN_KEYS_DISABLED')
    _require(sql.execute('PRAGMA encoding')[0]==[('UTF-8',)],'DELTA_V2_ENCODING')
    for ddl in _ledger_ddl(binding.business_schema_version): sql.execute(ddl)
    sql.execute('INSERT INTO db_identity VALUES(1,?,1)',(binding.logical_identity,))
    sql.execute('INSERT INTO persistent_binding VALUES(?,?,?,?,?,?,?,?,?)',binding.row)
    sql.execute('INSERT INTO workflow_runtime_scope VALUES(1,?,NULL)',(binding.descriptor_sha256,))
    snapshot=_physical_snapshot(sql,binding)
    _require(snapshot[3]==(0,)*10+(1,0,0,0)+(0,)*7+(1,), 'DELTA_V2_NOT_EMPTY')
    return snapshot


def _row_key(name,row,*,schema_version=4):
    _require(type(schema_version) is int and schema_version in (4,5,6,7))
    tables=_TABLES_SCHEMA7 if schema_version==7 else _TABLES_SCHEMA6 if schema_version==6 else _TABLES
    _require(name in tables)
    cols,pk=tables[name]
    _require(type(row) in (tuple,list) and len(row)==len(cols))
    for value,(_,kind,nullable) in zip(row,cols):
        _require((value is None and nullable) or
                 (kind=='TEXT' and _text(value)) or (kind=='INTEGER' and _integer(value)))
    if schema_version==7 and name=='request_attempts':
        from ._channel_provenance import validate_provenance_row
        try: validate_provenance_row(row)
        except (ValueError,TypeError,AttributeError,IndexError) as exc:
            raise BoundaryError('DELTA_V2_PROVENANCE_MISMATCH') from exc
    indexes=[next(i for i,c in enumerate(cols) if c[0]==k) for k in pk]
    key=tuple(row[i] for i in indexes)
    _require(all(v is not None for v in key))
    return key


def _sort_key(key):
    return tuple(v.encode('utf-8') if type(v) is str else v for v in key)


def _changes(value,account,*,schema_version=4):
    _require(type(schema_version) is int and schema_version in (4,5,6,7))
    _require(type(value) is list)
    previous=None
    for change in value:
        _require(type(change) is dict and set(change)=={'table','key','before','after'})
        name=change['table']; key=change['key']; before=change['before']; after=change['after']
        _require(type(name) is str and name in _ORDER_RANK and type(key) is list and bool(key))
        _require(before!=after and key[0]==account)
        for row in (before,after):
            if row is not None:
                _require(type(row) is list and _row_key(name,row,schema_version=schema_version)==tuple(key))
                # bool and float compare equal to ints in Python: enforce types in key too.
                _require(all(type(a) is type(b) for a,b in zip(_row_key(name,row,schema_version=schema_version),key)))
        rank=(_ORDER_RANK[name],_sort_key(key))
        _require(previous is None or previous<rank)
        previous=rank


def _event(raw,*,schema_version=4):
    _require(type(raw) is str)
    try: event=_parse(raw.encode('utf-8'))
    except UnicodeError as exc: raise BoundaryError('DELTA_V2_FORMAT_INVALID') from exc
    _require(type(event) is dict and set(event)==_EVENT_KEYS)
    _require(type(event['format']) is int and event['format'] in (2,3) and
             _integer(event['ordinal']) and event['ordinal']>0)
    _require(all(_text(event[k]) for k in ('operation_id','work','account','command_key')))
    _require(all(_hex(event[k]) for k in ('plan_sha256','prev_event_sha256','logical_result_sha256')))
    for field in ('lifecycle_before','lifecycle_after'):
        value=event[field]
        _require(type(value) is dict and set(value)==(_LIFECYCLE_KEYS|({'previous_session'} if event['format']==3 else set())) and
                 all(type(rows) is list and all(type(r) is list for r in rows) for rows in value.values()))
    _changes(event['changes'],event['account'],schema_version=schema_version)
    return event


def _chain(rows,binding):
    events={}
    for row in rows:
        _require(row[4]=='WORKFLOW_TRANSITION' and row[5]==1 and row[8]=='APPLIED')
        text=row[11]
        event=_event(text,schema_version=binding.business_schema_version); ordinal=event['ordinal']
        # _event proved exact canonical UTF-8 bytes; do not trust row[12].
        digest=hashlib.sha256(text.encode('utf-8')).hexdigest()
        _require(ordinal not in events and digest==row[12] and
                 (event['operation_id'],event['work'],event['command_key'],event['plan_sha256'])==
                 (row[0],row[1],row[2],row[7]),'DELTA_V2_EVENT_MISMATCH')
        events[ordinal]=(event,digest)
    head=_genesis(binding)
    for ordinal in range(1,len(events)+1):
        _require(ordinal in events,'DELTA_V2_ORDINAL_GAP')
        event,digest=events[ordinal]
        _require(event['prev_event_sha256']==head,'DELTA_V2_CHAIN_MISMATCH')
        head=digest
    return len(events),head


def _physical_snapshot(sql,binding):
    """Physical digest only. Caller must separately perform full semantic replay.

    Includes all rows and exact schema; validates the physical registry chain,
    not audit logical references, master history or dispatch semantics.
    """
    _require(type(binding) in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate,_OpsBindingSchema7Candidate))
    _verify_schema(sql,binding)
    if type(binding) is _OpsBindingSchema6Candidate:
        _verify_ops_schema6_candidate(sql,binding)
    elif type(binding) is _OpsBindingSchema7Candidate:
        _verify_ops_schema7_candidate(sql,binding)
    else:
        _verify_ops_v2_binding(sql,binding)
    _require(sql.execute('PRAGMA integrity_check')[0]==[('ok',)],'DELTA_V2_INTEGRITY')
    _require(not sql.execute('PRAGMA foreign_key_check')[0],'DELTA_V2_FOREIGN_KEY')
    return _digest_rows(binding, lambda name,pk: sql.execute(
        'SELECT * FROM '+name+' ORDER BY '+','.join(k+' COLLATE BINARY' for k in pk))[0])


def _digest_rows(binding, table_rows):
    """Shared framing for actual SQL rows and independently expected rows."""
    _require(type(binding) in (*_MANAGED_OPS_BINDINGS,_OpsBindingSchema6Candidate,_OpsBindingSchema7Candidate))
    digest=hashlib.sha256()
    def feed(value): digest.update(_frame(value))
    objects=_schema_objects(binding.business_schema_version)
    feed(['HEADER','OPS_DELTA_V2',2,binding.business_schema_version,binding.pair_id,binding.descriptor_sha256,
          binding.logical_identity,1,23,len(objects)])
    for schema in objects: feed(['SCHEMA',*schema])
    counts={}; chain=None
    tables=TABLES_SCHEMA7 if binding.business_schema_version==7 else TABLES_SCHEMA6 if binding.business_schema_version==6 else TABLES
    for name,cols,pk in tables:
        rows=table_rows(name,pk)
        counts[name]=len(rows)
        feed(['TABLE',name,cols,pk,len(rows)])
        previous=None
        for row in rows:
            key=_row_key(name,row,schema_version=binding.business_schema_version); sort=_sort_key(key)
            _require(previous is None or previous<sort,'DELTA_V2_KEY_ORDER')
            feed(['ROW',name,key,row]); previous=sort
        if name=='operation_registry': chain=_chain(rows,binding)
    _require(counts['synthetic_item']==0,'DELTA_V2_SYNTHETIC_ITEM')
    _require(chain is not None)
    n,head=chain
    feed(['END',n,head])
    return binding.logical_identity,1,digest.hexdigest(),tuple(counts[k] for k in _COUNT_NAMES)


def _empty_snapshot(binding):
    """Independent initial evidence for the selected explicit schema."""
    initial={'db_identity':[(1,binding.logical_identity,1)],
             'persistent_binding':[binding.row],
             'workflow_runtime_scope':[(1,binding.descriptor_sha256,None)]}
    return _digest_rows(binding,lambda name,pk:initial.get(name,[]))
