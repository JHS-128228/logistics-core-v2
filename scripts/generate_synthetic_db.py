"""DATA-01 local-only ProductsDB inspection and bounded synthetic projection.

Not a general anonymizer or a production repository. No source DDL is executed.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import sys
import tempfile
import uuid

FIELDS = ('item_code', 'item_name', 'packing_group', 'full_box_packs',
          'product_packs', 'shipping_type', 'is_active')
MAX_ROWS = 120
PROJECT = Path(__file__).absolute().parent.parent


class Refusal(Exception):
    """Only fixed reason codes may be printed."""


def plain_path(path: Path, *, directory=False):
    """Reject links/reparse points on existing components; not a race-proof sandbox."""
    if not path.is_absolute() or '..' in path.parts:
        raise Refusal('PATH_NOT_ABSOLUTE')
    for part in reversed((path, *path.parents)):
        info = part.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise Refusal('LINK_OR_REPARSE_POINT')
        if part != path and not stat.S_ISDIR(info.st_mode):
            raise Refusal('PARENT_NOT_DIRECTORY')
    if directory and not stat.S_ISDIR(info.st_mode):
        raise Refusal('NOT_DIRECTORY')
    if not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
        raise Refusal('NOT_SINGLE_REGULAR_FILE')
    return info


def source_stamp(path):
    info = plain_path(path)
    for suffix in ('-wal', '-shm', '-journal'):
        if Path(str(path) + suffix).exists() or Path(str(path) + suffix).is_symlink():
            raise Refusal('SOURCE_SIDECAR_PRESENT')
    with path.open('rb') as f:
        header = f.read(100)
    # Rollback journal format only: avoid opening a WAL database that may need SHM.
    if len(header) != 100 or header[:16] != b'SQLite format 3\0' or header[18:20] != b'\x01\x01':
        raise Refusal('SOURCE_NOT_OFFLINE_ROLLBACK_SQLITE')
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)


def declared_type(value):
    # Arbitrary SQLite type strings can contain literal business data.
    text = (value or '').strip().upper()
    return text if re.fullmatch(r'(?:INTEGER|INT|BIGINT|SMALLINT|TEXT|REAL|FLOAT|DOUBLE(?: PRECISION)?|NUMERIC|DECIMAL|BOOLEAN|DATE|DATETIME|TIMESTAMP|BLOB|VARCHAR|CHAR)(?:\(\d{1,4}(?:\s*,\s*\d{1,4})?\))?', text) else ('UNDECLARED' if not text else 'CUSTOM_TYPE_WITHHELD')


def schema_report(conn):
    tables = []
    objects = conn.execute('SELECT name, type FROM pragma_table_list WHERE schema=? ORDER BY name', ('main',)).fetchall()
    for name, kind in objects:
        if name.startswith('sqlite_'):
            continue
        if kind != 'table':
            tables.append({'name': name, 'kind': kind, 'details': 'NOT_EXTRACTED'})
            continue
        cols = [{'name': r[1], 'declared_type': declared_type(r[2]),
                 'not_null': bool(r[3]), 'has_default': r[4] is not None,
                 'pk_position': r[5], 'hidden_or_generated': r[6]}
                for r in conn.execute('SELECT * FROM pragma_table_xinfo(?)', (name,))]
        foreign = [{'id': r[0], 'seq': r[1], 'table': r[2], 'from': r[3],
                    'to': r[4], 'on_update': r[5], 'on_delete': r[6], 'match': r[7]}
                   for r in conn.execute('SELECT * FROM pragma_foreign_key_list(?)', (name,))]
        indexes = []
        for r in conn.execute('SELECT * FROM pragma_index_list(?)', (name,)):
            indexes.append({'name': r[1], 'unique': bool(r[2]), 'origin': r[3], 'partial': bool(r[4]),
                            'columns': [{'name': q[2], 'cid': q[1], 'descending': bool(q[3]), 'key': bool(q[5])}
                                        for q in conn.execute('SELECT * FROM pragma_index_xinfo(?)', (r[1],))]})
        tables.append({'name': name, 'kind': kind, 'columns': cols, 'foreign_keys': foreign, 'indexes': indexes})
    return {'kind': 'SCHEMA_METADATA_REVIEW_REQUIRED', 'source': 'ProductsDB', 'tables': tables,
            'sample_limit': MAX_ROWS,
            'limits': ['No row values, raw DDL, defaults, CHECK expressions, trigger/view bodies or partial-index expressions exported.',
                       'Identifiers are actual schema identifiers; review before sharing. Metadata is not complete DDL.']}


def synthetic_rows(conn, report):
    table = next((t for t in report['tables'] if t['name'] == 'products' and t['kind'] == 'table'), None)
    if table is None or not set(FIELDS).issubset({c['name'] for c in table['columns'] if c['hidden_or_generated'] == 0}):
        raise Refusal('PRODUCT_PROFILE_NOT_MATCHED')
    rows = conn.execute('SELECT item_code,item_name,packing_group,full_box_packs,product_packs,shipping_type,is_active FROM main.products LIMIT ?', (MAX_ROWS,)).fetchall()
    if not rows:
        raise Refusal('NO_PRODUCT_SAMPLE')
    groups, keys, rates = {}, set(), {}
    for code, name, group, full, packs, rate, active in rows:
        # Unknown or unusual data must not silently be repaired or copied.
        if not all(isinstance(x, str) and x.strip() for x in (code, name, group)) or code in keys:
            raise Refusal('UNSUPPORTED_PRODUCT_IDENTITY')
        if type(full) is not int or type(packs) is not int or min(full, packs) <= 0 or type(active) is not int or active not in (0,1):
            raise Refusal('UNSUPPORTED_PRODUCT_QUANTITY_OR_STATUS')
        if rate is not None and not isinstance(rate, str):
            raise Refusal('UNSUPPORTED_SHIPPING_TYPE')
        keys.add(code)
        g = groups.setdefault(group, {'full': full, 'sizes': set(), 'id': 'TEST_G_' + uuid.uuid4().hex})
        if full != g['full']:
            raise Refusal('INCONSISTENT_SAMPLE_FULL_BOX')
        g['sizes'].update((full, packs))
    for g in groups.values():
        # Generate new ordered values; preserve equality and relative order, not actual magnitudes/ratios.
        g['map'] = {}
        value = 0
        for original in sorted(g['sizes']):
            value += 1 + secrets.randbelow(4)
            g['map'][original] = value
    out = []
    for code, name, group, full, packs, rate, active in rows:
        g = groups[group]
        # Fresh IDs; no mapping file. Empty rate remains missing; status is an approved enum.
        if rate and rate.strip():
            normalized = rate.strip().upper()
            rates.setdefault(normalized, 'TEST_RATE_' + uuid.uuid4().hex)
            new_rate = rates[normalized]
        else:
            new_rate = None
        size = g['map'][packs]
        new_code = 'TEST_SKU_' + uuid.uuid4().hex
        new_name = f"{g['id']} {size}팩"
        # Check explicit identifier/value equality against the sampled original strings.
        if new_code in keys or new_name == name or g['id'] == group or (new_rate is not None and new_rate == rate):
            raise Refusal('GENERATED_VALUE_COLLISION')
        out.append((new_code, new_name, g['id'], g['map'][full], size, new_rate, active))
    return out


def write_fixture(path, rows):
    # This is a fresh, explicitly partial fixture schema, never a clone of the source.
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.execute('CREATE TABLE products (item_code TEXT PRIMARY KEY NOT NULL, item_name TEXT NOT NULL, packing_group TEXT NOT NULL, full_box_packs INTEGER NOT NULL CHECK(full_box_packs>0), product_packs INTEGER NOT NULL CHECK(product_packs>0), shipping_type TEXT, is_active INTEGER NOT NULL CHECK(is_active IN (0,1)))')
            conn.executemany('INSERT INTO products VALUES (?,?,?,?,?,?,?)', rows)
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or conn.execute('PRAGMA foreign_key_check').fetchall():
                raise Refusal('FIXTURE_INTEGRITY_FAILED')
            if conn.execute('SELECT COUNT(*) FROM products').fetchone()[0] != len(rows):
                raise Refusal('FIXTURE_COUNT_FAILED')
            if conn.execute('SELECT packing_group FROM products GROUP BY packing_group HAVING COUNT(DISTINCT full_box_packs)>1').fetchone():
                raise Refusal('FIXTURE_GROUP_FAILED')


def collect(source, *, include_sample):
    before = source_stamp(source)
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
        conn.execute('PRAGMA query_only=ON')
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('BEGIN')
        report = schema_report(conn)
        rows = None
        if include_sample:
            try:
                rows = synthetic_rows(conn, report)
                report['sample_status'] = 'PARTIAL_PRODUCTS_FIXTURE'
            except Refusal as exc:
                report['sample_status'] = str(exc)
        else:
            report['sample_status'] = 'NOT_REQUESTED'
        conn.rollback()
    if before != source_stamp(source):
        raise Refusal('SOURCE_CHANGED_DURING_READ')
    return report, rows


def run(project, *, include_sample):
    # Only the documented ProductsDB path; no fallback and no arbitrary output path.
    source = project.parent / 'CompanyData' / 'database' / 'ProductsDB.db'
    plain_path(project, directory=True)
    report, rows = collect(source, include_sample=include_sample)
    data = project / 'data'
    data.mkdir(exist_ok=True)
    plain_path(data, directory=True)
    output = data / 'synthetic'
    output.mkdir(exist_ok=True)
    plain_path(output, directory=True)
    # Unique output dir, no overwrite. No actual row values or source paths in files.
    with tempfile.TemporaryDirectory(prefix='.data01-stage-', dir=output) as stage_name:
        stage = Path(stage_name)
        (stage/'ProductsDB_schema.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        if rows is not None:
            write_fixture(stage/'ProductsDB_synthetic.db', rows)
        dest = output / ('data01_' + uuid.uuid4().hex)
        dest.mkdir(exist_ok=False)
        try:
            for p in stage.iterdir():
                p.rename(dest/p.name)
        except BaseException:
            # Only files in this invocation's new output directory.
            for p in dest.iterdir():
                p.unlink()
            dest.rmdir()
            raise
    return {'status': 'DATA01_LOCAL_REVIEW_REQUIRED', 'schema_report': True,
            'synthetic_fixture': rows is not None, 'sample_status': report['sample_status'],
            'output': str(dest.relative_to(project)), 'production_repository_connected': False,
            'source_sql_writes': 0, 'api_calls': 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--allow-products-read', action='store_true', help='Explicit approval for local read of fixed ProductsDB; close writers first.')
    p.add_argument('--sample', action='store_true', help='Read at most 120 rows of the seven known product columns and synthesize a partial fixture.')
    args = p.parse_args()
    if not args.allow_products_read:
        print(json.dumps({'status':'BLOCKED','reason':'EXPLICIT_READ_APPROVAL_REQUIRED'}))
        return 2
    try:
        result = run(PROJECT, include_sample=args.sample)
    except Refusal as exc:
        print(json.dumps({'status':'BLOCKED','reason':str(exc)}))
        return 2
    except (OSError, sqlite3.Error, ValueError):
        # Do not print exceptions, actual data, or absolute paths.
        print(json.dumps({'status':'BLOCKED','reason':'LOCAL_IO_OR_SQLITE_ERROR'}))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
