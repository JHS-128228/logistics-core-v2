"""Source-bound, local test evidence for D6 R3; no operating inputs or upload.

Run with the existing project interpreter. Output is a fresh temporary ZIP.
Review the generated logs before sharing. Only fixed source/test paths are read.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'docs/qa/DATA03_ORDER_IDENTITY_D5B_R3_TEST_SOURCE_SHA256.txt'
GROUPS = (('order', 'test_order*.py', 47), ('product', 'test_product*.py', 72),
          ('core', 'test_core_*.py', 521))

# Existing DATA-01/02 tests are outside the three D6 discovery patterns.
# Only these byte-identical legacy files are optional; unexpected source/test
# files still block the run. The original 53-file audit manifest is unchanged.
LEGACY_OPTIONAL = {
    'tests/unit/test_data01_synthetic_db.py': '44ade605f2a4cbd0d927326d2949d17175c67fb1fc3bfe8db99edc571d19b994',
    'tests/unit/test_data02_business_probe.py': '6a4c8a5a9523e765f71ccd2075e2c4ab79f3457e5377deffc30815628aa6126f',
    'tests/unit/test_data02_business_r1.py': 'da9e91b85c28dc3bf9509c8a9429ccaae5849896d35e54b5b239fba2976d5290',
    'tests/unit/test_data02_followup.py': '656c5e80f86c50e82b2b6d4ec2ce3e396ab75edefd4c2a34247b12ea091ab1bf',
    'tests/unit/test_data02_followup_r1.py': 'ff8e7e6eb926c8675c2a8aa09fe27544a082d01ef53c705a67d3a4eca831e265',
    'tests/unit/test_data02_mapping_probe.py': '63bc78ab78c35cbca1d35215bfba713300908777d30a385502660c73a8242505',
    'tests/unit/test_data02_mapping_r1.py': '28b56a09962b5299877b608b47f1c3329ae7267928c14f959b35fe38b42a1086',
    'tests/unit/test_data02_mapping_r2.py': '1777835f0ad7f19e47a851301e8fe35765f3fb150d1709f4dee3b2dbdefedc54',
    'tests/unit/test_data02_mapping_r3.py': 'de7557d0f137ab075f741ddbabdb175d3e1d4dec9b132a3bd3134ad47f63b699',
    'tests/unit/test_data02_mapping_r4.py': '9051c835736bc14e7bb2a043ec747135d5cf3aa2c9b1270be4123d3b325219ea',
    'tests/unit/test_data02_naver_recovery.py': 'fa897c0cb321ad04baf14d7e9c62fa791683149413d257f1767de7f8b127d79c',
    'tests/unit/test_data02_pilot_activation.py': '23191239067808f8ffcb14e262d4667bab0db1202ea204747275ecb432ffe02d',
    'tests/unit/test_data02_prepare.py': 'eb3a906f04c95c95bf19b5cdbdfeae5be03e886dac87f80db335ce57debaeb6a',
    'tests/unit/test_data02_qa04_r1.py': '62b8ad29e20871cc709d4bbb81ae07cf7832a10663b441f68529ae6e0eefb0ef',
    'tests/unit/test_data02_qa04_r2.py': '2beb3e19a45695328704918bcd8d93675f0b3741d0efb66680011319eb3425fa',
    'tests/unit/test_data02_structure_probe.py': 'b848550ef1c3094fbce3e084e4c4c69a2a0ec297b21f067e4df44391697a5aca',
    'tests/unit/test_data02_windows_guard.py': '73731632ce53474402c7504ad6f1515fd96a0090cab3bec6cfb47b8b53817197',
}


def compare_sources(actual, expected):
    missing = sorted(expected.keys() - actual.keys())
    changed = sorted(k for k in expected.keys() & actual.keys()
                     if actual[k] != expected[k])
    extras = {k: actual[k] for k in sorted(actual.keys() - expected.keys())}
    unexpected = sorted(k for k, v in extras.items()
                        if LEGACY_OPTIONAL.get(k) != v)
    return {"matched": not (missing or changed or unexpected),
            "missing": missing, "changed": changed,
            "legacy_extra_count": len(extras) - len(unexpected),
            "unexpected_or_changed_extra": unexpected}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes():
    paths = sorted(p for base in ('src/logistics_core', 'tests/unit')
                   for p in (ROOT / base).rglob('*.py'))
    hashes = {}
    for p in paths:
        if p.is_symlink() or not p.resolve().is_relative_to(ROOT):
            raise RuntimeError('UNSUPPORTED_SOURCE_PATH')
        hashes[p.relative_to(ROOT).as_posix()] = digest(p)
    return hashes


def manifest_text(hashes):
    return ''.join(f'{value}  {name}\n' for name, value in sorted(hashes.items()))


def run_group(name, pattern, count, env, work):
    args = ['-B', '-P', '-X', 'utf8', '-m', 'unittest', 'discover', '-s',
            'tests/unit', '-p', pattern, '-v']
    print(f'\n[{name}] expected {count} tests', flush=True)
    log = work / f'{name}.log'
    with log.open('wb') as output, subprocess.Popen([sys.executable, *args], cwd=ROOT,
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        for line in proc.stdout:
            output.write(line)
            print(line.decode('utf-8', errors='replace'), end='', flush=True)
        code = proc.wait()
    raw = log.read_bytes()
    found = re.findall(rb'^Ran (\d+) tests? in [0-9.]+s\r?$', raw, re.M)
    actual = int(found[-1]) if found else None
    ok = code == 0 and actual == count and bool(re.search(rb'^OK\r?$', raw, re.M))
    return {'group': name, 'arguments': args, 'expected': count,
            'actual': actual, 'exit_code': code, 'passed': ok}


def main():
    expected = {}
    for line in MANIFEST.read_text(encoding='ascii').splitlines():
        value, name = line.split('  ', 1)
        if name in expected or not re.fullmatch(r'[0-9a-f]{64}', value):
            raise RuntimeError('INVALID_EXPECTED_MANIFEST')
        expected[name] = value
    with tempfile.TemporaryDirectory(prefix='d6-r3-evidence-') as tmp:
        work = Path(tmp)
        before = source_hashes()
        (work / 'SHA256_EXPECTED.txt').write_text(manifest_text(expected), encoding='ascii')
        (work / 'SHA256_BEFORE.txt').write_text(manifest_text(before), encoding='ascii')
        before_check = compare_sources(before, expected)
        report = {'target': 'D5-B R3 / D6-F01', 'platform': platform.system(),
                  'python': platform.python_version(), 'sqlite': sqlite3.sqlite_version,
                  'runner_sha256': digest(Path(__file__)), 'manifest_sha256': digest(MANIFEST),
                  'expected_file_count': len(expected), 'source_match_before': before_check['matched'],
                  'source_check_before': before_check,
                  'package_path_verified': False, 'groups': []}
        env = os.environ.copy()
        env.update(PYTHONPATH=str(ROOT / 'src'), PYTHONNOUSERSITE='1',
                   PYTHONPYCACHEPREFIX=str(work / 'empty_cache'), PYTHONUTF8='1')
        if before_check['matched']:
            print(f"SOURCE MATCH: {len(expected)} audit files; "
                  f"{before_check['legacy_extra_count']} verified legacy extras.", flush=True)
            check = subprocess.run([sys.executable, '-B', '-P', '-X', 'utf8', '-c',
                "from pathlib import Path; import logistics_core; "
                "assert Path(logistics_core.__file__).resolve() == "
                "(Path.cwd()/'src/logistics_core/__init__.py').resolve()"],
                cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            (work / 'package_check.log').write_bytes(check.stdout)
            report['package_path_verified'] = check.returncode == 0
            if report['package_path_verified']:
                for group in GROUPS:
                    report['groups'].append(run_group(*group, env, work))
        else:
            print('SOURCE HASH MISMATCH: tests not started. Do not overwrite files blindly.', flush=True)
        after = source_hashes()
        (work / 'SHA256_AFTER.txt').write_text(manifest_text(after), encoding='ascii')
        after_check = compare_sources(after, expected)
        report['source_check_after'] = after_check
        report['source_inventory_unchanged'] = before == after
        report['source_match_after'] = after_check['matched'] and before == after
        report['passed'] = (report['source_match_before'] and report['source_match_after'] and
            report['package_path_verified'] and len(report['groups']) == len(GROUPS) and
            all(g['passed'] for g in report['groups']))
        (work / 'RESULT.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        outdir = Path(tempfile.mkdtemp(prefix='D6_R3_EVIDENCE_'))
        output = outdir / 'D6_R3_TEST_EVIDENCE.zip'
        with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as z:
            for p in sorted(work.iterdir()):
                if p.is_file():
                    z.write(p, p.name)
        print('\n' + ('PASS' if report['passed'] else 'FAIL'))
        print('Evidence ZIP (review before sharing):', output)
        return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
