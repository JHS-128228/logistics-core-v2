"""Offline activation verification; no real collection or CompanyData access."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
import naver_recovery_hash_check as baseline

ROOT=baseline.ROOT
REL='scripts/data02_followup.py'
ACTIVE_SHA='1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc'

def check(condition):
    if not condition: raise ValueError('verification failed')

def invoke(module,args):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code=module.main(args)
    return code,json.loads(out.getvalue())

def main():
    stage='ACTIVATION_DIFF'
    try:
        data=(ROOT/REL).read_bytes()
        old=b'RECOVERY_ENABLED = False  # Separate approval required.'
        new=b'RECOVERY_ENABLED = True  # Separate approval required.'
        check(hashlib.sha256(data).hexdigest()==ACTIVE_SHA)
        check(data.count(new)==1 and old not in data)
        check(hashlib.sha256(data.replace(new,old,1)).hexdigest()==baseline.EXPECTED[REL])
        stage='AUDITED_FILES_AND_CORE'
        with patch.dict(baseline.EXPECTED,{REL:ACTIVE_SHA}),contextlib.redirect_stdout(io.StringIO()) as out:
            check(baseline.main()==0)
        verified=json.loads(out.getvalue())
        check(verified['status']=='NAVER_RECOVERY_HASH_OK')
        sys.path.insert(0,str(ROOT/'scripts'))
        import data02_followup as f
        import prepare_data02 as d
        check(Path(f.__file__).resolve()==(ROOT/REL).resolve())
        check(Path(d.__file__).resolve()==(ROOT/'scripts/prepare_data02.py').resolve())
        stage='PLANS_AND_GATES'
        flags=['--qa04-reviewed','--allow-live-read','--confirm-private-storage','--confirm-same-account']
        args=['--naver-recovery','c034891ea3ea4404a7b8679444b07b90']
        check(f.APPROVED_FOLLOWUP==args[1])
        with patch.object(d.request.OpenerDirector,'open',side_effect=AssertionError), \
             patch.object(d,'credentials',side_effect=AssertionError), \
             patch.object(f,'recovery_prior',side_effect=AssertionError), \
             patch.object(f,'read_pilots',side_effect=AssertionError), \
             patch.object(d,'run_live',side_effect=AssertionError) as pilot, \
             patch.object(f,'run_live',side_effect=AssertionError) as followup, \
             patch.object(f,'run_recovery',return_value={'status':'SYNTHETIC_DISPATCH'}) as recovery:
            code,plan=invoke(f,['--recovery-plan'])
            check(code==0 and plan['enabled'] is True and plan['export_enabled'] is False and plan['live_calls']==0)
            check(plan['calls_per_channel']==52 and plan['coupang_calls']==0 and plan['limits']=={'auth':1,'products':40,'policy':11})
            check(plan['routes']=={'products':['n_products','n_origin','n_channel','n_group'],'policy':['n_bundle','n_guides','n_standard','n_carriers']})
            code,prior=invoke(f,['--plan']); check(code==0 and prior['enabled'] is False and prior['export_enabled'] is False)
            code,prior=invoke(d,['--plan']); check(code==0 and prior['collection_enabled'] is False and prior['export_enabled'] is False)
            for flag in flags:
                code,result=invoke(f,args+[x for x in flags if x!=flag]); check(code==2 and result['reason']=='RECOVERY_NOT_AUTHORIZED')
            code,result=invoke(f,['--naver-recovery','a'*32]+flags); check(code==2 and result['reason']=='RECOVERY_PRIOR_MISMATCH')
            recovery.assert_not_called()
            code,result=invoke(f,['--collect-followup',f.APPROVED_PILOT]+flags); check(code==2 and result['reason']=='FOLLOWUP_NOT_AUTHORIZED')
            for mode in [['--collect'],['--local-review',f.APPROVED_PILOT],['--replay',f.APPROVED_PILOT]]:
                code,result=invoke(d,mode+flags[:-1]); check(code==2 and result['status']=='BLOCKED')
            pilot.assert_not_called(); followup.assert_not_called()
            code,result=invoke(f,args+flags); check(code==0 and result['status']=='SYNTHETIC_DISPATCH')
            recovery.assert_called_once(); check(recovery.call_args.args[2]==args[1])
    except Exception:
        print(json.dumps({'status':'NAVER_RECOVERY_ACTIVATION_BLOCKED','stage':stage,'live_calls':0,'export_created':False})); return 1
    print(json.dumps({'status':'NAVER_RECOVERY_ACTIVATION_OK','candidate_sha256':ACTIVE_SHA,'audited_files':verified['audited_files'],'unchanged_audited_files':verified['audited_files']-1,'core_files':verified['core_files'],'core_boundary_imports':verified['core_boundary_imports'],'single_switch_diff':True,'recovery_enabled':True,'followup_enabled':False,'pilot_enabled':False,'local_review_enabled':False,'export_enabled':False,'calls_per_channel':52,'coupang_calls':0,'routes':8,'approval_gates_mock_verified':True,'live_calls':0,'export_created':False})); return 0

if __name__=='__main__': raise SystemExit(main())
