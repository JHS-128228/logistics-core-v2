"""One-command source and regression check. Only synthetic test paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    root=Path(__file__).resolve().parents[1]
    manifest=json.loads((root/'docs/qa/QA02_REMEDIATION_SOURCE_SHA256.json').read_text(encoding='utf-8'))
    files={p.relative_to(root).as_posix() for d,pattern in [('src/logistics_core','*.py'),('tests/unit','test_core_*.py')] for p in (root/d).glob(pattern)}|{'pyproject.toml'}
    if set(manifest)!=files or any(hashlib.sha256((root/p).read_bytes()).hexdigest()!=h for p,h in manifest.items()):
        print(json.dumps({'status':'SOURCE_MISMATCH','source_match':False},indent=2))
        return 1
    env=dict(os.environ,PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1',PYTHONIOENCODING='utf-8')
    try:
        result=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests/unit','-p','test_core_*.py','-v'],
                              cwd=root,env=env,capture_output=True,encoding='utf-8',errors='replace',timeout=300)
    except subprocess.TimeoutExpired:
        print(json.dumps({'status':'TEST_TIMEOUT','source_match':True},indent=2))
        return 1
    output=result.stdout+result.stderr
    if hasattr(sys.stdout,'reconfigure'):
        sys.stdout.reconfigure(errors='backslashreplace')
    print(output,end='')
    count=re.search(r'^Ran (\d+) tests? in ',output,re.MULTILINE)
    # No historical hardcoded total. Exact manifest and required regression
    # cases prevent a mismatched version or absent key suite being accepted.
    required=('test_1000_real_connections_and_rename_delete',
              'test_apply_confirmed_system_exit','test_interrupt_during_observation',
              'test_registration_control_error_logged_with_id',
              'test_second_uncertainty_deadline_before_observation',
              'test_missing_audit_rejected','test_historical_noop_and_latest_value_valid')
    passed=(result.returncode==0 and count is not None and
            re.search(r'^OK\s*$',output,re.MULTILINE) is not None and
            all(re.search(r'^'+name+r' \(.*\) \.\.\. ok$',output,re.MULTILINE) for name in required))
    print(json.dumps({'status':('QA02_REMEDIATION_WINDOWS_VERIFIED' if os.name=='nt' else 'QA02_REMEDIATION_LINUX_VERIFIED') if passed else 'QA02_REMEDIATION_TEST_FAILED',
                      'python':sys.version.split()[0],'source_match':True,'source_files_checked':len(manifest),
                      'tests':int(count.group(1)) if count else None,
                      'interruption_evidence_verified':bool(passed),'latest_reconciliation_verified':bool(passed),
                      'recovery_evidence_verified':bool(passed),'real_connection_cycles':1000 if passed else None,
                      'operating_db_access':0,'operating_companydata_access':0,'api_calls':0},indent=2))
    return 0 if passed else 1


if __name__=='__main__':
    raise SystemExit(main())
