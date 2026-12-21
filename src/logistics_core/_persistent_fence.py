"""Durable external lifecycle record. No business SQL and no replay authority."""
import hashlib
import json
import os
import re
import uuid

from . import _persistent_boundary as pb
from ._db_boundary import BoundaryError
from .operation_store import _canonical as _business_canonical

_LIMIT=4*1024*1024
_INTENT_LIMIT=2*1024*1024
_NAMES={'MASTER':'master.fence.json','OPERATIONS':'operations.fence.json'}


def _intent_limit(binding):
    from ._persistent_schema import _Binding,_MANAGED_OPS_BINDINGS
    return None if type(binding) in (_Binding,*_MANAGED_OPS_BINDINGS) and binding.input_limit_version==2 else _INTENT_LIMIT


def _fence_limit(binding):
    return None if _intent_limit(binding) is None else _LIMIT


def _digest(value,*,limit=_LIMIT):
    return hashlib.sha256(pb._canonical(value,limit=limit)).hexdigest()


def _valid_digest(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def _initial_record(binding, evidence):
    return dict(lifecycle_version=1,pair_id=binding.pair_id,
                descriptor_sha256=binding.descriptor_sha256,role=binding.role,
                logical_identity=binding.logical_identity,generation=1,
                business_schema_version=binding.business_schema_version,
                epoch=0,record_seq=1,state='CLEAN',owner_instance=None,
                scope=binding.role,reason='INITIALIZED',last_terminal=evidence,
                pending_intent=None)


def _check_record(record,binding):
    base=_initial_record(binding,None)
    immutable=('lifecycle_version','pair_id','descriptor_sha256','role','logical_identity','generation','business_schema_version')
    if (type(record) is not dict or set(record)!=set(base) or
            any(type(record[k]) is not type(base[k]) or record[k]!=base[k] for k in immutable) or
            type(record['epoch']) is not int or not 0<=record['epoch']<2**63 or
            type(record['record_seq']) is not int or not 1<=record['record_seq']<2**63 or
            record['record_seq']<record['epoch']+1 or
            record['state'] not in ('CLEAN','DIRTY','HOLD') or
            record['scope']!=binding.role or
            record['reason'] not in ('INITIALIZED','OWNER_OPEN','COMMAND_PENDING','COMMAND_TERMINAL','NORMAL_CLOSE','UNCONFIRMED') or
            type(record['last_terminal']) is not dict or
            set(record['last_terminal'])!={'content_sha256','revision_or_count','terminal'} or
            not _valid_digest(record['last_terminal']['content_sha256']) or
            type(record['last_terminal']['revision_or_count']) is not int or
            record['last_terminal']['revision_or_count']<0 or
            record['last_terminal']['terminal'] not in ('INITIALIZED','APPLIED','NOT_APPLIED','NORMAL_CLOSE')):
        raise BoundaryError('PERSISTENT_FENCE_INVALID')
    if record['state']=='CLEAN':
        if record['pending_intent'] is not None or record['owner_instance'] is not None or record['reason'] not in ('INITIALIZED','NORMAL_CLOSE'):
            raise BoundaryError('PERSISTENT_FENCE_INVALID')
    elif type(record['owner_instance']) is not str or not re.fullmatch(r'[0-9a-f]{32}',record['owner_instance']):
        raise BoundaryError('PERSISTENT_FENCE_INVALID')
    pending=record['pending_intent']
    if pending is not None:
        if (type(pending) is not dict or set(pending)!={'intent','intent_sha256','prior','key','action','scope'} or
                not _valid_digest(pending['intent_sha256']) or
                pending['prior']!=record['last_terminal'] or
                hashlib.sha256(_business_canonical(pending['intent']).encode('utf-8')).hexdigest()!=pending['intent_sha256'] or
                type(pending['key']) is not str or type(pending['action']) is not str or type(pending['scope']) is not str or
                (_intent_limit(binding) is not None and len(_business_canonical(pending['intent']).encode('utf-8'))>_intent_limit(binding))):
            raise BoundaryError('PERSISTENT_FENCE_INVALID')
    return record


def _publish(path, value, *, root_id, check, previous=None, limit=_LIMIT, _phase_check=None):
    """Shared checked publication of descriptor, READY and fences.

    `check` validates the stable lease/root/anchor, not the mutable stage name.
    First publication never clobbers. Replacements require the exact old value
    and file identity. A failed publication cannot be retried by this owner.
    """
    # Only the two exact managed phase callbacks perform the same full
    # validation as check(). Generic publishers retain every original check.
    combined=False
    if _phase_check is not None:
        from ._ledger_publication import _LivePublication, _Invocation, _call_valid
        from ._ledger_terminal import _ClosedPublication
        from types import MethodType
        if type(check) is MethodType and type(_phase_check) is MethodType:
            owner=check.__self__
            if owner is _phase_check.__self__ and type(owner) in (_LivePublication,_ClosedPublication):
                cls=type(owner)
                phase=cls._phase if cls is _LivePublication else cls.advance
                combined=(check.__func__ is cls.check and _phase_check.__func__ is phase
                          and type(owner.deadline) is _Invocation
                          and _call_valid(owner.fence,owner.deadline))
    check()
    stage=path.with_name('.'+path.name+'.stage')
    raw=pb._canonical(value,limit=limit)
    if previous is None:
        if path.exists() or path.is_symlink():
            raise BoundaryError('PERSISTENT_PUBLICATION_EXISTS')
        old_id=None
    else:
        old_id=pb._check(path,False,private=True)
        if pb._read_file(path,limit=limit)!=previous:
            raise BoundaryError('PERSISTENT_PUBLICATION_STALE')
    if _phase_check is not None:
        _phase_check("BEFORE_STAGE",old_id,None)
    stage_id=pb._new_file(stage,raw)
    if _phase_check is not None:
        _phase_check("AFTER_STAGE_CREATE",old_id,stage_id)
    if not combined: check()
    if pb._check(stage,False,private=True)!=stage_id:
        raise BoundaryError('PERSISTENT_STAGE_CHANGED')
    if previous is not None:
        if pb._check(path,False,private=True)!=old_id or pb._read_file(path,limit=limit)!=previous:
            raise BoundaryError('PERSISTENT_PUBLICATION_STALE')
    if _phase_check is not None:
        _phase_check("BEFORE_REPLACE",old_id,stage_id)
    pb._move_stage(stage,path,stage_id,old_id=old_id)
    pb._fsync_dir(path.parent,root_id)
    # Let the live permit advance from stage-present to target-replaced
    # before the shared full inventory check. The phase also checks readback;
    # the original independent target identity/value check remains below.
    if _phase_check is not None:
        _phase_check("AFTER_REPLACE_AND_DIR_FLUSH",old_id,stage_id)
    if not combined: check()
    if pb._check(path,False,private=True)!=stage_id or pb._read_file(path,limit=limit)!=value:
        raise BoundaryError('PERSISTENT_PUBLICATION_CHANGED')
    return stage_id


class _Fence:
    """State machine tied to a single held role lease. No dirty recovery."""
    def __init__(self,inventory,binding):
        self.inventory=inventory; self.binding=binding
        inventory._clean_marker()
        self.path=inventory.path/_NAMES[binding.role]
        self.file_id=pb._check(self.path,False,private=True)
        self.record=self._read(); self.failed=False
        if pb._check(self.path,False,private=True)!=self.file_id:
            raise BoundaryError('PERSISTENT_FENCE_CHANGED')
        if self.record['state']!='CLEAN':
            raise BoundaryError('PERSISTENT_DIRTY_RESTART_HOLD')
        self.owner=uuid.uuid4().hex
        self.opened=False

    def _read(self):
        self.inventory.validate()
        return _check_record(pb._read_file(self.path,limit=_fence_limit(self.binding)),self.binding)

    def check(self):
        if self.failed or pb._check(self.path,False,private=True)!=self.file_id or self._read()!=self.record:
            self.failed=True
            raise BoundaryError('PERSISTENT_FENCE_CHANGED')

    def _change(self,**changes):
        self.check()
        new=dict(self.record,record_seq=self.record['record_seq']+1,**changes)
        _check_record(new,self.binding)
        try:
            self.file_id=_publish(self.path,new,root_id=self.inventory.root_id,check=self.inventory.check_lease,previous=self.record,limit=_fence_limit(self.binding))
        except BaseException:
            self.failed=True
            raise
        self.record=new

    def confirm_clean(self,evidence):
        self.check()
        if self.record['state']!='CLEAN' or any(self.record['last_terminal'][k]!=evidence[k] for k in ('content_sha256','revision_or_count')):
            self.failed=True
            raise BoundaryError('PERSISTENT_CLEAN_EVIDENCE_MISMATCH')

    def open_owner(self):
        if self.opened or self.record['state']!='CLEAN':
            raise BoundaryError('PERSISTENT_OWNER_OPEN_BLOCKED')
        self.inventory._activate_marker()
        self._change(state='DIRTY',epoch=self.record['epoch']+1,owner_instance=self.owner,reason='OWNER_OPEN')
        self.opened=True

    def intent(self,key,action,scope,canonical_intent):
        if not self.opened or self.record['state']!='DIRTY' or self.record['pending_intent'] is not None:
            raise BoundaryError('PERSISTENT_PENDING_COMMAND')
        # Keep the existing business canonical semantics; the envelope is UTF-8
        # and contains the exact parsed canonical data and its digest.
        if type(canonical_intent) is not str or (_intent_limit(self.binding) is not None and len(canonical_intent.encode('utf-8'))>_intent_limit(self.binding)):
            raise BoundaryError('PERSISTENT_COMMAND_INPUT_LIMIT')
        intent=json.loads(canonical_intent)
        if _business_canonical(intent)!=canonical_intent:
            raise BoundaryError('PERSISTENT_INTENT_NOT_CANONICAL')
        pending=dict(intent=intent,intent_sha256=hashlib.sha256(canonical_intent.encode('utf-8')).hexdigest(),prior=self.record['last_terminal'],key=key,action=action,scope=scope)
        self._change(reason='COMMAND_PENDING',pending_intent=pending)

    def terminal(self,evidence):
        if not self.opened or self.record['pending_intent'] is None:
            raise BoundaryError('PERSISTENT_NO_PENDING_COMMAND')
        self._change(reason='COMMAND_TERMINAL',pending_intent=None,last_terminal=evidence)

    def close(self,evidence):
        if not self.opened or self.record['state']!='DIRTY' or self.record['pending_intent'] is not None:
            raise BoundaryError('PERSISTENT_CLOSE_UNCONFIRMED')
        if any(self.record['last_terminal'][k]!=evidence[k] for k in ('content_sha256','revision_or_count')):
            raise BoundaryError('PERSISTENT_CLOSE_EVIDENCE_MISMATCH')
        self._change(state='CLEAN',owner_instance=None,reason='NORMAL_CLOSE')
        if self.inventory._marker_expected is not None:
            self.check(); self.inventory.validate()
            self.inventory._clear_marker()
            self.check()
        self.opened=False
