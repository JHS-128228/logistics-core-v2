"""Read-only pilot integrity/count check. No report files, API, DB or credentials."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import prepare_data02 as d

EXPECTED = 'f24262e74e82b09d57eb8882d5a13aa79fed1b0c52b649f55d73979e3bff4ead'
STATES = ('RECEIVED', 'EMPTY', 'FAILED', 'BUSINESS_ERROR', 'UNEXPECTED_ENVELOPE')
STOP_REASONS = ('BUDGET_EXHAUSTED', 'CONSECUTIVE_FAILURES', 'HTTP_401', 'HTTP_403', 'HTTP_429', 'INVALID_TOKEN', 'SIGNATURE_INPUT_INVALID', 'NETWORK_ERROR', 'BCRYPT_REQUIRED', 'RESPONSE_SIZE_LIMIT', 'LOCAL_STORAGE_FAILURE', 'INTERRUPTED_OR_LOCAL_FAILURE')


def summarize(folder, channel):
    index = d.strict_json(d.read_safe(folder / 'index.json'))
    if type(index) is not dict or index.get('format_version') != 2 or index.get('call_limit') != 10 or type(index.get('calls')) is not int or not 0 <= index['calls'] <= 10:
        raise d.Stop('INVALID_PILOT_INDEX')
    rows, counts, limited = d.load_collection(folder, channel)
    reason = index.get('stop_reason')
    if reason is not None and reason not in STOP_REASONS:
        reason = 'OTHER_STOP_REASON'
    return {
        'status': 'INDEX_AND_RESPONSES_VERIFIED',
        'calls': index['calls'], 'auth_calls': index.get('auth_calls', 0),
        'saved_response_files': sum('file' in e for e in index['events']),
        'state': index['state'], 'stop_reason': reason, 'limited': limited,
        'routes': {r: {s: counts[r][s] for s in (*STATES, 'AUTH_OR_PERMISSION_ERROR', 'RATE_LIMIT_ERROR', 'PREFLIGHT_REJECTED') if counts[r][s]} for r in d.ROUTES if r in counts and counts[r]},
    }


def main():
    p = argparse.ArgumentParser(); p.add_argument('run'); args = p.parse_args()
    try:
        if not d.RUN_RE.fullmatch(args.run) or hashlib.sha256(Path(d.__file__).read_bytes()).hexdigest() != EXPECTED:
            raise d.Stop('VERSION_OR_RUN_UNVERIFIED')
        company = Path(__file__).absolute().parent.parent.parent / 'CompanyData'
        d.verify_live_directory(company)
    except Exception:
        print(json.dumps({'status':'CHECK_BLOCKED','live_calls':0,'export_created':False})); return 2
    results = {}
    for channel in ('coupang', 'naver'):
        folder = company / 'data' / channel / 'raw' / 'data02' / args.run
        try:
            with d.windows_parent_guard(folder):
                d.verify_live_directory(folder, private=True)
                results[channel] = summarize(folder, channel)
        except Exception:
            results[channel] = {'status':'CHANNEL_VERIFICATION_BLOCKED'}
    ok = all(v['status'] == 'INDEX_AND_RESPONSES_VERIFIED' for v in results.values())
    print(json.dumps({'status':'PILOT_COUNTS_VERIFIED' if ok else 'PILOT_COUNTS_PARTIAL_OR_BLOCKED','channels':results,'live_calls':0,'export_created':False}))
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())
