"""V2 live inventory and single-use expected-fence publication.

Private full-only building block. The managed owner still has to prove P,
reservation/rollback tickets, artifact semantics, invocation and post-close A.
This module never issues a terminal, CLEAN, or a business authority result.
"""
import math
import time
import threading
from dataclasses import dataclass
from contextlib import contextmanager
from . import _persistent_boundary as pb, _persistent_fence as pf
from . import _persistent_pair as pp, _ledger_fence as lf, _ledger_transaction as tx
from ._persistent_runtime import _AttachedInventory
from ._persistent_schema import _MANAGED_OPS_BINDINGS
from ._ledger_live_journal import _JournalWitness
from ._ledger_mutation import _inventory
from ._db_boundary import BoundaryError

_PHASES=('BEFORE_STAGE','AFTER_STAGE_CREATE','BEFORE_REPLACE','AFTER_REPLACE_AND_DIR_FLUSH')


def _require(condition):
    if not condition:
        raise BoundaryError('PERSISTENT_LIVE_PUBLICATION_BLOCKED')


@dataclass(frozen=True, eq=False)
class _Invocation:
    fence: object
    inventory: object
    binding: object
    lease_fd: int
    thread: object
    kind: str
    owner: object
    epoch: int
    gate: object
    key: object
    action: object
    scope: object
    open_owner: object


def _same_call(a,b):
    # Old numeric proof arguments are supported only in isolated profile1
    # component fixtures. Actual managed invocations always compare identity.
    return a is b if type(a) is _Invocation or type(b) is _Invocation else a==b


def _call_valid(f, call, *, kinds=None):
    if type(call) is not _Invocation:
        return (f.binding.input_limit_version==1 and f._invocation is None and
                type(call) in (int,float) and math.isfinite(call) and time.monotonic()<call)
    if not (f._invocation is call and call.fence is f and call.inventory is f.inventory and
            call.binding is f.binding is f.inventory.binding and call.lease_fd==f._lease_fd==f.inventory.fd and
            f.inventory._live_fence is f and call.thread is threading.current_thread() and
            (kinds is None or call.kind in kinds) and not f.failed):
        return False
    r=f.record; state=r['state']; owner=r['owner_instance']; epoch=r['epoch']; pending=r['pending_intent']
    if call.kind=='OPEN':
        return pending is None and ((state,owner,epoch)==('CLEAN',None,call.epoch) or
               (state,owner,epoch)==('DIRTY',call.open_owner,call.epoch+1))
    if call.kind=='RECOVER':
        return (f.binding.business_schema_version in (5,6,7) and state=='DIRTY' and
                ((owner==call.owner and epoch==call.epoch and (pending is None or pending['stage']=='APPLY')) or
                 (owner==call.open_owner and epoch==call.epoch+1 and pending is None)))
    if call.kind=='CLOSE':
        return pending is None and epoch==call.epoch and ((state,owner) in
               (('DIRTY',call.owner),('CLEAN',None),('HOLD',call.owner)))
    if (state,owner,epoch)!=('DIRTY',call.owner,call.epoch): return False
    if call.kind=='READ':
        return pending is None and (call.gate is None or (not call.gate._blocked and not call.gate._removed and call.scope in call.gate._active))
    if call.kind not in ('WORK','ARTIFACT') or call.gate is None or call.gate._blocked or call.gate._removed: return False
    if call.kind=='WORK' and call.scope not in call.gate._active: return False
    if pending is not None and (pending['key'],pending['action'],pending['scope'])!=(call.key,call.action,call.scope): return False
    return True


def _publication_allowed(f, call, new):
    if not _call_valid(f,call,kinds=('OPEN','RECOVER','CLOSE','WORK','ARTIFACT')): return False
    if type(call) is not _Invocation: return True
    old=f.record; p=new['pending_intent']; prior=old['pending_intent']
    if call.kind=='OPEN':
        return old['state']=='CLEAN' and new==lf._candidate_open(old,f.binding,call.open_owner)
    if call.kind=='RECOVER':
        proof=getattr(f,'_recovery_proof',None)
        if proof is None: return False
        limit,db,checked,record,identity,candidate=proof
        return (limit is call and db._root.inventory is f.inventory and db.last_result is checked and
                checked.ok and not db.cleanup_blocked and not f.inventory._quarantine and
                f.inventory._marker_expected==b'\x01' and identity==f.file_id and
                lf._same(record,old,binding=f.binding) and candidate==new and
                new==lf._candidate_recover(old,f.binding,call.open_owner))
    if call.kind=='CLOSE':
        if old['state']=='DIRTY': return new==lf._candidate_close(old,f.binding)
        return old['state']=='CLEAN' and new==lf._candidate(old,f.binding,state='HOLD',owner_instance=call.owner,reason='UNCONFIRMED')
    if (new['state'],new['owner_instance'],new['epoch'])!=('DIRTY',call.owner,call.epoch): return False
    if p is not None and ((p['key'],p['action'],p['scope'])!=(call.key,call.action,call.scope) or
                          call.scope not in call.gate._active): return False
    if prior is None: return p is not None and p['stage']=='INTENT'
    if p is None: return new['reason']=='COMMAND_TERMINAL'
    return call.kind=='ARTIFACT' and p['stage'] in ('RAW_FILE','LOG_FILE')


class _LiveFence:
    """Exact expected old record from the owner, not a disk-derived baseline."""
    def __init__(self,inventory,record,file_id,*,_clean=False,_recover=False):
        _require(type(inventory) is _AttachedInventory and inventory.role=='OPERATIONS'
                 and type(inventory.binding) in _MANAGED_OPS_BINDINGS
                 and getattr(inventory,'_live_fence',None) is None)
        inventory.validate()
        self.inventory=inventory; self.binding=inventory.binding
        self.path=inventory.path/pf._NAMES['OPERATIONS']
        self.record=lf._clone(lf._check_record(record,self.binding),binding=self.binding); self.file_id=file_id
        pending=self.record['pending_intent']
        _require((self.record['state']=='CLEAN' and pending is None) if _clean else
                 (self.record['state']=='DIRTY' and ((inventory.binding.business_schema_version in (5,6,7) and
                  (pending is None or pending['stage']=='APPLY')) if _recover else pending is not None)))
        self.failed=False; self._context=None; self._invocation=None
        self._invocation_lock=threading.Lock()
        self._owner=self.record['owner_instance']; self._epoch=self.record['epoch']
        self._lease_fd=inventory.fd
        self._check_record(self.record,self.file_id)
        inventory._live_fence=self

    @contextmanager
    def invocation(self,kind,*,gate=None,key=None,action=None,scope=None,open_owner=None):
        from .account_gate import AccountBusy
        if not self._invocation_lock.acquire(blocking=False):
            raise AccountBusy('INVOCATION_BUSY')
        try:
            _require(self._invocation is None and not self.failed and self._context is None and
                     kind in ('OPEN','RECOVER','CLOSE','READ','WORK','ARTIFACT'))
            self.inventory.check_lease()
            call=_Invocation(self,self.inventory,self.binding,self._lease_fd,threading.current_thread(),kind,
                             self._owner,self._epoch,gate,key,action,scope,open_owner)
            self._invocation=call
            try:
                _require(_call_valid(self,call))
                yield call
            finally:
                # Revoke even on an unconfirmed outcome; retain failure/evidence.
                self._invocation=None
        finally:
            self._invocation_lock.release()

    def _check_record(self,record,identity):
        self.inventory.check_lease()
        _require(not self.failed and self.inventory.fd==self._lease_fd
                 and pb._check(self.path,False,private=True)==identity
                 and lf._same(lf._check_record(pb._read_file(self.path,limit=lf._fence_limit(self.binding)),self.binding),record,binding=self.binding))

    def begin(self,db,sql,*,deadline):
        try:
            _require(not self.failed and self._context is None and self.inventory.fd==self._lease_fd
                     and type(db._root) is pp._PairFile and db._root.inventory is self.inventory
                     and db.path==self.inventory.path/pp._OPS
                     and _call_valid(self,deadline,kinds=('WORK','ARTIFACT'))
                     and (deadline.scope in deadline.gate._active if type(deadline) is _Invocation
                          else deadline-time.monotonic()<=60))
            self.inventory.validate()
            old_raw=pb._canonical(self.record,limit=lf._fence_limit(self.binding))
            old=lf._parse_record(old_raw,self.binding); old_id=self.file_id
            binding_row=self.binding.row
            self._check_record(old,old_id)
            context=_LivePublication(self,db,sql,deadline,old,old_id,old_raw,binding_row)
            self._context=context
            context.check()
            return context
        except BaseException:
            self.failed=True
            raise


class _LivePublication:
    def __init__(self,fence,db,sql,deadline,old,old_id,old_raw,binding_row):
        self.fence=fence; self.inventory=fence.inventory; self.binding=fence.binding
        self._deadline=deadline; self.old=old; self.old_id=old_id
        # Fixed independent expected bytes, scoped to this transaction only.
        self._old_raw=old_raw; self._binding_row=binding_row
        self.new=None; self.new_raw=None; self.stage_id=None; self.journal_id=None
        self.phase=0; self.active=True; self.published=False; self.attempted=False
        self._ready_to_commit=False
        self.witness=_JournalWitness(db,sql,self.binding)
        self.witness._publication=self

    @property
    def invocation(self):
        return self._deadline

    @property
    def deadline(self):
        # Legacy component fixture spelling; managed callers carry _Invocation.
        return self.invocation

    def _inventory_entries(self):
        f=self.fence
        _require(self.active and not f.failed and f._context is self and
                 f.inventory._live_fence is f and _call_valid(f,self.deadline,kinds=('WORK','ARTIFACT')) and
                 (type(self.invocation) is not _Invocation or self.invocation.scope in self.invocation.gate._active) and
                 f.inventory.fd==f._lease_fd and f.record['owner_instance']==f._owner and
                 f.record['epoch']==f._epoch and f.inventory is self.inventory and
                 f.binding is self.binding is self.inventory.binding and
                 self.binding.row==self._binding_row and self.witness._publication is self and
                 type(self.phase) is int and 0<=self.phase<=4 and
                 (self.attempted or self.phase==0))
        journal=self.witness.observe()
        if self.attempted:
            _require(journal==self.journal_id and self.witness._sealed)
        extras={}
        if journal is not None: extras[pp._OPS+'-journal']=journal
        _require(pb._canonical(self.old,limit=lf._fence_limit(self.binding))==self._old_raw)
        if self.attempted:
            _require(type(self.new_raw) is bytes and pb._canonical(self.new,limit=lf._fence_limit(self.binding))==self.new_raw)
        owner_raw=pb._canonical(f.record,limit=lf._fence_limit(self.binding))
        if self.published:
            _require(self.attempted and self.phase==4 and f.file_id==self.stage_id and owner_raw==self.new_raw)
        else:
            _require(f.file_id==self.old_id and owner_raw==self._old_raw)
        # Preserve the original lease check; observe actual bounded bytes each time.
        f.inventory.check_lease()
        identity,raw=(self.stage_id,self.new_raw) if self.phase==4 else (self.old_id,self._old_raw)
        _require(not f.failed and f.inventory.fd==f._lease_fd and identity is not None and
                 pb._read_bytes(f.path,limit=lf._fence_limit(self.binding),expected=identity)==raw)
        if self.phase in (2,3):
            stage=f.path.with_name('.'+f.path.name+'.stage')
            _require(self.stage_id is not None and pb._check(stage,False,private=True)==self.stage_id
                     and pb._canonical(pb._read_file(stage,limit=lf._fence_limit(self.binding)),limit=lf._fence_limit(self.binding))==self.new_raw)
            extras[stage.name]=self.stage_id
        return extras

    def check(self):
        _require(self.active)
        try: self.inventory._validate_live(self)
        except BaseException:
            self.fence.failed=True
            raise

    def _phase(self,name,old_id,stage_id):
        _require(self.attempted and not self.published and self.phase<4 and
                 name==_PHASES[self.phase] and old_id==self.old_id)
        if self.phase==0:
            _require(stage_id is None)
        elif self.phase==1:
            _require(stage_id is not None and stage_id!=self.old_id)
            self.stage_id=stage_id
        else:
            _require(stage_id==self.stage_id)
        self.phase+=1
        self.check()

    def publish_work(self,stage,expected_rows):
        """Only after the original final validators. No terminal or rollback proof.

        `expected_rows` is the independent C1 map; provenance and MASTER/
        artifact checks remain the enclosing owner's responsibility.
        """
        try:
            _require(not self.attempted and not self.published)
            self.check()
            # Require the actual full SQL state, not just a matching digest.
            _require(_inventory(self.witness,self.binding)==expected_rows)
            accounts=tuple(self.inventory.descriptor['accounts'])
            _require(tx._full(self.witness,self.binding,accounts)==tx._physical_expected(expected_rows,self.binding))
            self.check()
            expected=lf._work_commitment(self.old,self.binding,stage,expected_rows)
            self.new=lf._candidate_work_stage(self.old,self.binding,stage,expected)
            return self._publish_expected(expected)
        except BaseException:
            self.fence.failed=True
            raise

    def publish_artifact_prefile(self,stage,prior,expected_rows,prior_artifacts):
        """Existing live journal permit, limited to SQL before file writing."""
        try:
            _require(not self.attempted and not self.published)
            self.check()
            _require(_inventory(self.witness,self.binding)==expected_rows)
            accounts=tuple(self.inventory.descriptor['accounts'])
            _require(tx._full(self.witness,self.binding,accounts)==tx._physical_expected(expected_rows,self.binding))
            expected=lf._artifact_prefile_commitment(self.old,self.binding,stage,prior,expected_rows)
            from ._ledger_cross_evidence import _cross_live_evidence,_ArtifactEvidence
            _require(type(prior_artifacts) is _ArtifactEvidence and prior_artifacts.digest==expected['artifact_sha256'])
            _cross_live_evidence(self,expected_artifact=expected['artifact_sha256'],prior_artifacts=prior_artifacts,
                                 prefile=(self.old,stage,expected_rows))
            self.new=lf._candidate_artifact_prefile(self.old,self.binding,stage,expected)
            return self._publish_expected(expected)
        except BaseException:
            self.fence.failed=True
            raise

    def publish_artifact_stored(self,stage,prior,expected_rows,file_proof,artifacts):
        try:
            _require(not self.attempted and not self.published)
            self.check()
            _require(_inventory(self.witness,self.binding)==expected_rows)
            accounts=tuple(self.inventory.descriptor['accounts'])
            _require(tx._full(self.witness,self.binding,accounts)==tx._physical_expected(expected_rows,self.binding))
            expected=lf._artifact_stored_commitment(self.old,self.binding,stage,prior,expected_rows,file_proof)
            from ._ledger_cross_evidence import _cross_live_evidence,_ArtifactEvidence
            _require(type(artifacts) is _ArtifactEvidence and artifacts.digest==expected['artifact_sha256'])
            _cross_live_evidence(self,expected_artifact=expected['artifact_sha256'],prior_artifacts=artifacts)
            self.new=lf._candidate_artifact_stored(self.old,self.binding,stage,expected)
            return self._publish_expected(expected)
        except BaseException:
            self.fence.failed=True
            raise

    def _publish_expected(self,expected):
        raw=pb._canonical(self.new,limit=lf._fence_limit(self.binding))
        lf._parse_record(raw,self.binding)
        self.new_raw=raw
        self.witness.seal(); self.journal_id=self.witness.observe(); self.attempted=True
        self.check()
        f=self.fence
        new_id=pf._publish(f.path,self.new,root_id=self.inventory.root_id,check=self.check,
                           previous=self.old,_phase_check=self._phase,limit=lf._fence_limit(self.binding))
        _require(self.phase==4 and new_id==self.stage_id)
        f.record=lf._clone(self.new,binding=self.binding); f.file_id=new_id; self.published=True
        self.check()
        return expected

    def before_commit(self):
        try:
            _require(self.published and self.attempted and self.phase==4)
            self.check()
            self.fence._check_record(self.new,self.stage_id)
            self.check()
            self._ready_to_commit=True
        except BaseException:
            self.fence.failed=True
            raise

    def revoke(self):
        self.active=False
        # An incomplete publication can never be retried by this owner.
        # A source-classified business rejection may proceed only to an
        # explicit post-close rollback observation, never to COMMIT.
        business_abort=(getattr(self,'_business_abort',None) is not None and
                        not self.attempted and not self.published)
        from ._ledger_outcome import _sql_abort_closed
        sql_abort=_sql_abort_closed(self)
        if (not self._ready_to_commit and not business_abort and not sql_abort) or (self.witness._failed and not sql_abort):
            self.fence.failed=True
        # Keep context associated until the future post-close owner proves
        # G/A and explicitly advances. No automatic new transaction here.
