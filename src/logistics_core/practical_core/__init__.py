"""Practical Core (Option C, rebuild/practical-core) — CP1 + CP2 + CP3 + CP4 + CP5 isolated package.

Zero coupling to legacy _ledger_* / _persistent_* / _db_* modules.
"""
from .allocator import (
    AccountRecord,
    CloseRunRecord,
    IdentifierAllocator,
    SessionRecord,
    WorkAllocation,
)
from .channel_adapters import (
    Cafe24ChannelAdapter,
    Cafe24Credentials,
    ElevenStChannelAdapter,
    ElevenStCredentials,
)
from .checklist import (
    ChecklistDocument,
    ChecklistRow,
    build_checklist,
    render_checklist_text,
)
from .close_service import (
    CloseOutcome,
    CloseService,
    ConfirmAttemptResult,
)
from .db import (
    CommitOutcomeUnknownError,
    OperationsDB,
    StorageRetryExhaustedError,
    WriteResult,
)
from .hanjin_export import (
    HANJIN_COLUMNS,
    HanjinExportResult,
    build_hanjin_rows,
    export_hanjin_csv,
    select_hanjin_phone,
)
from .invoice_service import (
    InvoiceBatchOutcome,
    InvoiceImportResult,
    InvoiceReconcileOutcome,
    InvoiceRegisterAttemptResult,
    InvoiceService,
    RejectedImportRow,
    ShipmentSummary,
    is_delivery_completed_evidence,
    select_representative_tracking_number,
    validate_tracking_number,
)
from .ops_safety import (
    ActiveOwnerLockError,
    BackupResult,
    BoundedRetryResult,
    HttpAttemptOutcome,
    RETRY_CEILINGS,
    RestoreCandidateResult,
    RuntimeOwnerLock,
    UnknownMutationRetryBlockedError,
    backup_operations_db,
    execute_bounded_http,
    stage_restore_candidate,
    verify_sqlite_db_integrity,
)
from .order_store import (
    OrderDocumentStore,
    UpsertOrderOutcome,
    canonical_json,
    merge_order_documents,
    sha256_canonical,
)
from .packing_service import (
    MappingIssue,
    PlannedDelivery,
    extract_exact_sku_code,
    plan_deliveries_for_orders,
)
from .reporting import (
    CsvExtractionResult,
    OperationalReport,
    build_operational_report,
    export_extracted_orders_csv,
    extract_orders_rows,
)
from .schema import SCHEMA_VERSION, initialize_schema
from .staff_ui import StaffAppServer, build_overview_payload
from .sync_service import ChannelSyncService, SyncOutcome
from .work_log import WorkLogEntry, WorkLogger

__all__ = [
    "AccountRecord",
    "ActiveOwnerLockError",
    "BackupResult",
    "BoundedRetryResult",
    "Cafe24ChannelAdapter",
    "Cafe24Credentials",
    "ChannelSyncService",
    "ChecklistDocument",
    "ChecklistRow",
    "CloseOutcome",
    "CloseRunRecord",
    "CloseService",
    "CommitOutcomeUnknownError",
    "ConfirmAttemptResult",
    "CsvExtractionResult",
    "ElevenStChannelAdapter",
    "ElevenStCredentials",
    "HANJIN_COLUMNS",
    "HanjinExportResult",
    "HttpAttemptOutcome",
    "IdentifierAllocator",
    "InvoiceBatchOutcome",
    "InvoiceImportResult",
    "InvoiceReconcileOutcome",
    "InvoiceRegisterAttemptResult",
    "InvoiceService",
    "MappingIssue",
    "OperationalReport",
    "OperationsDB",
    "OrderDocumentStore",
    "PlannedDelivery",
    "RETRY_CEILINGS",
    "RejectedImportRow",
    "RestoreCandidateResult",
    "RuntimeOwnerLock",
    "SCHEMA_VERSION",
    "SessionRecord",
    "ShipmentSummary",
    "StaffAppServer",
    "StorageRetryExhaustedError",
    "SyncOutcome",
    "UnknownMutationRetryBlockedError",
    "UpsertOrderOutcome",
    "WorkAllocation",
    "WorkLogEntry",
    "WorkLogger",
    "WriteResult",
    "backup_operations_db",
    "build_checklist",
    "build_hanjin_rows",
    "build_operational_report",
    "build_overview_payload",
    "canonical_json",
    "execute_bounded_http",
    "export_extracted_orders_csv",
    "export_hanjin_csv",
    "extract_exact_sku_code",
    "extract_orders_rows",
    "initialize_schema",
    "is_delivery_completed_evidence",
    "merge_order_documents",
    "plan_deliveries_for_orders",
    "render_checklist_text",
    "select_hanjin_phone",
    "select_representative_tracking_number",
    "sha256_canonical",
    "stage_restore_candidate",
    "validate_tracking_number",
    "verify_sqlite_db_integrity",
]

from .channel_adapters import (
    CoupangChannelAdapter,
    CoupangCredentials,
    LiveWriteNotApprovedError,
    NaverChannelAdapter,
    NaverCredentials,
    RawHttpExchange,
    RawHttpResponse,
    sign_coupang_cea_header,
)
from .staff_ui import StaffWorkflowController

from .channel_adapters import NaverTokenManager, sign_naver_oauth_secret
from .master_db import SqliteProductMasterRepo
