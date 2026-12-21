"""Private terminal publication after an original cross-checked SQL observation.

No public command entry, restart recovery, CLEAN close, or trusted-P promotion.
The managed command adapter must still bind the original pending command and
use the result only after all enclosing owner obligations have been met.
"""
from dataclasses import dataclass
from . import _ledger_fence as lf, _ledger_v2 as fmt
from . import _persistent_boundary as pb, _persistent_fence as pf
from ._ledger_outcome import _closed, _LocalOutcome
from ._ledger_publication import _LiveFence, _PHASES, _call_valid, _same_call, _publication_allowed
from ._ledger_transaction import _physical_expected
from ._db_boundary import BoundaryError
from .database import DbState


def _require(ok):
    if not ok:
        raise BoundaryError('DELTA_V2_TERMINAL_UNCONFIRMED')


@dataclass(frozen=True)
class _TerminalObservation:
    # Not a RuntimeResult; no authorization of public work or next command.
    record: dict
    identity: tuple
    outcome: _LocalOutcome
    observation_only: bool
    rows: object
    logical_body: object


class _ClosedPublication:
    """Exact stage-only inventory exception; never permits a DB journal."""
    def __init__(self, fence, new, deadline):
        _require(type(fence) is _LiveFence and not fence.failed and
                 (fence._context is None or not fence._context.active) and
                 _publication_allowed(fence,deadline,new))
        if getattr(deadline,'kind',None)=='RECOVER':
            fence._recovery_proof=None  # one-use, even if publication subsequently fails
        lf._check_record(new,fence.binding)
        self.fence=fence; self.inventory=fence.inventory; self.deadline=deadline
        self.old=lf._clone(fence.record,binding=fence.binding); self.old_id=fence.file_id
        self.new=lf._clone(new,binding=fence.binding); self.raw=pb._canonical(new,limit=lf._fence_limit(self.fence.binding))
        self.phase=0; self.stage_id=None; self.active=True

    def _inventory_entries(self):
        f=self.fence
        _require(self.active and not f.failed and self.inventory._live_fence is f
                 and f.inventory is self.inventory and f.inventory.fd==f._lease_fd
                 and _call_valid(self.fence,self.deadline) and f.file_id==self.old_id
                 and lf._same(f.record,self.old,binding=self.fence.binding) and
                 pb._canonical(self.new,limit=lf._fence_limit(self.fence.binding))==self.raw)
        f._check_record(self.new if self.phase==4 else self.old,
                        self.stage_id if self.phase==4 else self.old_id)
        if self.phase in (2,3):
            stage=f.path.with_name('.'+f.path.name+'.stage')
            _require(pb._check(stage,False,private=True)==self.stage_id and
                     pb._canonical(pb._read_file(stage,limit=lf._fence_limit(self.fence.binding)),limit=lf._fence_limit(self.fence.binding))==self.raw)
            return {stage.name:self.stage_id}
        return {}

    def check(self):
        self.inventory._validate_closed_publication(self)

    def advance(self, name, old_id, stage_id):
        _require(self.active and self.phase<4 and name==_PHASES[self.phase] and old_id==self.old_id)
        if self.phase==0: _require(stage_id is None)
        elif self.phase==1:
            _require(stage_id is not None and stage_id!=old_id)
            self.stage_id=stage_id
        else: _require(stage_id==self.stage_id)
        self.phase+=1; self.check()

    def publish(self):
        try:
            new_id=pf._publish(self.fence.path,self.new,root_id=self.inventory.root_id,
                               check=self.check,previous=self.old,_phase_check=self.advance,limit=lf._fence_limit(self.fence.binding))
            _require(self.phase==4 and new_id==self.stage_id)
            self.inventory.validate()
            self.fence._check_record(self.new,new_id)
            _require(_call_valid(self.fence,self.deadline))
            return new_id
        finally:
            self.active=False


def _finish_apply(fence, db, outcome, *, deadline, prior_artifacts):
    """Consume the original observation once and durably publish APPLIED.

    A locally observed result, copied result, wrong owner, altered receipt, or
    intervening SQL cannot confer this capability. This is the private final
    publication component, not the full managed owner/P/command adapter.
    """
    try:
        _require(type(fence) is _LiveFence and fence._context is not None)
        c=fence._context; proof=getattr(c,'_terminal_proof',None)
        _require(proof is not None)
        del c._terminal_proof
        _closed(fence,c,db,deadline)
        original, rows, expected, body, artifacts, mode, store=proof
        _require(mode in ('UNKNOWN','CONFIRMED','NORMAL'))
        ack_loss=mode=='UNKNOWN'
        _require(store._db is db and store._pending_command is None and
                 store._ledger_command_guard.fence is fence and not store._integrity_hold and
                 type(outcome) is _LocalOutcome and outcome is original and
                 outcome.outcome=='APPLY_OBSERVED' and outcome.observation.ok and
                 db.last_result is outcome.observation and prior_artifacts is artifacts and
                 fence.record['pending_intent']['stage']=='APPLY' and
                 lf._same(expected,fence.record['pending_intent']['expected'],binding=fence.binding) and
                 _physical_expected(rows,fence.binding)[2]==expected['content_sha256'] and
                 artifacts.digest==expected['artifact_sha256'] and db._commit_ticket is None)
        if ack_loss:
            _require(outcome.write_result.state is DbState.UNKNOWN and
                     outcome.write_result.failure_stage=='COMMIT' and db.cleanup_blocked and
                     db._reconcile_result is outcome.observation)
        elif mode=='CONFIRMED':
            w=outcome.write_result
            _require(fence.binding.business_schema_version in (5,6,7) and w.state is DbState.APPLIED and
                     w.failure_stage=='COMMIT' and w.error and not w.rollback_error and not w.cleanup_errors and
                     not db.cleanup_blocked and not fence.inventory._quarantine and fmt._bytes(w.value)==body)
        else:
            _require(outcome.write_result.ok and not db.cleanup_blocked and
                     fmt._bytes(outcome.write_result.value)==body)
        new=lf._candidate_terminal(fence.record,fence.binding,expected)
        new_id=_ClosedPublication(fence,new,deadline).publish()
        # Accept only the executor's original successful observation. A failure
        # here leaves this owner poisoned even though the fence may be durable.
        if ack_loss:
            db._accept_reconciliation(outcome.observation)
        fence.record=lf._clone(new,binding=fence.binding); fence.file_id=new_id
        fence._context=None
        return _TerminalObservation(lf._clone(new,binding=fence.binding),new_id,outcome,mode!='NORMAL',rows,fmt._parse(body))
    except BaseException:
        fence.failed=True
        raise


def _finish_artifact(owner,*,deadline):
    """Publish terminal only with the original successful STORED observation.

    The owner advances P and verifies the public read boundary afterwards.
    No special no-change, response-loss acceptance, or dirty recovery.
    """
    f=owner.fence; db=owner.db; store=owner.store
    try:
        proof=getattr(f,'_artifact_stored_proof',None)
        f._artifact_stored_proof=None
        _require(proof is not None and not owner.failed and not f.failed and
                 not store.cleanup_blocked and not store._gate._blocked and
                 store._ledger_command_guard is owner and f._context is None and
                 db._commit_ticket is None and _call_valid(f,deadline,kinds=('ARTIFACT',)))
        original,limit,observed,record,identity,prior,rows,artifacts=proof
        p=record['pending_intent']
        _require(original is owner and _same_call(limit,deadline) and observed is db.last_result and observed.ok and
                 p is not None and p['stage'] in lf._STORED and lf._same(record,f.record,binding=f.binding) and
                 identity==f.file_id and prior is owner.artifacts and observed.value==artifacts)
        owner.inv.validate(); f._check_record(record,identity)
        expected=p['expected']; physical=_physical_expected(rows,f.binding)
        _require(physical[2]==expected['content_sha256'] and artifacts.digest==expected['artifact_sha256'])
        new=lf._candidate_terminal(record,f.binding,expected)
        owner._verify_terminal(new,rows,physical)
        new_id=_ClosedPublication(f,new,deadline).publish()
        f.record=lf._clone(new,binding=f.binding); f.file_id=new_id
        return rows,artifacts
    except BaseException:
        owner.failed=f.failed=store._integrity_hold=True
        raise
