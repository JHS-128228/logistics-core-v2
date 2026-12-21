"""Offline check of the independently audited DATA-02C files; no raw data access."""
import hashlib
import importlib
import json
from pathlib import Path

EXPECTED = {'scripts/data02_business_probe.py': '5ff3a614b44c2bd7857437a1fb4ca00585b1aea68ed87227421b3888bd0270f4', 'tests/unit/test_data02_business_probe.py': '6a4c8a5a9523e765f71ccd2075e2c4ab79f3457e5377deffc30815628aa6126f', 'scripts/data02_structure_probe.py': 'a2bc8f1262e3369191b117d342d1edf6060b28ae8336f56dd978fbca87659354', 'scripts/prepare_data02.py': 'e1f1845b6555298eef7ea69ef034882fa314787c53a1353e2fee68dbc31bf75b', 'scripts/data02_followup.py': '1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc'}
CORE = {'logistics_core': '3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504', 'logistics_core._db_boundary': 'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974', 'logistics_core._db_windows_boundary': '7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b'}

def main():
    root=Path(__file__).resolve().parents[2]
    try:
        for path, digest in EXPECTED.items():
            if hashlib.sha256((root/path).read_bytes()).hexdigest()!=digest:
                raise ValueError('hash')
        for name, digest in CORE.items():
            m=importlib.import_module(name)
            if hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()!=digest:
                raise ValueError('core hash')
    except (Exception, KeyboardInterrupt):
        print(json.dumps({'status':'DATA02C_HASH_BLOCKED','live_calls':0,'export_created':False})); return 2
    print(json.dumps({'status':'DATA02C_HASH_OK','audited_files':len(EXPECTED),'core_boundary_imports':len(CORE),'live_calls':0,'export_created':False})); return 0

if __name__=='__main__': raise SystemExit(main())
