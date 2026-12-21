"""Frozen Schema 4 inventory from approved v0.2 + Terminal Anchor overlay.
Not derived from the database being verified.
"""

SCHEMA_OBJECTS = (('index',
  'one_active_attempt',
  'execution_attempts',
  "CREATE UNIQUE INDEX one_active_attempt ON execution_attempts(work) WHERE state='RUNNING'"),
 ('index',
  'one_active_run',
  'close_runs',
  "CREATE UNIQUE INDEX one_active_run ON close_runs(session) WHERE state='IN_PROGRESS'"),
 ('index',
  'one_open_session',
  'work_sessions',
  "CREATE UNIQUE INDEX one_open_session ON work_sessions(account) WHERE state='OPEN'"),
 ('index',
  'one_running_work',
  'work_executions',
  "CREATE UNIQUE INDEX one_running_work ON work_executions(account) WHERE state='RUNNING'"),
 ('index',
  'order_work_account',
  'work_executions',
  'CREATE UNIQUE INDEX order_work_account ON work_executions(work,account)'),
 ('index', 'sqlite_autoindex_audit_trail_1', 'audit_trail', None),
 ('index', 'sqlite_autoindex_business_days_1', 'business_days', None),
 ('index', 'sqlite_autoindex_close_runs_1', 'close_runs', None),
 ('index', 'sqlite_autoindex_close_runs_2', 'close_runs', None),
 ('index', 'sqlite_autoindex_execution_attempts_1', 'execution_attempts', None),
 ('index', 'sqlite_autoindex_execution_attempts_2', 'execution_attempts', None),
 ('index', 'sqlite_autoindex_log_event_refs_1', 'log_event_refs', None),
 ('index', 'sqlite_autoindex_log_event_refs_2', 'log_event_refs', None),
 ('index', 'sqlite_autoindex_mock_box_tracking_1', 'mock_box_tracking', None),
 ('index', 'sqlite_autoindex_mock_box_tracking_2', 'mock_box_tracking', None),
 ('index', 'sqlite_autoindex_operation_registry_1', 'operation_registry', None),
 ('index', 'sqlite_autoindex_operation_registry_2', 'operation_registry', None),
 ('index', 'sqlite_autoindex_operation_registry_3', 'operation_registry', None),
 ('index', 'sqlite_autoindex_order_coverage_1', 'order_coverage', None),
 ('index', 'sqlite_autoindex_order_items_1', 'order_items', None),
 ('index', 'sqlite_autoindex_order_observations_1', 'order_observations', None),
 ('index', 'sqlite_autoindex_orders_1', 'orders', None),
 ('index', 'sqlite_autoindex_request_attempts_1', 'request_attempts', None),
 ('index', 'sqlite_autoindex_request_attempts_2', 'request_attempts', None),
 ('index', 'sqlite_autoindex_request_attempts_3', 'request_attempts', None),
 ('index', 'sqlite_autoindex_run_scope_revisions_1', 'run_scope_revisions', None),
 ('index', 'sqlite_autoindex_seller_accounts_1', 'seller_accounts', None),
 ('index', 'sqlite_autoindex_shipment_items_1', 'shipment_items', None),
 ('index', 'sqlite_autoindex_shipment_items_2', 'shipment_items', None),
 ('index', 'sqlite_autoindex_shipments_1', 'shipments', None),
 ('index', 'sqlite_autoindex_shipments_2', 'shipments', None),
 ('index', 'sqlite_autoindex_shipments_3', 'shipments', None),
 ('index', 'sqlite_autoindex_synthetic_item_1', 'synthetic_item', None),
 ('index', 'sqlite_autoindex_work_executions_1', 'work_executions', None),
 ('index', 'sqlite_autoindex_work_executions_2', 'work_executions', None),
 ('index', 'sqlite_autoindex_work_executions_3', 'work_executions', None),
 ('index', 'sqlite_autoindex_work_sessions_1', 'work_sessions', None),
 ('index', 'sqlite_autoindex_work_sessions_2', 'work_sessions', None),
 ('index', 'sqlite_autoindex_work_sessions_3', 'work_sessions', None),
 ('index', 'sqlite_autoindex_workflow_dispatches_1', 'workflow_dispatches', None),
 ('index',
  'workflow_command_key',
  'operation_registry',
  'CREATE UNIQUE INDEX workflow_command_key ON operation_registry(step_key) WHERE '
  "operation_kind='WORKFLOW_TRANSITION'"),
 ('table',
  'audit_trail',
  'audit_trail',
  'CREATE TABLE audit_trail (\n'
  '        audit_id INTEGER PRIMARY KEY, operation_id TEXT NOT NULL REFERENCES '
  'operation_registry(operation_id),\n'
  '        event_no INTEGER NOT NULL CHECK(event_no=1), target_kind TEXT NOT NULL CHECK(target_kind IN '
  "('SYNTHETIC_ITEM','WORKFLOW')), target_ref TEXT NOT NULL,\n"
  '        before_json TEXT NOT NULL, after_json TEXT NOT NULL, reason TEXT NOT NULL, evidence_ref TEXT NOT '
  'NULL,\n'
  '        recorded_at TEXT NOT NULL, UNIQUE(operation_id,event_no)) STRICT'),
 ('table', 'business_days', 'business_days', 'CREATE TABLE business_days(day TEXT PRIMARY KEY) STRICT'),
 ('table',
  'close_runs',
  'close_runs',
  'CREATE TABLE close_runs(work TEXT PRIMARY KEY REFERENCES work_executions, session TEXT NOT NULL '
  'REFERENCES work_sessions,\n'
  '        seq INTEGER NOT NULL CHECK(seq>0), state TEXT NOT NULL CHECK(state IN '
  "('IN_PROGRESS','COMPLETED','ROLLED_OVER')),\n"
  '        freeze_evidence TEXT NOT NULL, close_evidence TEXT, UNIQUE(session,seq),\n'
  '        FOREIGN KEY(work,session) REFERENCES work_executions(work,session),\n'
  "        CHECK((state='IN_PROGRESS' AND close_evidence IS NULL) OR (state IN ('COMPLETED','ROLLED_OVER') "
  'AND close_evidence IS NOT NULL))) STRICT'),
 ('table',
  'db_identity',
  'db_identity',
  'CREATE TABLE db_identity (singleton INTEGER PRIMARY KEY CHECK(singleton=1), identity TEXT NOT NULL, '
  'generation INTEGER NOT NULL CHECK(generation>0)) STRICT'),
 ('table',
  'execution_attempts',
  'execution_attempts',
  'CREATE TABLE execution_attempts(execution TEXT PRIMARY KEY, work TEXT NOT NULL REFERENCES '
  'work_executions,\n'
  '        seq INTEGER NOT NULL CHECK(seq>0), state TEXT NOT NULL CHECK(state IN '
  "('RUNNING','SUCCEEDED','FAILED','PARTIAL')),\n"
  '        evidence TEXT, UNIQUE(work,seq)) STRICT'),
 ('table',
  'log_event_refs',
  'log_event_refs',
  'CREATE TABLE log_event_refs(\n'
  '        execution TEXT NOT NULL REFERENCES execution_attempts, event_key TEXT NOT NULL,\n'
  '        seq INTEGER NOT NULL CHECK(seq>0), payload_sha256 TEXT NOT NULL,\n'
  "        state TEXT NOT NULL CHECK(state IN ('PENDING','STORED')), ref TEXT NOT NULL,\n"
  '        line_sha256 TEXT, file_identity TEXT,\n'
  '        PRIMARY KEY(execution,event_key), UNIQUE(execution,seq)) STRICT'),
 ('table',
  'mock_box_tracking',
  'mock_box_tracking',
  'CREATE TABLE mock_box_tracking(account TEXT NOT NULL,target TEXT NOT NULL,run_work TEXT NOT NULL,\n'
  '        scope_revision INTEGER NOT NULL, ordinal INTEGER NOT NULL CHECK(ordinal>0),\n'
  '        tracking_number TEXT NOT NULL, numeric_number TEXT NOT NULL UNIQUE, evidence TEXT NOT NULL,\n'
  '        PRIMARY KEY(account,target,ordinal), FOREIGN KEY(account,target) REFERENCES shipments,\n'
  '        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,\n'
  '        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account)) STRICT'),
 ('table',
  'operation_registry',
  'operation_registry',
  'CREATE TABLE operation_registry (\n'
  '        operation_id TEXT PRIMARY KEY, work_code TEXT NOT NULL, step_key TEXT NOT NULL,\n'
  '        sequence_no INTEGER NOT NULL CHECK(sequence_no>0), operation_kind TEXT NOT NULL '
  "CHECK(operation_kind IN ('SYNTHETIC_SET','WORKFLOW_TRANSITION')),\n"
  '        plan_version INTEGER NOT NULL CHECK(plan_version=1), plan_json TEXT NOT NULL, plan_sha256 TEXT '
  'NOT NULL CHECK(length(plan_sha256)=64),\n'
  "        state TEXT NOT NULL CHECK(state IN ('REGISTERED','APPLIED')), registered_at TEXT NOT NULL,\n"
  '        applied_at TEXT, result_json TEXT, result_sha256 TEXT,\n'
  '        UNIQUE(work_code,step_key), UNIQUE(work_code,sequence_no),\n'
  "        CHECK((state='REGISTERED' AND applied_at IS NULL AND result_json IS NULL AND result_sha256 IS "
  'NULL)\n'
  "           OR (state='APPLIED' AND applied_at IS NOT NULL AND result_json IS NOT NULL AND result_sha256 "
  'IS NOT NULL AND length(result_sha256)=64))) STRICT'),
 ('table',
  'order_coverage',
  'order_coverage',
  'CREATE TABLE order_coverage(account TEXT NOT NULL,execution TEXT NOT NULL REFERENCES execution_attempts,\n'
  '        start_position INTEGER NOT NULL CHECK(start_position>=0), end_position INTEGER NOT NULL,\n'
  "        checkpoint INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('SUCCESS','PARTIAL')),\n"
  '        evidence TEXT NOT NULL, detail_json TEXT NOT NULL, PRIMARY KEY(account,execution),\n'
  '        FOREIGN KEY(account) REFERENCES seller_accounts,\n'
  '        CHECK(end_position=start_position+1), CHECK(checkpoint IN (start_position,end_position)),\n'
  "        CHECK((state='SUCCESS')=(checkpoint=end_position))) STRICT"),
 ('table',
  'order_items',
  'order_items',
  'CREATE TABLE order_items(account TEXT NOT NULL, item_key TEXT NOT NULL,\n'
  '        order_key TEXT NOT NULL, latest_json TEXT NOT NULL, confirmed_json TEXT,\n'
  '        PRIMARY KEY(account,item_key), FOREIGN KEY(account,order_key) REFERENCES orders) STRICT'),
 ('table',
  'order_observations',
  'order_observations',
  'CREATE TABLE order_observations(account TEXT NOT NULL,response_ref TEXT NOT NULL,object_ref TEXT NOT '
  'NULL,\n'
  '        item_key TEXT NOT NULL, observation_json TEXT NOT NULL,\n'
  '        PRIMARY KEY(account,response_ref,object_ref), FOREIGN KEY(account,item_key) REFERENCES '
  'order_items) STRICT'),
 ('table',
  'orders',
  'orders',
  'CREATE TABLE orders(account TEXT NOT NULL REFERENCES seller_accounts,\n'
  '        order_key TEXT NOT NULL, PRIMARY KEY(account,order_key)) STRICT'),
 ('table',
  'persistent_binding',
  'persistent_binding',
  'CREATE TABLE persistent_binding(singleton INTEGER PRIMARY KEY CHECK(singleton=1),\n'
  '        lifecycle_version INTEGER NOT NULL CHECK(lifecycle_version=1),\n'
  "        mode TEXT NOT NULL CHECK(mode='SYNTHETIC_PERSISTENT'),\n"
  "        role TEXT NOT NULL CHECK(role='OPERATIONS'),\n"
  '        pair_id TEXT NOT NULL, descriptor_sha256 TEXT NOT NULL,\n'
  '        logical_identity TEXT NOT NULL, generation INTEGER NOT NULL CHECK(generation=1),\n'
  '        business_schema_version INTEGER NOT NULL CHECK(business_schema_version=4)) STRICT'),
 ('table',
  'request_attempts',
  'request_attempts',
  'CREATE TABLE request_attempts(\n'
  '        execution TEXT NOT NULL REFERENCES execution_attempts, request_key TEXT NOT NULL,\n'
  '        attempt_key TEXT NOT NULL, request_no INTEGER NOT NULL CHECK(request_no>0),\n'
  '        attempt_no INTEGER NOT NULL CHECK(attempt_no>0), attempt_code TEXT PRIMARY KEY,\n'
  "        state TEXT NOT NULL CHECK(state IN ('RESERVED','PENDING','STORED')),\n"
  '        sha256 TEXT, byte_count INTEGER, disposition TEXT, ref TEXT, file_identity TEXT,\n'
  '        UNIQUE(execution,request_key,attempt_key), UNIQUE(execution,request_no,attempt_no)) STRICT'),
 ('table',
  'run_scope_revisions',
  'run_scope_revisions',
  'CREATE TABLE run_scope_revisions(work TEXT NOT NULL REFERENCES close_runs, revision INTEGER NOT NULL '
  'CHECK(revision>0),\n'
  '        scope_json TEXT NOT NULL, evidence TEXT NOT NULL, PRIMARY KEY(work,revision)) STRICT'),
 ('table',
  'seller_accounts',
  'seller_accounts',
  'CREATE TABLE seller_accounts(account TEXT PRIMARY KEY) STRICT'),
 ('table',
  'shipment_items',
  'shipment_items',
  'CREATE TABLE shipment_items(account TEXT NOT NULL,target TEXT NOT NULL,item_key TEXT NOT NULL,\n'
  '        quantity INTEGER CHECK(quantity>=0), PRIMARY KEY(account,target), UNIQUE(account,item_key),\n'
  '        FOREIGN KEY(account,target,item_key) REFERENCES shipments(account,target,item_key)) STRICT'),
 ('table',
  'shipments',
  'shipments',
  'CREATE TABLE shipments(account TEXT NOT NULL, target TEXT NOT NULL, item_key TEXT NOT NULL,\n'
  '        state TEXT NOT NULL CHECK(state IN '
  "('OPEN','HELD','EXCLUDED','RECONCILE','FROZEN','FROZEN_HELD','MOCK_COMPLETED')),\n"
  '        reason TEXT NOT NULL, plan_json TEXT, run_work TEXT REFERENCES close_runs,\n'
  '        scope_revision INTEGER, representative TEXT,\n'
  '        PRIMARY KEY(account,target), UNIQUE(account,item_key), UNIQUE(account,target,item_key),\n'
  '        FOREIGN KEY(account,item_key) REFERENCES order_items,\n'
  '        FOREIGN KEY(run_work,scope_revision) REFERENCES run_scope_revisions,\n'
  '        FOREIGN KEY(run_work,account) REFERENCES work_executions(work,account),\n'
  "        CHECK((state IN ('FROZEN','FROZEN_HELD','MOCK_COMPLETED'))=(run_work IS NOT NULL)),\n"
  '        CHECK((run_work IS NULL)=(scope_revision IS NULL)),\n'
  "        CHECK((state='MOCK_COMPLETED')=(representative IS NOT NULL))) STRICT"),
 ('table',
  'synthetic_item',
  'synthetic_item',
  'CREATE TABLE synthetic_item (target TEXT PRIMARY KEY, value INTEGER NOT NULL, version INTEGER NOT NULL '
  'CHECK(version>0)) STRICT'),
 ('table',
  'work_executions',
  'work_executions',
  'CREATE TABLE work_executions(work TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES seller_accounts,\n'
  "        day TEXT NOT NULL REFERENCES business_days, kind TEXT NOT NULL CHECK(kind IN ('Q','P','F')),\n"
  '        seq INTEGER NOT NULL CHECK(seq>0), session TEXT REFERENCES work_sessions,\n'
  "        state TEXT NOT NULL CHECK(state IN ('RUNNING','SUCCEEDED','FAILED','PARTIAL','ROLLED_OVER')),\n"
  '        evidence TEXT, UNIQUE(account,day,kind,seq), UNIQUE(work,session),\n'
  '        FOREIGN KEY(session,account,day) REFERENCES work_sessions(session,account,day)) STRICT'),
 ('table',
  'work_sessions',
  'work_sessions',
  'CREATE TABLE work_sessions(session TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES seller_accounts,\n'
  '        day TEXT NOT NULL REFERENCES business_days, state TEXT NOT NULL CHECK(state IN '
  "('OPEN','CLOSED')),\n"
  '        initial_evidence TEXT NOT NULL, close_evidence TEXT, UNIQUE(account,day), '
  'UNIQUE(session,account,day),\n'
  "        CHECK((state='OPEN' AND close_evidence IS NULL) OR (state='CLOSED' AND close_evidence IS NOT "
  'NULL))) STRICT'),
 ('table',
  'workflow_dispatches',
  'workflow_dispatches',
  'CREATE TABLE workflow_dispatches(\n'
  '    command_key TEXT PRIMARY KEY, account TEXT NOT NULL,\n'
  '    plan_sha256 TEXT NOT NULL, reserved_at TEXT NOT NULL,\n'
  "    state TEXT NOT NULL CHECK(state IN ('RESERVED','NOT_APPLIED')),\n"
  '    failure_code TEXT,\n'
  "    CHECK((state='RESERVED' AND failure_code IS NULL) OR\n"
  "          (state='NOT_APPLIED' AND failure_code IS NOT NULL))) STRICT"),
 ('table',
  'workflow_runtime_scope',
  'workflow_runtime_scope',
  'CREATE TABLE workflow_runtime_scope(singleton INTEGER PRIMARY KEY CHECK(singleton=1), receipt_sha256 TEXT '
  'NOT NULL, last_effect_json TEXT) STRICT'),
 ('trigger',
  'audit_trail_v2_no_delete',
  'audit_trail',
  'CREATE TRIGGER audit_trail_v2_no_delete BEFORE DELETE ON audit_trail BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_LEDGER'); END"),
 ('trigger',
  'audit_trail_v2_no_replace',
  'audit_trail',
  'CREATE TRIGGER audit_trail_v2_no_replace BEFORE INSERT ON audit_trail WHEN EXISTS(SELECT 1 FROM '
  'audit_trail WHERE audit_id=NEW.audit_id OR (operation_id=NEW.operation_id AND event_no=NEW.event_no)) '
  "BEGIN SELECT RAISE(ABORT,'IMMUTABLE_LEDGER'); END"),
 ('trigger',
  'audit_trail_v2_no_update',
  'audit_trail',
  'CREATE TRIGGER audit_trail_v2_no_update BEFORE UPDATE ON audit_trail BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_LEDGER'); END"),
 ('trigger',
  'operation_registry_v2_no_delete',
  'operation_registry',
  'CREATE TRIGGER operation_registry_v2_no_delete BEFORE DELETE ON operation_registry BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_LEDGER'); END"),
 ('trigger',
  'operation_registry_v2_no_replace',
  'operation_registry',
  'CREATE TRIGGER operation_registry_v2_no_replace BEFORE INSERT ON operation_registry WHEN EXISTS(SELECT 1 '
  'FROM operation_registry WHERE operation_id=NEW.operation_id OR step_key=NEW.step_key OR '
  "(work_code=NEW.work_code AND sequence_no=NEW.sequence_no)) BEGIN SELECT RAISE(ABORT,'IMMUTABLE_LEDGER'); "
  'END'),
 ('trigger',
  'operation_registry_v2_no_update',
  'operation_registry',
  'CREATE TRIGGER operation_registry_v2_no_update BEFORE UPDATE ON operation_registry BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_LEDGER'); END"),
 ('trigger',
  'persistent_binding_no_delete',
  'persistent_binding',
  'CREATE TRIGGER persistent_binding_no_delete BEFORE DELETE ON persistent_binding BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_BINDING'); END"),
 ('trigger',
  'persistent_binding_no_replace',
  'persistent_binding',
  'CREATE TRIGGER persistent_binding_no_replace BEFORE INSERT ON persistent_binding WHEN EXISTS(SELECT 1 '
  "FROM persistent_binding) BEGIN SELECT RAISE(ABORT,'IMMUTABLE_BINDING'); END"),
 ('trigger',
  'persistent_binding_no_update',
  'persistent_binding',
  'CREATE TRIGGER persistent_binding_no_update BEFORE UPDATE ON persistent_binding BEGIN SELECT '
  "RAISE(ABORT,'IMMUTABLE_BINDING'); END"))

TABLES = (('audit_trail',
  (('audit_id', 'INTEGER', False),
   ('operation_id', 'TEXT', False),
   ('event_no', 'INTEGER', False),
   ('target_kind', 'TEXT', False),
   ('target_ref', 'TEXT', False),
   ('before_json', 'TEXT', False),
   ('after_json', 'TEXT', False),
   ('reason', 'TEXT', False),
   ('evidence_ref', 'TEXT', False),
   ('recorded_at', 'TEXT', False)),
  ('audit_id',)),
 ('business_days', (('day', 'TEXT', False),), ('day',)),
 ('close_runs',
  (('work', 'TEXT', False),
   ('session', 'TEXT', False),
   ('seq', 'INTEGER', False),
   ('state', 'TEXT', False),
   ('freeze_evidence', 'TEXT', False),
   ('close_evidence', 'TEXT', True)),
  ('work',)),
 ('db_identity',
  (('singleton', 'INTEGER', False), ('identity', 'TEXT', False), ('generation', 'INTEGER', False)),
  ('singleton',)),
 ('execution_attempts',
  (('execution', 'TEXT', False),
   ('work', 'TEXT', False),
   ('seq', 'INTEGER', False),
   ('state', 'TEXT', False),
   ('evidence', 'TEXT', True)),
  ('execution',)),
 ('log_event_refs',
  (('execution', 'TEXT', False),
   ('event_key', 'TEXT', False),
   ('seq', 'INTEGER', False),
   ('payload_sha256', 'TEXT', False),
   ('state', 'TEXT', False),
   ('ref', 'TEXT', False),
   ('line_sha256', 'TEXT', True),
   ('file_identity', 'TEXT', True)),
  ('execution', 'event_key')),
 ('mock_box_tracking',
  (('account', 'TEXT', False),
   ('target', 'TEXT', False),
   ('run_work', 'TEXT', False),
   ('scope_revision', 'INTEGER', False),
   ('ordinal', 'INTEGER', False),
   ('tracking_number', 'TEXT', False),
   ('numeric_number', 'TEXT', False),
   ('evidence', 'TEXT', False)),
  ('account', 'target', 'ordinal')),
 ('operation_registry',
  (('operation_id', 'TEXT', False),
   ('work_code', 'TEXT', False),
   ('step_key', 'TEXT', False),
   ('sequence_no', 'INTEGER', False),
   ('operation_kind', 'TEXT', False),
   ('plan_version', 'INTEGER', False),
   ('plan_json', 'TEXT', False),
   ('plan_sha256', 'TEXT', False),
   ('state', 'TEXT', False),
   ('registered_at', 'TEXT', False),
   ('applied_at', 'TEXT', True),
   ('result_json', 'TEXT', True),
   ('result_sha256', 'TEXT', True)),
  ('operation_id',)),
 ('order_coverage',
  (('account', 'TEXT', False),
   ('execution', 'TEXT', False),
   ('start_position', 'INTEGER', False),
   ('end_position', 'INTEGER', False),
   ('checkpoint', 'INTEGER', False),
   ('state', 'TEXT', False),
   ('evidence', 'TEXT', False),
   ('detail_json', 'TEXT', False)),
  ('account', 'execution')),
 ('order_items',
  (('account', 'TEXT', False),
   ('item_key', 'TEXT', False),
   ('order_key', 'TEXT', False),
   ('latest_json', 'TEXT', False),
   ('confirmed_json', 'TEXT', True)),
  ('account', 'item_key')),
 ('order_observations',
  (('account', 'TEXT', False),
   ('response_ref', 'TEXT', False),
   ('object_ref', 'TEXT', False),
   ('item_key', 'TEXT', False),
   ('observation_json', 'TEXT', False)),
  ('account', 'response_ref', 'object_ref')),
 ('orders', (('account', 'TEXT', False), ('order_key', 'TEXT', False)), ('account', 'order_key')),
 ('persistent_binding',
  (('singleton', 'INTEGER', False),
   ('lifecycle_version', 'INTEGER', False),
   ('mode', 'TEXT', False),
   ('role', 'TEXT', False),
   ('pair_id', 'TEXT', False),
   ('descriptor_sha256', 'TEXT', False),
   ('logical_identity', 'TEXT', False),
   ('generation', 'INTEGER', False),
   ('business_schema_version', 'INTEGER', False)),
  ('singleton',)),
 ('request_attempts',
  (('execution', 'TEXT', False),
   ('request_key', 'TEXT', False),
   ('attempt_key', 'TEXT', False),
   ('request_no', 'INTEGER', False),
   ('attempt_no', 'INTEGER', False),
   ('attempt_code', 'TEXT', False),
   ('state', 'TEXT', False),
   ('sha256', 'TEXT', True),
   ('byte_count', 'INTEGER', True),
   ('disposition', 'TEXT', True),
   ('ref', 'TEXT', True),
   ('file_identity', 'TEXT', True)),
  ('attempt_code',)),
 ('run_scope_revisions',
  (('work', 'TEXT', False),
   ('revision', 'INTEGER', False),
   ('scope_json', 'TEXT', False),
   ('evidence', 'TEXT', False)),
  ('work', 'revision')),
 ('seller_accounts', (('account', 'TEXT', False),), ('account',)),
 ('shipment_items',
  (('account', 'TEXT', False),
   ('target', 'TEXT', False),
   ('item_key', 'TEXT', False),
   ('quantity', 'INTEGER', True)),
  ('account', 'target')),
 ('shipments',
  (('account', 'TEXT', False),
   ('target', 'TEXT', False),
   ('item_key', 'TEXT', False),
   ('state', 'TEXT', False),
   ('reason', 'TEXT', False),
   ('plan_json', 'TEXT', True),
   ('run_work', 'TEXT', True),
   ('scope_revision', 'INTEGER', True),
   ('representative', 'TEXT', True)),
  ('account', 'target')),
 ('synthetic_item',
  (('target', 'TEXT', False), ('value', 'INTEGER', False), ('version', 'INTEGER', False)),
  ('target',)),
 ('work_executions',
  (('work', 'TEXT', False),
   ('account', 'TEXT', False),
   ('day', 'TEXT', False),
   ('kind', 'TEXT', False),
   ('seq', 'INTEGER', False),
   ('session', 'TEXT', True),
   ('state', 'TEXT', False),
   ('evidence', 'TEXT', True)),
  ('work',)),
 ('work_sessions',
  (('session', 'TEXT', False),
   ('account', 'TEXT', False),
   ('day', 'TEXT', False),
   ('state', 'TEXT', False),
   ('initial_evidence', 'TEXT', False),
   ('close_evidence', 'TEXT', True)),
  ('session',)),
 ('workflow_dispatches',
  (('command_key', 'TEXT', False),
   ('account', 'TEXT', False),
   ('plan_sha256', 'TEXT', False),
   ('reserved_at', 'TEXT', False),
   ('state', 'TEXT', False),
   ('failure_code', 'TEXT', True)),
  ('command_key',)),
 ('workflow_runtime_scope',
  (('singleton', 'INTEGER', False), ('receipt_sha256', 'TEXT', False), ('last_effect_json', 'TEXT', True)),
  ('singleton',)))
