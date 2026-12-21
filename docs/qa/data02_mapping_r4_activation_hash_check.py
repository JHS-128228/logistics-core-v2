"""Offline R4 activation hash check. Reads only listed project source files."""
import hashlib
import json
from pathlib import Path

EXPECTED = {'candidate': {'scripts/data02_mapping_probe.py': '3f460b4b33fe34ccc7a186bcc5584d5753cdb7e91d80343afcadedc881928732', 'tests/unit/test_data02_mapping_probe.py': '63bc78ab78c35cbca1d35215bfba713300908777d30a385502660c73a8242505', 'tests/unit/test_data02_mapping_r1.py': '28b56a09962b5299877b608b47f1c3329ae7267928c14f959b35fe38b42a1086', 'tests/unit/test_data02_mapping_r2.py': '1777835f0ad7f19e47a851301e8fe35765f3fb150d1709f4dee3b2dbdefedc54', 'tests/unit/test_data02_mapping_r3.py': 'de7557d0f137ab075f741ddbabdb175d3e1d4dec9b132a3bd3134ad47f63b699', 'tests/unit/test_data02_mapping_r4.py': '9051c835736bc14e7bb2a043ec747135d5cf3aa2c9b1270be4123d3b325219ea'}, 'unchanged_dependencies': {'scripts/prepare_data02.py': '450a9e938c4a41636527e4a165aaea76a85612915d6dbe8b369354452e11993b', 'scripts/data02_followup.py': '1f2b4b3115fd34ad1ab1150c9e3b374641e6b07d407eb2e6e2024f1ce86945bc', 'scripts/data02_structure_probe.py': 'daafd00e72ed4765f8795ca45f0b1b87c2d2734dd35b2a2ea559f412d6e2f5b1', 'scripts/data02_business_probe.py': '0d141b3d16df5dbb5cba39fb8aeff75b9d4ca72e98568c846f633da61fb8059c'}, 'core_modules': {'src/logistics_core/__init__.py': '3183f3be6ff313a16deed4c7902b75ead173626ce7615996f91d5dfc09e28504', 'src/logistics_core/_db_boundary.py': 'c64e393bfb5538dc5e06ee380083e3c62f3e3f3864d53518cfd17011f00d4974', 'src/logistics_core/_db_windows_boundary.py': '7f0dd0963e80401ccb17df4ef71ee3e9206262a21721f58229e7b4ec0ab6f71b', 'src/logistics_core/account_gate.py': 'ac024b95af60639d0a36889bd845bf65a9393b4bee8c5fc3077dfae24806f49e', 'src/logistics_core/backup.py': 'bf49d93e555acbc013052f5a81d1c023c35244a28def34e4f2a9b92d62c75552', 'src/logistics_core/database.py': '1de9795e266cec75f395e6e9517db2c58450cfd5618463da939b6c9a19135977', 'src/logistics_core/errors.py': 'dec484827e5793740974cc40acc3034d4fd719d7c7d739c0822c9595dfbfe284', 'src/logistics_core/event_log.py': 'e7bf869b84baaf1deefaed8fd66cbe14424feade31f84cf26975d71558b2543b', 'src/logistics_core/identifiers.py': 'a01fed19c14be013a72e10119944704d1d8fbd3b569c49ef3de75f8d7e58049c', 'src/logistics_core/operation_store.py': '22bdc77eb7ab26c61e666285a8163920b96d7cbdedc12d77fd4231a48a95b020', 'src/logistics_core/paths.py': '46caabcd12e50a7c706432c663eee1db56dce2f3b05326b9531260864d502331', 'src/logistics_core/raw_store.py': '4478bbab099d8e2bb791fb3190da120055db55200c541bfac131129cb76dc02d', 'src/logistics_core/retry.py': 'b8f036451e35bc1779c221e852abff38fbc89c3c429c9fb47c6132666a4ef953', 'src/logistics_core/workflow_artifacts.py': 'be6a7218e2013973843563dd5da02b749c9ec4e4eab01c4ee4e5834df58871ce', 'src/logistics_core/workflow_recovery.py': '7e16475f32754858c7950aa6c17952b1bc298da7446d2b2e6855eedfa971e61d', 'src/logistics_core/workflow_runtime.py': '4706a5ebaa7d72068fd133ee6189ab0891eecfb46f98f4cbcd9d110c6bdc16b4', 'src/logistics_core/workflow_store.py': '40a09126e537dc8fc9f8e31c6c1aac8d72b2f053c8533d43115755ba1f51d9e5'}}

def main():
    root = Path(__file__).resolve().parents[2]
    counts = {}
    for group, items in EXPECTED.items():
        good = 0
        for name, expected in items.items():
            try:
                good += hashlib.sha256((root / name).read_bytes()).hexdigest() == expected
            except OSError:
                pass
        counts[group] = good
    ok = all(counts[g] == len(items) for g, items in EXPECTED.items())
    print(json.dumps({'status': 'DATA02_MAPPING_R4_ACTIVATION_HASH_OK' if ok else 'BLOCKED',
                      'candidate_files': counts['candidate'],
                      'dependency_files': counts['unchanged_dependencies'],
                      'core_modules': counts['core_modules'], 'live_calls': 0,
                      'db_writes': 0, 'export_created': False}))
    return 0 if ok else 2

if __name__ == '__main__':
    raise SystemExit(main())
