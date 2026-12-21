"""Explicit physical format delta from frozen schema6 (no runtime admission)."""
from ._ledger_schema6_inventory import SCHEMA_OBJECTS as BASE_OBJECTS, TABLES as BASE_TABLES

SCHEMA_OBJECTS = tuple(
    (*r[:3], r[3].replace('file_identity TEXT,\n', 'file_identity TEXT,\n        provenance_json TEXT,\n'))
    if r[:2]==('table','request_attempts') else
    (*r[:3], r[3].replace('business_schema_version=6','business_schema_version=7'))
    if r[:2]==('table','persistent_binding') else r for r in BASE_OBJECTS)
TABLES = tuple((name,(*cols,('provenance_json','TEXT',True)),pk)
               if name=='request_attempts' else (name,cols,pk)
               for name,cols,pk in BASE_TABLES)
