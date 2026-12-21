"""Offline clean-install evidence and fixed-manifest audit export. No operating data.
The bundled wheel was built from the verified F10 source, not from a user's venv.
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
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'docs/qa/d07/source_manifest.json'
WHEEL = 'docs/qa/d07/logistics_core-0.1.0-py3-none-any.whl'
EVIDENCE = 'docs/qa/QA01_D07_INSTALL_EVIDENCE.txt'
EXPECTED_TESTS = 260

PROBE = r'''
import hashlib, importlib, importlib.metadata, json, sys, sysconfig, tempfile
from pathlib import Path
expected = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
site = Path(sysconfig.get_path('purelib')).resolve()
assert sys.prefix != sys.base_prefix, 'not an isolated venv'
mods = {}
for filename, digest in expected.items():
    name = 'logistics_core' if filename == '__init__.py' else 'logistics_core.' + filename[:-3]
    module = importlib.import_module(name)
    path = Path(module.__file__).resolve()
    assert path == site/'logistics_core'/filename, f'wrong import location: {name}'
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual == digest, f'installed hash mismatch: {name}'
    mods[name] = {'path': str(path), 'sha256': actual}
assert {p.name for p in (site/'logistics_core').glob('*.py')} == set(expected)
metadata = importlib.metadata.metadata('logistics-core')
assert metadata['Requires-Python'] == '<3.14,>=3.12'
print(json.dumps({'python':sys.version.split()[0], 'isolated_venv':True, 'installed_modules':mods,
                  'requires_python':metadata['Requires-Python']}, ensure_ascii=False, indent=2))
sys.path.insert(0, sys.argv[2])
from logistics_core.paths import PathLayout, PathMode
from core04_check_raw_storage import probe as raw_probe
from core05_check_logging import probe as log_probe
with tempfile.TemporaryDirectory(prefix='d07_') as tmp:
    root=Path(tmp)/'CompanyData'
    layout=PathLayout(root,PathMode.TEST)
    for path in layout._live_leaves(): path.mkdir(parents=True,exist_ok=True)
    layout=PathLayout.connect_live(root)
    raw=[raw_probe(layout,ch,prefix) for ch,prefix in [('naver','NV'),('coupang','CP')]]
    log=log_probe(layout)
    for item in raw:
        assert all(item[k] is True for k in ('stored','collision_blocked','retry_verified','cleanup'))
    assert all(log[k] is True for k in ('work_view','raw_reference','collision_blocked','retry_verified','sequence_verified','uncertain_append_blocked','cleanup'))
    print(json.dumps({'raw':raw,'log':log,'api_calls':0,'operating_db_access':0,'operating_companydata_access':0},indent=2))
'''

def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(rel):
    parts = rel.split('/')
    if any(not part or part in ('.','..') or '\\' in part or ':' in part for part in parts):
        raise ValueError('invalid manifest path')
    p = ROOT
    for part in parts:
        p = p / part
        info = p.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('linked manifest path: '+rel)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('not a regular file: '+rel)
    return p.read_bytes()


def main():
    transcript=[]
    def emit(s):
        transcript.append(s)
        print(s,flush=True)
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('PYTHON','PIP'))}
    env['PIP_CONFIG_FILE']=os.devnull
    def run(args, cwd):
        emit('COMMAND '+json.dumps([str(x) for x in args],ensure_ascii=False))
        r=subprocess.run([str(x) for x in args],cwd=cwd,env=env,capture_output=True,
                         encoding='utf-8',errors='replace',timeout=180)
        emit('STDOUT\n'+r.stdout+'\nSTDERR\n'+r.stderr+f'\nEXIT_CODE {r.returncode}')
        if r.returncode: raise RuntimeError('subprocess failed')
        return r.stdout+'\n'+r.stderr
    try:
        manifest_bytes=read_regular(MANIFEST)
        manifest=json.loads(manifest_bytes)
        files={}
        mismatches=[]
        for rel,digest in manifest.items():
            try:
                data=read_regular(rel)
                if sha(data)!=digest: mismatches.append(rel)
                else: files[rel]=data
            except (OSError,ValueError): mismatches.append(rel)
        if mismatches:
            emit('MANIFEST_MISMATCH '+json.dumps(mismatches,ensure_ascii=False)); return 1
        # Unexpected product/test Python files could change the audited baseline.
        expected_code={rel for rel in manifest if rel.endswith('.py') and rel.startswith(('src/logistics_core/','tests/unit/','scripts/'))}
        actual_code={p.relative_to(ROOT).as_posix() for area in ('src/logistics_core','tests/unit','scripts')
                     for p in (ROOT/area).rglob('*.py') if '__pycache__' not in p.parts}
        if expected_code != actual_code:
            emit('SOURCE_INVENTORY_MISMATCH '+json.dumps(sorted(expected_code ^ actual_code),ensure_ascii=False)); return 1
        emit('SOURCE_MANIFEST_SHA256 '+sha(manifest_bytes))
        emit('SOURCE_FILES_VERIFIED '+str(len(files)))
        # Never include arbitrary extra files, environments, caches, or user data.
        files[MANIFEST]=manifest_bytes
        modules={rel.rsplit('/',1)[-1]:sha(data) for rel,data in files.items()
                 if rel.startswith('src/logistics_core/') and rel.endswith('.py')}
        if len(modules)!=7: raise RuntimeError('unexpected module inventory')
        with zipfile.ZipFile(__import__('io').BytesIO(files[WHEEL])) as z:
            if {n for n in z.namelist() if n.startswith('logistics_core/') and n.endswith('.py')} != {'logistics_core/'+name for name in modules}:
                raise RuntimeError('wheel module inventory mismatch')
            for name,digest in modules.items():
                if sha(z.read('logistics_core/'+name))!=digest: raise RuntimeError('wheel source mismatch')
        emit('WHEEL_SHA256 '+sha(files[WHEEL]))
        with tempfile.TemporaryDirectory(prefix='d07_') as tmp:
            t=Path(tmp); stage=t/'stage'; stage.mkdir()
            for rel,data in files.items():
                if rel==WHEEL or rel.startswith(('tests/unit/','scripts/')):
                    p=stage/rel; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
            expected=t/'modules.json'; expected.write_text(json.dumps(modules),encoding='utf-8')
            venv=t/'venv'
            run([sys.executable,'-I','-X','utf8','-m','venv',venv],t)
            py=venv/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            base=[py,'-I','-X','utf8']
            run(base+['-m','pip','--isolated','--disable-pip-version-check','--no-input','install',
                      '--no-index','--no-deps','--no-cache-dir',stage/WHEEL],t)
            run(base+['-c',PROBE,expected,stage/'scripts'],t)
            output=run(base+['-m','unittest','discover','-s',stage/'tests/unit','-p','test_core_*.py','-v'],t)
            if not re.search(r'Ran '+str(EXPECTED_TESTS)+r' tests? in ',output) or not re.search(r'^OK\s*$',output,re.M):
                raise RuntimeError('suite count or no-skip success requirement not met')
        status='D07_WINDOWS_INSTALL_VERIFIED' if os.name=='nt' and sys.version_info[:3]==(3,12,10) else 'D07_NON_TARGET_ENVIRONMENT_VERIFIED'
        emit(json.dumps({'status':status,'python':sys.version.split()[0],'tests':EXPECTED_TESTS,'installed_modules':len(modules),'source_match':True,'api_calls':0,'operating_db_access':0,'operating_companydata_access':0},ensure_ascii=False,indent=2))
        # Only export after tests. Use a unique name; never overwrite an existing archive.
        name='logistics_core_project_QA01_F10_D07_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.zip'
        out=ROOT.parent/name
        files[EVIDENCE]=('\n'.join(transcript)+'\n').encode('utf-8')
        with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
            for rel,data in sorted(files.items()): z.writestr('logistics_core_project/'+rel,data)
        with zipfile.ZipFile(out) as z:
            if z.testzip() is not None: raise RuntimeError('export integrity failure')
        emit('AUDIT_ZIP '+str(out))
        emit('AUDIT_ZIP_SHA256 '+sha(out.read_bytes()))
        return 0
    except Exception as exc:
        emit('BLOCKED '+type(exc).__name__+': '+str(exc))
        return 1

if __name__=='__main__':
    raise SystemExit(main())
