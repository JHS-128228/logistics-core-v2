"""Schema5 exact inventory: two non-unique access indexes and binding CHECK.
Static transform of approved schema4 inventory, independent of live DDL.
No table/column or automatic-index changes.
"""
from ._ledger_schema4_inventory import SCHEMA_OBJECTS as SCHEMA4_OBJECTS

REPLACEMENTS = {
    'one_active_run': ('index','active_runs_by_session','close_runs',
                       "CREATE INDEX active_runs_by_session ON close_runs(session) WHERE state='IN_PROGRESS'"),
    'one_open_session': ('index','open_sessions_by_account','work_sessions',
                         "CREATE INDEX open_sessions_by_account ON work_sessions(account) WHERE state='OPEN'"),
}
SCHEMA_OBJECTS = tuple(sorted((
    REPLACEMENTS[row[1]] if row[1] in REPLACEMENTS else
    (*row[:3], row[3].replace('business_schema_version=4', 'business_schema_version=5'))
    if row[0]=='table' and row[1]=='persistent_binding' else row
    for row in SCHEMA4_OBJECTS), key=lambda row:(row[0],row[1])))
