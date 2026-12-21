"""Durable references for the isolated workflow runtime; not an API adapter.

DB intents precede file publication. File contents remain in the existing raw
and JSONL stores; only references/digests are persisted in SQLite. A missing or
ambiguous artifact never authorizes a new external request or append.
"""
from datetime import datetime
import hashlib
import json
import os
import re
import stat
from threading import Lock
import time

from ._db_boundary import BoundaryError, _identity
from .event_log import EventLog, LogError
from .identifiers import (IdentifierKind,parse_identifier,make_request_code,make_attempt_code)
from .operation_store import _canonical, _digest
from .paths import PathLayout, PathMode
from .raw_store import (ContentDisposition,ResponsePurpose,save_response,_suffix,_SUFFIXES)
from .retry import Budget
from .workflow_store import _token

ARTIFACT_DDL=(
    """CREATE TABLE request_attempts(
        execution TEXT NOT NULL REFERENCES execution_attempts, request_key TEXT NOT NULL,
        attempt_key TEXT NOT NULL, request_no INTEGER NOT NULL CHECK(request_no>0),
        attempt_no INTEGER NOT NULL CHECK(attempt_no>0), attempt_code TEXT PRIMARY KEY,
        state TEXT NOT NULL CHECK(state IN ('RESERVED','PENDING','STORED')),
        sha256 TEXT, byte_count INTEGER, disposition TEXT, ref TEXT, file_identity TEXT,
        UNIQUE(execution,request_key,attempt_key), UNIQUE(execution,request_no,attempt_no)) STRICT""",
    """CREATE TABLE log_event_refs(
        execution TEXT NOT NULL REFERENCES execution_attempts, event_key TEXT NOT NULL,
        seq INTEGER NOT NULL CHECK(seq>0), payload_sha256 TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('PENDING','STORED')), ref TEXT NOT NULL,
        line_sha256 TEXT, file_identity TEXT,
        PRIMARY KEY(execution,event_key), UNIQUE(execution,seq)) STRICT""",
)
# Existing tables only; the distinct physical format commits the extra column.
ARTIFACT_DDL_SCHEMA7 = (ARTIFACT_DDL[0].replace('file_identity TEXT,\n',
                        'file_identity TEXT,\n        provenance_json TEXT,\n'), ARTIFACT_DDL[1])
_CHANNEL={'NV':'naver','CP':'coupang'}
_METHODS=frozenset(('execution','api','record_attempt','storage','error','diagnostic','db_cycle','audit_notice'))


def _execution(code):
    p=parse_identifier(code)
    if p.kind is not IdentifierKind.EXECUTION or p.prefix not in _CHANNEL:
        raise ValueError('INVALID_SYNTHETIC_EXECUTION')
    return p


def _raw_relative(attempt,ext):
    execution,req,at=attempt.rsplit('-',2)
    p=_execution(execution)
    account,day,work,e=execution.split('-')
    return f'data/{_CHANNEL[p.prefix]}/raw/logistics_core/{account}/{day}/{work}/{e}/{req}-{at}{ext}'


def _log_relative(execution):
    _execution(execution)
    account,day,work,e=execution.split('-')
    return f'data/logistics/logs/{day}/{account}/{work}-{e}.jsonl'


def _is_digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def _file_id(value):
    try:
        pair=json.loads(value)
        if type(pair) is not list or len(pair)!=2 or any(type(i) is not int or i<0 for i in pair) or not pair[1] or _canonical(pair)!=value:
            raise ValueError
        return tuple(pair)
    except (TypeError,ValueError):
        raise BoundaryError('ARTIFACT_IDENTITY_INVALID') from None


def validate_artifact_refs(sql,*,allow_unresolved):
    """Validate reference ledger metadata; DB backup does not copy file bytes."""
    raw=sql.execute('SELECT * FROM request_attempts ORDER BY execution,request_no,attempt_no')[0]
    logs=sql.execute('SELECT * FROM log_event_refs ORDER BY execution,seq')[0]
    requests={}; inverse={}; attempts={}; sequences={}; identities={}
    try:
        for row in raw:
            if len(row)==13:
                from ._channel_provenance import validate_provenance_row
                validate_provenance_row(row)
            elif len(row)!=12: raise ValueError
            execution,rkey,akey,rno,ano,code,state,digest,size,disp,ref,fid=row[:12]
            _execution(execution); _token(rkey,'REQ_'); _token(akey,'TRY_')
            if code!=make_attempt_code(make_request_code(execution,rno),ano):raise ValueError
            if requests.setdefault((execution,rkey),rno)!=rno or inverse.setdefault((execution,rno),rkey)!=rkey:raise ValueError
            if ano!=attempts.get((execution,rno),0)+1:raise ValueError
            attempts[(execution,rno)]=ano
            if state=='RESERVED':
                if any(x is not None for x in (digest,size,disp,ref,fid)):raise ValueError
            elif state in ('PENDING','STORED'):
                if (not _is_digest(digest) or type(size) is not int or size<0 or disp not in ('ORIGINAL','REDACTED') or
                    ref not in [_raw_relative(code,e) for e in _SUFFIXES if ('.redacted.' in e)==(disp=='REDACTED')]):raise ValueError
                if state=='STORED':_file_id(fid)
                elif fid is not None:raise ValueError
            else:raise ValueError
            if state!='STORED' and not allow_unresolved:raise BoundaryError('UNRESOLVED_RAW_REFERENCE')
        for execution in {e for e,_ in inverse}:
            nums=sorted(n for e,n in inverse if e==execution)
            if nums!=list(range(1,len(nums)+1)):raise ValueError
        for execution,key,seq,digest,state,ref,line_hash,fid in logs:
            _execution(execution);_token(key,'EVT_')
            if (seq!=sequences.get(execution,0)+1 or not _is_digest(digest) or ref!=_log_relative(execution)):raise ValueError
            sequences[execution]=seq
            if state=='STORED':
                identity=_file_id(fid)
                if not _is_digest(line_hash) or identities.setdefault(execution,identity)!=identity:raise ValueError
            elif state=='PENDING':
                if line_hash is not None or fid is not None:raise ValueError
                if not allow_unresolved:raise BoundaryError('UNRESOLVED_LOG_REFERENCE')
            else:raise ValueError
        pending={e:s for e,_,s,_,state,*_ in logs if state=='PENDING'}
        if any(sequences[e]!=s for e,s in pending.items()) or sum(r[4]=='PENDING' for r in logs)!=len(pending):raise ValueError
    except (ValueError,TypeError,AttributeError,IndexError) as exc:
        raise BoundaryError('ARTIFACT_LEDGER_MISMATCH') from exc
    return [raw,logs]


class _ValidatedEvent(EventLog):
    """Use existing typed log methods to validate fields, then durable append."""
    def _emit(self,category,event_code,outcome,fields,*,budget=None,dependencies=None,level=None):
        if budget is not None or dependencies is not None:
            raise LogError('MANAGED_LOG_SINGLE_APPEND_ONLY')
        return self._manager._record_event(self,category,event_code,outcome,fields,level)


def _payload(row):
    return _digest(_canonical({k:v for k,v in row.items() if k not in ('occurred_at','event_seq')}))


def _strict_object(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('DUPLICATE_JSON_KEY')
        result[k]=v
    return result


class WorkflowArtifacts:
    def __init__(self,runtime,root):
        self.runtime=runtime; self.root=root
        self.layout=PathLayout(root.path,PathMode.TEST)

    def _run(self,action,*,write=False):
        store=self.runtime._store
        if write:
            store._guard()
        ledger=store._ledger_owner() if hasattr(store,'_ledger_owner') else None
        if ledger is not None:
            return ledger.artifact_sql(self,action,write=write)
        def guarded(sql):
            store._check(sql)
            return action(sql)
        result=store._db._run(guarded,read_only=not write)
        if not result.ok:
            error=BoundaryError(result.error or 'ARTIFACT_DB_RESULT_UNCERTAIN')
            error.db_result=result
            raise error
        return result.value

    def _active(self,sql,execution,*,new):
        p=_execution(execution)
        rows=sql.execute('SELECT state FROM execution_attempts WHERE execution=?',(execution,))[0]
        if not rows or (new and rows!=[('RUNNING',)]):raise BoundaryError('ARTIFACT_EXECUTION_NOT_ACTIVE')
        if new and sql.execute("""SELECT d.command_key FROM workflow_dispatches d WHERE d.account=? AND d.state='RESERVED'
              AND NOT EXISTS(SELECT 1 FROM operation_registry o WHERE o.step_key=d.command_key AND o.operation_kind='WORKFLOW_TRANSITION')""",(p.account_code,))[0]:
            raise BoundaryError('UNRESOLVED_DISPATCH')

    def _lookup(self,ref,*,directory=False):
        # Only internally derived portable relative paths under the fixed data root.
        self.root.validate()
        parts=ref.split('/')
        if not parts or parts[0]!='data' or any(not re.fullmatch(r'[a-zA-Z0-9_.-]+',p) or p in ('.','..') for p in parts):
            raise BoundaryError('ARTIFACT_REF_INVALID')
        path=self.root.path
        for i,part in enumerate(parts):
            path=path/part
            try:info=self.root._check(path,i<len(parts)-1 or directory,private=False)
            except FileNotFoundError:return None
        return path,_identity(info)

    def _ensure_base(self,ref):
        # Existing storage helpers require pre-created base leaves. Prepare
        # only fixed synthetic leaves after a durable intent has been recorded.
        parts=ref.split('/')
        for i in range(2,len(parts)+1):
            relative='/'.join(parts[:i])
            if self._lookup(relative,directory=True) is None:
                (self.root.path/relative).mkdir(mode=0o700)
                if self._lookup(relative,directory=True) is None:
                    raise BoundaryError('ARTIFACT_DIRECTORY_UNCONFIRMED')

    def _read(self,ref):
        found=self._lookup(ref)
        if found is None:raise BoundaryError('ARTIFACT_FILE_MISSING')
        path,identity=found
        fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|getattr(os,'O_BINARY',0))
        try:
            with os.fdopen(fd,'rb') as f:
                if _identity(os.fstat(f.fileno()))!=identity:raise BoundaryError('ARTIFACT_FILE_CHANGED')
                body=f.read()
        except OSError:
            # A close failure cannot be distinguished safely here; preserve
            # the owner lease until the process exits.
            self.runtime._quarantine=True
            raise
        if self._lookup(ref)!=(path,identity):raise BoundaryError('ARTIFACT_FILE_CHANGED')
        return body,identity

    def _publish_file(self,plan,ref,body,*,append,writer):
        store=getattr(self.runtime,'_store',None)
        ledger=store._ledger_owner() if hasattr(store,'_ledger_owner') else None
        if ledger is not None:
            return ledger.artifact_file(self,plan,ref,body,append=append,writer=writer)
        return writer()

    def reserve_attempt(self,execution,request_key,attempt_key,*,provenance=None):
        p=_execution(execution);_token(request_key,'REQ_');_token(attempt_key,'TRY_')
        with self.runtime._gate.hold(p.account_code):
            def inspect(sql):
                validate_artifact_refs(sql,allow_unresolved=True)
                columns=sql.execute('PRAGMA table_info(request_attempts)')[0]
                extended=len(columns)==13 and columns[-1][1]=='provenance_json'
                if extended != (provenance is not None):
                    raise BoundaryError('RAW_PROVENANCE_REQUIRED')
                self._active(sql,execution,new=False)
                old=sql.execute('SELECT * FROM request_attempts WHERE execution=? AND request_key=? AND attempt_key=?',
                                (execution,request_key,attempt_key))[0]
                if old and extended and old[0][12]!=provenance:
                    raise BoundaryError('RAW_PROVENANCE_MISMATCH')
                return {'attempt_code':old[0][5],'state':old[0][6],'new':False} if old else None
            existing=self._run(inspect)
            if existing is not None:return existing
            def action(sql):
                self._active(sql,execution,new=True)
                if sql.execute("SELECT 1 FROM request_attempts WHERE execution=? AND state!='STORED'",(execution,))[0]:
                    raise BoundaryError('RAW_ATTEMPT_UNRESOLVED')
                rows=sql.execute('SELECT request_no,attempt_no,state FROM request_attempts WHERE execution=? AND request_key=? ORDER BY attempt_no',
                                 (execution,request_key))[0]
                if rows and any(r[2]!='STORED' for r in rows):raise BoundaryError('RAW_ATTEMPT_UNRESOLVED')
                if rows:rno,ano=rows[-1][0],rows[-1][1]+1
                else:rno,ano=sql.execute('SELECT COALESCE(MAX(request_no),0)+1 FROM request_attempts WHERE execution=?',(execution,))[0][0][0],1
                code=make_attempt_code(make_request_code(execution,rno),ano)
                if provenance is None:
                    sql.execute("INSERT INTO request_attempts VALUES(?,?,?,?,?,?,'RESERVED',NULL,NULL,NULL,NULL,NULL)",
                                (execution,request_key,attempt_key,rno,ano,code))
                else:
                    from ._ledger_mutation import _RAW_RESERVE7
                    sql.execute(_RAW_RESERVE7,(execution,request_key,attempt_key,rno,ano,code,provenance))
                return {'attempt_code':code,'state':'RESERVED','new':True}
            # The returned reservation is not an API call authorization.
            return self._run(action,write=True)

    def _matches_recorded_identity(self,ref,recorded,actual):
        # Live/legacy stores require the actual registered native identity.
        # A read-only verified capture may explicitly bind source and copy IDs.
        return _file_id(recorded)==actual

    def _raw_evidence(self,row):
        _,_,_,_,_,code,state,digest,size,disp,ref,fid=row[:12]
        if state=='RESERVED':raise BoundaryError('RAW_ATTEMPT_UNRESOLVED')
        # Any alternate suffix or retained claim is an ambiguity. Do not remove it.
        present=[r for ext in _SUFFIXES if self._lookup(r:=_raw_relative(code,ext)) is not None]
        stem=code.rsplit('-',2)[1]+'-'+code.rsplit('-',1)[1]
        claim=ref.rsplit('/',1)[0]+'/.'+stem+'.claim'
        if present!=[ref] or self._lookup(claim,directory=True) is not None:
            raise BoundaryError('RAW_PUBLICATION_UNCONFIRMED')
        body,identity=self._read(ref)
        if len(body)!=size or hashlib.sha256(body).hexdigest()!=digest or (fid is not None and not self._matches_recorded_identity(ref,fid,identity)):
            raise BoundaryError('RAW_EVIDENCE_MISMATCH')
        return {'attempt_code':code,'ref':ref,'sha256':digest,'byte_count':size,'disposition':disp},identity

    def save_raw(self,attempt,received_at,body,disposition,*,purpose):
        p=parse_identifier(attempt)
        if (p.kind is not IdentifierKind.ATTEMPT or p.prefix not in _CHANNEL or type(body) is not bytes or
            not isinstance(received_at,datetime) or received_at.utcoffset() is None or
            not isinstance(disposition,ContentDisposition) or disposition not in (ContentDisposition.ORIGINAL,ContentDisposition.REDACTED) or
            purpose is not ResponsePurpose.ORDER_RESPONSE):raise ValueError('INVALID_RAW_INPUT')
        digest=hashlib.sha256(body).hexdigest(); ref=_raw_relative(attempt,_suffix(body,disposition))
        with self.runtime._gate.hold(p.account_code):
            rows=self._run(lambda sql:(validate_artifact_refs(sql,allow_unresolved=True),
                    sql.execute('SELECT * FROM request_attempts WHERE attempt_code=?',(attempt,))[0])[1])
            if not rows:raise BoundaryError('RAW_ATTEMPT_NOT_RESERVED')
            row=rows[0]
            if row[6]=='RESERVED':
                # Evidence for a previously reserved attempt is not a new
                # request. Preserve late responses after either kind of pause,
                # while keeping new reservations restricted to RUNNING.
                if any(self._lookup(_raw_relative(attempt,e)) is not None for e in _SUFFIXES):raise BoundaryError('RAW_UNREGISTERED_FILE')
                def reserve(sql):
                    if sql.execute("SELECT state FROM execution_attempts WHERE execution=?",(row[0],))[0] not in ([('RUNNING',)],[('PARTIAL',)],[('FAILED',)]):
                        raise BoundaryError('ARTIFACT_EXECUTION_NOT_ACTIVE')
                    if sql.execute("UPDATE request_attempts SET state='PENDING',sha256=?,byte_count=?,disposition=?,ref=? WHERE attempt_code=? AND state='RESERVED'",
                                   (digest,len(body),disposition.value,ref,attempt))[1]!=1:raise BoundaryError('RAW_INTENT_CONFLICT')
                self._run(reserve,write=True)
                # Exactly one file entry in this synthetic cycle. If publication
                # fails, the durable intent remains; no API recall, no re-save.
                def publish():
                    self._ensure_base(f'data/{_CHANNEL[p.prefix]}/raw/logistics_core')
                    identities=[]
                    result=save_response(self.layout,_CHANNEL[p.prefix],attempt,received_at,body,disposition,
                                         Budget(time.monotonic()+60,0,1),purpose=purpose,
                                         _publication_identity=identities.append)
                    if not result.success or result.cleanup_error:
                        raise BoundaryError(result.error_code or result.cleanup_error or 'RAW_PUBLICATION_UNCONFIRMED')
                    if not result.stored or result.stored.relative_path!=ref or len(identities)!=1:
                        raise BoundaryError('RAW_REFERENCE_MISMATCH')
                    return identities[0]
                plan=dict(action='ARTIFACT_RAW',args=dict(execution=row[0],request_key=row[1],attempt_key=row[2],
                    received_at=received_at.isoformat(),body_sha256=digest,byte_count=len(body),
                    disposition=disposition.value,purpose=purpose.value))
                if len(row)==13:
                    plan['args']['provenance']=json.loads(row[12])
                self._publish_file(plan,ref,body,append=False,writer=publish)
                row=(*row[:6],'PENDING',digest,len(body),disposition.value,ref,None,*row[12:])
            elif row[7:11]!=(digest,len(body),disposition.value,ref):
                raise BoundaryError('RAW_ATTEMPT_CONTENT_CONFLICT')
            return self._confirm_raw(row)

    def _confirm_raw(self,row):
        value,identity=self._raw_evidence(row)
        if row[6]=='PENDING':
            def confirm(sql):
                if sql.execute("UPDATE request_attempts SET state='STORED',file_identity=? WHERE attempt_code=? AND state='PENDING'",
                               (_canonical(list(identity)),row[5]))[1]!=1:raise BoundaryError('RAW_INTENT_CONFLICT')
            self._run(confirm,write=True)
        return value

    def recover_raw(self,attempt):
        """Recover an existing complete publication, without body or API recall."""
        p=parse_identifier(attempt)
        if p.kind is not IdentifierKind.ATTEMPT or p.prefix not in _CHANNEL:raise ValueError('INVALID_ATTEMPT')
        with self.runtime._gate.hold(p.account_code):
            rows=self._run(lambda sql:(validate_artifact_refs(sql,allow_unresolved=True),
                    sql.execute('SELECT * FROM request_attempts WHERE attempt_code=?',(attempt,))[0])[1])
            if not rows:raise BoundaryError('RAW_ATTEMPT_NOT_RESERVED')
            return self._confirm_raw(rows[0])

    @staticmethod
    def _validate_log_request(sql,execution,category,fields):
        raw_ref=fields.get('raw_ref')
        if category in ('API','RETRY') and fields.get('role')=='REQUEST':
            try:
                request=fields['request_code' if category=='API' else 'request_ref']
                attempt=make_attempt_code(request,fields['attempt_no'])
            except (KeyError,TypeError,ValueError) as exc:
                raise BoundaryError('LOG_REQUEST_NOT_RESERVED') from exc
            rows=sql.execute('SELECT state,ref FROM request_attempts WHERE execution=? AND attempt_code=?',
                             (execution,attempt))[0]
            if not rows:raise BoundaryError('LOG_REQUEST_NOT_RESERVED')
            if raw_ref is not None and rows!=[('STORED',raw_ref)]:
                raise BoundaryError('LOG_RAW_REFERENCE_UNCONFIRMED')
        elif raw_ref is not None and not sql.execute("SELECT 1 FROM request_attempts WHERE execution=? AND ref=? AND state='STORED'",(execution,raw_ref))[0]:
            raise BoundaryError('LOG_RAW_REFERENCE_UNCONFIRMED')

    def _log_evidence(self,execution,rows):
        ref=_log_relative(execution)
        if not rows:
            if self._lookup(ref) is not None:raise BoundaryError('LOG_UNREGISTERED_FILE')
            return [],None,[]
        content,identity=self._read(ref)
        if not content or not content.endswith(b'\n'):raise BoundaryError('LOG_TAIL_UNCONFIRMED')
        lines=content.splitlines(keepends=True)
        if len(lines)!=len(rows):raise BoundaryError('LOG_SEQUENCE_UNCONFIRMED')
        values=[]; hashes=[]
        try:
            for line,(e,key,seq,digest,state,recorded_ref,line_hash,fid) in zip(lines,rows):
                value=json.loads(line,object_pairs_hook=_strict_object)
                actual=hashlib.sha256(line).hexdigest()
                if (type(value) is not dict or value['event_seq']!=seq or value['event_key']!=key or value['execution_code']!=e or
                    _payload(value)!=digest or recorded_ref!=ref or not isinstance(value['occurred_at'],str) or datetime.fromisoformat(value['occurred_at']).utcoffset() is None or
                    (state=='STORED' and (actual!=line_hash or not self._matches_recorded_identity(ref,fid,identity)))):raise ValueError
                values.append(value); hashes.append(actual)
        except (ValueError,TypeError,KeyError,UnicodeError) as exc:raise BoundaryError('LOG_EVIDENCE_MISMATCH') from exc
        # Check the relationship even when recovering a previously recorded
        # line, not just when first appending it. DB-only snapshots still carry
        # metadata only; file-backed validation belongs to this runtime.
        def verify(sql):
            for value in values:
                self._validate_log_request(sql,execution,value['category'],value)
        self._run(verify)
        return values,identity,hashes

    def log(self,execution,event_key,method,*args,**kwargs):
        p=_execution(execution);_token(event_key,'EVT_')
        if method not in _METHODS:raise ValueError('INVALID_MANAGED_LOG_METHOD')
        # Existing EventLog methods perform field validation before _emit.
        log=object.__new__(_ValidatedEvent)
        log.layout=self.layout;log.channel=_CHANNEL[p.prefix];log.execution_code=execution
        log.work_code=execution.rsplit('-',1)[0];log._seq=0;log._durable_event_key=event_key;log._manager=self
        log._file_plan=dict(action='ARTIFACT_LOG',args=dict(execution=execution,event_key=event_key,method=method,args=args,kwargs=kwargs))
        with self.runtime._gate.hold(p.account_code):
            return getattr(log,method)(*args,**kwargs)

    def _record_event(self,log,category,event_code,outcome,fields,level):
        execution=log.execution_code; key=log._durable_event_key; ref=_log_relative(execution)
        digest=_payload(log._event_payload(category,event_code,outcome,fields,level))
        def inspect(sql):
            validate_artifact_refs(sql,allow_unresolved=True);self._active(sql,execution,new=False)
            self._validate_log_request(sql,execution,category,fields)
            return sql.execute('SELECT * FROM log_event_refs WHERE execution=? ORDER BY seq',(execution,))[0]
        rows=self._run(inspect); old=next((r for r in rows if r[1]==key),None)
        if old:
            if old[3]!=digest:raise BoundaryError('LOG_EVENT_CONTENT_CONFLICT')
            values,identity,hashes=self._log_evidence(execution,rows)
        else:
            if any(r[4]=='PENDING' for r in rows):raise BoundaryError('LOG_EVENT_UNRESOLVED')
            values,identity,hashes=self._log_evidence(execution,rows)
            seq=len(rows)+1
            # The account gate is held. Freeze the new row/bytes exactly once
            # after validating the previous lines, before reserving/append.
            log._seq=seq-1
            prepared=log._build_row(category,event_code,outcome,fields,level)
            line=EventLog._line_bytes(prepared)
            if _payload(prepared)!=digest:raise BoundaryError('LOG_PREPARED_PAYLOAD_MISMATCH')
            expected_hashes=[*hashes,hashlib.sha256(line).hexdigest()]
            def reserve(sql):
                self._active(sql,execution,new=False)
                self._validate_log_request(sql,execution,category,fields)
                sql.execute("INSERT INTO log_event_refs VALUES(?,?,?,?,'PENDING',?,NULL,NULL)",(execution,key,seq,digest,ref))
            self._run(reserve,write=True)
            def publish():
                if not rows:
                    self._ensure_base('data/logistics/logs')
                    writer=EventLog(self.layout,log.channel,execution)
                else:
                    writer=object.__new__(EventLog)
                    writer.layout=self.layout;writer.channel=log.channel;writer.execution_code=execution;writer.work_code=log.work_code
                    writer.path=self.root.path/ref;writer._lock=Lock();writer._seq=len(rows);writer._blocked=False;writer._identity=identity
                writer._durable_event_key=key
                writer._emit_prepared(prepared,line)
                return writer._identity
            written_identity=self._publish_file(log._file_plan,ref,line,append=True,writer=publish)
            old=(execution,key,seq,digest,'PENDING',ref,None,None)
            rows=[*rows,old];values,identity,hashes=self._log_evidence(execution,rows)
            if hashes!=expected_hashes or values[-1]!=prepared or identity!=written_identity:
                raise BoundaryError('LOG_PREPARED_APPEND_MISMATCH')
        return self._confirm_log(old,values,identity,hashes)

    def _confirm_log(self,old,values,identity,hashes):
        execution,key,seq,_,state,*_=old; idx=seq-1
        if state=='PENDING':
            def confirm(sql):
                if sql.execute("UPDATE log_event_refs SET state='STORED',line_sha256=?,file_identity=? WHERE execution=? AND event_key=? AND state='PENDING'",
                               (hashes[idx],_canonical(list(identity)),execution,key))[1]!=1:raise BoundaryError('LOG_INTENT_CONFLICT')
            self._run(confirm,write=True)
        return values[idx]

    def recover_log(self,execution,event_key):
        """Recover a complete existing JSONL event using the reserved digest."""
        p=_execution(execution);_token(event_key,'EVT_')
        with self.runtime._gate.hold(p.account_code):
            rows=self._run(lambda sql:(validate_artifact_refs(sql,allow_unresolved=True),
                    sql.execute('SELECT * FROM log_event_refs WHERE execution=? ORDER BY seq',(execution,))[0])[1])
            old=next((r for r in rows if r[1]==event_key),None)
            if old is None:raise BoundaryError('LOG_EVENT_NOT_RESERVED')
            return self._confirm_log(old,*self._log_evidence(execution,rows))

    def verify_account_raw(self,account):
        rows=self._run(lambda sql:sql.execute("""SELECT a.* FROM request_attempts a
             JOIN execution_attempts e ON a.execution=e.execution JOIN work_executions w ON e.work=w.work
             WHERE w.account=? AND w.state NOT IN ('SUCCEEDED','ROLLED_OVER') ORDER BY a.execution,a.request_no,a.attempt_no""",(account,))[0])
        for row in rows:
            if row[6]!='STORED':raise BoundaryError('UNRESOLVED_RAW_REFERENCE')
            self._raw_evidence(row)

    def _verify_refs(self,raw,logs):
        # Existing content validators shared with the narrowly scoped V2
        # pre-file observer. Caller must establish the exact permitted rows.
        for row in raw:self._raw_evidence(row)
        for execution in sorted({r[0] for r in logs}):self._log_evidence(execution,[r for r in logs if r[0]==execution])
        from ._channel_capture_v3 import verify_applied_raw_captures
        self._run(lambda sql:verify_applied_raw_captures(sql,self,raw))
        return {r[10] for r in raw}|{r[5] for r in logs}

    def verify_all(self):
        raw,logs=self._run(lambda sql:validate_artifact_refs(sql,allow_unresolved=False))
        return self._verify_refs(raw,logs)

    def cleanup_plan(self):
        return self._inventory_plan(self.verify_all())

    def _inventory_plan(self,refs):
        files={self.root.path/r for r in refs}; data=self.root.path/'data'
        dirs={data}
        for f in files:dirs.update(p for p in f.parents if p==data or data in p.parents)
        actual_files=set();actual_dirs={data}
        def scan(path):
            for child in path.iterdir():
                info=child.lstat()
                if stat.S_ISDIR(info.st_mode):
                    self.root._check(child,True,private=False);actual_dirs.add(child);scan(child)
                else:self.root._check(child,False,private=False);actual_files.add(child)
        self.root.validate();scan(data)
        if actual_files!=files or actual_dirs!=dirs:raise BoundaryError('UNEXPECTED_ARTIFACT_ENTRY')
        return {p:_identity(p.lstat()) for p in files},{p:_identity(p.lstat()) for p in dirs}

    def cleanup(self,plan):
        # Caller has already verified normal workflow termination and DB close.
        files,dirs=plan;self.root.validate()
        for f,identity in files.items():
            if _identity(self.root._check(f,False,private=False))!=identity:raise BoundaryError('ARTIFACT_FILE_CHANGED')
        for d,identity in dirs.items():
            if _identity(self.root._check(d,True,private=False))!=identity:raise BoundaryError('ARTIFACT_DIRECTORY_CHANGED')
        for f,identity in files.items():
            if _identity(self.root._check(f,False,private=False))!=identity:raise BoundaryError('ARTIFACT_FILE_CHANGED')
            f.unlink()
        for d in sorted(dirs,key=lambda p:len(p.parts),reverse=True):
            if _identity(self.root._check(d,True,private=False))!=dirs[d]:raise BoundaryError('ARTIFACT_DIRECTORY_CHANGED')
            d.rmdir()
        self.root._data_id=None;self.root.cleanup()
