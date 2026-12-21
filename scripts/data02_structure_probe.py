"""One-off value-free diagnostic of the three completed DATA-02 runs.
No API/credentials/DB, no files created, no dynamic JSON keys or values emitted.
Not the legacy local_structure_review/export_run, neither is unlocked.
"""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path

import prepare_data02 as d
import data02_followup as f

RECOVERY_RUN = 'a9eb933f4dfa499bb8f378782b1125e4'
RECOVERY_COUNTS = {'n_products': {'RECEIVED': 1}, 'n_origin': {'RECEIVED': 16},
    'n_channel': {'RECEIVED': 15}, 'n_group': {'RECEIVED': 8},
    'n_guides': {'RECEIVED': 5}, 'n_standard': {'UNEXPECTED_ENVELOPE': 5},
    'n_carriers': {'RECEIVED': 1}}
TYPES = {dict:'object', list:'array', str:'string', int:'integer', float:'number',
         bool:'boolean', type(None):'null'}
# All labels are fixed code/public-schema probes or explicitly named candidate
# paths. Candidate paths are not a claim that the official schema defines them.
# Never derive a label from a raw JSON key.
DIAGNOSTICS = {
    'c_history': ('$', 'code', 'message', 'shipmentBoxId', 'data', 'data.[]',
                  'data.shipmentBoxId', 'data.details', 'data.details.[]',
                  'data.[].shipmentBoxId', 'data.[].details', 'data.[].deliveryStatus',
                  'data.[].deliveryStatusDesc', 'data.[].updatedAt', 'details', 'details.[]'),
    'n_standard': ('$', 'code', 'errorCode', 'message', 'data', 'data.[]',
                   'optionSetRequired', 'data.optionSetRequired', '[].optionSetRequired',
                   'data.[].optionSetRequired', 'standardOptions', 'data.standardOptions',
                   'optionSets', 'data.optionSets', 'options', 'data.options'),
}
# Only explicitly named mapping paths; no recursive search of arbitrary keys.
BUNDLE_PATHS = {'n_products': ('contents.[].deliveryBundleGroupId',
                              'contents.[].channelProducts.[].deliveryBundleGroupId'),
                'n_origin': ('originProduct.deliveryBundleGroupId',
                             'originProduct.deliveryInfo.deliveryBundleGroupId'),
                'n_channel': ('originProduct.deliveryBundleGroupId',
                              'originProduct.deliveryInfo.deliveryBundleGroupId'),
                'n_group': ('groupProduct.deliveryBundleGroupId',
                            'groupProduct.deliveryInfo.deliveryBundleGroupId')}

def nodes(obj, path):
    values = [obj]
    for token in (() if path == '$' else path.split('.')):
        if token == '[]':
            values = [item for value in values if type(value) is list for item in value]
        else:
            values = [value[token] for value in values if type(value) is dict and token in value]
    return values


def shape(obj, paths):
    return {path: sorted({TYPES[type(value)] for value in nodes(obj, path)}) or ['absent']
            for path in paths}


def check_recovery(index, eligible):
    events=index['events']; counts={}
    for e in events:
        counts.setdefault(e['route'], Counter())[e['result']]+=1
    if (index.get('format_version')!=2 or index.get('calls')!=52 or
        index.get('auth_calls')!=1 or index.get('call_limit')!=52 or
        index.get('state')!='STOPPED' or index.get('stop_reason')!='BUDGET_EXHAUSTED' or
        index.get('bounded_limit_observed') is not True or counts!=RECOVERY_COUNTS or
        len(events)!=51 or eligible!=46 or any(not e['attempted'] or 'file' not in e for e in events)):
        raise d.Stop('RECOVERY_COUNTS_MISMATCH')


def inspect(company):
    # Reuse audited verification of the original 75 response files and markers.
    d.verify_live_directory(company)
    f.recovery_prior(company)
    root=company/'data'/'naver'/'raw'/'data02'
    with d.windows_parent_guard(root):
        d.verify_live_directory(root,private=True)
        marker=d.strict_json(d.read_safe(root/f'naver-recovery-{f.APPROVED_FOLLOWUP}.json'))
        if marker!={'run':RECOVERY_RUN,'state':'CLAIMED'}:
            raise d.Stop('RECOVERY_MARKER_MISMATCH')
    diagnostics={r:Counter() for r in DIAGNOSTICS}
    bundles={r:False for r in BUNDLE_PATHS}
    # The earlier 75 are verified by recovery_prior. Re-read only the original
    # three history samples, and verify their byte digests again before probing.
    for ch,run,route in (('coupang',f.APPROVED_FOLLOWUP,'c_history'),
                         ('naver',RECOVERY_RUN,'n_standard')):
        folder=company/'data'/ch/'raw'/'data02'/run
        with d.windows_parent_guard(folder):
            d.verify_live_directory(folder,private=True)
            collection=d.load_collection(folder,ch)
            eligible,_,_=collection
            index=collection.index
            if hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()!=collection.index_sha256:
                raise d.Stop('INDEX_CHANGED')
            if ch=='naver':
                check_recovery(index,len(eligible))
                for _,r,obj,_ in eligible:
                    if r in BUNDLE_PATHS:
                        bundles[r] |= any(type(x) in (int,str) and d.ID_RE.fullmatch(str(x)) and int(x)>0
                                          for path in BUNDLE_PATHS[r] for x in nodes(obj,path))
            for e in index['events']:
                if e['route']!=route or e['result']!='UNEXPECTED_ENVELOPE': continue
                # Construct filename from validated route + sequence, not raw file key.
                filename=f"{e['sequence']:03d}_{route}.json"
                raw=d.read_safe(folder/filename)
                if hashlib.sha256(raw).hexdigest()!=e['sha256']: raise d.Stop('RAW_CHANGED')
                obj=d.strict_json(raw)
                if d.response_state(route,obj)!='UNEXPECTED_ENVELOPE': raise d.Stop('RESPONSE_STATE_MISMATCH')
                # Only fixed labels and type tokens enter the counter.
                key=json.dumps(shape(obj,DIAGNOSTICS[route]),sort_keys=True)
                diagnostics[route][key]+=1
            if hashlib.sha256(d.read_safe(folder/'index.json')).hexdigest()!=collection.index_sha256:
                raise d.Stop('INDEX_CHANGED')
    if [sum(diagnostics[r].values()) for r in DIAGNOSTICS]!=[3,5]:
        raise d.Stop('DIAGNOSTIC_COUNTS_MISMATCH')
    return {'status':'DATA02_STRUCTURE_PROBE_OK','saved_response_files_verified':126,
            'normal_or_empty':118,'unexpected_envelopes':8,
            'mismatches':{r:[{'responses':n,'types':json.loads(k)} for k,n in sorted(c.items())]
                          for r,c in diagnostics.items()},
            'naver_bundle_candidate_present':bundles,
            'live_calls':0,'export_created':False,'report_written':False}


def verify_code(project):
    expected={'prepare_data02.py':'450a9e938c4a41636527e4a165aaea76a85612915d6dbe8b369354452e11993b',
              'data02_followup.py':'1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc'}
    for mod in (d,f):
        path=project/'scripts'/Path(mod.__file__).name
        if (Path(mod.__file__).resolve()!=path.resolve() or path.name not in expected or
            hashlib.sha256(path.read_bytes()).hexdigest()!=expected[path.name]):
            raise d.Stop('SOURCE_HASH_MISMATCH')
    # Existing audited import checker verifies actual installed CORE modules.
    # Use fixed module file hashes here, without importing activation/dispatch code.
    import importlib
    for module,digest in {'logistics_core':'3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504',
        'logistics_core._db_boundary':'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974',
        'logistics_core._db_windows_boundary':'7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b'}.items():
        m=importlib.import_module(module)
        if hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()!=digest:
            raise d.Stop('CORE_HASH_MISMATCH')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--confirm-private-storage',action='store_true')
    args=parser.parse_args(argv)
    stage='PRIVATE_STORAGE_CONFIRMATION'
    try:
        if not args.confirm_private_storage: raise d.Stop('CONFIRMATION_REQUIRED')
        project=Path(__file__).absolute().parent.parent
        stage='SOURCE_VERIFICATION'; verify_code(project)
        stage='LOCAL_STRUCTURE'; result=inspect(project.parent/'CompanyData')
    except (Exception,KeyboardInterrupt):
        # Never print exception text: it can contain raw values or private paths.
        print(json.dumps({'status':'BLOCKED','stage':stage,'live_calls':0,'export_created':False,'report_written':False})); return 2
    print(json.dumps(result)); return 0

if __name__=='__main__': raise SystemExit(main())
