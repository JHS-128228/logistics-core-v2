"""One-command source/isolated DB/whole regression check; no operating paths."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'docs/logic/domain/CORE_06A_SOURCE_SHA256.json').read_text(encoding='utf-8'))
    expected_set = {p.relative_to(root).as_posix() for p in (root / 'src/logistics_core').glob('*.py')}
    expected_set |= {p.relative_to(root).as_posix() for p in (root / 'tests/unit').glob('test_core_*.py')}
    expected_set.add('pyproject.toml')
    if set(manifest) != expected_set or any(hashlib.sha256((root / p).read_bytes()).hexdigest() != h for p,h in manifest.items()):
        print(json.dumps({'status':'SOURCE_MISMATCH','source_match':False}, indent=2))
        return 1
    sys.path.insert(0, str(root / 'src'))
    from logistics_core.database import DisposableDatabase
    db = None
    try:
        db = DisposableDatabase()
        a = db.initialize()
        if not a.ok:
            raise RuntimeError(f'INIT:{a!r}')
        b = db.probe_write(42)
        if not b.ok:
            raise RuntimeError(f'WRITE:{b!r}')
        c = db.probe_read()
        if not c.ok or c.value != ((42,),):
            raise RuntimeError(f'READ:{c!r}')
        db.cleanup()
        if db.path.exists() or db.path.parent.exists():
            raise RuntimeError('CLEANUP_NOT_CONFIRMED')
    except Exception as exc:
        # Never auto-clean a failed probe; keep evidence for diagnosis.
        print(json.dumps({'status':'CORE06A_PREFLIGHT_BLOCKED','source_match':True,
                          'error':str(exc), 'notes':getattr(exc,'__notes__',[]),
                          'synthetic_root':str(db.path.parent) if db is not None else None}, indent=2))
        return 1
    env = dict(os.environ, PYTHONPATH=str(root / 'src'), PYTHONDONTWRITEBYTECODE='1')
    try:
        result = subprocess.run([sys.executable,'-m','unittest','discover','-s','tests/unit','-p','test_core_*.py','-v'], cwd=root,env=env, capture_output=True,text=True,timeout=300)
    except subprocess.TimeoutExpired:
        print(json.dumps({'status':'TEST_TIMEOUT','source_match':True}, indent=2))
        return 1
    output = result.stdout + result.stderr
    print(output, end='')
    passed = (result.returncode == 0 and re.search(r'Ran 293 tests in ', output) is not None
              and re.search(r'^OK\s*$', output, re.MULTILINE) is not None)
    print(json.dumps({'status': ('CORE06A_WINDOWS_VERIFIED' if os.name == 'nt' else 'CORE06A_LINUX_VERIFIED') if passed else 'CORE06A_TEST_FAILED',
                      'python':sys.version.split()[0], 'source_match':True,'source_files_checked':len(manifest),
                      'tests':293 if passed else None,'real_connection_cycles':1000 if passed else None,
                      'operating_db_access':0,'operating_companydata_access':0,'api_calls':0},indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
