"""Schema6 physical candidate: frozen transform of schema5 and approved R5 SQL.
Not derived from live DB or the runtime initializer. No authority admission.
"""
from ._ledger_schema5_inventory import SCHEMA_OBJECTS as SCHEMA5_OBJECTS
from ._ledger_schema4_inventory import TABLES as LEGACY_TABLES

REPLACEMENT_DDL = {'order_items': 'CREATE TABLE order_items(account TEXT NOT NULL, item_key TEXT NOT NULL,\n        order_key TEXT NOT NULL, latest_json TEXT NOT NULL, confirmed_json TEXT,\n        PRIMARY KEY(account,item_key), UNIQUE(account,order_key,item_key), FOREIGN KEY(account,order_key) REFERENCES orders) STRICT', 'shipments': "CREATE TABLE shipments(account TEXT NOT NULL, target TEXT NOT NULL, order_key TEXT NOT NULL, external_delivery_key TEXT NOT NULL,\n        state TEXT NOT NULL CHECK(state IN ('OPEN','HELD','EXCLUDED','RECONCILE','FROZEN','FROZEN_HELD','MOCK_COMPLETED')),\n        reason TEXT NOT NULL, plan_json TEXT, run_work TEXT REFERENCES close_runs,\n        scope_revision INTEGER, representative TEXT,\n        PRIMARY KEY(account,target), UNIQUE(account,external_delivery_key), UNIQUE(account,target,order_key),\n        FOREIGN KEY(account,order_key) REFERENCES orders,\n        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,\n        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account),\n        CHECK((state IN ('FROZEN','FROZEN_HELD','MOCK_COMPLETED'))=(run_work IS NOT NULL)),\n        CHECK((run_work IS NULL)=(scope_revision IS NULL)),\n        CHECK((state='MOCK_COMPLETED')=(representative IS NOT NULL))) STRICT", 'shipment_items': 'CREATE TABLE shipment_items(account TEXT NOT NULL,target TEXT NOT NULL,item_key TEXT NOT NULL,\n        quantity INTEGER CHECK(quantity>=0), order_key TEXT NOT NULL,\n        PRIMARY KEY(account,target,item_key), UNIQUE(account,item_key),\n        FOREIGN KEY(account,target,order_key) REFERENCES shipments(account,target,order_key),\n        FOREIGN KEY(account,order_key,item_key) REFERENCES order_items(account,order_key,item_key)) STRICT'}
SCHEMA_OBJECTS = tuple(sorted((
    *((*row[:3], REPLACEMENT_DDL[row[1]]) if row[0]=='table' and row[1] in REPLACEMENT_DDL else
      (*row[:3], row[3].replace('business_schema_version=5', 'business_schema_version=6'))
      if row[0]=='table' and row[1]=='persistent_binding' else row for row in SCHEMA5_OBJECTS),
    ('index','sqlite_autoindex_order_items_2','order_items',None),
), key=lambda row:(row[0],row[1])))

TABLES = tuple(
    (name, (*columns, ('order_key','TEXT',False)), ('account','target','item_key'))
    if name=='shipment_items' else
    (name, (*columns[:2], ('order_key','TEXT',False), ('external_delivery_key','TEXT',False), *columns[3:]), pk)
    if name=='shipments' else (name,columns,pk)
    for name,columns,pk in LEGACY_TABLES
)
