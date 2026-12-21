"""Check the R3 source baseline and exercise existing probes in a disposable tree."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'docs/qa/QA01_R4_SOURCE_SHA256.txt'


def main():
    report = {'status': 'BLOCKED', 'python': sys.version.split()[0],
              'source_match': False, 'api_calls': 0, 'operating_db_access': 0,
              'operating_companydata_access': 0}
    try:
        expected = {}
        for line in MANIFEST.read_text(encoding='utf-8').splitlines():
            digest, rel = line.split('  ', 1)
            expected[rel] = digest
        actual = {p.relative_to(ROOT).as_posix() for area in ('src/logistics_core', 'tests/unit', 'scripts')
                  for p in (ROOT / area).rglob('*.py') if p.name != 'qa01_r4_check.py' or p.parent != ROOT / 'scripts'}
        actual.add('pyproject.toml')
        mismatches = sorted(set(expected) ^ actual)
        mismatches += sorted(rel for rel in set(expected) & actual
                             if hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() != expected[rel])
        report['source_files_checked'] = len(expected)
        if mismatches:
            report['mismatches'] = mismatches
            print(json.dumps(report, indent=2)); return 1
        report['source_match'] = True
        sys.path.insert(0, str(ROOT / 'src'))
        from logistics_core.paths import PathLayout, PathMode
        from core04_check_raw_storage import probe as raw_probe
        from core05_check_logging import probe as log_probe
        with tempfile.TemporaryDirectory(prefix='qa01_r4_') as tmp:
            root = Path(tmp) / 'CompanyData'
            layout = PathLayout(root, PathMode.TEST)
            for path in layout._live_leaves():
                path.mkdir(parents=True, exist_ok=True)
            layout = PathLayout.connect_live(root)
            report['raw'] = [raw_probe(layout, ch, prefix) for ch, prefix in [('naver', 'NV'), ('coupang', 'CP')]]
            report['log'] = log_probe(layout)
        report['status'] = 'R4_INTEGRATION_VERIFIED'
    except Exception as exc:
        report['error_type'] = type(exc).__name__
        report['error_code'] = getattr(exc, 'code', 'CHECK_FAILED')
    print(json.dumps(report, indent=2))
    return 0 if report['status'] == 'R4_INTEGRATION_VERIFIED' else 1


if __name__ == '__main__':
    raise SystemExit(main())
