"""Offline pre-activation hash check; no operational files, credentials or API."""
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path

EXPECTED = {'scripts/prepare_data02.py': 'e1f1845b6555298eef7ea69ef034882fa314787c53a1353e2fee68dbc31bf75b', 'tests/unit/test_data02_prepare.py': 'eb3a906f04c95c95bf19b5cdbdfeae5be03e886dac87f80db335ce57debaeb6a', 'tests/unit/test_data02_qa04_r1.py': '62b8ad29e20871cc709d4bbb81ae07cf7832a10663b441f68529ae6e0eefb0ef', 'scripts/generate_synthetic_db.py': 'e9f4bbdeb58e47b7b5ec60cc85d513d90f27d3638de94158746d172b684db9b4', 'tests/unit/test_data01_synthetic_db.py': '44ade605f2a4cbd0d927326d2949d17175c67fb1fc3bfe8db99edc571d19b994', 'docs/qa/QA04/test_qa04_independent.py': '47a069cf844872774f4ac956fd21978fdf5f64245a07d4afbbee905c51b328a7', 'tests/unit/test_data02_qa04_r2.py': '2beb3e19a45695328704918bcd8d93675f0b3741d0efb66680011319eb3425fa', 'docs/qa/QA04_R1/test_qa04_r1_independent.py': '3a9453690878f0afc0f1f8df3d61ae440c587474ed6bcd8c054f4f42d47b5cb0', 'tests/unit/test_data02_windows_guard.py': '73731632ce53474402c7504ad6f1515fd96a0090cab3bec6cfb47b8b53817197', 'tests/unit/test_data02_pilot_activation.py': '23191239067808f8ffcb14e262d4667bab0db1202ea204747275ecb432ffe02d', 'scripts/data02_followup.py': '0e946d161f27ad194807047ff1bfccc2ce0d15993536622424da5c2e720b4546', 'tests/unit/test_data02_followup.py': '656c5e80f86c50e82b2b6d4ec2ce3e396ab75edefd4c2a34247b12ea091ab1bf', 'tests/unit/test_data02_followup_r1.py': 'ff8e7e6eb926c8675c2a8aa09fe27544a082d01ef53c705a67d3a4eca831e265', 'tests/unit/test_data02_naver_recovery.py': 'fa897c0cb321ad04baf14d7e9c62fa791683149413d257f1767de7f8b127d79c'}
CORE = {'__init__.py': '3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504', '_db_boundary.py': 'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974', '_db_windows_boundary.py': '7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b', 'account_gate.py': 'ac024b95af60639d0a36889bd845bf65a9393b4bee8c5fc3077dfae24806f49e', 'backup.py': 'bf49d93e555acbc013052f5a81d1c023c35244a28def34e4f2a9b92d62c75552', 'database.py': '1de9795e266cec75f395e6e9517db2c58450cfd5618463da939b6c9a19135977', 'errors.py': 'dec484827e5793740974cc40acc3034d4fd719d7c7d739c0822c9595dfbfe284', 'event_log.py': 'e7bf869b84baaf1deefaed8fd66cbe14424feade31f84cf26975d71558b2543b', 'identifiers.py': 'a01fed19c14be013a72e10119944704d1d8fbd3b569c49ef3de75f8d7e58049c', 'operation_store.py': '22bdc77eb7ab26c61e666285a8163920b96d7cbdedc12d77fd4231a48a95b020', 'paths.py': '46caabcd12e50a7c706432c663eee1db56dce2f3b05326b9531260864d502331', 'raw_store.py': '4478bbab099d8e2bb791fb3190da120055db55200c541bfac131129cb76dc02d', 'retry.py': 'b8f036451e35bc1779c221e852abff38fbc89c3c429c9fb47c6132666a4ef953', 'workflow_artifacts.py': 'be6a7218e2013973843563dd5da02b749c9ec4e4eab01c4ee4e5834df58871ce', 'workflow_recovery.py': '7e16475f32754858c7950aa6c17952b1bc298da7446d2b2e6855eedfa971e61d', 'workflow_runtime.py': '4706a5ebaa7d72068fd133ee6189ab0891eecfb46f98f4cbcd9d110c6bdc16b4', 'workflow_store.py': '40a09126e537dc8fc9f8e31c6c1aac8d72b2f053c8533d43115755ba1f51d9e5'}
ROOT = Path(__file__).resolve().parents[2]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    stage = 'AUDITED_FILES'
    try:
        for name, digest in EXPECTED.items():
            if sha(ROOT / name) != digest:
                raise ValueError('hash')
        stage = 'CORE_IMPORT_LOCATION'
        spec = importlib.util.find_spec('logistics_core')
        if spec is None or not spec.origin:
            raise ValueError('module')
        base = Path(spec.origin).resolve().parent
        stage = 'CORE_FILES'
        for name, digest in CORE.items():
            if sha(base / name) != digest:
                raise ValueError('hash')
        stage = 'CORE_BOUNDARY_IMPORT'
        for module, filename in [('logistics_core','__init__.py'),('logistics_core._db_boundary','_db_boundary.py'),('logistics_core._db_windows_boundary','_db_windows_boundary.py')]:
            mod = importlib.import_module(module)
            actual = Path(mod.__file__).resolve()
            if actual != (base / filename).resolve() or sha(actual) != CORE[filename]:
                raise ValueError('module')
    except Exception:
        print(json.dumps({'status':'NAVER_RECOVERY_HASH_BLOCKED','stage':stage,'live_calls':0}))
        return 1
    print(json.dumps({'status':'NAVER_RECOVERY_HASH_OK','audited_files':len(EXPECTED),'core_files':len(CORE),'core_boundary_imports':3,'live_calls':0,'export_created':False}))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
