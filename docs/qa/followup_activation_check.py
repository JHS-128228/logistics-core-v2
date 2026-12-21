"""Offline activation verification. Never calls actual collection or reads CompanyData."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
import followup_r1_hash_check as baseline

ROOT = baseline.ROOT
REL = 'scripts/data02_followup.py'
ACTIVE_SHA = 'f086985bd1ce7be8912b6bd7cd533da39938e3e26896d4a5ea3558834d0f98d6'


def check(condition):
    if not condition:
        raise ValueError('verification failed')


def invoke(module, args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = module.main(args)
    return code, json.loads(out.getvalue())


def main():
    stage = 'ACTIVATION_DIFF'
    try:
        data = (ROOT / REL).read_bytes()
        old = b'FOLLOWUP_ENABLED = False\n'
        new = b'FOLLOWUP_ENABLED = True\n'
        check(hashlib.sha256(data).hexdigest() == ACTIVE_SHA)
        check(data.count(new) == 1 and old not in data)
        check(hashlib.sha256(data.replace(new, old, 1)).hexdigest() == baseline.EXPECTED[REL])
        stage = 'AUDITED_FILES_AND_CORE'
        # Reuse original offline verifier; change the expected digest only in memory.
        with patch.dict(baseline.EXPECTED, {REL: ACTIVE_SHA}), contextlib.redirect_stdout(io.StringIO()) as out:
            check(baseline.main() == 0)
        verified = json.loads(out.getvalue())
        check(verified['status'] == 'FOLLOWUP_R1_HASH_OK')
        sys.path.insert(0, str(ROOT / 'scripts'))
        import data02_followup as f
        import prepare_data02 as d
        check(Path(f.__file__).resolve() == (ROOT / REL).resolve())
        check(Path(d.__file__).resolve() == (ROOT / 'scripts/prepare_data02.py').resolve())
        stage = 'PLANS_AND_GATES'
        flags = ['--qa04-reviewed', '--allow-live-read', '--confirm-private-storage', '--confirm-same-account']
        args = ['--collect-followup', f.APPROVED_PILOT]
        # No real calls or local operations: mock the entire collection entry point,
        # plus guard network and credentials independently.
        with patch.object(d.request.OpenerDirector, 'open', side_effect=AssertionError), \
             patch.object(d, 'credentials', side_effect=AssertionError), \
             patch.object(f, 'read_pilots', side_effect=AssertionError), \
             patch.object(d, 'run_live', side_effect=AssertionError) as old_live, \
             patch.object(f, 'run_live', return_value={'status':'SYNTHETIC_DISPATCH'}) as live:
            code, plan = invoke(f, ['--plan'])
            check(code == 0 and plan['enabled'] is True and plan['export_enabled'] is False and plan['live_calls'] == 0)
            check(plan['calls_per_channel'] == 60 and plan['limits'] == {'coupang':{'orders':9,'claims':16,'products':35},'naver':{'orders':9,'products':40,'policy':11}})
            check(sum(len(routes) for groups in plan['routes'].values() for routes in groups.values()) == 22)
            code, old_plan = invoke(d, ['--plan'])
            check(code == 0 and old_plan['collection_enabled'] is False and old_plan['export_enabled'] is False)
            for flag in flags:
                code, result = invoke(f, args + [x for x in flags if x != flag])
                check(code == 2 and result['reason'] == 'FOLLOWUP_NOT_AUTHORIZED')
            code, result = invoke(f, ['--collect-followup','a'*32] + flags)
            check(code == 2 and result['reason'] == 'PILOT_NOT_APPROVED')
            live.assert_not_called()
            for mode in [['--collect'], ['--local-review',f.APPROVED_PILOT], ['--replay',f.APPROVED_PILOT]]:
                code, result = invoke(d, mode + flags[:-1])
                check(code == 2 and result['status'] == 'BLOCKED')
            old_live.assert_not_called()
            code, result = invoke(f, args + flags)
            check(code == 0 and result['status'] == 'SYNTHETIC_DISPATCH')
            live.assert_called_once()
            check(live.call_args.args[2] == f.APPROVED_PILOT)
    except Exception:
        print(json.dumps({'status':'FOLLOWUP_ACTIVATION_BLOCKED','stage':stage,'live_calls':0,'export_created':False}))
        return 1
    print(json.dumps({'status':'FOLLOWUP_ACTIVATION_OK','candidate_sha256':ACTIVE_SHA,'audited_files':verified['audited_files'],'unchanged_audited_files':verified['audited_files']-1,'core_files':verified['core_files'],'core_boundary_imports':verified['core_boundary_imports'],'single_switch_diff':True,'followup_enabled':True,'pilot_enabled':False,'local_review_enabled':False,'export_enabled':False,'calls_per_channel':60,'routes':22,'approval_gates_mock_verified':True,'live_calls':0,'export_created':False}))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
