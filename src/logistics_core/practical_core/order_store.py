"""Single-DB unified order document store, change events, order-less results, and recovery checkpoints.

Implements docs/PROJECT_STATUS.md §3.1 & §4.2 (D01~D14):
- One unified latest JSON document per (account_id, external_order_id) in LogisticsOperations.db.
- Preserves ALL received business fields (including unused & newly added fields).
- Distinguishes missing fields (keep existing) vs explicit null vs empty arrays [].
- Guards against stale observations overwriting newer values.
- Protects buyer/recipient/address/phone as an atomic consistency group (D05).
- Merges keyed arrays (shipments, items, claims) by identity key, not array position (D06).
- Zero redundant writes and zero duplicate change events when re-ingesting identical data (D01, D07).
- Persists order-less API envelopes/batch results/errors and pending discoveries for safe recovery (D08).
- Advances checkpoints ONLY on complete normal commit (Q07, S10).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import sqlite3
from typing import Any, Callable, Iterable, Optional, Sequence

from .db import OperationsDB, WriteResult
from .schema import utc_now_iso

DEFAULT_RECEIVER_GROUP_KEYS: frozenset[str] = frozenset(
    {
        "receiverName",
        "receiverPhone",
        "receiverSafeNumber",
        "receiverAddress",
        "receiverAddressDetail",
        "receiverPostCode",
    }
)
DEFAULT_BUYER_ONLY_KEYS: frozenset[str] = frozenset(
    {
        "buyerName",
        "buyerPhone",
    }
)
DEFAULT_BUYER_GROUP_KEYS: frozenset[str] = DEFAULT_RECEIVER_GROUP_KEYS | DEFAULT_BUYER_ONLY_KEYS

DEFAULT_NESTED_RECEIVER_OBJECT_KEYS: frozenset[str] = frozenset(
    {
        "receiver",
        "shippingAddress",
        "deliveryAddress",
        "overseaShippingInfoDto",
    }
)
DEFAULT_NESTED_RECEIVER_FIELDS: frozenset[str] = DEFAULT_RECEIVER_GROUP_KEYS | frozenset(
    {
        "name",
        "safeNumber",
        "receiverTelNumber1",
        "receiverTelNumber2",
        "tel1",
        "tel2",
        "phone",
        "phoneNumber",
        "addr1",
        "addr2",
        "baseAddress",
        "detailedAddress",
        "address",
        "addressDetail",
        "postCode",
        "zipCode",
    }
)

DEFAULT_ARRAY_IDENTITY_KEYS: tuple[str, ...] = (
    "productOrderId",
    "shipmentBoxId",
    "claimId",
    "receiptId",
    "sequenceNo",
    "vendorItemId",
    "id",
)


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


_KST = timezone(timedelta(hours=9))


def _parse_iso_utc(ts: str, *, default_tz: timezone = timezone.utc) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp and normalize to timezone-aware UTC (F05)."""
    s = ts.strip()
    if not s:
        return None
    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=default_tz)
    return dt.astimezone(timezone.utc)


def _is_newer_or_equal(incoming_ts: Optional[str], existing_ts: Optional[str]) -> bool:
    """Compare ISO-8601 timestamps normalized to UTC (F05).

    If incoming_ts is None and existing_ts is set, treat incoming as NOT newer.
    If existing_ts is None, incoming is accepted as newer.
    """
    if existing_ts is None:
        return True
    if incoming_ts is None:
        return False
    dt_in = _parse_iso_utc(incoming_ts)
    dt_ex = _parse_iso_utc(existing_ts)
    if dt_in is not None and dt_ex is not None:
        return dt_in >= dt_ex
    return incoming_ts >= existing_ts


def _detect_array_key(items: list[Any], candidate_keys: Sequence[str]) -> Optional[str]:
    if not items or not all(isinstance(x, dict) for x in items):
        return None
    for key in candidate_keys:
        if all(key in x and x[key] is not None for x in items):
            return key
    return None


def _normalize_legacy_st_item_keys(doc: dict[str, Any]) -> dict[str, Any]:
    """N-01: Canonicalize legacy ST `orderItems` sequenceNo (`{ordPrdSeq}:0` / `{ordPrdSeq}:{addPrdNo}`)
    to `{ordPrdSeq}:{prdNo}` before merging so upgrading from Round 1/v15.32 docs NEVER duplicates items.
    """
    ships = doc.get("shipments")
    if not isinstance(ships, list):
        return doc
    changed_any = False
    new_ships: list[Any] = []
    for sh in ships:
        if not isinstance(sh, dict) or not isinstance(sh.get("orderItems"), list):
            new_ships.append(sh)
            continue
        items = sh["orderItems"]
        new_items: list[Any] = []
        seen_seq: dict[str, int] = {}
        sh_changed = False
        for it in items:
            if not isinstance(it, dict):
                new_items.append(it)
                continue
            oseq = str(it.get("ordPrdSeq") or "").strip()
            prd_no = str(it.get("prdNo") or "").strip()
            if oseq and prd_no:
                canon_seq = f"{oseq}:{prd_no}"
                if str(it.get("sequenceNo") or "") != canon_seq:
                    it = dict(it)
                    it["sequenceNo"] = canon_seq
                    sh_changed = True
                if canon_seq in seen_seq:
                    # Deduplicate if an earlier write had already created both legacy and canonical entries
                    prev_idx = seen_seq[canon_seq]
                    merged_it, _ = merge_order_documents(
                        new_items[prev_idx],
                        it,
                        incoming_is_newer=True,
                    )
                    new_items[prev_idx] = merged_it
                    sh_changed = True
                    continue
                seen_seq[canon_seq] = len(new_items)
            new_items.append(it)
        if sh_changed:
            sh_copy = dict(sh)
            sh_copy["orderItems"] = new_items
            new_ships.append(sh_copy)
            changed_any = True
        else:
            new_ships.append(sh)
    if not changed_any:
        return doc
    out = dict(doc)
    out["shipments"] = new_ships
    return out


def merge_order_documents(
    existing: dict[str, Any],
    incoming: dict[str, Any],
    *,
    incoming_is_newer: bool,
    buyer_group_keys: frozenset[str] = DEFAULT_BUYER_GROUP_KEYS,
    array_identity_keys: Sequence[str] = DEFAULT_ARRAY_IDENTITY_KEYS,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Merge incoming order observation into existing unified document.

    Returns (merged_doc, changed_fields_diff).
    Rules:
    - Missing key in incoming NEVER deletes existing key.
    - Explicit None or [] in incoming updates key ONLY when incoming_is_newer is True.
    - Older observation (incoming_is_newer=False) may only fill previously missing keys,
      never overwriting existing values.
    - Buyer/recipient consistency group keys are evaluated together as one unit so partial
      older/newer contact fields are never mixed.
    - Arrays of dicts with a shared identity key are merged by key (not index).
    """
    merged = dict(existing)
    diff: dict[str, Any] = {}

    incoming_buyer_present = any(k in incoming for k in buyer_group_keys)
    existing_buyer_present = any(k in existing for k in buyer_group_keys)

    for key, val in incoming.items():
        if key in buyer_group_keys:
            # Handle buyer consistency group atomically below
            continue

        if key not in existing:
            merged[key] = val
            diff[key] = {"old": "__MISSING__", "new": val}
            continue

        old_val = existing[key]
        if old_val == val:
            continue

        if isinstance(old_val, dict) and isinstance(val, dict):
            nested_group = (
                DEFAULT_NESTED_RECEIVER_FIELDS
                if key in DEFAULT_NESTED_RECEIVER_OBJECT_KEYS
                else DEFAULT_BUYER_GROUP_KEYS
            )
            sub_merged, sub_diff = merge_order_documents(
                old_val,
                val,
                incoming_is_newer=incoming_is_newer,
                buyer_group_keys=nested_group,
                array_identity_keys=array_identity_keys,
            )
            if sub_diff:
                merged[key] = sub_merged
                diff[key] = sub_diff
        elif isinstance(old_val, list) and isinstance(val, list):
            if key == "shipments" and incoming.get("_cf_complete_snapshot") is True:
                # P0-04 / R2-P1-02: Authoritative complete Cafe24 order snapshot replaces shipments & nested
                # orderItems when incoming_is_newer=True, and is completely ignored when stale so deleted
                # items are NEVER restored by an older observation!
                if incoming_is_newer:
                    merged[key] = val
                    diff[key] = {"replaced_snapshot": True, "count": len(val), "old": old_val}
            elif len(val) == 0:
                # Explicit empty list []
                if incoming_is_newer and len(old_val) > 0:
                    merged[key] = []
                    diff[key] = {"old": old_val, "new": []}
            else:
                id_key = _detect_array_key(old_val + val, array_identity_keys)
                if id_key is not None:
                    by_key: dict[str, dict[str, Any]] = {}
                    order_keys: list[str] = []
                    for item in old_val:
                        ik = str(item[id_key])
                        by_key[ik] = dict(item)
                        order_keys.append(ik)
                    array_changed = False
                    for item in val:
                        ik = str(item[id_key])
                        if ik not in by_key:
                            by_key[ik] = dict(item)
                            order_keys.append(ik)
                            array_changed = True
                        else:
                            sub_m, sub_d = merge_order_documents(
                                by_key[ik],
                                item,
                                incoming_is_newer=incoming_is_newer,
                                buyer_group_keys=DEFAULT_BUYER_GROUP_KEYS,
                                array_identity_keys=array_identity_keys,
                            )
                            if sub_d:
                                by_key[ik] = sub_m
                                array_changed = True
                    if array_changed:
                        new_list = [by_key[k] for k in order_keys]
                        merged[key] = new_list
                        diff[key] = {"merged_by": id_key, "count": len(new_list), "old": old_val}
                else:
                    if incoming_is_newer:
                        merged[key] = val
                        diff[key] = {"old": old_val, "new": val}
        else:
            if incoming_is_newer:
                merged[key] = val
                diff[key] = {"old": old_val, "new": val}

    # Atomic consistency group handling for receiver/address/phone and buyer (D05, F05).
    # When a newer observation changes a receiver/address field, replace the receiver subgroup
    # atomically so stale phone/contact fields from an older address are NEVER glued to the new address.
    subgroups: list[frozenset[str]] = []
    if buyer_group_keys == DEFAULT_BUYER_GROUP_KEYS:
        subgroups = [DEFAULT_RECEIVER_GROUP_KEYS, DEFAULT_BUYER_ONLY_KEYS]
    elif buyer_group_keys:
        subgroups = [buyer_group_keys]

    group_diff: dict[str, Any] = {}
    for sg in subgroups:
        in_sg = [k for k in sg if k in incoming]
        if not in_sg:
            continue
        ex_sg = [k for k in sg if k in existing]
        if not ex_sg:
            for bk in in_sg:
                merged[bk] = incoming[bk]
                group_diff[bk] = {"old": "__MISSING__", "new": incoming[bk]}
        elif incoming_is_newer:
            has_value_change = any(existing.get(bk, "__MISSING__") != incoming[bk] for bk in in_sg)
            if has_value_change:
                # Atomically replace subgroup: apply incoming keys and clear stale un-sent subgroup keys
                for bk in sg:
                    if bk in incoming:
                        old_b = existing.get(bk, "__MISSING__")
                        if old_b != incoming[bk]:
                            merged[bk] = incoming[bk]
                            group_diff[bk] = {"old": old_b, "new": incoming[bk]}
                    elif bk in merged:
                        old_b = merged.pop(bk)
                        group_diff[bk] = {"old": old_b, "new": "__CLEARED_ON_GROUP_REPLACE__"}
    if group_diff:
        diff["__buyer_group__"] = group_diff

    return merged, diff


@dataclass(frozen=True)
class UpsertOrderOutcome:
    order_pk: int
    action: str  # 'INSERTED' | 'UPDATED' | 'UNCHANGED'
    doc_version: int
    doc_sha256: str
    event_recorded: bool
    incoming_is_newer: bool = True


class OrderDocumentStore:
    """Single-DB order document, event, business-result, discovery, and checkpoint store."""

    def __init__(self, db: OperationsDB) -> None:
        self.db = db

    def upsert_order(
        self,
        account_id: int,
        external_order_id: str,
        payload: dict[str, Any],
        *,
        source_op: str,
        source_observed_at_utc: Optional[str] = None,
        work_id: Optional[int] = None,
        order_status: Optional[str] = None,
        inject_before_commit: Optional[Callable[[sqlite3.Connection], None]] = None,
    ) -> WriteResult[UpsertOrderOutcome]:
        """Insert or merge a unified order document in LogisticsOperations.db.

        Uses OperationsDB.execute_write_with_retry so transient DB locks retry the same
        RAM payload without extra API calls, and COMMIT-UNKNOWN reconciles via logical key.
        """
        if not isinstance(payload, dict):
            raise ValueError("ORDER_PAYLOAD_MUST_BE_DICT")
        if not external_order_id or not external_order_id.strip():
            raise ValueError("INVALID_EXTERNAL_ORDER_ID")
        ext_id = external_order_id.strip()

        expected_state_holder: dict[str, Any] = {}

        def _write(conn: sqlite3.Connection) -> UpsertOrderOutcome:
            now = utc_now_iso()
            row = conn.execute(
                """
                SELECT order_pk, latest_doc_json, doc_sha256, doc_version,
                       source_observed_at_utc, order_status,
                       buyer_group_json, buyer_group_observed_at_utc
                FROM orders
                WHERE account_id = ? AND external_order_id = ?
                """,
                (account_id, ext_id),
            ).fetchone()

            if row is None:
                doc_json = canonical_json(payload)
                doc_hash = sha256_canonical(payload)
                expected_state_holder["sha"] = doc_hash
                expected_state_holder["obs_ts"] = source_observed_at_utc
                expected_state_holder["event_recorded"] = True
                expected_state_holder["incoming_is_newer"] = True
                status_val = order_status if order_status is not None else payload.get("status")
                buyer_sub = {k: payload[k] for k in DEFAULT_BUYER_GROUP_KEYS if k in payload}
                buyer_json = canonical_json(buyer_sub) if buyer_sub else None
                buyer_ts = source_observed_at_utc if buyer_sub else None

                cur = conn.execute(
                    """
                    INSERT INTO orders (
                        account_id, external_order_id, latest_doc_json, doc_sha256,
                        doc_version, source_observed_at_utc, last_received_at_utc,
                        last_source_op, last_work_id, order_status,
                        buyer_group_json, buyer_group_observed_at_utc,
                        created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        account_id,
                        ext_id,
                        doc_json,
                        doc_hash,
                        source_observed_at_utc,
                        now,
                        source_op,
                        work_id,
                        status_val,
                        buyer_json,
                        buyer_ts,
                        now,
                        now,
                    ),
                )
                order_pk = int(cur.lastrowid)
                ev_diff = {"__created__": True, "status": status_val}
                conn.execute(
                    """
                    INSERT INTO order_change_events (
                        order_pk, account_id, work_id, event_type,
                        changed_fields_json, event_sha256, observed_at_utc, recorded_at_utc
                    ) VALUES (?, ?, ?, 'CREATED', ?, ?, ?, ?)
                    """,
                    (
                        order_pk,
                        account_id,
                        work_id,
                        canonical_json(ev_diff),
                        sha256_canonical({"type": "CREATED", "doc": doc_hash}),
                        source_observed_at_utc,
                        now,
                    ),
                )
                if inject_before_commit is not None:
                    inject_before_commit(conn)
                return UpsertOrderOutcome(
                    order_pk=order_pk,
                    action="INSERTED",
                    doc_version=1,
                    doc_sha256=doc_hash,
                    event_recorded=True,
                )

            existing_doc = _normalize_legacy_st_item_keys(json.loads(row["latest_doc_json"]))
            incoming_doc = _normalize_legacy_st_item_keys(payload)
            incoming_is_newer = _is_newer_or_equal(
                source_observed_at_utc, row["source_observed_at_utc"]
            )
            # P1-08: For Cafe24 complete snapshots, never allow a strictly older business timestamp
            # (`updatedAt`) to overwrite a newer business timestamp just because its HTTP `received_at`
            # arrived later. Equal business timestamps (e.g. market_cancel_request without updatedAt bump)
            # still fall back to `source_observed_at_utc`.
            if (
                incoming_is_newer
                and incoming_doc.get("_cf_complete_snapshot") is True
                and existing_doc.get("_cf_complete_snapshot") is True
            ):
                in_biz_ts = incoming_doc.get("updatedAt") or incoming_doc.get("paidAt") or incoming_doc.get("orderedAt")
                ex_biz_ts = existing_doc.get("updatedAt") or existing_doc.get("paidAt") or existing_doc.get("orderedAt")
                if in_biz_ts and ex_biz_ts:
                    # P1-C: Naive Cafe24 business timestamps are KST (matching channel_adapters & sync_service)
                    dt_in_b = _parse_iso_utc(str(in_biz_ts), default_tz=_KST)
                    dt_ex_b = _parse_iso_utc(str(ex_biz_ts), default_tz=_KST)
                    if dt_in_b is not None and dt_ex_b is not None and dt_in_b < dt_ex_b:
                        incoming_is_newer = False
            merged_doc, diff = merge_order_documents(
                existing_doc,
                incoming_doc,
                incoming_is_newer=incoming_is_newer,
            )
            new_hash = sha256_canonical(merged_doc)
            expected_state_holder["sha"] = new_hash
            expected_state_holder["incoming_is_newer"] = incoming_is_newer

            if new_hash == row["doc_sha256"]:
                # Identical semantic content: ZERO doc rewrite, ZERO change event (D01, D07).
                # R3-P1-01: Still advance `source_observed_at_utc` monotonically when a newer identical
                # observation arrives so a subsequent older (out-of-order) snapshot cannot beat it!
                should_bump_obs = (
                    incoming_is_newer
                    and source_observed_at_utc is not None
                    and source_observed_at_utc != row["source_observed_at_utc"]
                    and (
                        row["source_observed_at_utc"] is None
                        or not _is_newer_or_equal(row["source_observed_at_utc"], source_observed_at_utc)
                    )
                )
                expected_state_holder["obs_ts"] = (
                    source_observed_at_utc if should_bump_obs else row["source_observed_at_utc"]
                )
                expected_state_holder["event_recorded"] = False
                if should_bump_obs:
                    conn.execute(
                        """
                        UPDATE orders
                        SET source_observed_at_utc = ?, last_received_at_utc = ?, updated_at_utc = ?
                        WHERE order_pk = ?
                        """,
                        (source_observed_at_utc, now, now, int(row["order_pk"])),
                    )
                if inject_before_commit is not None:
                    inject_before_commit(conn)
                return UpsertOrderOutcome(
                    order_pk=int(row["order_pk"]),
                    action="UNCHANGED",
                    doc_version=int(row["doc_version"]),
                    doc_sha256=row["doc_sha256"],
                    event_recorded=False,
                    incoming_is_newer=incoming_is_newer,
                )

            new_version = int(row["doc_version"]) + 1
            new_obs_ts = (
                source_observed_at_utc
                if incoming_is_newer and source_observed_at_utc is not None
                else row["source_observed_at_utc"]
            )
            expected_state_holder["obs_ts"] = new_obs_ts
            expected_state_holder["event_recorded"] = True
            new_status = (
                (order_status if order_status is not None else merged_doc.get("status"))
                if incoming_is_newer
                else row["order_status"]
            )
            buyer_sub = {k: merged_doc[k] for k in DEFAULT_BUYER_GROUP_KEYS if k in merged_doc}
            buyer_json = canonical_json(buyer_sub) if buyer_sub else row["buyer_group_json"]
            buyer_ts = (
                source_observed_at_utc
                if ("__buyer_group__" in diff and source_observed_at_utc is not None)
                else row["buyer_group_observed_at_utc"]
            )

            conn.execute(
                """
                UPDATE orders
                SET latest_doc_json = ?,
                    doc_sha256 = ?,
                    doc_version = ?,
                    source_observed_at_utc = ?,
                    last_received_at_utc = ?,
                    last_source_op = ?,
                    last_work_id = ?,
                    order_status = ?,
                    buyer_group_json = ?,
                    buyer_group_observed_at_utc = ?,
                    updated_at_utc = ?
                WHERE order_pk = ?
                """,
                (
                    canonical_json(merged_doc),
                    new_hash,
                    new_version,
                    new_obs_ts,
                    now,
                    source_op,
                    work_id,
                    new_status,
                    buyer_json,
                    buyer_ts,
                    now,
                    int(row["order_pk"]),
                ),
            )
            event_type = "STATUS_CHANGED" if "status" in diff else "UPDATED"
            conn.execute(
                """
                INSERT INTO order_change_events (
                    order_pk, account_id, work_id, event_type,
                    changed_fields_json, event_sha256, observed_at_utc, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(row["order_pk"]),
                    account_id,
                    work_id,
                    event_type,
                    canonical_json(diff),
                    sha256_canonical({"type": event_type, "to": new_hash, "diff": diff}),
                    source_observed_at_utc,
                    now,
                ),
            )
            if inject_before_commit is not None:
                inject_before_commit(conn)
            return UpsertOrderOutcome(
                order_pk=int(row["order_pk"]),
                action="UPDATED",
                doc_version=new_version,
                doc_sha256=new_hash,
                event_recorded=True,
                incoming_is_newer=incoming_is_newer,
            )

        def _reconcile(rconn: sqlite3.Connection) -> Optional[UpsertOrderOutcome]:
            row = rconn.execute(
                """
                SELECT order_pk, doc_version, doc_sha256, source_observed_at_utc
                FROM orders
                WHERE account_id = ? AND external_order_id = ?
                """,
                (account_id, ext_id),
            ).fetchone()
            target_sha = expected_state_holder.get("sha")
            target_obs = expected_state_holder.get("obs_ts")
            if row is not None and target_sha is not None and row["doc_sha256"] == target_sha:
                # P1-07: Also verify `source_observed_at_utc` actually committed when it was expected to advance!
                if target_obs is not None and row["source_observed_at_utc"] != target_obs:
                    return None
                return UpsertOrderOutcome(
                    order_pk=int(row["order_pk"]),
                    action="RECONCILED_COMMITTED",
                    doc_version=int(row["doc_version"]),
                    doc_sha256=row["doc_sha256"],
                    event_recorded=bool(expected_state_holder.get("event_recorded", False)),
                    incoming_is_newer=bool(expected_state_holder.get("incoming_is_newer", True)),
                )
            return None

        return self.db.execute_write_with_retry(_write, reconcile_fn=_reconcile)

    def record_api_business_result(
        self,
        account_id: int,
        operation_name: str,
        result_kind: str,
        payload: dict[str, Any],
        *,
        work_id: Optional[int] = None,
        attempt_exec_id: Optional[int] = None,
        scope: Optional[dict[str, Any]] = None,
    ) -> tuple[int, bool]:
        """Store order-less API envelopes, batch results, or error payloads (D08).

        Deduplicates identical payloads within the same (account, work, op, kind) so
        identical payloads are not endlessly cloned. Returns (result_id, inserted).
        """
        payload_json = canonical_json(payload)
        payload_hash = sha256_canonical(payload)
        scope_json = canonical_json(scope) if scope is not None else None

        def _op(conn: sqlite3.Connection) -> tuple[int, bool]:
            now = utc_now_iso()
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO api_business_results (
                    account_id, work_id, attempt_exec_id, operation_name,
                    result_kind, scope_json, payload_json, payload_sha256, recorded_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    account_id,
                    work_id,
                    attempt_exec_id,
                    operation_name,
                    result_kind,
                    scope_json,
                    payload_json,
                    payload_hash,
                    now,
                ),
            )
            if cur.rowcount > 0:
                return int(cur.lastrowid), True
            row = conn.execute(
                """
                SELECT result_id FROM api_business_results
                WHERE account_id = ? AND work_id IS ? AND operation_name = ?
                  AND result_kind = ? AND payload_sha256 = ?
                """,
                (account_id, work_id, operation_name, result_kind, payload_hash),
            ).fetchone()
            return int(row["result_id"]), False

        return self.db.execute_write_with_retry(_op).value

    def record_pending_discoveries(
        self,
        account_id: int,
        stream_name: str,
        external_key_type: str,
        external_keys: Iterable[str],
        *,
        source_op: str,
        work_id: Optional[int] = None,
    ) -> int:
        """Persist discovered keys durably BEFORE applying details so crashes never lose obligations (D08)."""
        keys = [k.strip() for k in external_keys if k and k.strip()]
        if not keys:
            return 0

        def _op(conn: sqlite3.Connection) -> int:
            now = utc_now_iso()
            count = 0
            for k in keys:
                cur = conn.execute(
                    """
                    INSERT INTO pending_discoveries (
                        account_id, work_id, stream_name, external_key_type,
                        external_key, source_op, status, created_at_utc, updated_at_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, 'PENDING', ?, ?)
                    ON CONFLICT(account_id, stream_name, external_key_type, external_key)
                    DO UPDATE SET
                        work_id = excluded.work_id,
                        status = CASE WHEN pending_discoveries.status = 'FAILED' THEN 'PENDING' ELSE pending_discoveries.status END,
                        updated_at_utc = excluded.updated_at_utc
                    """,
                    (account_id, work_id, stream_name, external_key_type, k, source_op, now, now),
                )
                count += cur.rowcount
            return count

        return self.db.execute_write_with_retry(_op).value

    def mark_discovery_applied(
        self,
        account_id: int,
        stream_name: str,
        external_key_type: str,
        external_key: str,
    ) -> None:
        def _op(conn: sqlite3.Connection) -> None:
            conn.execute(
                """
                UPDATE pending_discoveries
                SET status = 'APPLIED', last_error = NULL, updated_at_utc = ?
                WHERE account_id = ? AND stream_name = ?
                  AND external_key_type = ? AND external_key = ?
                """,
                (utc_now_iso(), account_id, stream_name, external_key_type, external_key),
            )

        self.db.execute_write_with_retry(_op)

    def list_pending_discoveries(
        self,
        account_id: int,
        *,
        stream_name: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        with self.db.read_connection() as conn:
            if stream_name is None:
                rows = conn.execute(
                    """
                    SELECT stream_name, external_key_type, external_key, source_op, status
                    FROM pending_discoveries
                    WHERE account_id = ? AND status IN ('PENDING', 'FAILED')
                    ORDER BY discovery_id
                    """,
                    (account_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT stream_name, external_key_type, external_key, source_op, status
                    FROM pending_discoveries
                    WHERE account_id = ? AND stream_name = ? AND status IN ('PENDING', 'FAILED')
                    ORDER BY discovery_id
                    """,
                    (account_id, stream_name),
                ).fetchall()
            return [dict(r) for r in rows]

    def get_checkpoint(self, account_id: int, stream_name: str) -> Optional[dict[str, Any]]:
        """Return stored checkpoint row for (account_id, stream_name), or None."""
        with self.db.read_connection() as conn:
            row = conn.execute(
                """
                SELECT stream_name, required_scope_json, checkpoint_cursor,
                       checkpoint_at_utc, last_work_id, status, updated_at_utc
                FROM query_checkpoints
                WHERE account_id = ? AND stream_name = ?
                """,
                (account_id, stream_name),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_checkpoints(self, account_id: int) -> dict[str, Optional[str]]:
        """F13: Return {stream_name: checkpoint_cursor} for all streams of an account."""
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT stream_name, checkpoint_cursor
                FROM query_checkpoints
                WHERE account_id = ?
                """,
                (account_id,),
            ).fetchall()
            return {str(r["stream_name"]): r["checkpoint_cursor"] for r in rows}

    def get_checkpoint_details(self, account_id: int) -> dict[str, dict[str, Any]]:
        """F13: Return per-stream checkpoint cursor, status, and parsed required_scope (incl. pending_failed_ranges)."""
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT stream_name, checkpoint_cursor, status, required_scope_json
                FROM query_checkpoints
                WHERE account_id = ?
                """,
                (account_id,),
            ).fetchall()
        out: dict[str, dict[str, Any]] = {}
        for r in rows:
            scope_raw = r["required_scope_json"]
            scope_obj: dict[str, Any] = {}
            if scope_raw:
                try:
                    parsed = json.loads(scope_raw)
                    if isinstance(parsed, dict):
                        scope_obj = parsed
                except Exception:
                    scope_obj = {}
            out[str(r["stream_name"])] = {
                "checkpoint_cursor": r["checkpoint_cursor"],
                "status": str(r["status"]),
                "required_scope": scope_obj,
                "pending_failed_ranges": list(scope_obj.get("pending_failed_ranges") or []),
            }
        return out

    def update_checkpoint(
        self,
        account_id: int,
        stream_name: str,
        *,
        status: str,
        required_scope: Optional[dict[str, Any]] = None,
        checkpoint_cursor: Optional[str] = None,
        checkpoint_at_utc: Optional[str] = None,
        work_id: Optional[int] = None,
    ) -> None:
        """Record stream sync outcome. Advances checkpoint cursor/timestamp ONLY when status == 'OK'."""
        if status not in ("OK", "PARTIAL", "FAILED"):
            raise ValueError("INVALID_CHECKPOINT_STATUS")
        scope_json = canonical_json(required_scope) if required_scope is not None else None

        def _op(conn: sqlite3.Connection) -> None:
            now = utc_now_iso()
            existing = conn.execute(
                """
                SELECT checkpoint_cursor, checkpoint_at_utc
                FROM query_checkpoints
                WHERE account_id = ? AND stream_name = ?
                """,
                (account_id, stream_name),
            ).fetchone()

            if status == "OK":
                new_cursor = checkpoint_cursor
                new_ts = checkpoint_at_utc or now
            else:
                # Never advance checkpoint on PARTIAL or FAILED (S10, Q07)
                new_cursor = existing["checkpoint_cursor"] if existing else None
                new_ts = existing["checkpoint_at_utc"] if existing else None

            conn.execute(
                """
                INSERT INTO query_checkpoints (
                    account_id, stream_name, required_scope_json,
                    checkpoint_cursor, checkpoint_at_utc, last_work_id, status, updated_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(account_id, stream_name) DO UPDATE SET
                    required_scope_json = COALESCE(excluded.required_scope_json, query_checkpoints.required_scope_json),
                    checkpoint_cursor = excluded.checkpoint_cursor,
                    checkpoint_at_utc = excluded.checkpoint_at_utc,
                    last_work_id = excluded.last_work_id,
                    status = excluded.status,
                    updated_at_utc = excluded.updated_at_utc
                """,
                (
                    account_id,
                    stream_name,
                    scope_json,
                    new_cursor,
                    new_ts,
                    work_id,
                    status,
                    now,
                ),
            )

        self.db.execute_write_with_retry(_op)

    def get_order(self, account_id: int, external_order_id: str) -> Optional[dict[str, Any]]:
        with self.db.read_connection() as conn:
            row = conn.execute(
                "SELECT * FROM orders WHERE account_id = ? AND external_order_id = ?",
                (account_id, external_order_id),
            ).fetchone()
            if row is None:
                return None
            out = dict(row)
            out["doc"] = json.loads(row["latest_doc_json"])
            return out

    def extract_orders_readonly(
        self,
        *,
        account_id: Optional[int] = None,
        order_status: Optional[str] = None,
        fields: Optional[Sequence[str]] = None,
    ) -> list[dict[str, Any]]:
        """Generic read-only extraction of any stored business fields (D14, P02).

        Never triggers API calls or DB writes. Supports dot-notation paths for nested fields.
        """
        clauses = []
        params: list[Any] = []
        if account_id is not None:
            clauses.append("account_id = ?")
            params.append(account_id)
        if order_status is not None:
            clauses.append("order_status = ?")
            params.append(order_status)
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with self.db.read_connection() as conn:
            rows = conn.execute(
                f"SELECT order_pk, account_id, external_order_id, order_status, source_observed_at_utc, updated_at_utc, latest_doc_json FROM orders {where_sql} ORDER BY order_pk",
                params,
            ).fetchall()

        results: list[dict[str, Any]] = []
        for r in rows:
            doc = json.loads(r["latest_doc_json"])
            if not fields:
                results.append(
                    {
                        "order_pk": int(r["order_pk"]),
                        "account_id": r["account_id"],
                        "external_order_id": r["external_order_id"],
                        "order_status": r["order_status"],
                        "source_observed_at_utc": r["source_observed_at_utc"],
                        "updated_at_utc": r["updated_at_utc"],
                        "doc": doc,
                    }
                )
            else:
                item: dict[str, Any] = {
                    "account_id": r["account_id"],
                    "external_order_id": r["external_order_id"],
                }
                for path in fields:
                    cur: Any = doc
                    found = True
                    for part in path.split("."):
                        if isinstance(cur, dict) and part in cur:
                            cur = cur[part]
                        else:
                            found = False
                            cur = None
                            break
                    item[path] = cur if found else None
                results.append(item)
        return results
