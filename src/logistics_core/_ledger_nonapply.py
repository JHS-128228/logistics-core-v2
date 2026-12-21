"""Same-owner positive rollback -> durable NOT_APPLIED for managed V2 work."""
import time
from . import _ledger_fence as lf, _ledger_transaction as tx, _ledger_replay as replay
from ._ledger_mutation import _inventory, _copy
from ._ledger_outcome import _closed, _closed_preapply, _LocalOutcome
from ._ledger_terminal import _ClosedPublication, _TerminalObservation
from ._ledger_cross_evidence import _cross_evidence, _cross_live_evidence
from ._ledger_publication import _LiveFence
from ._db_boundary import BoundaryError
from .database import DbResult, DbState
from .operation_store import _canonical


def _require(ok):
    if not ok:
        raise BoundaryError('DELTA_V2_NONAPPLY_UNCONFIRMED')


def _finish_nonapply(fence,db,outcome,*,deadline,prior_artifacts):
    try:
        _require(type(fence) is _LiveFence and fence._context is not None)
        c=fence._context; proof=getattr(c,'_nonapply_proof',None)
        _require(proof is not None); del c._nonapply_proof
        original,prior,artifacts,store,commit_rollback=proof
        p=fence.record['pending_intent']; binding=fence.binding; accounts=tuple(fence.inventory.descriptor['accounts'])
        _require(type(outcome) is _LocalOutcome and outcome is original and outcome.observation.ok and
                 db.last_result is outcome.observation and artifacts is prior_artifacts and store._db is db and
                 store._ledger_command_guard.fence is fence and not store._integrity_hold and
                 store._pending_command is None and db._commit_ticket is None and
                 tx._physical_expected(prior,binding)[2]==p['reserve_expected']['content_sha256'])
        if commit_rollback:
            _closed(fence,c,db,deadline)
            _require(outcome.outcome=='ROLLBACK_OBSERVED' and p['stage']=='APPLY' and
                     db.cleanup_blocked and db._reconcile_result is outcome.observation and
                     outcome.write_result.state is DbState.UNKNOWN and outcome.write_result.failure_stage=='COMMIT')
            db._accept_reconciliation(outcome.observation)
            failure=DbResult(DbState.NOT_APPLIED,failure_stage='COMMIT',error='COMMIT_NOT_APPLIED_VERIFIED',nonapply_confirmed=True)
        else:
            _closed_preapply(fence,c,db,deadline)
            _require(outcome.outcome=='PRE_APPLY_OBSERVED' and p['stage']=='RESERVE' and
                     not db.cleanup_blocked and outcome.write_result.nonapply_confirmed)
            failure=outcome.write_result
        failure_code=_canonical(dict(state='NOT_APPLIED',nonapply_confirmed=True,
            failure_stage=failure.failure_stage,error=failure.error,sqlite_code=failure.sqlite_code))
        fence._context=None; capture={}
        def write(sql):
            _cross_evidence(fence.inventory,sql,expected_artifact=p['reserve_expected']['artifact_sha256'],
                            deadline=deadline,prior_artifacts=artifacts)
            ctx=fence.begin(db,sql,deadline=deadline); capture['context']=ctx
            rows,_=tx._nonapply(ctx.witness,binding,accounts,prior,key=p['key'],plan_text=_canonical(p['intent']),failure_code=failure_code)
            _cross_live_evidence(ctx,expected_artifact=p['reserve_expected']['artifact_sha256'],prior_artifacts=artifacts)
            expected=ctx.publish_work('NONAPPLY',rows)
            capture.update(rows=rows,expected=expected)
            return expected
        result=db._run(write)
        # NONAPPLY ACK loss is never reconciled or retried.
        _require(result.ok and not db.cleanup_blocked and db.last_result is result and db._commit_ticket is None)
        ctx=capture['context']; _closed(fence,ctx,db,deadline)
        rows=capture['rows']; expected=capture['expected']
        _require(lf._same(result.value,expected,binding=fence.binding) and lf._same(fence.record['pending_intent']['expected'],expected,binding=fence.binding))
        def observe(sql):
            fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
            physical,found=replay._full_replay(sql,binding,accounts,allow_unresolved_workflow=True,
                                              allow_unresolved_refs=True,key=p['key'])
            _require(found is None and physical==tx._physical_expected(rows,binding) and
                     physical[2]==expected['content_sha256'] and _inventory(sql,binding)==rows and
                     rows['workflow_dispatches'][(p['key'],)][4:]==('NOT_APPLIED',failure_code))
            _cross_evidence(fence.inventory,sql,expected_artifact=expected['artifact_sha256'],
                            deadline=deadline,prior_artifacts=artifacts)
            fence.inventory.validate(); fence._check_record(fence.record,fence.file_id)
            return 'NONAPPLY_OBSERVED'
        observation=db._run(observe,read_only=True)
        _require(observation.ok and db.last_result is observation and not db.cleanup_blocked)
        _closed(fence,ctx,db,deadline)
        new=lf._candidate_terminal(fence.record,binding,expected)
        new_id=_ClosedPublication(fence,new,deadline).publish()
        fence.record=lf._clone(new,binding=fence.binding); fence.file_id=new_id; fence._context=None
        return _TerminalObservation(lf._clone(new,binding=fence.binding),new_id,outcome,commit_rollback,_copy(rows,binding),None),failure
    except BaseException:
        fence.failed=True
        raise
