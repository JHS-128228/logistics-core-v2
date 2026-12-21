"""Optional target-Windows pre-activation evidence; only audited source paths and disposable synthetic files. Run from project root while both locks remain False. No credential contents, network, or operational path access. Not executed on Windows by the independent auditor."""
import hashlib, importlib.util, json, os, sys, tempfile
from pathlib import Path

EXPECTED = {'scripts/prepare_data02.py': 'a1917a5421f688967f0e380d38cb33df627217afbe3bbee1828a22f7683d0374', 'tests/unit/test_data02_prepare.py': 'd7622c24ab7ef652f2fbbb8b48b5c0fc3982a559b932f3c8fb8d1d04a7f2c178', 'tests/unit/test_data02_qa04_r1.py': '62b8ad29e20871cc709d4bbb81ae07cf7832a10663b441f68529ae6e0eefb0ef', 'scripts/generate_synthetic_db.py': 'e9f4bbdeb58e47b7b5ec60cc85d513d90f27d3638de94158746d172b684db9b4', 'tests/unit/test_data01_synthetic_db.py': '44ade605f2a4cbd0d927326d2949d17175c67fb1fc3bfe8db99edc571d19b994', 'docs/qa/QA04/test_qa04_independent.py': '47a069cf844872774f4ac956fd21978fdf5f64245a07d4afbbee905c51b328a7', 'tests/unit/test_data02_qa04_r2.py': 'daa72a1fa992af14bf0def89b02ee2e2d45f96022ec52a6ca63cfe9bec779216', 'docs/qa/QA04_R1/test_qa04_r1_independent.py': '3a9453690878f0afc0f1f8df3d61ae440c587474ed6bcd8c054f4f42d47b5cb0'}
CORE_EXPECTED = {'__init__.py': '3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504', '_db_boundary.py': 'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974', '_db_windows_boundary.py': '7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b'}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if os.name != 'nt':
        print(json.dumps({'status':'WINDOWS_REQUIRED'})); return 2
    root=Path.cwd().resolve()
    try:
        if any(sha(root/name)!=digest for name,digest in EXPECTED.items()):
            print(json.dumps({'status':'BLOCKED','reason':'AUDITED_FILE_HASH_MISMATCH'})); return 2
        spec=importlib.util.find_spec('logistics_core')
        if spec is None or not spec.origin: raise RuntimeError('CORE_IMPORT')
        core=Path(spec.origin).parent
        if any(sha(core/name)!=digest for name,digest in CORE_EXPECTED.items()):
            print(json.dumps({'status':'BLOCKED','reason':'CORE_BOUNDARY_HASH_MISMATCH'})); return 2
        spec=importlib.util.spec_from_file_location('qa04_r2_candidate',root/'scripts'/'prepare_data02.py')
        m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        if m.LIVE_ENABLED or m.EXPORT_ENABLED: raise RuntimeError('LOCK_CHANGED')
        with tempfile.TemporaryDirectory(prefix='qa04_r2_probe_') as tmp:
            base=Path(tmp).resolve(); d=base/'parent'; d.mkdir(); f=d/'a.json'
            m.write_new(f,b'SYNTHETIC')
            if m.read_safe(f)!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
            with m.windows_parent_guard(d):
                try: d.rename(base/'renamed')
                except OSError: pass
                else: raise RuntimeError('PARENT_RENAME_NOT_BLOCKED')
            other=d/'b.json'; m.write_new(other,b'OTHER')
            with m.read_handle(f) as opened:
                try: os.replace(other,f)
                except OSError: pass
                else: raise RuntimeError('FILE_REPLACEMENT_NOT_BLOCKED')
                try:
                    with f.open('wb') as w: w.write(b'OTHER')
                except OSError: pass
                else: raise RuntimeError('FILE_WRITE_NOT_BLOCKED')
                if opened.read()!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
            if m.read_safe(f)!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
        print(json.dumps({'status':'WINDOWS_BOUNDARY_PROBE_OK','audited_files':len(EXPECTED),'core_boundary_files':len(CORE_EXPECTED),'python':sys.version.split()[0],'synthetic_read_write':True,'parent_rename_blocked':True,'file_replacement_blocked':True,'file_write_blocked':True,'live_calls':0,'export_created':False})); return 0
    except Exception:
        # Avoid revealing paths, file contents or OS account names in evidence.
        print(json.dumps({'status':'BLOCKED','reason':'LOCAL_BOUNDARY_OR_ENVIRONMENT_UNVERIFIED','live_calls':0})); return 2

if __name__=='__main__': raise SystemExit(main())
