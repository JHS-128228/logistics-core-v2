"""R3 pre-activation diagnostic. No CompanyData access. Windows native checks
use disposable synthetic files only; no ACL mutation, API or product code changes.
"""
import contextlib
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

BASE = {'live_calls': 0, 'operating_data_reads': 0, 'operating_db_writes': 0,
        'export_created': False, 'report_written': False}


def need(condition):
    if not condition:
        raise RuntimeError('CHECK_FAILED')


def fixtures():
    import openpyxl
    need(openpyxl.__version__ == '3.1.5')
    need(hasattr(sqlite3.Connection, 'deserialize'))
    with contextlib.closing(sqlite3.connect(':memory:')) as db:
        db.execute('CREATE TABLE products (item_code TEXT, is_active INTEGER, packing_group TEXT, product_packs INTEGER, full_box_packs INTEGER, shipping_type TEXT)')
        db.execute('INSERT INTO products VALUES (?,?,?,?,?,?)', ('TEST-A', 1, 'TEST-G', 1, 4, 'TEST-R'))
        db.commit()
        raw = db.serialize()
    def xlsx(header, row):
        wb = openpyxl.Workbook()
        try:
            wb.active.append(header)
            wb.active.append(row)
            out = io.BytesIO()
            wb.save(out)
            return out.getvalue()
        finally:
            wb.close()
    c = xlsx(['등록상품ID', '옵션ID', '업체상품코드'], [21, 22, 'TEST-A'])
    n = xlsx(['상품번호', '판매자상품코드'], [10, 'TEST-A'])
    csv = '상품번호\t판매자상품코드\n10\tTEST-A\n'.encode('cp949')
    return raw, c, n, csv


def check_parsers(m, data):
    raw, c, n, csv = data
    need(m.master_from_bytes(raw) == [('TEST-A', 1, 'TEST-G', 1, 4, 'TEST-R')])
    need(m.parse_xlsx(c, 'coupang') == ('PARSED', [('21', '22', 'TEST-A', None)], 0))
    need(m.parse_xlsx(n, 'naver', template=True) == ('TEMPLATE_HEADER_ONLY', [], 0))
    need(m.parse_csv(csv, 'naver') == ('PARSED', [('10', None, 'TEST-A', None)], 0))


def denied_io(action):
    try:
        action()
    except OSError as exc:
        # Only Windows sharing/access denial; unrelated errors are not success.
        winerror = getattr(exc, 'winerror', None)
        need(winerror in (5, 32, 33) or
             (winerror is None and exc.errno in (errno.EACCES, errno.EPERM)))
    else:
        raise RuntimeError('EXPECTED_IO_DENIAL')


def denied_stop(d, action, expected=None):
    try:
        action()
    except d.Stop as exc:
        if expected is not None:
            need(str(exc) == expected)
    else:
        raise RuntimeError('EXPECTED_CONTRACT_DENIAL')


def main():
    if os.name != 'nt':
        print(json.dumps({'status': 'WINDOWS_REQUIRED', **BASE}))
        return 2
    stage = 'SOURCE_HASHES'
    try:
        from data02_mapping_r3_hash_check import EXPECTED
        project = Path(__file__).resolve().parents[2]
        for items in EXPECTED.values():
            for name, digest in items.items():
                need(hashlib.sha256((project / name).read_bytes()).hexdigest() == digest)
        sys.path.insert(0, str(project / 'scripts'))
        import data02_mapping_probe as m
        import prepare_data02 as d
        stage = 'LOCK_AND_IMPORTED_BOUNDARY'
        need(m.MAPPING_ENABLED is False and d.EXPORT_ENABLED is False and d.LIVE_ENABLED is False)
        m.verify_code(project)
        from logistics_core._db_windows_boundary import WindowsBoundary
        stage = 'DEPENDENCIES_AND_PARSERS'
        data = fixtures()
        check_parsers(m, data)
        stage = 'NATIVE_TEMP_PARENT'
        parent = WindowsBoundary().parent()
        d.verify_live_directory(parent, private=True)
        with tempfile.TemporaryDirectory(prefix='data02-mapping-r3-', dir=parent) as tmp:
            root = Path(tmp)
            d.verify_live_directory(root, private=True)
            stage = 'NATIVE_FIXED_INPUT_READ'
            dbdir = root / 'database'; dbdir.mkdir()
            tabdir = root / 'data' / 'data02_mapping_inputs'; tabdir.mkdir(parents=True)
            dbfile = dbdir / 'ProductsDB.db'
            raw, c, n, csv = data
            inputs = {dbfile: raw}
            for label, (name, channel) in m.INPUTS.items():
                inputs[tabdir / name] = csv if label == 'naver_list' else n if label == 'naver_template' else c
            for path, content in inputs.items():
                d.write_new(path, content)
                need(m.same_source_bytes(path) == content)
            need(m.master_read(root) == [('TEST-A', 1, 'TEST-G', 1, 4, 'TEST-R')])
            tables = m.tabular_read(root)
            need({key: value[0] for key, value in tables.items()} == {
                'coupang_price': 'PARSED', 'coupang_detail': 'PARSED',
                'naver_list': 'PARSED', 'naver_template': 'TEMPLATE_HEADER_ONLY'})
            stage = 'NATIVE_SIDECAR_DENIAL'
            sidecar = dbdir / 'ProductsDB.db-wal'
            d.write_new(sidecar, b'SYNTHETIC')
            denied_stop(d, lambda: m.master_read(root), 'DATABASE_SIDECAR_PRESENT')
            sidecar.unlink()
            stage = 'NATIVE_HANDLE_GUARDS'
            folder = root / 'guard'; folder.mkdir()
            f = folder / 'a'; other = folder / 'b'; renamed = root / 'renamed'
            d.write_new(f, b'SYNTHETIC'); d.write_new(other, b'OTHER')
            # Positive controls rule out unrelated access restrictions.
            folder.rename(renamed); renamed.rename(folder)
            with d.read_handle(f) as handle:
                denied_io(lambda: folder.rename(renamed))
                denied_io(lambda: os.replace(other, f))
                def write_target():
                    with f.open('r+b') as out:
                        out.write(b'OTHER')
                denied_io(write_target)
                need(handle.read() == b'SYNTHETIC')
            folder.rename(renamed); renamed.rename(folder)
            need(d.read_safe(f) == b'SYNTHETIC')
            os.replace(other, f); need(d.read_safe(f) == b'OTHER')
            with f.open('r+b') as out:
                out.write(b'TEST!')
            need(d.read_safe(f) == b'TEST!')
            stage = 'NATIVE_HARDLINK_DENIAL'
            link = folder / 'alias'
            os.link(f, link)
            try:
                denied_stop(d, lambda: m.same_source_bytes(f))
                denied_stop(d, lambda: d.read_safe(link))
            finally:
                link.unlink()
            need(m.same_source_bytes(f) == b'TEST!')
            stage = 'SYNTHETIC_INTEGRITY'
            need(all(m.same_source_bytes(path) == content for path, content in inputs.items()))
            stage = 'SYNTHETIC_CLEANUP'
        need(not root.exists())
        print(json.dumps({'status': 'DATA02_MAPPING_WINDOWS_PREFLIGHT_OK',
                          'candidate_files': 5, 'dependency_files': 4, 'core_modules': 17,
                          'python': sys.version.split()[0], 'sqlite': sqlite3.sqlite_version,
                          'openpyxl': '3.1.5', 'mapping_enabled': False,
                          'synthetic_private_acl': True, 'synthetic_fixed_inputs': 5,
                          'sidecar_blocked': True, 'parent_rename_blocked': True,
                          'file_replace_blocked': True, 'file_write_blocked': True,
                          'hardlink_blocked': True, 'synthetic_inputs_unchanged': True,
                          'synthetic_cleanup': True, **BASE}))
        return 0
    except (Exception, KeyboardInterrupt):
        # Only fixed stage names: never display exception text, paths or user SID.
        print(json.dumps({'status': 'BLOCKED', 'stage': stage, **BASE}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
