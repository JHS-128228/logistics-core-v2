"""QA-03-R2 candidate: verify exact sources and run all tests from a fresh wheel.
Only temporary synthetic scopes. No operating paths, credentials or network.
Run using Python 3.12.10 on Windows for D07 target evidence.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
MANIFEST='docs/qa/qa03_r2/source_manifest.json'
WHEEL='docs/qa/qa03_r2/logistics_core-0.1.0-py3-none-any.whl'
INDEPENDENT='tests/qa03/test_qa03_independent.py'
RUNNER='scripts/qa03_r2_check.py'
INDEPENDENT_R1='tests/qa03/test_qa03_r1_independent.py'
EXPECTED_UNIT=521
EXPECTED_INDEPENDENT=12
EXPECTED_INDEPENDENT_R1=8

PROBE=r'''
import hashlib, importlib, importlib.metadata, json, sys, sysconfig
from pathlib import Path
expected=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
site=Path(sysconfig.get_path('purelib')).resolve()
assert sys.prefix!=sys.base_prefix, 'not an isolated venv'
assert {p.name for p in (site/'logistics_core').glob('*.py')}==set(expected)
for filename,digest in expected.items():
    name='logistics_core' if filename=='__init__.py' else 'logistics_core.'+filename[:-3]
    path=Path(importlib.import_module(name).__file__).resolve()
    assert path==site/'logistics_core'/filename, 'incorrect import origin: '+name
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest, 'installed mismatch: '+name
metadata=importlib.metadata.metadata('logistics-core')
assert metadata['Version']=='0.1.0'
assert metadata['Requires-Python']=='<3.14,>=3.12'
print(json.dumps({'installed_modules':len(expected),'installed_source_match':True,'isolated_venv':True,'python':sys.version.split()[0],'installed_package_path':str(site/'logistics_core'),'venv_prefix':sys.prefix}))
'''


def sha(data):return hashlib.sha256(data).hexdigest()


def read_regular(relative):
    path=ROOT
    for part in relative.split('/'):
        if not part or part in ('.','..') or '\\' in part or ':' in part:
            raise ValueError('invalid manifest path')
        path=path/part; info=path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info,'st_file_attributes',0)&0x400:
            raise ValueError('linked manifest path: '+relative)
    if not stat.S_ISREG(info.st_mode):raise ValueError('not regular: '+relative)
    return path.read_bytes()


def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8',errors='backslashreplace')
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','PIP'))}
    env['PIP_CONFIG_FILE']=os.devnull
    def run(args,cwd):
        print('COMMAND '+json.dumps([str(a) for a in args]),flush=True)
        result=subprocess.run([str(a) for a in args],cwd=cwd,env=env,capture_output=True,
                              encoding='utf-8',errors='replace',timeout=1800)
        print(result.stdout+result.stderr,end='',flush=True)
        print('EXIT_CODE '+str(result.returncode),flush=True)
        if result.returncode:raise RuntimeError('subprocess failed')
        return result.stdout+result.stderr
    def check_suite(output,expected):
        if not re.search(r'^Ran '+str(expected)+r' tests? in ',output,re.M) or not re.search(r'^OK\s*$',output,re.M):
            raise RuntimeError('test count or no-skip success requirement not met')
    try:
        raw_manifest=read_regular(MANIFEST)
        manifest=json.loads(raw_manifest)
        inventory={p.relative_to(ROOT).as_posix() for d,pattern in [('src/logistics_core','*.py'),('tests/unit','test_core_*.py')] for p in (ROOT/d).glob(pattern)}|{'pyproject.toml',RUNNER,INDEPENDENT,INDEPENDENT_R1,WHEEL}
        if inventory!=set(manifest):raise RuntimeError('source inventory mismatch')
        files={name:read_regular(name) for name in manifest}
        mismatch=[name for name,data in files.items() if sha(data)!=manifest[name]]
        if mismatch:raise RuntimeError('source hash mismatch: '+', '.join(mismatch))
        modules={name.rsplit('/',1)[-1]:sha(data) for name,data in files.items() if name.startswith('src/logistics_core/')}
        if len(modules)!=17:raise RuntimeError('unexpected module count')
        import io
        with zipfile.ZipFile(io.BytesIO(files[WHEEL])) as z:
            if z.testzip() is not None:raise RuntimeError('wheel CRC failure')
            expected={'logistics_core/'+name for name in modules}
            if {name for name in z.namelist() if name.startswith('logistics_core/') and name.endswith('.py')}!=expected:
                raise RuntimeError('wheel module inventory mismatch')
            for name,digest in modules.items():
                if sha(z.read('logistics_core/'+name))!=digest:raise RuntimeError('wheel source mismatch: '+name)
        print('MANIFEST_SHA256 '+sha(raw_manifest),flush=True)
        print('SOURCE_FILES_VERIFIED '+str(len(files)),flush=True)
        print('WHEEL_SHA256 '+sha(files[WHEEL]),flush=True)
        with tempfile.TemporaryDirectory(prefix='qa03_r2_install_') as tmp:
            t=Path(tmp);stage=t/'stage';stage.mkdir()
            # Do not copy src or use editable install. Child processes import
            # the installed package too, from the new venv.
            for name,data in files.items():
                if name==WHEEL or name.startswith(('tests/unit/','tests/qa03/')):
                    p=stage/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
            expected=t/'modules.json';expected.write_text(json.dumps(modules),encoding='utf-8')
            venv=t/'venv';run([sys.executable,'-I','-X','utf8','-m','venv',venv],t)
            py=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            base=[py,'-I','-X','utf8']
            run(base+['-m','pip','--isolated','--disable-pip-version-check','--no-input','install','--no-index','--no-deps','--no-cache-dir',stage/WHEEL],t)
            run(base+['-c',PROBE,expected],t)
            unit=run(base+['-m','unittest','discover','-s',stage/'tests/unit','-p','test_core_*.py','-v'],t)
            check_suite(unit,EXPECTED_UNIT)
            independent=run(base+[stage/INDEPENDENT],t)
            check_suite(independent,EXPECTED_INDEPENDENT)
            independent_r1=run(base+[stage/INDEPENDENT_R1],t)
            check_suite(independent_r1,EXPECTED_INDEPENDENT_R1)
        target=os.name=='nt' and sys.version_info[:3]==(3,12,10)
        print(json.dumps({'status':'QA03_R2_WINDOWS_VERIFIED' if target else 'QA03_R2_NON_TARGET_INSTALL_VERIFIED',
                          'python':sys.version.split()[0],'source_match':True,'source_files_checked':len(files),
                          'manifest_sha256':sha(raw_manifest),'wheel_sha256':sha(files[WHEEL]),
                          'installed_modules':len(modules),'clean_install_verified':True,'unit_tests':EXPECTED_UNIT,
                          'independent_replay_tests':EXPECTED_INDEPENDENT+EXPECTED_INDEPENDENT_R1,
                          'qa03_replay_tests':EXPECTED_INDEPENDENT,'qa03_r1_replay_tests':EXPECTED_INDEPENDENT_R1,
                          'tests':EXPECTED_UNIT+EXPECTED_INDEPENDENT+EXPECTED_INDEPENDENT_R1,
                          'd07_windows_verified':target,'real_connection_cycles':1000,'core09_complete':False,
                          'independent_reaudit_complete':False,'operating_db_access':0,'operating_companydata_access':0,'api_calls':0},indent=2))
        return 0
    except Exception as exc:
        print('BLOCKED '+type(exc).__name__+': '+str(exc),flush=True)
        return 1

if __name__=='__main__':raise SystemExit(main())
