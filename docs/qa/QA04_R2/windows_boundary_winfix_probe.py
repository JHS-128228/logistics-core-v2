"""Development winfix derivative of the independent probe; original audit probe unchanged; guard-free rename controls added. Optional target-Windows pre-activation evidence; only audited source paths and disposable synthetic files. Run from project root while both locks remain False. No credential contents, network, or operational path access. Not executed on Windows by the independent auditor."""
import hashlib, importlib.util, json, os, sys, tempfile
from pathlib import Path

EXPECTED = {'scripts/prepare_data02.py': 'c79944e2f08d6aa502e6e9392d42735c9887e94d8d3920975ea69aff72cc678d', 'tests/unit/test_data02_prepare.py': 'd7622c24ab7ef652f2fbbb8b48b5c0fc3982a559b932f3c8fb8d1d04a7f2c178', 'tests/unit/test_data02_qa04_r1.py': '62b8ad29e20871cc709d4bbb81ae07cf7832a10663b441f68529ae6e0eefb0ef', 'scripts/generate_synthetic_db.py': 'e9f4bbdeb58e47b7b5ec60cc85d513d90f27d3638de94158746d172b684db9b4', 'tests/unit/test_data01_synthetic_db.py': '44ade605f2a4cbd0d927326d2949d17175c67fb1fc3bfe8db99edc571d19b994', 'docs/qa/QA04/test_qa04_independent.py': '47a069cf844872774f4ac956fd21978fdf5f64245a07d4afbbee905c51b328a7', 'tests/unit/test_data02_qa04_r2.py': 'daa72a1fa992af14bf0def89b02ee2e2d45f96022ec52a6ca63cfe9bec779216', 'docs/qa/QA04_R1/test_qa04_r1_independent.py': '3a9453690878f0afc0f1f8df3d61ae440c587474ed6bcd8c054f4f42d47b5cb0'}
CORE_EXPECTED = {'__init__.py': '3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504', '_db_boundary.py': 'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974', '_db_windows_boundary.py': '7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b'}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    if os.name != 'nt':
        print(json.dumps({'status':'WINDOWS_REQUIRED'})); return 2
    root=Path.cwd().resolve()
    stage='AUDITED_FILES'; item=None
    try:
        for name,digest in EXPECTED.items():
            item=name
            if sha(root/name)!=digest:
                print(json.dumps({'status':'BLOCKED','reason':'AUDITED_FILE_HASH_MISMATCH','stage':stage,'item':item,'live_calls':0})); return 2
        item=None; stage='CORE_FIND_SPEC'
        spec=importlib.util.find_spec('logistics_core')
        if spec is None or not spec.origin: raise RuntimeError('CORE_IMPORT')
        core=Path(spec.origin).parent
        stage='CORE_BOUNDARY_FILES'
        for name,digest in CORE_EXPECTED.items():
            item=name
            if sha(core/name)!=digest:
                print(json.dumps({'status':'BLOCKED','reason':'CORE_BOUNDARY_HASH_MISMATCH','stage':stage,'item':item,'live_calls':0})); return 2
        item=None; stage='CANDIDATE_IMPORT'
        spec=importlib.util.spec_from_file_location('qa04_r2_winfix_candidate',root/'scripts'/'prepare_data02.py')
        m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        stage='LOCK_CHECK'
        if m.LIVE_ENABLED or m.EXPORT_ENABLED: raise RuntimeError('LOCK_CHANGED')
        stage='TEMP_CREATE'
        with tempfile.TemporaryDirectory(prefix='qa04_r2_probe_') as tmp:
            base=Path(tmp).resolve(); d=base/'parent'; d.mkdir(); f=d/'a.json'
            stage='SYNTHETIC_WRITE'
            m.write_new(f,b'SYNTHETIC')
            stage='SYNTHETIC_READ'
            if m.read_safe(f)!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
            stage='UNGUARDED_RENAME_CONTROL'
            d.rename(base/'renamed'); (base/'renamed').rename(d)
            stage='PARENT_GUARD_ENTER'
            with m.windows_parent_guard(d):
                stage='PARENT_RENAME'
                try: d.rename(base/'renamed')
                except OSError: pass
                else: raise RuntimeError('PARENT_RENAME_NOT_BLOCKED')
            stage='RELEASED_RENAME_CONTROL'
            d.rename(base/'renamed'); (base/'renamed').rename(d)
            stage='SECOND_SYNTHETIC_WRITE'
            other=d/'b.json'; m.write_new(other,b'OTHER')
            stage='READ_HANDLE_ENTER'
            with m.read_handle(f) as opened:
                stage='FILE_REPLACE'
                try: os.replace(other,f)
                except OSError: pass
                else: raise RuntimeError('FILE_REPLACEMENT_NOT_BLOCKED')
                stage='FILE_WRITE'
                try:
                    with f.open('wb') as w: w.write(b'OTHER')
                except OSError: pass
                else: raise RuntimeError('FILE_WRITE_NOT_BLOCKED')
                stage='HELD_FILE_READ'
                if opened.read()!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
            stage='FINAL_READ'
            if m.read_safe(f)!=b'SYNTHETIC': raise RuntimeError('READ_MISMATCH')
            stage='TEMP_CLEANUP'
        print(json.dumps({'status':'WINDOWS_WINFIX_PROBE_OK','baseline_files_checked':len(EXPECTED), 'unchanged_audited_files':len(EXPECTED)-1, 'candidate_sha256':EXPECTED['scripts/prepare_data02.py'],'core_boundary_files':len(CORE_EXPECTED),'python':sys.version.split()[0],'synthetic_read_write':True,'parent_rename_blocked':True,'file_replacement_blocked':True,'file_write_blocked':True,'live_calls':0,'export_created':False})); return 0
    except Exception as exc:
        # Avoid revealing paths, file contents or OS account names in evidence.
        # No traceback, arbitrary exception message, filename, or local path.
        codes={'CORE_IMPORT','LOCK_CHANGED','READ_MISMATCH','PARENT_RENAME_NOT_BLOCKED','FILE_REPLACEMENT_NOT_BLOCKED','FILE_WRITE_NOT_BLOCKED','UNSAFE_PATH','WINDOWS_PATH_HANDLE_UNVERIFIED','WINDOWS_READ_HANDLE_UNVERIFIED','UNSAFE_OR_UNREADABLE_FILE','FILE_SIZE_LIMIT'}
        kind=type(exc).__name__
        if kind not in {'Stop','RuntimeError','FileNotFoundError','PermissionError','OSError','ImportError','ModuleNotFoundError','AttributeError','ValueError','TypeError','NotADirectoryError','FileExistsError'}: kind='OTHER_EXCEPTION'
        result={'status':'BLOCKED','reason':'LOCAL_BOUNDARY_OR_ENVIRONMENT_UNVERIFIED','stage':stage,'exception_type':kind,'live_calls':0,'export_created':False}
        if item is not None: result['item']=item
        if str(exc) in codes: result['code']=str(exc)
        for key in ('winerror','errno'):
            value=getattr(exc,key,None)
            if type(value) is int: result[key]=value
        print(json.dumps(result)); return 2

if __name__=='__main__': raise SystemExit(main())
