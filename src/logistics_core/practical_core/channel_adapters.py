"""Real Coupang & Naver Channel Adapters (Read + Order Confirm + Invoice Register + GET Reconcile).

Bridges existing `logistics_core.channel_reads` (`CoupangReads`, `NaverReads`) and official
Coupang/Naver write APIs into `practical_core` (`ChannelSyncService`, `CloseService`, `InvoiceService`)
with zero third-party runtime dependencies:
- Standard-library HMAC-SHA256 Coupang CEA signing & urllib HTTP transport.
- Hard O10 live-write safety guard: `allow_live_writes=False` by default; real internet writes are
  blocked with `LiveWriteNotApprovedError` unless explicitly approved and enabled.
- Bounded HTTP retry budgets (Q11/Q12/Q14) via `execute_bounded_http`.
- Secret fields are marked `repr=False` and never logged (O03).
"""
from __future__ import annotations

import base64
from contextlib import contextmanager
from dataclasses import dataclass, field
import os
import time
from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import threading
from typing import Any, Callable, Iterator, Optional, Sequence
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote as url_quote, urlencode
from urllib.request import HTTPRedirectHandler, Request as UrlRequest, build_opener
import xml.etree.ElementTree as ET

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows
    _fcntl = None

try:
    import msvcrt as _msvcrt
except ImportError:  # pragma: no cover - POSIX
    _msvcrt = None

from logistics_core.channel_reads import Attempt, CP_STATES, CoupangReads, NaverReads, ReadResult, Request, Response, Source

from .close_service import ConfirmAttemptResult
from .invoice_service import InvoiceReconcileOutcome, InvoiceRegisterAttemptResult, is_delivery_completed_evidence
from .ops_safety import HttpAttemptOutcome, HttpAttemptRecord, execute_bounded_http
from .work_log import WorkLogger, explain_error_ko

_STREAM_KO_LABELS: dict[str, str] = {
    "CP_ORDERS": "쿠팡 주문목록",
    "CP_CLAIMS": "쿠팡 클레임",
    "CP_ORDER_DETAIL": "쿠팡 주문상세",
    "CP_SHIPMENT_DETAIL": "쿠팡 배송상세",
    "CP_LIST_ACCEPT": "쿠팡 결제완료(ACCEPT)",
    "CP_LIST_INSTRUCT": "쿠팡 상품준비중(INSTRUCT)",
    "CP_LIST_DEPARTURE": "쿠팡 배송지시(DEPARTURE)",
    "CP_LIST_DELIVERING": "쿠팡 배송중(DELIVERING)",
    "CP_LIST_FINAL_DELIVERY": "쿠팡 배송완료(FINAL_DELIVERY)",
    "CP_LIST_NONE_TRACKING": "쿠팡 직접배송(NONE_TRACKING)",
    "CP_CLAIM_CANCEL": "쿠팡 취소(CANCEL)",
    "CP_CLAIM_RETURN_RU": "쿠팡 반품접수(RU)",
    "CP_CLAIM_RETURN_UC": "쿠팡 반품회수(UC)",
    "CP_CLAIM_RETURN_CC": "쿠팡 반품완료(CC)",
    "CP_CLAIM_RETURN_PR": "쿠팡 반품철회(PR)",
    "CP_PRE_CLOSE_DETAIL": "쿠팡 마감전 상세조회",
    "NV_CHANGED": "네이버 변경주문",
    "NV_DETAILS": "네이버 상품주문 상세",
    "NV_CONDITIONAL": "네이버 조건조회",
    "NV_PRE_CLOSE_DETAIL": "네이버 마감전 상세조회",
    "ST_COMPLETE": "11번가 결제완료(complete)",
    "ST_PACKAGING": "11번가 배송준비중(packaging)",
    "ST_SHIPPING": "11번가 배송중(shipping)",
    "ST_DLVCOMPLETED": "11번가 배송완료(dlvcompleted)",
    "ST_CLAIM_CANCEL_REQ": "11번가 취소신청(cancelorders)",
    "ST_CLAIM_CANCEL_DONE": "11번가 취소완료(canceledorders)",
    "ST_CLAIM_CANCEL_WITHDRAW": "11번가 취소철회(withdrawcanceledorders)",
    "ST_CLAIM_RETURN_REQ": "11번가 반품신청(returnorders)",
    "ST_CLAIM_RETURN_DONE": "11번가 반품완료(returnedorders)",
    "ST_CLAIM_RETURN_WITHDRAW": "11번가 반품철회(retractretorders)",
    "ST_CLAIM_EXCHANGE_REQ": "11번가 교환신청(exchangeorders)",
    "ST_CLAIM_EXCHANGE_DONE": "11번가 교환완료(exchangedorders)",
    "ST_CLAIM_EXCHANGE_WITHDRAW": "11번가 교환철회(retractexcorders)",
    "ST_ORDER_STATUS": "11번가 주문별 상태조회(orderlistalladdr)",
    "ST_PRE_CLOSE_DETAIL": "11번가 마감전 상세조회",
    "ST_SINGLE_DETAIL": "11번가 단일주문 상세조회",
    "CF_ORDERS_ORDER_DATE": "카페24 주문일 조회(자사몰·G마켓·옥션)",
    "CF_ORDERS_PAY_DATE": "카페24 결제일 조회(자사몰·G마켓·옥션)",
    "CF_OPEN_REFRESH": "카페24 미출고 주문 최신화",
    "CF_PRE_CLOSE_DETAIL": "카페24 마감전 상세조회",
    "CF_SINGLE_DETAIL": "카페24 단일주문 상세조회",
    "CF_CARRIERS": "카페24 택배사 목록조회",
}


def _stream_label_ko(stream: str) -> str:
    return _STREAM_KO_LABELS.get(stream, stream)



def _normalize_naver_empty_200(stream: str, status: int, body: bytes) -> bytes:
    """Normalize Naver Commerce API's official 0-row HTTP 200 response (omitted or null `data`)."""
    if status != 200 or not body:
        return body
    try:
        parsed = json.loads(body.decode("utf-8"))
    except Exception:
        return body
    if not isinstance(parsed, dict):
        return body
    # Never alter error envelopes
    if any(k in parsed for k in ("code", "error", "message", "invalidInputs")):
        return body
    if parsed.get("data") is not None:
        return body
    if not ("timestamp" in parsed or "traceId" in parsed or "data" in parsed):
        return body
    if stream == "NV_CHANGED":
        parsed["data"] = {"count": 0, "lastChangeStatuses": []}
    elif stream == "NV_CONDITIONAL":
        parsed["data"] = {"contents": []}
    elif stream == "NV_DETAILS":
        parsed["data"] = []
    else:
        return body
    return json.dumps(parsed, ensure_ascii=False).encode("utf-8")


def _count_response_rows(body_bytes: bytes) -> Optional[int]:
    """Lightweight row count for real-time Korean page progress logs."""
    try:
        obj = json.loads(body_bytes.decode("utf-8"))
    except Exception:
        return None
    if not isinstance(obj, dict):
        return None
    data = obj.get("data")
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict):
        for k in ("contents", "lastChangeStatuses", "orders", "items"):
            v = data.get(k)
            if isinstance(v, list):
                return len(v)
        if "orderId" in data or "shipmentBoxId" in data or "productOrderId" in data:
            return 1
    for k in ("items", "orders"):
        v = obj.get(k)
        if isinstance(v, list):
            return len(v)
    return None

KST = timezone(timedelta(hours=9))
MAX_LOOKBACK_DAYS = 10


def compute_kst_cutoff(work_date: date, *, now_kst: Optional[datetime] = None) -> datetime:
    """F13: Compute fixed KST cutoff for a KST business day."""
    day_end = datetime(work_date.year, work_date.month, work_date.day, 23, 59, 59, tzinfo=KST)
    if now_kst is not None:
        nk = now_kst.astimezone(KST) if now_kst.tzinfo is not None else now_kst.replace(tzinfo=KST)
        nk = nk.replace(microsecond=0)
        return min(nk, day_end)
    return day_end


def _parse_iso_kst(iso_str: Optional[str]) -> Optional[datetime]:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        dt = dt.astimezone(KST) if dt.tzinfo is not None else dt.replace(tzinfo=KST)
        return dt.replace(microsecond=(dt.microsecond // 1000) * 1000)
    except Exception:
        return None


def _split_24h_windows(start_dt: datetime, end_dt: datetime) -> list[tuple[datetime, datetime]]:
    """Split [start_dt, end_dt] into <=24h chunks matching NaverReads._window() contract."""
    if end_dt <= start_dt:
        start_dt = end_dt - timedelta(minutes=5)
    windows: list[tuple[datetime, datetime]] = []
    cur = start_dt
    step = timedelta(hours=24)
    while cur < end_dt:
        nxt = min(cur + step, end_dt)
        windows.append((cur, nxt))
        cur = nxt
    return windows


def _merge_nv_pending_windows(
    base_windows: list[tuple[datetime, datetime]],
    pending_ranges: Optional[Sequence[dict[str, str]]],
    *,
    max_end_dt: Optional[datetime] = None,
) -> list[tuple[datetime, datetime]]:
    """F13: Prepend exact unrecovered failed Naver windows not already covered by base_windows."""
    if not pending_ranges:
        return base_windows
    extra: list[tuple[datetime, datetime]] = []
    for rng in pending_ranges:
        if not isinstance(rng, dict):
            continue
        ps = _parse_iso_kst(rng.get("start"))
        pe = _parse_iso_kst(rng.get("end"))
        if ps is None or pe is None or pe <= ps:
            continue
        if max_end_dt is not None:
            if ps >= max_end_dt:
                continue
            if pe > max_end_dt:
                pe = max_end_dt
        for ws, we in _split_24h_windows(ps, pe):
            covered = any(bs <= ws and we <= be for bs, be in base_windows) or any(
                es <= ws and we <= ee for es, ee in extra
            )
            if not covered:
                extra.append((ws, we))
    extra.sort(key=lambda w: (w[0], w[1]))
    return extra + base_windows


def _merge_cp_pending_date_ranges(
    base_from: date,
    base_to: date,
    pending_ranges: Optional[Sequence[dict[str, str]]],
) -> list[tuple[date, date]]:
    """F13: Prepend exact unrecovered failed Coupang date ranges not already covered by (base_from, base_to)."""
    out: list[tuple[date, date]] = []
    if pending_ranges:
        for rng in pending_ranges:
            if not isinstance(rng, dict):
                continue
            s_raw = str(rng.get("start") or "")[:10]
            e_raw = str(rng.get("end") or "")[:10]
            try:
                pf = date.fromisoformat(s_raw)
                pt = date.fromisoformat(e_raw)
            except Exception:
                continue
            if pt < pf:
                continue
            if base_from <= pf and pt <= base_to:
                continue
            if (pf, pt) not in out:
                out.append((pf, pt))
        out.sort()
    out.append((base_from, base_to))
    return out


def _collect_cp_observed_box_ids(streams: Sequence[tuple[str, ReadResult]]) -> set[str]:
    """Collect shipmentBoxIds already observed in Coupang list streams to avoid redundant detail reads."""
    seen: set[str] = set()
    for _sname, rr in streams:
        for s in rr.sources:
            if s.id:
                seen.add(str(s.id))
    return seen


CP_API_HOST = "https://api-gateway.coupang.com"
NV_API_HOST = "https://api.commerce.naver.com/external"
ST_API_HOST = "https://api.11st.co.kr"
CF_DEFAULT_API_VERSION = "2026-12-01"


class LiveWriteNotApprovedError(RuntimeError):
    """Raised when a live external write is attempted while allow_live_writes=False (O10)."""


@dataclass(frozen=True)
class RawHttpExchange:
    """Minimal transport-agnostic HTTP request/response contract for adapter testing and live calls."""
    method: str
    url: str
    headers: dict[str, str]
    body_bytes: Optional[bytes] = None


@dataclass(frozen=True)
class RawHttpResponse:
    status: int
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)
    received_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


HttpSender = Callable[[RawHttpExchange], RawHttpResponse]


class _NoRedirectHandler(HTTPRedirectHandler):
    """F-13: Block automatic 3xx redirects so auth headers never leak and GET writes never replay."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def _stdlib_http_sender(timeout_s: float = 30.0) -> HttpSender:
    """Zero-dependency stdlib urllib HTTP sender (strictly no automatic redirect or retry)."""
    opener = build_opener(_NoRedirectHandler())

    def _send(ex: RawHttpExchange) -> RawHttpResponse:
        req = UrlRequest(ex.url, data=ex.body_bytes, headers=ex.headers, method=ex.method)
        try:
            with opener.open(req, timeout=timeout_s) as resp:
                return RawHttpResponse(
                    status=int(resp.status),
                    body=resp.read(),
                    headers={k.lower(): v for k, v in resp.headers.items()},
                    received_at=datetime.now(timezone.utc),
                )
        except HTTPError as err:
            return RawHttpResponse(
                status=int(err.code),
                body=err.read() if err.fp else b"",
                headers={k.lower(): v for k, v in (err.headers.items() if err.headers else [])},
                received_at=datetime.now(timezone.utc),
            )
        except URLError as err:
            raise ConnectionError(f"HTTP_NETWORK_ERROR:{err.reason}") from err

    return _send


def sign_coupang_cea_header(
    method: str,
    path: str,
    query: str,
    access_key: str,
    secret_key: str,
    *,
    signed_date: Optional[str] = None,
) -> str:
    """Generate Coupang Open API CEA HMAC-SHA256 Authorization header (stdlib only)."""
    dt = signed_date or datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
    message = f"{dt}{method.upper()}{path}{query}"
    sig = hmac.new(secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={dt}, signature={sig}"


@dataclass(frozen=True)
class CoupangCredentials:
    vendor_id: str
    access_key: str = field(repr=False)
    secret_key: str = field(repr=False)


def sign_naver_oauth_secret(
    client_id: str,
    client_secret: str,
    timestamp_ms: int,
    *,
    signer_fn: Optional[Callable[[str, str], str]] = None,
) -> str:
    """Generate Naver Commerce OAuth2 client_secret_sign (Base64(bcrypt(client_id_timestamp, secret)))."""
    if signer_fn is not None:
        return signer_fn(f"{client_id}_{timestamp_ms}", client_secret)
    try:
        import bcrypt  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("BCRYPT_REQUIRED_FOR_NAVER_SIGNING: install bcrypt or provide token_provider/signer_fn") from exc
    hashed = bcrypt.hashpw(f"{client_id}_{timestamp_ms}".encode("utf-8"), client_secret.encode("utf-8"))
    return base64.b64encode(hashed).decode("utf-8")


class NaverTokenManager:
    """Automatic Naver Commerce OAuth2 token issuer, cache, and 401 refresh manager."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        *,
        http_sender: Optional[HttpSender] = None,
        signer_fn: Optional[Callable[[str, str], str]] = None,
        skew_seconds: int = 60,
    ) -> None:
        self.client_id = client_id
        self.client_secret = client_secret
        self._sender: HttpSender = http_sender or _stdlib_http_sender()
        self._signer_fn = signer_fn
        self._skew_seconds = max(0, int(skew_seconds))
        self._cached_token: Optional[str] = None
        self._expires_at_mono: float = 0.0

    def invalidate(self) -> None:
        self._cached_token = None
        self._expires_at_mono = 0.0

    def get_token(self) -> str:
        now_mono = time.monotonic()
        if self._cached_token and now_mono < (self._expires_at_mono - self._skew_seconds):
            return self._cached_token

        ts_ms = int(time.time() * 1000)
        sign = sign_naver_oauth_secret(
            self.client_id, self.client_secret, ts_ms, signer_fn=self._signer_fn
        )
        form = urlencode(
            {
                "client_id": self.client_id,
                "timestamp": str(ts_ms),
                "client_secret_sign": sign,
                "grant_type": "client_credentials",
                "type": "SELF",
            }
        ).encode("utf-8")
        ex = RawHttpExchange(
            method="POST",
            url=f"{NV_API_HOST}/v1/oauth2/token",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            body_bytes=form,
        )
        raw = self._sender(ex)
        if raw.status != 200:
            raise RuntimeError(f"NAVER_TOKEN_ISSUE_FAILED:HTTP_{raw.status}")
        data = json.loads(raw.body.decode("utf-8"))
        token = str(data.get("access_token") or "").strip()
        expires_in = int(data.get("expires_in") or 0)
        if not token or expires_in <= 0:
            raise RuntimeError("NAVER_TOKEN_INVALID_RESPONSE")
        self._cached_token = token
        self._expires_at_mono = now_mono + expires_in
        return token


@dataclass(frozen=True)
class NaverCredentials:
    client_id: str
    token_provider: Optional[Callable[[], str]] = field(default=None, repr=False)
    client_secret: Optional[str] = field(default=None, repr=False)
    signer_fn: Optional[Callable[[str, str], str]] = field(default=None, repr=False)



def _parse_coupang_mutation_response(
    raw: Optional[RawHttpResponse],
    target_delivery_key: str,
    *,
    success_outcome: str,
    ok_detail: str,
) -> tuple[str, str]:
    """F08: Never assume HTTP 200 means Coupang business success; inspect JSON contract."""
    if raw is None:
        return ("UNKNOWN", "CP_EMPTY_RESPONSE")
    try:
        body = json.loads(raw.body.decode("utf-8"))
    except Exception:
        return ("UNKNOWN", "CP_INVALID_JSON_BODY")
    if not isinstance(body, dict):
        return ("UNKNOWN", "CP_NON_DICT_JSON_BODY")

    top_code = body.get("code")
    if top_code is not None and str(top_code).upper() not in ("200", "0", "SUCCESS", "OK"):
        return ("FAILED", f"CP_CODE_{top_code}:{body.get('message', '')}")
    if body.get("succeed") is False or body.get("success") is False:
        return ("FAILED", f"CP_TOP_FAIL:{body.get('message') or body.get('error') or 'REJECTED'}")
    if str(body.get("status") or "").upper() in ("FAIL", "FAILED", "ERROR"):
        return ("FAILED", f"CP_STATUS_FAIL:{body.get('message', '')}")

    data = body.get("data")
    if isinstance(data, dict):
        resp_list = data.get("responseList")
        if isinstance(resp_list, list):
            matched_item = None
            for item in resp_list:
                if isinstance(item, dict) and str(item.get("shipmentBoxId", "")) == str(target_delivery_key):
                    matched_item = item
                    break
            # F08: strict target delivery_key match only; never accept a different shipmentBoxId
            if matched_item is not None:
                if matched_item.get("succeed") is False or str(matched_item.get("resultType") or "").upper() in ("FAIL", "FAILED", "ERROR"):
                    return (
                        "FAILED",
                        f"CP_ITEM_FAIL:{matched_item.get('resultCode') or matched_item.get('resultMessage') or 'REJECTED'}",
                    )
                rc = matched_item.get("resultCode")
                if rc is not None and str(rc).upper() not in ("", "0", "200", "SUCCESS", "OK") and matched_item.get("succeed") is not True:
                    return ("FAILED", f"CP_ITEM_CODE_{rc}:{matched_item.get('resultMessage', '')}")
                if matched_item.get("succeed") is True or str(matched_item.get("resultType") or "").upper() == "SUCCESS":
                    return (success_outcome, ok_detail)
            else:
                return ("UNKNOWN", "CP_TARGET_MISSING_IN_RESPONSE_LIST")

        for fail_key in ("failedList", "failList", "errors", "failedShipmentBoxIds"):
            fl = data.get(fail_key)
            if isinstance(fl, list) and len(fl) > 0:
                return ("FAILED", f"CP_{fail_key.upper()}:{fl[0]}")

        resp_code = data.get("responseCode")
        if resp_code is not None and str(resp_code).upper() not in ("0", "200", "SUCCESS", "OK"):
            return ("FAILED", f"CP_RESP_CODE_{resp_code}:{data.get('responseMessage', '')}")
        if data.get("succeed") is False or data.get("success") is False:
            return ("FAILED", f"CP_DATA_FAIL:{data.get('responseMessage') or data.get('message') or 'REJECTED'}")

        if resp_code in (0, "0", 200, "200", "SUCCESS", "OK") or str(data.get("responseMessage") or "").upper() in ("SUCCESS", "OK"):
            return (success_outcome, ok_detail)

    # F08: bare HTTP 200 / code=200 without target business result is UNKNOWN, never CONFIRMED/REGISTERED

    return ("UNKNOWN", "CP_AMBIGUOUS_200_BODY")


def _parse_naver_mutation_response(
    raw: Optional[RawHttpResponse],
    target_delivery_key: str,
    *,
    success_outcome: str,
    ok_detail: str,
) -> tuple[str, str]:
    """F08: Never assume HTTP 200 means Naver business success; inspect success/failProductOrderInfos."""
    if raw is None:
        return ("UNKNOWN", "NV_EMPTY_RESPONSE")
    try:
        body = json.loads(raw.body.decode("utf-8"))
    except Exception:
        return ("UNKNOWN", "NV_INVALID_JSON_BODY")
    if not isinstance(body, dict):
        return ("UNKNOWN", "NV_NON_DICT_JSON_BODY")

    top_code = body.get("code")
    if top_code is not None and str(top_code).upper() not in ("200", "0", "SUCCESS", "OK"):
        return ("FAILED", f"NV_CODE_{top_code}:{body.get('message', '')}")
    if body.get("error") or body.get("success") is False or body.get("succeed") is False:
        return ("FAILED", f"NV_TOP_FAIL:{body.get('message') or body.get('error') or 'REJECTED'}")

    container = body.get("data") if isinstance(body.get("data"), dict) else body
    fail_infos = container.get("failProductOrderInfos")
    if isinstance(fail_infos, list):
        for finfo in fail_infos:
            if isinstance(finfo, dict) and str(finfo.get("productOrderId", "")) == str(target_delivery_key):
                return ("FAILED", f"NV_ITEM_FAIL:{finfo.get('code', '')}:{finfo.get('message', '')}")

    succ_ids = container.get("successProductOrderIds")
    if isinstance(succ_ids, list):
        if str(target_delivery_key) in {str(x) for x in succ_ids}:
            return (success_outcome, ok_detail)
        if isinstance(fail_infos, list) and len(fail_infos) > 0:
            first = fail_infos[0]
            return ("FAILED", f"NV_ITEM_FAIL:{first}")
        return ("FAILED", "NV_TARGET_NOT_IN_SUCCESS_IDS")

    # Naver POST /product-orders/confirm returns data.successProductOrderInfos: [{"productOrderId": "..."}]
    succ_infos = container.get("successProductOrderInfos")
    if isinstance(succ_infos, list):
        matched_ids = {
            str(x.get("productOrderId", "")) if isinstance(x, dict) else str(x)
            for x in succ_infos
        }
        if str(target_delivery_key) in matched_ids:
            return (success_outcome, ok_detail)
        if isinstance(fail_infos, list) and len(fail_infos) > 0:
            first = fail_infos[0]
            return ("FAILED", f"NV_ITEM_FAIL:{first}")
        return ("FAILED", "NV_TARGET_NOT_IN_SUCCESS_INFOS")

    if isinstance(fail_infos, list) and len(fail_infos) > 0:
        return ("FAILED", f"NV_ITEM_FAIL:{fail_infos[0]}")

    return ("UNKNOWN", "NV_AMBIGUOUS_200_BODY")


class CoupangChannelAdapter:
    """Coupang Read + Order Confirm + Invoice Upload + GET Reconcile adapter."""

    def __init__(
        self,
        account_code: str,
        credentials: CoupangCredentials,
        *,
        http_sender: Optional[HttpSender] = None,
        allow_live_writes: bool = False,
        delivery_company_code: str = "HANJIN",
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.account_code = account_code
        self.channel_prefix = "CP"
        self.credentials = credentials
        self._is_live_transport = http_sender is None
        self._sender: HttpSender = http_sender or _stdlib_http_sender()
        self.allow_live_writes = allow_live_writes
        self.delivery_company_code = delivery_company_code
        self.logger: Optional[WorkLogger] = logger
        self._http_traces: dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]] = {}

    def consume_http_traces(self) -> dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]]:
        """F15: Drain recorded per-request HTTP retry attempt logs."""
        traces = self._http_traces
        self._http_traces = {}
        return traces

    def _guard_write_allowed(self, operation: str) -> None:
        if self._is_live_transport and not self.allow_live_writes:
            raise LiveWriteNotApprovedError(
                f"O10_LIVE_WRITE_BLOCKED:{self.account_code}:{operation} (allow_live_writes=False)"
            )

    def _to_attempt_outcome(self, ex: RawHttpExchange) -> HttpAttemptOutcome:
        try:
            raw = self._sender(ex)
        except Exception:
            return HttpAttemptOutcome(status_code=503, value=None)
        ra_raw = raw.headers.get("retry-after")
        ra_sec = int(float(ra_raw)) if ra_raw and ra_raw.replace(".", "", 1).isdigit() else None
        return HttpAttemptOutcome(status_code=raw.status, value=raw, retry_after_seconds=ra_sec)

    def _read_transport(self, req: Request) -> Response:
        query = urlencode(req.params)
        url = req.url + (f"?{query}" if query else "")
        path = req.url.removeprefix(CP_API_HOST)
        auth = sign_coupang_cea_header(
            req.method, path, query, self.credentials.access_key, self.credentials.secret_key
        )
        headers = {"Authorization": auth, "Accept": "application/json"}
        label_ko = _stream_label_ko(req.stream)

        def _do_attempt(attempt_no: int) -> HttpAttemptOutcome:
            if attempt_no > 1 and self.logger is not None:
                self.logger.emit(
                    level="WARNING",
                    category="GENERAL",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {label_ko} 통신 지연/오류 — 재시도 중 ({attempt_no}회차)",
                )
            return self._to_attempt_outcome(
                RawHttpExchange(method=req.method, url=url, headers=headers)
            )

        res = execute_bounded_http("READ", _do_attempt)
        sig = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(sig, []).append(res.attempt_logs)
        if res.status != "SUCCESS" or res.value is None:
            last_code = res.attempt_logs[-1].status_code if res.attempt_logs and res.attempt_logs[-1].status_code else 503
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(f"HTTP_{last_code}_{res.reason}")
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=(
                        f"[{self.account_code}] {label_ko} 조회 실패 — {cause_ko} "
                        f"(해당 구간은 다음 조회 시 자동 복구 대상에 기록했습니다.)"
                    ),
                    next_action_ko=next_ko,
                    details={
                        "stream": req.stream,
                        "http_status": last_code,
                        "reason": res.reason,
                        "auto_recoverable": auto_rec,
                        "response_snippet": (
                            res.value.body.decode("utf-8", errors="replace")[:240]
                            if isinstance(res.value, RawHttpResponse) and res.value.body
                            else ""
                        ),
                    },
                )
            return Response(status=int(last_code), body=b"{}", received_at=datetime.now(timezone.utc))
        raw: RawHttpResponse = res.value
        if self.logger is not None:
            row_cnt = _count_response_rows(raw.body)
            cnt_txt = f" ({row_cnt}건)" if row_cnt is not None else ""
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=self.account_code,
                message_ko=f"[{self.account_code}] {label_ko} 페이지 수신 완료{cnt_txt}",
            )
        return Response(status=raw.status, body=raw.body, received_at=raw.received_at)

    def build_reader(self) -> CoupangReads:
        return CoupangReads(self.account_code, self.credentials.vendor_id, self._read_transport)

    def fetch_orders(self, work_date: date, *, status: str = "ACCEPT", lookback_days: int = 3) -> ReadResult:
        date_from = work_date - timedelta(days=max(0, lookback_days))
        return self.build_reader().orders(date_from, work_date, status)

    def fetch_orders_by_statuses(
        self,
        work_date: date,
        *,
        statuses: Sequence[str] = ("ACCEPT", "INSTRUCT", "DEPARTURE", "DELIVERING", "FINAL_DELIVERY"),
        lookback_days: int = 3,
    ) -> list[tuple[str, ReadResult]]:
        date_from = work_date - timedelta(days=max(0, lookback_days))
        reader = self.build_reader()
        return [(st, reader.orders(date_from, work_date, st)) for st in statuses]

    def fetch_claims(
        self,
        work_date: date,
        *,
        claim_type: str = "CANCEL",
        return_status: Optional[str] = None,
        lookback_days: int = 3,
    ) -> ReadResult:
        date_from = work_date - timedelta(days=max(0, lookback_days))
        return self.build_reader().claims(
            date_from, work_date, claim_type, return_status=return_status
        )

    def _resolve_cp_date_from(
        self,
        work_date: date,
        *,
        checkpoint_iso: Optional[str],
        default_lookback_days: int,
        overlap_minutes: int = 5,
    ) -> date:
        # Coupang ordersheets API filters by order creation date (`createdAtFrom`), NOT status-change date.
        # Keep at least `default_lookback_days` lookback so orders created 1~3 days ago that transitioned
        # to DEPARTURE/DELIVERING/FINAL_DELIVERY are never stranded in stale ACCEPT/INSTRUCT state.
        max_cap_from = work_date - timedelta(days=MAX_LOOKBACK_DAYS)
        floor_from = max(work_date - timedelta(days=max(0, default_lookback_days)), max_cap_from)
        cp_dt = _parse_iso_kst(checkpoint_iso)
        if cp_dt is not None:
            overlapped = cp_dt - timedelta(minutes=max(0, overlap_minutes))
            return max(min(overlapped.date(), floor_from, work_date), max_cap_from)
        return floor_from

    def fetch_shipment_detail(self, delivery_key: str) -> ReadResult:
        """F09: Targeted single-shipment detail read for unverified close candidates."""
        return self.build_reader().shipment(delivery_key)

    def _cp_stream_date_from(
        self,
        stream_name: str,
        date_to: date,
        *,
        stream_checkpoints: Optional[dict[str, Optional[str]]],
        checkpoint_iso: Optional[str],
        default_lookback_days: int,
        overlap_minutes: int,
    ) -> date:
        cp_val = (
            stream_checkpoints.get(stream_name)
            if stream_checkpoints is not None and stream_name in stream_checkpoints
            else checkpoint_iso
        )
        return self._resolve_cp_date_from(
            date_to,
            checkpoint_iso=cp_val,
            default_lookback_days=default_lookback_days,
            overlap_minutes=overlap_minutes,
        )

    def fetch_full_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 3,
        include_claims: bool = True,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """Full Coupang read contract (F13): per-stream checkpoint + unrecovered failed ranges + discoveries."""
        date_to = cutoff_kst.astimezone(KST).date() if cutoff_kst is not None else work_date
        reader = self.build_reader()
        pfr = pending_failed_ranges or {}
        streams: list[tuple[str, ReadResult]] = []
        for st in CP_STATES:
            sname = f"CP_LIST_{st}"
            d_from = self._cp_stream_date_from(
                sname,
                date_to,
                stream_checkpoints=stream_checkpoints,
                checkpoint_iso=checkpoint_iso,
                default_lookback_days=lookback_days,
                overlap_minutes=overlap_minutes,
            )
            for rf, rt in _merge_cp_pending_date_ranges(d_from, date_to, pfr.get(sname)):
                streams.append((sname, reader.orders(rf, rt, st)))
        if include_claims:
            d_cancel = self._cp_stream_date_from(
                "CP_CLAIM_CANCEL",
                date_to,
                stream_checkpoints=stream_checkpoints,
                checkpoint_iso=checkpoint_iso,
                default_lookback_days=lookback_days,
                overlap_minutes=overlap_minutes,
            )
            for rf, rt in _merge_cp_pending_date_ranges(d_cancel, date_to, pfr.get("CP_CLAIM_CANCEL")):
                streams.append(("CP_CLAIM_CANCEL", reader.claims(rf, rt, "CANCEL")))
            for rst in ("RU", "UC", "CC", "PR"):
                sname = f"CP_CLAIM_RETURN_{rst}"
                d_ret = self._cp_stream_date_from(
                    sname,
                    date_to,
                    stream_checkpoints=stream_checkpoints,
                    checkpoint_iso=checkpoint_iso,
                    default_lookback_days=lookback_days,
                    overlap_minutes=overlap_minutes,
                )
                for rf, rt in _merge_cp_pending_date_ranges(d_ret, date_to, pfr.get(sname)):
                    streams.append((sname, reader.claims(rf, rt, "RETURN", return_status=rst)))
        if pending_discovery_ids:
            already_seen = _collect_cp_observed_box_ids(streams)
            for pid in dict.fromkeys(str(x).strip() for x in pending_discovery_ids if str(x).strip()):
                if pid not in already_seen:
                    streams.append(("CP_RECOVERY_DETAIL", reader.shipment(pid)))
        return streams

    def _append_cp_other_pending_streams(
        self,
        reader: CoupangReads,
        out: list[tuple[str, ReadResult]],
        pfr: dict[str, list[dict[str, str]]],
        already_handled: set[str],
    ) -> None:
        """F13: Recover ONLY exact pending_failed_ranges for any other Coupang stream."""
        for sname, rngs in pfr.items():
            if sname in already_handled or not rngs:
                continue
            for rng in rngs:
                try:
                    rf = date.fromisoformat(str(rng.get("start") or "")[:10])
                    rt = date.fromisoformat(str(rng.get("end") or "")[:10])
                except Exception:
                    continue
                if rt < rf:
                    continue
                if sname.startswith("CP_LIST_"):
                    st = sname.removeprefix("CP_LIST_")
                    if st in CP_STATES:
                        out.append((sname, reader.orders(rf, rt, st)))
                elif sname == "CP_CLAIM_CANCEL":
                    out.append((sname, reader.claims(rf, rt, "CANCEL")))
                elif sname.startswith("CP_CLAIM_RETURN_"):
                    rst = sname.removeprefix("CP_CLAIM_RETURN_")
                    out.append((sname, reader.claims(rf, rt, "RETURN", return_status=rst)))

    def fetch_incremental_q_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """F13 Q read contract: per-stream checkpoint + all unrecovered failed ranges + pending discoveries."""
        date_to = cutoff_kst.astimezone(KST).date() if cutoff_kst is not None else work_date
        reader = self.build_reader()
        pfr = pending_failed_ranges or {}
        def _ranges(sname: str) -> list[tuple[date, date]]:
            d_from = self._cp_stream_date_from(
                sname,
                date_to,
                stream_checkpoints=stream_checkpoints,
                checkpoint_iso=checkpoint_iso,
                default_lookback_days=lookback_days,
                overlap_minutes=overlap_minutes,
            )
            return _merge_cp_pending_date_ranges(d_from, date_to, pfr.get(sname))
        out: list[tuple[str, ReadResult]] = []
        handled = {"CP_LIST_ACCEPT", "CP_LIST_INSTRUCT", "CP_CLAIM_CANCEL", "CP_CLAIM_RETURN_RU"}
        for rf, rt in _ranges("CP_LIST_ACCEPT"):
            out.append(("CP_LIST_ACCEPT", reader.orders(rf, rt, "ACCEPT")))
        for rf, rt in _ranges("CP_LIST_INSTRUCT"):
            out.append(("CP_LIST_INSTRUCT", reader.orders(rf, rt, "INSTRUCT")))
        for rf, rt in _ranges("CP_CLAIM_CANCEL"):
            out.append(("CP_CLAIM_CANCEL", reader.claims(rf, rt, "CANCEL")))
        for rf, rt in _ranges("CP_CLAIM_RETURN_RU"):
            out.append(("CP_CLAIM_RETURN_RU", reader.claims(rf, rt, "RETURN", return_status="RU")))
        self._append_cp_other_pending_streams(reader, out, pfr, handled)
        if pending_discovery_ids:
            already_seen = _collect_cp_observed_box_ids(out)
            for pid in dict.fromkeys(str(x).strip() for x in pending_discovery_ids if str(x).strip()):
                if pid not in already_seen:
                    out.append(("CP_RECOVERY_DETAIL", reader.shipment(pid)))
        return out

    def fetch_pre_close_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """F13 PRE_CLOSE read contract: latest ACCEPT + claims + any unrecovered failed ranges."""
        date_to = cutoff_kst.astimezone(KST).date() if cutoff_kst is not None else work_date
        reader = self.build_reader()
        pfr = pending_failed_ranges or {}
        def _ranges(sname: str) -> list[tuple[date, date]]:
            d_from = self._cp_stream_date_from(
                sname,
                date_to,
                stream_checkpoints=stream_checkpoints,
                checkpoint_iso=checkpoint_iso,
                default_lookback_days=lookback_days,
                overlap_minutes=overlap_minutes,
            )
            return _merge_cp_pending_date_ranges(d_from, date_to, pfr.get(sname))
        out: list[tuple[str, ReadResult]] = []
        handled = {"CP_LIST_ACCEPT", "CP_CLAIM_CANCEL", "CP_CLAIM_RETURN_RU"}
        for rf, rt in _ranges("CP_LIST_ACCEPT"):
            out.append(("CP_LIST_ACCEPT", reader.orders(rf, rt, "ACCEPT")))
        for rf, rt in _ranges("CP_CLAIM_CANCEL"):
            out.append(("CP_CLAIM_CANCEL", reader.claims(rf, rt, "CANCEL")))
        for rf, rt in _ranges("CP_CLAIM_RETURN_RU"):
            out.append(("CP_CLAIM_RETURN_RU", reader.claims(rf, rt, "RETURN", return_status="RU")))
        self._append_cp_other_pending_streams(reader, out, pfr, handled)
        if pending_discovery_ids:
            already_seen = _collect_cp_observed_box_ids(out)
            for pid in dict.fromkeys(str(x).strip() for x in pending_discovery_ids if str(x).strip()):
                if pid not in already_seen:
                    out.append(("CP_RECOVERY_DETAIL", reader.shipment(pid)))
        return out

    def fetch_pending_recovery_orders(
        self,
        work_date: date,
        *,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Recovery-only Coupang read: replay ONLY unrecovered failed ranges and pending discoveries."""
        pfr = pending_failed_ranges or {}
        has_ranges = any(bool(v) for v in pfr.values())
        clean_pids = list(dict.fromkeys(str(x).strip() for x in (pending_discovery_ids or []) if str(x).strip()))
        if not has_ranges and not clean_pids:
            return []
        reader = self.build_reader()
        out: list[tuple[str, ReadResult]] = []
        self._append_cp_other_pending_streams(reader, out, pfr, set())
        if clean_pids:
            already_seen = _collect_cp_observed_box_ids(out)
            for pid in clean_pids:
                if pid not in already_seen:
                    out.append(("CP_RECOVERY_DETAIL", reader.shipment(pid)))
        return out

    def make_confirm_fn(self) -> Callable[[str, dict[str, Any]], ConfirmAttemptResult]:
        """Return CloseService-compatible confirm_fn calling Coupang acknowledgement PATCH API."""
        def _confirm(delivery_key: str, payload: dict[str, Any]) -> ConfirmAttemptResult:
            self._guard_write_allowed("ORDER_CONFIRM")
            vid = self.credentials.vendor_id
            path = f"/v2/providers/openapi/apis/api/v4/vendors/{vid}/ordersheets/acknowledgement"
            body_obj = {
                "vendorId": vid,
                "shipmentBoxIds": [int(delivery_key) if delivery_key.isdigit() else delivery_key],
            }
            body_bytes = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
            auth = sign_coupang_cea_header("PATCH", path, "", self.credentials.access_key, self.credentials.secret_key)
            ex = RawHttpExchange(
                method="PATCH",
                url=f"{CP_API_HOST}{path}",
                headers={"Authorization": auth, "Content-Type": "application/json;charset=UTF-8"},
                body_bytes=body_bytes,
            )
            res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
            if res.status == "SUCCESS":
                outcome, detail = _parse_coupang_mutation_response(
                    res.value, delivery_key, success_outcome="CONFIRMED", ok_detail="CP_ACK_OK"
                )
                return ConfirmAttemptResult(outcome, detail=detail)
            if "HTTP_5" in res.reason or res.value is None:
                return ConfirmAttemptResult("UNKNOWN", detail=res.reason)
            return ConfirmAttemptResult("FAILED", detail=res.reason)

        return _confirm

    @staticmethod
    def _extract_verified_shipment_data(
        rr: ReadResult, delivery_key: str
    ) -> Optional[dict[str, Any]]:
        """F10 residual fix: enforce Reader validation (rr.issues), business success, and exact shipmentBoxId."""
        if any(
            iss in ("SHIPMENT_ID_MISMATCH", "ORDER_ID_MISMATCH", "INVALID_RESPONSE_SHAPE", "EMPTY_ORDER_DETAIL")
            or iss.startswith(("API_", "HTTP_", "JSON_", "TRANSPORT_"))
            for iss in rr.issues
        ):
            return None
        for att in rr.attempts:
            if att.error is not None or att.response is None or att.response.status != 200:
                continue
            try:
                body = json.loads(att.response.body.decode("utf-8"))
            except Exception:
                continue
            if not isinstance(body, dict):
                continue
            code = body.get("code")
            if code is not None and str(code) != "200":
                continue
            if body.get("succeed") is False:
                continue
            data = body.get("data")
            if not isinstance(data, dict) or not data:
                continue
            if data.get("succeed") is False:
                continue
            resp_code = data.get("responseCode")
            if resp_code is not None and resp_code != 0:
                continue
            resp_box = data.get("shipmentBoxId")
            if resp_box is None or str(resp_box) != str(delivery_key):
                continue
            return data
        return None

    def make_confirm_reconcile_fn(self) -> Callable[[str], Optional[bool]]:
        """GET-only 3-state reconcile (F10/C14): True=applied, False=verified not applied, None=unverifiable."""
        def _reconcile(delivery_key: str) -> Optional[bool]:
            rr = self.build_reader().shipment(delivery_key)
            data = self._extract_verified_shipment_data(rr, delivery_key)
            if data is None:
                return None
            st = str(data.get("status") or "").upper()
            if st in ("INSTRUCT", "DEPARTURE", "DELIVERING", "FINAL_DELIVERY"):
                return True
            if st in ("ACCEPT", "PAYMENT_COMPLETE"):
                return False
            return None

        return _reconcile

    def make_invoice_register_fn(self) -> Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult]:
        """Return InvoiceService-compatible register_fn calling Coupang invoice upload POST API."""
        def _register(delivery_key: str, rep_tracking: str, payload: dict[str, Any]) -> InvoiceRegisterAttemptResult:
            self._guard_write_allowed("INVOICE_REGISTER")
            vid = self.credentials.vendor_id
            path = f"/v2/providers/openapi/apis/api/v4/vendors/{vid}/orders/invoices"
            ext_oid = str(payload.get("external_order_id", ""))
            body_obj = {
                "vendorId": vid,
                "orderSheetInvoiceApplyDtos": [
                    {
                        "shipmentBoxId": int(delivery_key) if delivery_key.isdigit() else delivery_key,
                        "orderId": int(ext_oid) if ext_oid.isdigit() else ext_oid,
                        "deliveryCompanyCode": self.delivery_company_code,
                        "invoiceNumber": rep_tracking,
                        "splitShipping": False,
                        "preSplitShipped": False,
                        "estimatedShippingDate": "",
                    }
                ],
            }
            body_bytes = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
            auth = sign_coupang_cea_header("POST", path, "", self.credentials.access_key, self.credentials.secret_key)
            ex = RawHttpExchange(
                method="POST",
                url=f"{CP_API_HOST}{path}",
                headers={"Authorization": auth, "Content-Type": "application/json;charset=UTF-8"},
                body_bytes=body_bytes,
            )
            res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
            if res.status == "SUCCESS":
                outcome, detail = _parse_coupang_mutation_response(
                    res.value, delivery_key, success_outcome="REGISTERED", ok_detail="CP_INVOICE_OK"
                )
                return InvoiceRegisterAttemptResult(outcome, detail=detail)
            if "HTTP_5" in res.reason or res.value is None:
                return InvoiceRegisterAttemptResult("UNKNOWN", detail=res.reason)
            return InvoiceRegisterAttemptResult("FAILED", detail=res.reason)

        return _register

    def make_invoice_reconcile_fn(self) -> Callable[[str, str], InvoiceReconcileOutcome]:
        """GET-only invoice reconcile distinguishing our batch invoice vs manual dispatch (C14, C15, F10)."""
        def _reconcile(delivery_key: str, expected_tracking: str) -> InvoiceReconcileOutcome:
            rr = self.build_reader().shipment(delivery_key)
            data = self._extract_verified_shipment_data(rr, delivery_key)
            if data is None:
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CP_RECONCILE_READ_UNVERIFIABLE")
            st = str(data.get("status") or "").upper().strip()
            has_invoice_field = "invoiceNumber" in data
            remote_track = str(data.get("invoiceNumber") or "").strip() if has_invoice_field else ""
            if remote_track and remote_track.upper() != "NONE_TRACKING":
                if remote_track == expected_tracking:
                    return InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=remote_track)
                return InvoiceReconcileOutcome("EXTERNAL_MANUAL_DISPATCH", remote_tracking_no=remote_track)
            # F10 residual: Missing invoiceNumber field OR already-dispatched status without tracking
            # MUST remain UNVERIFIABLE (never falsely assert NOT_REGISTERED and trigger duplicate dispatch).
            if not has_invoice_field:
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CP_RECONCILE_INVOICE_FIELD_MISSING")
            if st in ("DEPARTURE", "DELIVERING", "FINAL_DELIVERY"):
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail=f"CP_RECONCILE_DISPATCHED_WITHOUT_INVOICE:{st}")
            if st in ("ACCEPT", "INSTRUCT", "PAYMENT_COMPLETE"):
                return InvoiceReconcileOutcome("NOT_REGISTERED")
            return InvoiceReconcileOutcome("UNVERIFIABLE", detail=f"CP_RECONCILE_AMBIGUOUS_STATUS:{st}")

        return _reconcile


class NaverChannelAdapter:
    """Naver Commerce Read + Order Confirm + Dispatch (Invoice) + DETAILS Reconcile adapter."""

    def __init__(
        self,
        account_code: str,
        credentials: NaverCredentials,
        *,
        http_sender: Optional[HttpSender] = None,
        allow_live_writes: bool = False,
        delivery_company_code: str = "HANJIN",
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.account_code = account_code
        self.channel_prefix = "NV"
        self.credentials = credentials
        self._is_live_transport = http_sender is None
        self._sender: HttpSender = http_sender or _stdlib_http_sender()
        self.allow_live_writes = allow_live_writes
        self.delivery_company_code = delivery_company_code
        self.logger: Optional[WorkLogger] = logger
        self._http_traces: dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]] = {}
        self._token_manager: Optional[NaverTokenManager] = None
        self._last_live_req_mono: float = 0.0
        if credentials.token_provider is None:
            if not credentials.client_secret:
                raise ValueError("NAVER_TOKEN_OR_SECRET_REQUIRED")
            self._token_manager = NaverTokenManager(
                credentials.client_id,
                credentials.client_secret,
                http_sender=self._sender,
                signer_fn=credentials.signer_fn,
            )

    def consume_http_traces(self) -> dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]]:
        """F15: Drain recorded per-request HTTP retry attempt logs."""
        traces = self._http_traces
        self._http_traces = {}
        return traces

    def _get_token(self) -> str:
        if self.credentials.token_provider is not None:
            return self.credentials.token_provider()
        assert self._token_manager is not None
        return self._token_manager.get_token()

    def _invalidate_token(self) -> None:
        if self._token_manager is not None:
            self._token_manager.invalidate()

    def _guard_write_allowed(self, operation: str) -> None:
        if self._is_live_transport and not self.allow_live_writes:
            raise LiveWriteNotApprovedError(
                f"O10_LIVE_WRITE_BLOCKED:{self.account_code}:{operation} (allow_live_writes=False)"
            )

    def _to_attempt_outcome(self, ex: RawHttpExchange) -> HttpAttemptOutcome:
        try:
            raw = self._sender(ex)
        except Exception:
            return HttpAttemptOutcome(status_code=503, value=None)
        ra_raw = raw.headers.get("retry-after")
        ra_sec = int(float(ra_raw)) if ra_raw and ra_raw.replace(".", "", 1).isdigit() else None
        return HttpAttemptOutcome(status_code=raw.status, value=raw, retry_after_seconds=ra_sec)

    def _read_transport(self, req: Request) -> Response:
        query = urlencode(req.params)
        url = req.url + (f"?{query}" if query else "")
        body_obj = req.json_body()
        body_bytes = json.dumps(body_obj, ensure_ascii=False).encode("utf-8") if body_obj is not None else None

        label_ko = _stream_label_ko(req.stream)

        def _attempt(attempt_no: int) -> HttpAttemptOutcome:
            if self._is_live_transport:
                now_m = time.monotonic()
                wait_s = (0.55 if attempt_no == 1 else 1.1) - (now_m - self._last_live_req_mono)
                if wait_s > 0:
                    time.sleep(wait_s)
                self._last_live_req_mono = time.monotonic()
            if attempt_no > 1 and self.logger is not None:
                self.logger.emit(
                    level="WARNING",
                    category="GENERAL",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {label_ko} 통신 지연/오류 — 재시도 중 ({attempt_no}회차)",
                )
            token = self._get_token()
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
            if body_bytes is not None:
                headers["Content-Type"] = "application/json;charset=UTF-8"
            return self._to_attempt_outcome(
                RawHttpExchange(method=req.method, url=url, headers=headers, body_bytes=body_bytes)
            )

        res = execute_bounded_http(
            "READ",
            _attempt,
            refresh_auth_fn=self._invalidate_token,
        )
        sig = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(sig, []).append(res.attempt_logs)
        if res.status != "SUCCESS" or res.value is None:
            last_code = res.attempt_logs[-1].status_code if res.attempt_logs and res.attempt_logs[-1].status_code else 503
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(f"HTTP_{last_code}_{res.reason}")
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=(
                        f"[{self.account_code}] {label_ko} 조회 실패 — {cause_ko} "
                        f"(해당 구간은 다음 조회 시 자동 복구 대상에 기록했습니다.)"
                    ),
                    next_action_ko=next_ko,
                    details={
                        "stream": req.stream,
                        "http_status": last_code,
                        "reason": res.reason,
                        "auto_recoverable": auto_rec,
                        "response_snippet": (
                            res.value.body.decode("utf-8", errors="replace")[:240]
                            if isinstance(res.value, RawHttpResponse) and res.value.body
                            else ""
                        ),
                    },
                )
            return Response(status=int(last_code), body=b"{}", received_at=datetime.now(timezone.utc))
        raw: RawHttpResponse = res.value
        norm_body = _normalize_naver_empty_200(req.stream, raw.status, raw.body)
        if self.logger is not None:
            row_cnt = _count_response_rows(norm_body)
            cnt_txt = f" ({row_cnt}건)" if row_cnt is not None else ""
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=self.account_code,
                message_ko=f"[{self.account_code}] {label_ko} 페이지 수신 완료{cnt_txt}",
            )
        return Response(status=raw.status, body=norm_body, received_at=raw.received_at)

    def build_reader(self) -> NaverReads:
        return NaverReads(self.account_code, self._read_transport)

    def fetch_details(self, product_order_ids: Sequence[str]) -> ReadResult:
        return self.build_reader().details(list(product_order_ids))

    def fetch_orders(self, work_date: date, *, lookback_hours: int = 24) -> ReadResult:
        end_dt = datetime(work_date.year, work_date.month, work_date.day, 23, 59, 59, tzinfo=timezone.utc)
        start_dt = end_dt - timedelta(hours=max(1, min(24, lookback_hours)))
        return self.build_reader().conditional(start_dt, end_dt)

    def fetch_changed_orders(self, work_date: date, *, lookback_hours: int = 24) -> ReadResult:
        end_dt = datetime(work_date.year, work_date.month, work_date.day, 23, 59, 59, tzinfo=timezone.utc)
        start_dt = end_dt - timedelta(hours=max(1, min(24, lookback_hours)))
        return self.build_reader().changed(start_dt, end_dt)

    def _resolve_nv_window(
        self,
        work_date: date,
        *,
        checkpoint_iso: Optional[str],
        cutoff_kst: Optional[datetime],
        default_lookback_days: int,
        overlap_minutes: int = 5,
    ) -> tuple[datetime, datetime]:
        raw_end = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        end_dt = raw_end.replace(microsecond=(raw_end.microsecond // 1000) * 1000)
        cp_dt = _parse_iso_kst(checkpoint_iso)
        if cp_dt is not None and cp_dt <= end_dt:
            # F13: Never truncate a valid prior checkpoint to default_lookback_days (no silent gap).
            start_dt = cp_dt - timedelta(minutes=max(0, overlap_minutes))
        else:
            # R12-F03: If no checkpoint OR a corrupt future checkpoint (> end_dt) is present,
            # never shrink recovery to a 5-minute tail; re-query the required lookback window.
            start_dt = end_dt - timedelta(days=max(1, default_lookback_days))
        max_cap_start = end_dt - timedelta(days=MAX_LOOKBACK_DAYS)
        if start_dt < max_cap_start:
            start_dt = max_cap_start
        if start_dt >= end_dt:
            start_dt = end_dt - timedelta(minutes=max(1, overlap_minutes))
        return start_dt, end_dt

    def fetch_full_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 10,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """Full Naver read contract (§8, F13): independent per-stream checkpoints + failed ranges + pending discoveries."""
        pfr = pending_failed_ranges or {}
        changed_cp = (
            stream_checkpoints.get("NV_CHANGED")
            if stream_checkpoints is not None and "NV_CHANGED" in stream_checkpoints
            else checkpoint_iso
        )
        cond_cp = (
            stream_checkpoints.get("NV_CONDITIONAL")
            if stream_checkpoints is not None and "NV_CONDITIONAL" in stream_checkpoints
            else checkpoint_iso
        )
        ch_start, ch_end = self._resolve_nv_window(
            work_date,
            checkpoint_iso=changed_cp,
            cutoff_kst=cutoff_kst,
            default_lookback_days=lookback_days,
            overlap_minutes=overlap_minutes,
        )
        co_start, co_end = self._resolve_nv_window(
            work_date,
            checkpoint_iso=cond_cp,
            cutoff_kst=cutoff_kst,
            default_lookback_days=lookback_days,
            overlap_minutes=overlap_minutes,
        )
        ch_windows = _merge_nv_pending_windows(_split_24h_windows(ch_start, ch_end), pfr.get("NV_CHANGED"), max_end_dt=ch_end)
        co_windows = _merge_nv_pending_windows(_split_24h_windows(co_start, co_end), pfr.get("NV_CONDITIONAL"), max_end_dt=co_end)

        reader = self.build_reader()
        streams: list[tuple[str, ReadResult]] = []
        changed_ids: list[str] = []
        for w_start, w_end in ch_windows:
            rr = reader.changed(w_start, w_end)
            streams.append(("NV_CHANGED", rr))
            for s in rr.sources:
                if s.kind == "NV_PRODUCT_ORDER" and s.id and s.id not in changed_ids:
                    changed_ids.append(s.id)
        if pending_discovery_ids:
            for pid in pending_discovery_ids:
                pstr = str(pid).strip()
                if pstr and pstr not in changed_ids:
                    changed_ids.append(pstr)
        if changed_ids:
            streams.append(("NV_DETAILS", reader.details(changed_ids)))
        for w_start, w_end in co_windows:
            streams.append(("NV_CONDITIONAL", reader.conditional(w_start, w_end)))
        return streams

    def fetch_incremental_q_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """F13 Q/PRE_CLOSE read contract: recovers pending failed ranges (CHANGED & CONDITIONAL) + pending discoveries."""
        pfr = pending_failed_ranges or {}
        changed_cp = (
            stream_checkpoints.get("NV_CHANGED")
            if stream_checkpoints is not None and "NV_CHANGED" in stream_checkpoints
            else checkpoint_iso
        )
        start_dt, end_dt = self._resolve_nv_window(
            work_date,
            checkpoint_iso=changed_cp,
            cutoff_kst=cutoff_kst,
            default_lookback_days=lookback_days,
            overlap_minutes=overlap_minutes,
        )
        windows = _merge_nv_pending_windows(_split_24h_windows(start_dt, end_dt), pfr.get("NV_CHANGED"), max_end_dt=end_dt)
        reader = self.build_reader()
        streams: list[tuple[str, ReadResult]] = []
        changed_ids: list[str] = []
        for w_start, w_end in windows:
            rr = reader.changed(w_start, w_end)
            streams.append(("NV_CHANGED", rr))
            for s in rr.sources:
                if s.kind == "NV_PRODUCT_ORDER" and s.id and s.id not in changed_ids:
                    changed_ids.append(s.id)
        if pending_discovery_ids:
            for pid in pending_discovery_ids:
                pstr = str(pid).strip()
                if pstr and pstr not in changed_ids:
                    changed_ids.append(pstr)
        if changed_ids:
            streams.append(("NV_DETAILS", reader.details(changed_ids)))
        # F13: Recover ONLY unrecovered NV_CONDITIONAL failed chunks (do not re-query succeeded ranges)
        cond_pending_windows = _merge_nv_pending_windows([], pfr.get("NV_CONDITIONAL"))
        for w_start, w_end in cond_pending_windows:
            streams.append(("NV_CONDITIONAL", reader.conditional(w_start, w_end)))
        return streams

    def fetch_pre_close_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """F13 PRE_CLOSE read contract for Naver: recovers pending failed ranges & discoveries + CHANGED -> DETAILS."""
        return self.fetch_incremental_q_orders(
            work_date,
            lookback_days=lookback_days,
            checkpoint_iso=checkpoint_iso,
            stream_checkpoints=stream_checkpoints,
            pending_failed_ranges=pending_failed_ranges,
            pending_discovery_ids=pending_discovery_ids,
            cutoff_kst=cutoff_kst,
            overlap_minutes=overlap_minutes,
        )

    def fetch_pending_recovery_orders(
        self,
        work_date: date,
        *,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Recovery-only Naver read: replay ONLY unrecovered failed windows (CHANGED/CONDITIONAL) and pending discoveries."""
        pfr = pending_failed_ranges or {}
        max_end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        ch_windows = _merge_nv_pending_windows([], pfr.get("NV_CHANGED"), max_end_dt=max_end_dt)
        co_windows = _merge_nv_pending_windows([], pfr.get("NV_CONDITIONAL"), max_end_dt=max_end_dt)
        clean_pids = list(dict.fromkeys(str(x).strip() for x in (pending_discovery_ids or []) if str(x).strip()))
        if not ch_windows and not co_windows and not clean_pids:
            return []
        reader = self.build_reader()
        streams: list[tuple[str, ReadResult]] = []
        changed_ids: list[str] = []
        for w_start, w_end in ch_windows:
            rr = reader.changed(w_start, w_end)
            streams.append(("NV_CHANGED", rr))
            for s in rr.sources:
                if s.kind == "NV_PRODUCT_ORDER" and s.id and s.id not in changed_ids:
                    changed_ids.append(s.id)
        for pstr in clean_pids:
            if pstr not in changed_ids:
                changed_ids.append(pstr)
        if changed_ids:
            streams.append(("NV_DETAILS", reader.details(changed_ids)))
        for w_start, w_end in co_windows:
            streams.append(("NV_CONDITIONAL", reader.conditional(w_start, w_end)))
        return streams

    def _pace_live_mutation(self, min_interval_sec: float = 0.6) -> None:
        """Pace live Naver Commerce API mutation/reconcile calls under 2 req/sec (GW.RATE_LIMIT HTTP 429)."""
        if not getattr(self, '_is_live_transport', False):
            return  # Skip sleep when mock http_transport is injected in tests
        now = time.monotonic()
        last = getattr(self, "_last_live_mutation_ts", 0.0)
        wait_s = min_interval_sec - (now - last)
        if wait_s > 0:
            time.sleep(wait_s)
        self._last_live_mutation_ts = time.monotonic()

    def make_confirm_fn(self) -> Callable[[str, dict[str, Any]], ConfirmAttemptResult]:
        """Return CloseService-compatible confirm_fn calling Naver POST /product-orders/confirm."""
        def _confirm(delivery_key: str, payload: dict[str, Any]) -> ConfirmAttemptResult:
            self._guard_write_allowed("ORDER_CONFIRM")
            self._pace_live_mutation()
            token = self._get_token()
            url = f"{NV_API_HOST}/v1/pay-order/seller/product-orders/confirm"
            body_bytes = json.dumps({"productOrderIds": [delivery_key]}, ensure_ascii=False).encode("utf-8")
            ex = RawHttpExchange(
                method="POST",
                url=url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json;charset=UTF-8",
                    "Accept": "application/json",
                },
                body_bytes=body_bytes,
            )
            res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
            if res.status == "SUCCESS":
                outcome, detail = _parse_naver_mutation_response(
                    res.value, delivery_key, success_outcome="CONFIRMED", ok_detail="NV_CONFIRM_OK"
                )
                return ConfirmAttemptResult(outcome, detail=detail)
            if "HTTP_5" in res.reason or res.value is None:
                return ConfirmAttemptResult("UNKNOWN", detail=res.reason)
            return ConfirmAttemptResult("FAILED", detail=res.reason)

        return _confirm

    def make_confirm_reconcile_fn(self) -> Callable[[str], Optional[bool]]:
        """DETAILS POST 3-state reconcile (F10/C14): True=applied, False=verified not applied, None=unverifiable."""
        def _reconcile(delivery_key: str) -> Optional[bool]:
            self._pace_live_mutation()
            rr = self.build_reader().details([delivery_key])
            for att in rr.attempts:
                if att.response is None or att.response.status != 200:
                    continue
                try:
                    items = json.loads(att.response.body.decode("utf-8")).get("data", [])
                except Exception:
                    continue
                if not isinstance(items, list):
                    continue
                for row in items:
                    po = row.get("productOrder", row) if isinstance(row, dict) else {}
                    if str(po.get("productOrderId", "")) != delivery_key:
                        continue
                    place_st = str(po.get("placeOrderStatus") or "").upper()
                    po_st = str(po.get("productOrderStatus") or "").upper()
                    if place_st == "OK" or po_st in ("PRODUCT_PREPARE", "DELIVERING", "DELIVERED"):
                        return True
                    if place_st == "NOT_YET" or po_st == "PAYED":
                        return False
            return None

        return _reconcile

    def make_invoice_register_fn(self) -> Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult]:
        """Return InvoiceService-compatible register_fn calling Naver POST /product-orders/dispatch."""
        def _register(delivery_key: str, rep_tracking: str, payload: dict[str, Any]) -> InvoiceRegisterAttemptResult:
            self._guard_write_allowed("INVOICE_REGISTER")
            self._pace_live_mutation()
            token = self._get_token()
            url = f"{NV_API_HOST}/v1/pay-order/seller/product-orders/dispatch"
            dispatch_dt = datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="milliseconds")
            body_obj = {
                "dispatchProductOrders": [
                    {
                        "productOrderId": delivery_key,
                        "deliveryMethod": "DELIVERY",
                        "deliveryCompanyCode": self.delivery_company_code,
                        "trackingNumber": rep_tracking,
                        "dispatchDate": dispatch_dt,
                    }
                ]
            }
            body_bytes = json.dumps(body_obj, ensure_ascii=False).encode("utf-8")
            ex = RawHttpExchange(
                method="POST",
                url=url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json;charset=UTF-8",
                    "Accept": "application/json",
                },
                body_bytes=body_bytes,
            )
            res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
            if res.status == "SUCCESS":
                outcome, detail = _parse_naver_mutation_response(
                    res.value, delivery_key, success_outcome="REGISTERED", ok_detail="NV_DISPATCH_OK"
                )
                return InvoiceRegisterAttemptResult(outcome, detail=detail)
            if "HTTP_5" in res.reason or res.value is None:
                return InvoiceRegisterAttemptResult("UNKNOWN", detail=res.reason)
            return InvoiceRegisterAttemptResult("FAILED", detail=res.reason)

        return _register

    def make_invoice_reconcile_fn(self) -> Callable[[str, str], InvoiceReconcileOutcome]:
        """DETAILS POST (read-only) reconcile distinguishing our invoice vs manual dispatch (C14)."""
        def _reconcile(delivery_key: str, expected_tracking: str) -> InvoiceReconcileOutcome:
            rr = self.build_reader().details([delivery_key])
            for att in rr.attempts:
                if att.response is None or att.response.status != 200:
                    continue
                try:
                    items = json.loads(att.response.body.decode("utf-8")).get("data", [])
                except Exception:
                    continue
                for row in items:
                    if not isinstance(row, dict):
                        continue
                    po = row.get("productOrder", row)
                    deliv = row.get("delivery", {}) or {}
                    if str(po.get("productOrderId", "")) != delivery_key:
                        continue
                    remote_track = str(deliv.get("trackingNumber") or po.get("trackingNumber") or "").strip()
                    if not remote_track:
                        return InvoiceReconcileOutcome("NOT_REGISTERED")
                    if remote_track == expected_tracking:
                        return InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=remote_track)
                    return InvoiceReconcileOutcome("EXTERNAL_MANUAL_DISPATCH", remote_tracking_no=remote_track)
            return InvoiceReconcileOutcome("UNVERIFIABLE", detail="NV_RECONCILE_READ_UNVERIFIABLE")

        return _reconcile


# ============================================================================
# 11st (ST) Open API Adapter — Phase 2 Full Read, Claim, Write & Reconcile
# ============================================================================

# Official 11st ordPrdStat codes (docs/reference/api/11st/02_order.md ST-02-26)
_ST_STATUS_MAP: dict[str, str] = {
    "101": "PAYMENT_WAITING",   # 주문완료
    "102": "PAYMENT_WAITING",   # 입금대기
    "103": "PAYMENT_WAITING",   # 예약대기
    "200": "PAYMENT_WAITING",   # 배송지입력대기
    "201": "PAYMENT_WAITING",   # 예약결제완료
    "202": "PAYED",             # 결제완료
    "301": "PREPARING",         # 발주확인 (배송준비중)
    "401": "DELIVERING",        # 발송완료 (배송중)
    "501": "DELIVERED",         # 배송완료
    "601": "CLAIM_REQUEST",     # 클레임진행중 (보류)
    "701": "CANCEL_REQUEST",    # 취소처리중 (보류)
    "801": "REAPPROVAL_WAITING",  # 재승인대기중 (보류)
    "901": "PURCHASE_DECIDED",  # 수취확인 (구매확정)
    "A01": "RETURNED",          # 반품완료
    "B01": "CANCELED",          # 주문취소
    "C01": "CANCELED",          # 수취확인후주문취소
}

_ST_HANJIN_COMPANY_CODE = "00011"  # Official 11st dlvEtprsCd for 한진택배 (ST-02-14)

# (stream_name, endpoint_slug, claim_family, receipt_status, claim_stage)
_ST_CLAIM_STREAM_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    ("ST_CLAIM_CANCEL_REQ", "cancelorders", "CANCEL", "CANCEL_REQUEST", "REQ"),
    ("ST_CLAIM_CANCEL_DONE", "canceledorders", "CANCEL", "CANCELED", "DONE"),
    ("ST_CLAIM_CANCEL_WITHDRAW", "withdrawcanceledorders", "CANCEL", "CANCEL_WITHDRAWN", "WITHDRAW"),
    ("ST_CLAIM_RETURN_REQ", "returnorders", "RETURN", "RETURN_REQUEST", "REQ"),
    ("ST_CLAIM_RETURN_DONE", "returnedorders", "RETURN", "RETURNS_COMPLETED", "DONE"),
    ("ST_CLAIM_RETURN_WITHDRAW", "retractretorders", "RETURN", "RETURN_WITHDRAWN", "WITHDRAW"),
    ("ST_CLAIM_EXCHANGE_REQ", "exchangeorders", "EXCHANGE", "EXCHANGE_REQUEST", "REQ"),
    ("ST_CLAIM_EXCHANGE_DONE", "exchangedorders", "EXCHANGE", "EXCHANGE_DONE", "DONE"),
    ("ST_CLAIM_EXCHANGE_WITHDRAW", "retractexcorders", "EXCHANGE", "EXCHANGE_WITHDRAWN", "WITHDRAW"),
)
_ST_CLAIM_SPEC_BY_STREAM: dict[str, tuple[str, str, str, str]] = {
    sname: (slug, fam, status, stage) for sname, slug, fam, status, stage in _ST_CLAIM_STREAM_SPECS
}
_ST_ORDER_STREAM_SPECS: dict[str, tuple[str, str]] = {
    "ST_COMPLETE": ("complete", "PAYED"),
    "ST_PACKAGING": ("packaging", "PREPARING"),
    "ST_DLVCOMPLETED": ("dlvcompleted", "DELIVERED"),
}

_XML_DECL_ENCODING_RE = re.compile(r"(<\?xml[^>]*?)\s+encoding\s*=\s*['\"][^'\"]+['\"]", re.IGNORECASE)
_XML_UNBOUND_PREFIX_RE = re.compile(r"<(/?)[A-Za-z_][A-Za-z0-9_.-]*:")
_CHARSET_RE = re.compile(r"charset\s*=\s*([A-Za-z0-9_\-]+)", re.IGNORECASE)


def _parse_11st_xml_root(raw: bytes, headers: dict[str, str]) -> Optional[ET.Element]:
    """Decode and parse 11st XML, tolerating unbound namespace prefixes seen in 11st docs/responses."""
    xml_text = _decode_11st_xml_bytes(raw, headers)
    xml_text_clean = _XML_DECL_ENCODING_RE.sub(r"\1", xml_text, count=1)
    try:
        return ET.fromstring(xml_text_clean)
    except ET.ParseError as exc:
        if "unbound prefix" in str(exc).lower():
            try:
                stripped = _XML_UNBOUND_PREFIX_RE.sub(r"<\1", xml_text_clean)
                return ET.fromstring(stripped)
            except Exception:
                return None
        return None
    except Exception:
        return None


def _split_7d_windows(start_dt: datetime, end_dt: datetime) -> list[tuple[datetime, datetime]]:
    """Split [start_dt, end_dt] into <=7d chunks for 11st Open API endpoints."""
    if end_dt <= start_dt:
        start_dt = end_dt - timedelta(minutes=5)
    windows: list[tuple[datetime, datetime]] = []
    cur = start_dt
    step = timedelta(days=7)
    while cur < end_dt:
        nxt = min(cur + step, end_dt)
        windows.append((cur, nxt))
        cur = nxt
    return windows


def _merge_st_pending_windows(
    base_windows: list[tuple[datetime, datetime]],
    pending_ranges: Optional[Sequence[dict[str, str]]],
    *,
    max_end_dt: Optional[datetime] = None,
) -> list[tuple[datetime, datetime]]:
    """F13: Prepend exact unrecovered failed 11st windows not already covered by base_windows."""
    if not pending_ranges:
        return base_windows
    extra: list[tuple[datetime, datetime]] = []
    for rng in pending_ranges:
        if not isinstance(rng, dict):
            continue
        ps = _parse_iso_kst(rng.get("start"))
        pe = _parse_iso_kst(rng.get("end"))
        if ps is None or pe is None or pe <= ps:
            continue
        if max_end_dt is not None:
            if ps >= max_end_dt:
                continue
            if pe > max_end_dt:
                pe = max_end_dt
        for ws, we in _split_7d_windows(ps, pe):
            covered = any(bs <= ws and we <= be for bs, be in base_windows) or any(
                es <= ws and we <= ee for es, ee in extra
            )
            if not covered:
                extra.append((ws, we))
    extra.sort(key=lambda w: (w[0], w[1]))
    return extra + base_windows


def _decode_11st_xml_bytes(raw: bytes, headers: dict[str, str]) -> str:
    """Decode 11st Open API XML response (typically EUC-KR / CP949)."""
    ct = ""
    for k, v in (headers or {}).items():
        if str(k).lower() == "content-type":
            ct = str(v)
            break
    encodings: list[str] = []
    m = _CHARSET_RE.search(ct)
    if m:
        cs = m.group(1).lower()
        if cs in ("euc-kr", "euckr", "ks_c_5601-1987"):
            encodings.extend(["cp949", "euc-kr"])
        else:
            encodings.append(cs)
    for fallback in ("cp949", "euc-kr", "utf-8"):
        if fallback not in encodings:
            encodings.append(fallback)
    for enc in encodings:
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("cp949", errors="replace")


def _strip_xml_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _parse_11st_kst_timestamp(val: Optional[str]) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if "T" in s and ("+" in s or s.endswith("Z")):
        return s
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y%m%d%H%M%S", "%Y%m%d%H%M"):
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=KST)
            return dt.isoformat()
        except ValueError:
            continue
    return s


def _safe_int(val: Optional[str], default: int = 0) -> int:
    try:
        return int(str(val or "").strip())
    except Exception:
        return default


def _clean_11st_null(val: Optional[str]) -> str:
    """Normalize empty and literal 'null' values observed in live 11st XML responses."""
    s = (val or "").strip()
    return "" if s.lower() == "null" else s


def _is_11st_empty_result(rcode: str, rtext: str) -> bool:
    """Recognize valid empty 11st list responses (ordservices '0' and live claimservice '-1' + exact empty message, F-11)."""
    code = (rcode or "").strip()
    if code == "0":
        return True
    if code == "-1":
        txt = (rtext or "").strip().rstrip(". ")
        if txt in ("해당 건이 없습니다", "조회된 결과가 없습니다"):
            return True
    return False


def _is_plausible_tracking_no(track: str, *, require_hanjin: bool = False) -> bool:
    """F-02: Validate tracking number format before accepting remote invoice reconciliation."""
    s = (track or "").strip()
    if not s or not s.isascii():
        return False
    if require_hanjin:
        return s.isdigit() and len(s) in (10, 12)
    # External manual dispatch on another carrier: alphanumeric/digits >= 8 chars with at least 6 digits
    return len(s) >= 8 and s.isalnum() and sum(ch.isdigit() for ch in s) >= 6


def _is_explicit_client_4xx(reason: str) -> bool:
    r = str(reason or "").upper()
    return any(
        tok in r
        for tok in (
            "TERMINAL_HTTP_400",
            "TERMINAL_HTTP_403",
            "HTTP_401_AUTH_EXHAUSTED",
            "HTTP_400",
            "HTTP_403",
            "HTTP_404",
        )
    )


_ST_CONFIRM_DEFINITE_FAIL_CODES: frozenset[str] = frozenset({"-3210", "-3211", "-3214", "-3215"})
_ST_DISPATCH_DEFINITE_FAIL_CODES: frozenset[str] = frozenset({"-3301", "-3306", "-3307", "-3320", "-3215"})
_ST_HOLD_LINE_STATUSES: frozenset[str] = frozenset({"CLAIM_REQUEST", "CANCEL_REQUEST", "REAPPROVAL_WAITING"})
_ST_OPEN_PACK_STATUSES: frozenset[str] = frozenset({"PAYED", "PREPARING"})
_ST_INCOMPATIBLE_WITH_OPEN_STATUSES: frozenset[str] = frozenset(
    {"PAYMENT_WAITING", "DELIVERING", "DELIVERED", "PURCHASE_DECIDED"}
)


def _aggregate_st_shipment_status(line_statuses: Sequence[str], fallback: str) -> str:
    """Safety-first status aggregation across lines sharing (ordNo, dlvNo) (F-07)."""
    clean = [str(s or "").strip().upper() for s in line_statuses if str(s or "").strip()]
    if not clean:
        return fallback
    for st in clean:
        if st.startswith("UNKNOWN_STAT_"):
            return st
    for hold_st in ("CLAIM_REQUEST", "CANCEL_REQUEST", "REAPPROVAL_WAITING"):
        if hold_st in clean:
            return hold_st
    if all(s == "CANCELED" for s in clean):
        return "CANCELED"
    if all(s == "RETURNED" for s in clean):
        return "RETURNED"
    if all(s in ("CANCELED", "RETURNED") for s in clean):
        return "CANCELED"
    # F-07: Never mix open packing statuses (PAYED/PREPARING) with unpaid or already-shipped/delivered lines!
    has_open = any(s in _ST_OPEN_PACK_STATUSES for s in clean)
    has_incompat = any(s in _ST_INCOMPATIBLE_WITH_OPEN_STATUSES for s in clean)
    if has_open and has_incompat:
        return "MIXED_STATUS_HOLD"
    for open_st in ("PAYED", "PREPARING", "DELIVERING", "DELIVERED", "PURCHASE_DECIDED", "PAYMENT_WAITING"):
        if open_st in clean:
            return open_st
    return clean[0]


def _parse_11st_orders_xml(
    raw: bytes,
    headers: dict[str, str],
    *,
    default_status: str = "PAYED",
    partial_fields_only: bool = False,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Parse 11st Open API XML into normalized shipment dicts grouped by (ordNo, dlvNo).

    Preserves `sellerStockCd` and `sellerPrdCd` verbatim without `.strip()` (M02/M03).
    Uses unified `sequenceNo = f"{ordPrdSeq}:{prdNo}"` across both full and partial endpoints
    so add-on items never duplicate on `orderlistalladdr` merges (F-06).
    When `partial_fields_only=True`, never emits empty SKU tags or partial receiver defaults.
    """
    if not raw or not raw.strip():
        return [], ["EMPTY_RESPONSE_BODY"], {}
    root = _parse_11st_xml_root(raw, headers)
    if root is None:
        return [], ["XML_PARSE_ERROR"], {}
    if _strip_xml_tag(root.tag).lower() != "orders":
        return [], ["INVALID_XML_ROOT"], {}

    meta: dict[str, Any] = {}
    order_elems: list[ET.Element] = []
    for child in list(root):
        cname = _strip_xml_tag(child.tag)
        if cname == "order":
            order_elems.append(child)
        elif cname in ("result_code", "resultCode", "result_text", "resultMessage"):
            meta[cname] = (child.text or "").strip()

    if not order_elems:
        rcode = meta.get("result_code", meta.get("resultCode", ""))
        rtext = meta.get("result_text", meta.get("resultMessage", ""))
        if rcode and not _is_11st_empty_result(rcode, rtext):
            return [], [f"API_11ST_ERROR:{rcode}"], meta
        return [], [], meta

    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    group_statuses: dict[tuple[str, str], list[str]] = {}
    group_order: list[tuple[str, str]] = []

    for el in order_elems:
        raw_fields: dict[str, str] = {}
        for sub in list(el):
            sname = _strip_xml_tag(sub.tag)
            raw_fields[sname] = "" if sub.text is None else sub.text

        ord_no = raw_fields.get("ordNo", "").strip()
        if not ord_no:
            continue
        ord_prd_seq = raw_fields.get("ordPrdSeq", "").strip() or "1"
        add_prd_no = _clean_11st_null(raw_fields.get("addPrdNo")) or "0"
        add_prd_yn = _clean_11st_null(raw_fields.get("addPrdYn")) or "N"
        dlv_no = raw_fields.get("dlvNo", "").strip() or f"{ord_no}-{ord_prd_seq}"
        prd_no = raw_fields.get("prdNo", "").strip()

        ord_prd_stat = raw_fields.get("ordPrdStat", "").strip()
        # F-07: Unknown ordPrdStat codes MUST NOT silently fall back to PAYED!
        if ord_prd_stat:
            norm_status = _ST_STATUS_MAP.get(ord_prd_stat, f"UNKNOWN_STAT_{ord_prd_stat}")
        else:
            norm_status = default_status

        seq_key = f"{ord_prd_seq}:{prd_no}" if prd_no else ord_prd_seq
        item_dict: dict[str, Any] = {
            "sequenceNo": seq_key,
            "ordNo": ord_no,
            "ordPrdSeq": ord_prd_seq,
        }
        if norm_status:
            item_dict["status"] = norm_status
        if ord_prd_stat:
            item_dict["ordPrdStat"] = ord_prd_stat
        if "prdNo" in raw_fields or not partial_fields_only:
            item_dict["prdNo"] = prd_no
        if "prdNm" in raw_fields or not partial_fields_only:
            prd_nm = raw_fields.get("prdNm", "").strip()
            item_dict["productName"] = prd_nm
            item_dict["sellerProductName"] = prd_nm
        if "ordQty" in raw_fields or not partial_fields_only:
            qty = _safe_int(raw_fields.get("ordQty"), 0)
            item_dict["shippingCount"] = qty
            item_dict["quantity"] = qty
        if "ordCnQty" in raw_fields:
            item_dict["ordCnQty"] = _safe_int(raw_fields.get("ordCnQty"), 0)

        # M02/M03: preserve exact raw SKU strings without `.strip()`.
        # Live probe confirmed `orderlistalladdr` returns empty `<sellerStockCd/>`, so in
        # partial mode NEVER emit empty SKU keys that would overwrite existing values.
        raw_stock = raw_fields.get("sellerStockCd", "")
        raw_prd_cd = raw_fields.get("sellerPrdCd", "")
        if not partial_fields_only:
            item_dict["sellerStockCd"] = raw_stock
            item_dict["sellerPrdCd"] = raw_prd_cd
        else:
            if raw_stock != "":
                item_dict["sellerStockCd"] = raw_stock
            if raw_prd_cd != "":
                item_dict["sellerPrdCd"] = raw_prd_cd

        opt_nm = raw_fields.get("slctPrdOptNm", "").strip()
        if not partial_fields_only:
            item_dict.update(
                {
                    "sellerProductItemName": opt_nm,
                    "prdStckNo": raw_fields.get("prdStckNo", "").strip(),
                    "addPrdYn": add_prd_yn,
                    "addPrdNo": add_prd_no,
                    "selPrc": _safe_int(raw_fields.get("selPrc"), 0),
                    "ordAmt": _safe_int(raw_fields.get("ordAmt"), 0),
                    "ordPayAmt": _safe_int(raw_fields.get("ordPayAmt"), 0),
                    "ordPayAmtPerSeq": _safe_int(raw_fields.get("ordPayAmtPerSeq"), 0),
                }
            )
        else:
            if "slctPrdOptNm" in raw_fields and opt_nm:
                item_dict["sellerProductItemName"] = opt_nm
            if "prdStckNo" in raw_fields and raw_fields.get("prdStckNo", "").strip():
                item_dict["prdStckNo"] = raw_fields.get("prdStckNo", "").strip()
            if "addPrdYn" in raw_fields:
                item_dict["addPrdYn"] = add_prd_yn
            if "addPrdNo" in raw_fields:
                item_dict["addPrdNo"] = add_prd_no

        gkey = (ord_no, dlv_no)
        group_statuses.setdefault(gkey, []).append(norm_status)
        if gkey not in grouped:
            rcvr_prtbl = _clean_11st_null(raw_fields.get("rcvrPrtblNo"))
            rcvr_tlphn = _clean_11st_null(raw_fields.get("rcvrTlphn"))
            ord_prtbl = _clean_11st_null(raw_fields.get("ordPrtblTel"))
            ord_tlphn = _clean_11st_null(raw_fields.get("ordTlphnNo"))
            shp_dict: dict[str, Any] = {
                "orderId": ord_no,
                "shipmentBoxId": dlv_no,
                "dlvNo": dlv_no,
                "status": norm_status,
                "ordPrdStat": ord_prd_stat,
                "orderItems": [item_dict],
            }
            if "ordPrdStatNm" in raw_fields:
                shp_dict["ordPrdStatNm"] = raw_fields.get("ordPrdStatNm", "").strip()
            if "sndEndDt" in raw_fields:
                shp_dict["sndEndDt"] = _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("sndEndDt")))

            if not partial_fields_only:
                shp_dict["receiver"] = {
                    "name": _clean_11st_null(raw_fields.get("rcvrNm")),
                    "safeNumber": rcvr_prtbl,
                    "receiverNumber": rcvr_prtbl or rcvr_tlphn,
                    "tel2": rcvr_tlphn if (rcvr_tlphn and rcvr_tlphn != rcvr_prtbl) else "",
                    "postCode": _clean_11st_null(raw_fields.get("rcvrMailNo")),
                    "addr1": _clean_11st_null(raw_fields.get("rcvrBaseAddr")),
                    "addr2": _clean_11st_null(raw_fields.get("rcvrDtlsAddr")),
                }
            elif all(_clean_11st_null(raw_fields.get(k)) for k in ("rcvrNm", "rcvrBaseAddr", "rcvrPrtblNo", "rcvrDtlsAddr", "rcvrMailNo")):
                # F-06 / R3-07: Only emit receiver in partial mode when ALL address/contact fields are non-empty,
                # so atomic receiver replacement NEVER erases existing addr2 or postCode on truncated responses!
                rcvr_obj: dict[str, str] = {
                    "name": _clean_11st_null(raw_fields.get("rcvrNm")),
                    "safeNumber": rcvr_prtbl,
                    "receiverNumber": rcvr_prtbl or rcvr_tlphn,
                    "addr1": _clean_11st_null(raw_fields.get("rcvrBaseAddr")),
                    "addr2": _clean_11st_null(raw_fields.get("rcvrDtlsAddr")),
                    "postCode": _clean_11st_null(raw_fields.get("rcvrMailNo")),
                }
                if _clean_11st_null(raw_fields.get("rcvrTlphn")):
                    rcvr_obj["tel2"] = rcvr_tlphn if (rcvr_tlphn and rcvr_tlphn != rcvr_prtbl) else ""
                shp_dict["receiver"] = rcvr_obj

            if not partial_fields_only or all(k in raw_fields for k in ("ordNm", "ordPrtblTel")):
                shp_dict["orderer"] = {
                    "name": _clean_11st_null(raw_fields.get("ordNm")),
                    "ordererNumber": ord_prtbl or ord_tlphn,
                    "tel": ord_tlphn,
                }
            if not partial_fields_only or "ordDt" in raw_fields:
                shp_dict["orderedAt"] = _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("ordDt")))
            if not partial_fields_only or "ordStlEndDt" in raw_fields:
                shp_dict["paidAt"] = _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("ordStlEndDt")))
            if not partial_fields_only:
                # Populate monotonic progression timestamp so 501/401/301 strictly outrank 202 paidAt
                prog_ts = (
                    _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("dlvEndDt")))
                    or _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("pocnfrmDt")))
                    or _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("sndEndDt")))
                    or _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("plcodrCnfDt")))
                )
                if prog_ts:
                    shp_dict["updatedAt"] = prog_ts
            if not partial_fields_only or "dlvSndDue" in raw_fields:
                shp_dict["dlvSndDue"] = _parse_11st_kst_timestamp(_clean_11st_null(raw_fields.get("dlvSndDue")))
            if not partial_fields_only or "ordDlvReqCont" in raw_fields:
                shp_dict["parcelPrintMessage"] = _clean_11st_null(raw_fields.get("ordDlvReqCont"))
            if not partial_fields_only or "invcNo" in raw_fields:
                shp_dict["invoiceNumber"] = _clean_11st_null(raw_fields.get("invcNo"))
            if not partial_fields_only or "dlvEtprsCd" in raw_fields:
                shp_dict["dlvEtprsCd"] = _clean_11st_null(raw_fields.get("dlvEtprsCd"))
            if not partial_fields_only or "dlvMthdCd" in raw_fields:
                shp_dict["dlvMthdCd"] = _clean_11st_null(raw_fields.get("dlvMthdCd"))
            if not partial_fields_only or "bndlDlvYN" in raw_fields:
                shp_dict["bndlDlvYN"] = _clean_11st_null(raw_fields.get("bndlDlvYN"))
            if not partial_fields_only or "bndlDlvSeq" in raw_fields:
                shp_dict["bndlDlvSeq"] = _clean_11st_null(raw_fields.get("bndlDlvSeq"))
            grouped[gkey] = shp_dict
            group_order.append(gkey)
        else:
            existing_items = grouped[gkey]["orderItems"]
            if not any(it.get("sequenceNo") == item_dict["sequenceNo"] for it in existing_items):
                existing_items.append(item_dict)
            # F-07: Recompute shipment-level status safely across mixed line statuses
            grouped[gkey]["status"] = _aggregate_st_shipment_status(group_statuses[gkey], default_status)

    shipments = [grouped[k] for k in group_order]
    return shipments, [], meta


def _parse_11st_claims_xml(
    raw: bytes,
    headers: dict[str, str],
    *,
    claim_family: str,
    receipt_status: str,
    claim_stage: str,
) -> tuple[list[dict[str, Any]], list[str], dict[str, Any]]:
    """Parse 11st claimservice XML into order-attributed claim dicts (no top-level shipmentBoxId).

    Live 11st claimservice returns `result_code=-1` with `result_text='해당 건이 없습니다.'`
    on empty windows — recognized cleanly via `_is_11st_empty_result`.
    """
    if not raw or not raw.strip():
        return [], ["EMPTY_RESPONSE_BODY"], {}
    root = _parse_11st_xml_root(raw, headers)
    if root is None:
        return [], ["XML_PARSE_ERROR"], {}
    if _strip_xml_tag(root.tag).lower() != "orders":
        return [], ["INVALID_XML_ROOT"], {}

    meta: dict[str, Any] = {}
    order_elems: list[ET.Element] = []
    for child in list(root):
        cname = _strip_xml_tag(child.tag)
        if cname == "order":
            order_elems.append(child)
        elif cname in ("result_code", "resultCode", "result_text", "resultMessage"):
            meta[cname] = (child.text or "").strip()

    if not order_elems:
        rcode = meta.get("result_code", meta.get("resultCode", ""))
        rtext = meta.get("result_text", meta.get("resultMessage", ""))
        if rcode and not _is_11st_empty_result(rcode, rtext):
            return [], [f"API_11ST_ERROR:{rcode}"], meta
        return [], [], meta

    claims: list[dict[str, Any]] = []
    for idx, el in enumerate(order_elems):
        rf: dict[str, str] = {}
        for sub in list(el):
            rf[_strip_xml_tag(sub.tag)] = "" if sub.text is None else sub.text

        ord_no = rf.get("ordNo", "").strip()
        if not ord_no:
            continue
        ord_prd_seq = rf.get("ordPrdSeq", "").strip() or "1"
        dlv_no = _clean_11st_null(rf.get("dlvNo"))
        prd_no = rf.get("prdNo", "").strip()
        claim_seq = (
            rf.get("ordPrdCnSeq", "").strip()
            or rf.get("clmReqSeq", "").strip()
            or f"{ord_no}:{ord_prd_seq}:{idx}"
        )
        qty = _safe_int(rf.get("ordCnQty") or rf.get("clmReqQty"), 0)
        # F-16 + live probe: canceledorders provides cnTrtEndDt/ordCnReqDt; returnedorders provides trtEndDt/reqDt
        obs_ts = _parse_11st_kst_timestamp(
            _clean_11st_null(rf.get("cnTrtEndDt"))
            or _clean_11st_null(rf.get("trtEndDt"))
            or _clean_11st_null(rf.get("ordCnReqDt"))
            or _clean_11st_null(rf.get("createDt"))
            or _clean_11st_null(rf.get("reqDt"))
        )
        receipt_id = f"ST-{claim_family}-{claim_stage}-{claim_seq}"
        return_item: dict[str, Any] = {
            "ordPrdSeq": ord_prd_seq,
            "prdNo": prd_no,
            "cancelCount": qty,
        }
        if dlv_no:
            return_item["shipmentBoxId"] = dlv_no
        claims.append(
            {
                "orderId": ord_no,
                "receiptId": receipt_id,
                "receiptType": claim_family,
                "receiptStatus": receipt_status,
                "claimFamily": claim_family,
                "claimStage": claim_stage,
                "claimSeq": claim_seq,
                "claimDlvNo": dlv_no,
                "ordPrdSeq": ord_prd_seq,
                "claimReason": (rf.get("ordCnDtlsRsn") or rf.get("clmReqCont") or "").strip(),
                "claimReasonCode": (rf.get("ordCnRsnCd") or rf.get("clmReqRsn") or "").strip(),
                "claimStatCode": (rf.get("ordCnStatCd") or rf.get("clmStat") or "").strip(),
                "updatedAt": obs_ts,
                "returnItems": [return_item],
            }
        )
    return claims, [], meta


def _parse_11st_result_order_xml(raw: Optional[RawHttpResponse]) -> tuple[Optional[str], str]:
    """Parse `<ResultOrder><result_code>/<result_text>` XML from 11st mutation endpoints.

    Returns (result_code_str_or_None, result_text). None means empty, invalid root, or unparseable XML.
    """
    if raw is None or not raw.body or not raw.body.strip():
        return None, "ST_EMPTY_RESPONSE"
    root = _parse_11st_xml_root(raw.body, dict(raw.headers or {}))
    if root is None:
        return None, "ST_INVALID_XML_BODY"
    # F-11: Official 11st write endpoints (reqpackaging, reqdelivery) strictly return <ResultOrder>.
    # Reject <orders> (empty read responses) so a read response can NEVER be mistaken for write success.
    if _strip_xml_tag(root.tag).lower() != "resultorder":
        return None, "ST_INVALID_XML_ROOT"

    code_val: Optional[str] = None
    text_val = ""
    for el in root.iter():
        tag = _strip_xml_tag(el.tag)
        if tag in ("result_code", "resultCode") and code_val is None:
            v = (el.text or "").strip()
            code_val = v if v else None
        elif tag in ("result_text", "resultMessage") and not text_val:
            text_val = (el.text or "").strip()
    return code_val, text_val


def _parse_11st_order_status_rows(raw: Optional[RawHttpResponse]) -> tuple[list[dict[str, str]], list[str]]:
    """Parse `orderlistalladdr/[ordNo]` XML rows for exact 3-state GET reconciliation (ST-02-26)."""
    if raw is None or not raw.body or not raw.body.strip():
        return [], ["EMPTY_RESPONSE_BODY"]
    root = _parse_11st_xml_root(raw.body, dict(raw.headers or {}))
    if root is None:
        return [], ["XML_PARSE_ERROR"]
    if _strip_xml_tag(root.tag).lower() != "orders":
        return [], ["INVALID_XML_ROOT"]

    rows: list[dict[str, str]] = []
    rcode = ""
    rtext = ""
    for child in list(root):
        cname = _strip_xml_tag(child.tag)
        if cname == "order":
            rf: dict[str, str] = {}
            for sub in list(child):
                rf[_strip_xml_tag(sub.tag)] = (sub.text or "").strip()
            rows.append(rf)
        elif cname in ("result_code", "resultCode"):
            rcode = (child.text or "").strip()
        elif cname in ("result_text", "resultMessage"):
            rtext = (child.text or "").strip()

    if not rows and rcode and not _is_11st_empty_result(rcode, rtext):
        return [], [f"API_11ST_ERROR:{rcode}"]
    return rows, []


def _normalize_st_carrier_code(code: Optional[str]) -> str:
    raw = (code or "").strip()
    if not raw or raw.upper() == "HANJIN":
        return _ST_HANJIN_COMPANY_CODE
    return raw


@dataclass(frozen=True)
class ElevenStCredentials:
    api_key: str = field(repr=False)
    api_host: str = ST_API_HOST


class ElevenStChannelAdapter:
    """11st (ST) Open API Adapter — Phase 2 Full Read, Claim, Write & GET Reconcile.

    Official endpoints (docs/reference/api/11st/):
    - Orders: `complete` (ST-02-04/01), `packaging` (ST-02-08), `dlvcompleted` (ST-02-20)
    - Claims: `cancelorders`/`canceledorders`/`withdrawcanceledorders`,
              `returnorders`/`returnedorders`/`retractretorders`,
              `exchangeorders`/`exchangedorders`/`retractexcorders`
    - Confirm (write, GET): `reqpackaging/{ordNo}/{ordPrdSeq}/{addPrdYn}/{addPrdNo}/{dlvNo}` (ST-02-07)
    - Dispatch (write, GET): `reqdelivery/{sendDt}/{dlvMthdCd}/{dlvEtprsCd}/{invcNo}/{dlvNo}` (ST-02-14, Hanjin=`00011`)
    - 3-state GET Reconcile: `orderlistalladdr/{ordNo}` (ST-02-26)
    - Hard O10 guard: `allow_live_writes=False` blocks live network mutations with `LiveWriteNotApprovedError`.
    """

    def __init__(
        self,
        account_code: str,
        credentials: ElevenStCredentials,
        *,
        http_sender: Optional[HttpSender] = None,
        allow_live_writes: bool = False,
        delivery_company_code: str = _ST_HANJIN_COMPANY_CODE,
        sleep_fn: Callable[[float], None] = time.sleep,
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.account_code = account_code
        self.channel_prefix = "ST"
        self.credentials = credentials
        self._is_live_transport = http_sender is None
        self._sender: HttpSender = http_sender or _stdlib_http_sender()
        self.allow_live_writes = allow_live_writes
        self.delivery_company_code = _normalize_st_carrier_code(delivery_company_code)
        self._sleep = sleep_fn
        self.logger: Optional[WorkLogger] = logger
        self._http_traces: dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]] = {}
        self._dlv_meta_cache: dict[str, dict[str, Any]] = {}
        self._last_live_mutation_ts: float = 0.0

    def _guard_write_allowed(self, operation: str) -> None:
        # F-08: Enforce O10 write guard unconditionally whenever allow_live_writes=False,
        # even if a custom http_sender wrapper is supplied.
        if not self.allow_live_writes:
            raise LiveWriteNotApprovedError(
                f"O10_LIVE_WRITE_BLOCKED:{self.account_code}:{operation} (allow_live_writes=False)"
            )

    def _pace_live_mutation(self, min_interval_sec: float = 0.25) -> None:
        if not self._is_live_transport:
            return
        now = time.monotonic()
        wait_s = min_interval_sec - (now - self._last_live_mutation_ts)
        if wait_s > 0:
            self._sleep(wait_s)
        self._last_live_mutation_ts = time.monotonic()

    def _remember_shipment_meta(self, shipments: Sequence[dict[str, Any]], *, partial: bool = False) -> None:
        """Cache delivery metadata preserving ALL ordNos sharing the same dlvNo (F-01).

        F-05: When `partial=True` (e.g., `orderlistalladdr` responses), merge incoming lines
        into any existing cached lines for that `ordNo` so a truncated remote response can
        NEVER shrink the expected `(ordNo, ordPrdSeq)` set on subsequent reconciliations.
        """
        for shp in shipments:
            dlv_no = str(shp.get("shipmentBoxId") or shp.get("dlvNo") or "").strip()
            ord_no = str(shp.get("orderId") or "").strip()
            if not (dlv_no and ord_no):
                continue
            entry = self._dlv_meta_cache.setdefault(dlv_no, {"dlvNo": dlv_no, "orders": {}})
            orders_map: dict[str, list[dict[str, Any]]] = entry.setdefault("orders", {})
            items_tagged: list[dict[str, Any]] = []
            for it in (shp.get("orderItems") or []):
                if isinstance(it, dict):
                    cp = dict(it)
                    cp.setdefault("ordNo", ord_no)
                    items_tagged.append(cp)
            if partial and ord_no in orders_map and orders_map[ord_no]:
                by_seq: dict[str, dict[str, Any]] = {}
                seq_order: list[str] = []
                for ex_it in orders_map[ord_no]:
                    sk = str(ex_it.get("ordPrdSeq") or ex_it.get("sequenceNo") or "")
                    by_seq[sk] = dict(ex_it)
                    seq_order.append(sk)
                for in_it in items_tagged:
                    sk = str(in_it.get("ordPrdSeq") or in_it.get("sequenceNo") or "")
                    if sk in by_seq:
                        merged_it = dict(by_seq[sk])
                        merged_it.update(in_it)
                        by_seq[sk] = merged_it
                    else:
                        by_seq[sk] = dict(in_it)
                        seq_order.append(sk)
                orders_map[ord_no] = [by_seq[k] for k in seq_order]
            elif items_tagged or ord_no not in orders_map:
                orders_map[ord_no] = items_tagged
            ord_ids = list(orders_map.keys())
            entry["orderId"] = ord_ids[0]
            entry["orderIds"] = ord_ids
            entry["orderItems"] = [it for oid in ord_ids for it in orders_map[oid]]

    def consume_http_traces(self) -> dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]]:
        """F10: Return & clear captured HTTP retry traces for sync_service logging."""
        out = self._http_traces
        self._http_traces = {}
        return out

    def _to_attempt_outcome(self, ex: RawHttpExchange) -> HttpAttemptOutcome:
        try:
            raw = self._sender(ex)
        except Exception:
            return HttpAttemptOutcome(status_code=503, value=None)
        ra_raw = raw.headers.get("retry-after")
        ra_sec = int(float(ra_raw)) if ra_raw and ra_raw.replace(".", "", 1).isdigit() else None
        return HttpAttemptOutcome(status_code=raw.status, value=raw, retry_after_seconds=ra_sec)

    def _resolve_st_window(
        self,
        work_date: date,
        *,
        checkpoint_iso: Optional[str],
        cutoff_kst: Optional[datetime],
        default_lookback_days: int,
        overlap_minutes: int,
    ) -> tuple[datetime, datetime]:
        end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        max_earliest = end_dt - timedelta(days=MAX_LOOKBACK_DAYS)
        cp_dt = _parse_iso_kst(checkpoint_iso)
        if cp_dt is not None:
            start_dt = max(cp_dt - timedelta(minutes=overlap_minutes), max_earliest)
            if start_dt >= end_dt:
                start_dt = max(end_dt - timedelta(minutes=overlap_minutes), max_earliest)
        else:
            days = min(max(1, default_lookback_days), MAX_LOOKBACK_DAYS)
            start_dt = max(end_dt - timedelta(days=days), max_earliest)
        return start_dt, end_dt

    def _fetch_window(
        self,
        stream_name: str,
        endpoint_slug: str,
        start_dt: datetime,
        end_dt: datetime,
        *,
        default_status: str,
    ) -> ReadResult:
        s_kst = start_dt.astimezone(KST)
        e_kst = end_dt.astimezone(KST)
        start_param = s_kst.strftime("%Y%m%d%H%M")
        end_param = e_kst.strftime("%Y%m%d%H%M")
        url = f"{self.credentials.api_host.rstrip('/')}/rest/ordservices/{endpoint_slug}/{start_param}/{end_param}"
        req = Request(
            account=self.account_code,
            stream=stream_name,
            method="GET",
            url=url,
            params=(("from", s_kst.isoformat()), ("to", e_kst.isoformat())),
        )
        headers = {
            "openapikey": self.credentials.api_key,
            "Accept": "application/xml",
        }
        ex = RawHttpExchange(method="GET", url=url, headers=headers, body_bytes=None)
        br = execute_bounded_http(
            "READ",
            lambda _attempt: self._to_attempt_outcome(ex),
        )
        tkey = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(tkey, []).append(br.attempt_logs)

        raw_resp: Optional[RawHttpResponse] = br.value
        if raw_resp is None:
            err_msg = br.reason or "TRANSPORT_ERROR"
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(err_msg)
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} 조회 통신 실패 — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "error_code": err_msg, "auto_recoverable": auto_rec},
                )
            return ReadResult(
                attempts=(Attempt(request=req, response=None, error=err_msg),),
                sources=(),
                issues=(f"TRANSPORT_ERROR:{err_msg}",),
                terminal=False,
            )

        status_code = int(raw_resp.status)
        raw_body = raw_resp.body or b""
        resp_headers = dict(raw_resp.headers or {})
        if status_code != 200:
            resp = Response(status=status_code, body=raw_body, received_at=raw_resp.received_at)
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(f"HTTP_{status_code}")
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} HTTP {status_code} 오류 — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "http_status": status_code, "auto_recoverable": auto_rec},
                )
            return ReadResult(
                attempts=(Attempt(request=req, response=resp, error=f"HTTP_{status_code}"),),
                sources=(),
                issues=(f"HTTP_{status_code}",),
                terminal=False,
            )

        shipments, parse_issues, meta = _parse_11st_orders_xml(
            raw_body, resp_headers, default_status=default_status
        )
        self._remember_shipment_meta(shipments)
        norm_payload = json.dumps({"data": shipments, "meta": meta}, ensure_ascii=False).encode("utf-8")
        resp = Response(status=200, body=norm_payload, received_at=raw_resp.received_at)
        sources = tuple(
            Source(
                attempt_index=0,
                object_path=f"data[{idx}]",
                kind="ST_DELIVERY",
                id=str(shp["shipmentBoxId"]),
            )
            for idx, shp in enumerate(shipments)
            if shp.get("shipmentBoxId")
        )
        if self.logger is not None:
            if parse_issues:
                cause_ko, next_ko, auto_rec = explain_error_ko(",".join(parse_issues))
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} 응답 파싱/API 경고: {', '.join(parse_issues)} — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "issues": list(parse_issues), "auto_recoverable": auto_rec},
                )
            else:
                self.logger.emit(
                    level="INFO",
                    category="GENERAL",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} ({start_param}~{end_param}) {len(shipments)}건 수신",
                )
        return ReadResult(
            attempts=(Attempt(request=req, response=resp, error=None),),
            sources=sources,
            issues=tuple(parse_issues),
            terminal=not parse_issues,
        )

    def _fetch_claim_window(
        self,
        stream_name: str,
        endpoint_slug: str,
        start_dt: datetime,
        end_dt: datetime,
        *,
        claim_family: str,
        receipt_status: str,
        claim_stage: str,
    ) -> ReadResult:
        s_kst = start_dt.astimezone(KST)
        e_kst = end_dt.astimezone(KST)
        start_param = s_kst.strftime("%Y%m%d%H%M")
        end_param = e_kst.strftime("%Y%m%d%H%M")
        url = f"{self.credentials.api_host.rstrip('/')}/rest/claimservice/{endpoint_slug}/{start_param}/{end_param}"
        req = Request(
            account=self.account_code,
            stream=stream_name,
            method="GET",
            url=url,
            params=(("from", s_kst.isoformat()), ("to", e_kst.isoformat())),
        )
        ex = RawHttpExchange(
            method="GET",
            url=url,
            headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
            body_bytes=None,
        )
        br = execute_bounded_http("READ", lambda _attempt: self._to_attempt_outcome(ex))
        tkey = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(tkey, []).append(br.attempt_logs)

        raw_resp: Optional[RawHttpResponse] = br.value
        if raw_resp is None:
            err_msg = br.reason or "TRANSPORT_ERROR"
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(err_msg)
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} 조회 통신 실패 — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "error_code": err_msg, "auto_recoverable": auto_rec},
                )
            return ReadResult(
                attempts=(Attempt(request=req, response=None, error=err_msg),),
                sources=(),
                issues=(f"TRANSPORT_ERROR:{err_msg}",),
                terminal=False,
            )

        status_code = int(raw_resp.status)
        raw_body = raw_resp.body or b""
        resp_headers = dict(raw_resp.headers or {})
        if status_code != 200:
            resp = Response(status=status_code, body=raw_body, received_at=raw_resp.received_at)
            if self.logger is not None:
                cause_ko, next_ko, auto_rec = explain_error_ko(f"HTTP_{status_code}")
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} HTTP {status_code} 오류 — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "http_status": status_code, "auto_recoverable": auto_rec},
                )
            return ReadResult(
                attempts=(Attempt(request=req, response=resp, error=f"HTTP_{status_code}"),),
                sources=(),
                issues=(f"HTTP_{status_code}",),
                terminal=False,
            )

        claims, parse_issues, meta = _parse_11st_claims_xml(
            raw_body,
            resp_headers,
            claim_family=claim_family,
            receipt_status=receipt_status,
            claim_stage=claim_stage,
        )
        norm_payload = json.dumps({"data": claims, "meta": meta}, ensure_ascii=False).encode("utf-8")
        resp = Response(status=200, body=norm_payload, received_at=raw_resp.received_at)
        sources = tuple(
            Source(
                attempt_index=0,
                object_path=f"data[{idx}]",
                kind="ST_CLAIM",
                id=str(c["receiptId"]),
            )
            for idx, c in enumerate(claims)
            if c.get("receiptId")
        )
        if self.logger is not None:
            if parse_issues:
                cause_ko, next_ko, auto_rec = explain_error_ko(",".join(parse_issues))
                self.logger.emit(
                    level="WARNING",
                    category="IMPORTANT_NOTICE",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} 응답 파싱/API 경고: {', '.join(parse_issues)} — {cause_ko}",
                    next_action_ko=next_ko,
                    details={"stream": stream_name, "issues": list(parse_issues), "auto_recoverable": auto_rec},
                )
            else:
                self.logger.emit(
                    level="INFO",
                    category="GENERAL",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} ({start_param}~{end_param}) {len(claims)}건 수신",
                )
        return ReadResult(
            attempts=(Attempt(request=req, response=resp, error=None),),
            sources=sources,
            issues=tuple(parse_issues),
            terminal=not parse_issues,
        )

    def fetch_order_complete_by_ord_no(self, ord_no: str, *, stream_name: str = "ST_PRE_CLOSE_DETAIL") -> ReadResult:
        """Read-only `GET /rest/ordservices/complete/{ordNo}` (ST-02-01) for targeted order verification."""
        clean_ord = str(ord_no or "").strip()
        url = f"{self.credentials.api_host.rstrip('/')}/rest/ordservices/complete/{url_quote(clean_ord, safe='')}"
        req = Request(
            account=self.account_code,
            stream=stream_name,
            method="GET",
            url=url,
            params=(("ordNo", clean_ord),),
        )
        ex = RawHttpExchange(
            method="GET",
            url=url,
            headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
            body_bytes=None,
        )
        br = execute_bounded_http("READ", lambda _attempt: self._to_attempt_outcome(ex))
        tkey = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(tkey, []).append(br.attempt_logs)
        raw_resp: Optional[RawHttpResponse] = br.value
        if raw_resp is None:
            err_msg = br.reason or "TRANSPORT_ERROR"
            return ReadResult(
                attempts=(Attempt(request=req, response=None, error=err_msg),),
                sources=(),
                issues=(f"TRANSPORT_ERROR:{err_msg}",),
                terminal=False,
            )
        status_code = int(raw_resp.status)
        raw_body = raw_resp.body or b""
        resp_headers = dict(raw_resp.headers or {})
        if status_code != 200:
            return ReadResult(
                attempts=(Attempt(request=req, response=Response(status=status_code, body=raw_body, received_at=raw_resp.received_at), error=f"HTTP_{status_code}"),),
                sources=(),
                issues=(f"HTTP_{status_code}",),
                terminal=False,
            )
        shipments, parse_issues, meta = _parse_11st_orders_xml(raw_body, resp_headers, default_status="PAYED")
        self._remember_shipment_meta(shipments)
        norm_payload = json.dumps({"data": shipments, "meta": meta}, ensure_ascii=False).encode("utf-8")
        resp = Response(status=200, body=norm_payload, received_at=raw_resp.received_at)
        sources = tuple(
            Source(attempt_index=0, object_path=f"data[{idx}]", kind="ST_DELIVERY", id=str(shp["shipmentBoxId"]))
            for idx, shp in enumerate(shipments)
            if shp.get("shipmentBoxId")
        )
        return ReadResult(
            attempts=(Attempt(request=req, response=resp, error=None),),
            sources=sources,
            issues=tuple(parse_issues),
            terminal=not parse_issues,
        )

    def _fetch_order_status_raw(self, ord_nos: Sequence[str], *, stream_name: str = "ST_ORDER_STATUS") -> tuple[list[dict[str, str]], ReadResult]:
        """Read-only `GET /rest/claimservice/orderlistalladdr/{ordNos}` (ST-02-26, chunked in batches of 100, F-12)."""
        clean_ids = list(dict.fromkeys(str(x).strip() for x in ord_nos if str(x).strip()))
        if not clean_ids:
            return [], ReadResult(attempts=(), sources=(), issues=(), terminal=True)

        all_rows: list[dict[str, str]] = []
        all_attempts: list[Attempt] = []
        all_sources: list[Source] = []
        all_issues: list[str] = []
        all_terminal = True

        for start in range(0, len(clean_ids), 100):
            chunk = clean_ids[start : start + 100]
            joined = ",".join(chunk)
            url = f"{self.credentials.api_host.rstrip('/')}/rest/claimservice/orderlistalladdr/{url_quote(joined, safe=',')}"
            req = Request(
                account=self.account_code,
                stream=stream_name,
                method="GET",
                url=url,
                params=(("ordNo", joined),),
                ids=tuple(chunk),
            )
            ex = RawHttpExchange(
                method="GET",
                url=url,
                headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
                body_bytes=None,
            )
            br = execute_bounded_http("READ", lambda _attempt: self._to_attempt_outcome(ex))
            tkey = (req.stream, req.method, tuple(req.params), tuple(req.ids))
            self._http_traces.setdefault(tkey, []).append(br.attempt_logs)
            raw_resp: Optional[RawHttpResponse] = br.value
            if raw_resp is None:
                err_msg = br.reason or "TRANSPORT_ERROR"
                all_attempts.append(Attempt(request=req, response=None, error=err_msg))
                all_issues.append(f"TRANSPORT_ERROR:{err_msg}")
                all_terminal = False
                continue
            status_code = int(raw_resp.status)
            if status_code != 200:
                all_attempts.append(
                    Attempt(
                        request=req,
                        response=Response(status=status_code, body=raw_resp.body or b"", received_at=raw_resp.received_at),
                        error=f"HTTP_{status_code}",
                    )
                )
                all_issues.append(f"HTTP_{status_code}")
                all_terminal = False
                continue
            rows, parse_issues = _parse_11st_order_status_rows(raw_resp)
            ships, ord_issues, meta = _parse_11st_orders_xml(
                raw_resp.body or b"",
                dict(raw_resp.headers or {}),
                default_status="",
                partial_fields_only=True,
            )
            self._remember_shipment_meta(ships, partial=True)
            norm_payload = json.dumps({"data": ships, "meta": meta}, ensure_ascii=False).encode("utf-8")
            resp = Response(status=200, body=norm_payload, received_at=raw_resp.received_at)
            att_idx = len(all_attempts)
            all_attempts.append(Attempt(request=req, response=resp, error=None))
            all_rows.extend(rows)
            for idx, shp in enumerate(ships):
                if shp.get("shipmentBoxId"):
                    all_sources.append(
                        Source(attempt_index=att_idx, object_path=f"data[{idx}]", kind="ST_DELIVERY", id=str(shp["shipmentBoxId"]))
                    )
            combined_issues = list(dict.fromkeys([*parse_issues, *ord_issues]))
            if combined_issues:
                all_issues.extend(combined_issues)
                all_terminal = False

        return all_rows, ReadResult(
            attempts=tuple(all_attempts),
            sources=tuple(all_sources),
            issues=tuple(all_issues),
            terminal=all_terminal and not all_issues,
        )

    def fetch_order_status_by_ord_nos(self, ord_nos: Sequence[str], *, stream_name: str = "ST_ORDER_STATUS") -> ReadResult:
        """Public ReadResult wrapper for `orderlistalladdr/{ordNos}` (max 100 per call, ST-02-26)."""
        _rows, rr = self._fetch_order_status_raw(ord_nos, stream_name=stream_name)
        return rr

    def _fetch_shipping_window(
        self,
        start_dt: datetime,
        end_dt: datetime,
        *,
        stream_name: str = "ST_SHIPPING",
    ) -> tuple[list[str], ReadResult]:
        """Read-only `GET /rest/ordservices/shipping/{startTime}/{endTime}` (ST-02-23).

        Returns only 5 fields (ordNo/ordPrdSeq/invcNo/dlvEtprsCd/sndEndDt) without `dlvNo`, so
        this discovers `ordNo`s that entered 401(배송중) and delegates real `dlvNo`-keyed updates
        to `orderlistalladdr` without ever fabricating phantom `dlvNo`s.
        """
        s_kst = start_dt.astimezone(KST)
        e_kst = end_dt.astimezone(KST)
        start_param = s_kst.strftime("%Y%m%d%H%M")
        end_param = e_kst.strftime("%Y%m%d%H%M")
        url = f"{self.credentials.api_host.rstrip('/')}/rest/ordservices/shipping/{start_param}/{end_param}"
        req = Request(
            account=self.account_code,
            stream=stream_name,
            method="GET",
            url=url,
            params=(("from", s_kst.isoformat()), ("to", e_kst.isoformat())),
        )
        ex = RawHttpExchange(
            method="GET",
            url=url,
            headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
            body_bytes=None,
        )
        br = execute_bounded_http("READ", lambda _attempt: self._to_attempt_outcome(ex))
        tkey = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(tkey, []).append(br.attempt_logs)
        raw_resp: Optional[RawHttpResponse] = br.value
        if raw_resp is None:
            err_msg = br.reason or "TRANSPORT_ERROR"
            return [], ReadResult(
                attempts=(Attempt(request=req, response=None, error=err_msg),),
                sources=(),
                issues=(f"TRANSPORT_ERROR:{err_msg}",),
                terminal=False,
            )
        status_code = int(raw_resp.status)
        if status_code != 200:
            return [], ReadResult(
                attempts=(
                    Attempt(
                        request=req,
                        response=Response(status=status_code, body=raw_resp.body or b"", received_at=raw_resp.received_at),
                        error=f"HTTP_{status_code}",
                    ),
                ),
                sources=(),
                issues=(f"HTTP_{status_code}",),
                terminal=False,
            )
        rows, parse_issues = _parse_11st_order_status_rows(raw_resp)
        ord_nos = list(dict.fromkeys(r.get("ordNo", "").strip() for r in rows if r.get("ordNo", "").strip()))
        # Emit empty `data` so sync_service records HTTP attempts/checkpoints without creating phantom dlvNos
        norm_payload = json.dumps({"data": [], "meta": {"shipping_ord_nos": ord_nos}}, ensure_ascii=False).encode("utf-8")
        resp = Response(status=200, body=norm_payload, received_at=raw_resp.received_at)
        if self.logger is not None and not parse_issues:
            self.logger.emit(
                level="INFO",
                category="GENERAL",
                phase="QUERY",
                account_code=self.account_code,
                message_ko=f"[{self.account_code}] {_stream_label_ko(stream_name)} ({start_param}~{end_param}) {len(ord_nos)}건 발견",
            )
        return ord_nos, ReadResult(
            attempts=(Attempt(request=req, response=resp, error=None),),
            sources=(),
            issues=tuple(parse_issues),
            terminal=not parse_issues,
        )

    def _append_st_stream_windows(
        self,
        streams: list[tuple[str, ReadResult]],
        stream_name: str,
        windows: Sequence[tuple[datetime, datetime]],
        discovered_shipping_ords: Optional[list[str]] = None,
    ) -> None:
        if stream_name == "ST_SHIPPING":
            for ws, we in windows:
                ord_nos, rr = self._fetch_shipping_window(ws, we, stream_name=stream_name)
                streams.append((stream_name, rr))
                if discovered_shipping_ords is not None and ord_nos:
                    discovered_shipping_ords.extend(ord_nos)
        elif stream_name in _ST_ORDER_STREAM_SPECS:
            slug, def_st = _ST_ORDER_STREAM_SPECS[stream_name]
            for ws, we in windows:
                streams.append((stream_name, self._fetch_window(stream_name, slug, ws, we, default_status=def_st)))
        elif stream_name in _ST_CLAIM_SPEC_BY_STREAM:
            slug, fam, rec_st, stage = _ST_CLAIM_SPEC_BY_STREAM[stream_name]
            for ws, we in windows:
                streams.append(
                    (
                        stream_name,
                        self._fetch_claim_window(
                            stream_name,
                            slug,
                            ws,
                            we,
                            claim_family=fam,
                            receipt_status=rec_st,
                            claim_stage=stage,
                        ),
                    )
                )

    def _run_st_streams(
        self,
        work_date: date,
        active_streams: Sequence[str],
        *,
        lookback_days: int,
        checkpoint_iso: Optional[str],
        stream_checkpoints: Optional[dict[str, Optional[str]]],
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]],
        cutoff_kst: Optional[datetime],
        overlap_minutes: int,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        pfr = pending_failed_ranges or {}
        max_end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        streams: list[tuple[str, ReadResult]] = []
        covered: set[str] = set()
        discovered_shipping_ords: list[str] = []

        for sname in active_streams:
            covered.add(sname)
            # F-12: Keep per-stream checkpoints independent — never borrow ST_COMPLETE's
            # checkpoint for a brand-new stream that has never synced yet.
            s_cp = stream_checkpoints.get(sname) if stream_checkpoints is not None else checkpoint_iso
            ws_dt, we_dt = self._resolve_st_window(
                work_date,
                checkpoint_iso=s_cp,
                cutoff_kst=cutoff_kst,
                default_lookback_days=lookback_days,
                overlap_minutes=overlap_minutes,
            )
            windows = _merge_st_pending_windows(_split_7d_windows(ws_dt, we_dt), pfr.get(sname), max_end_dt=we_dt)
            self._append_st_stream_windows(streams, sname, windows, discovered_shipping_ords=discovered_shipping_ords)

        # F13: Replay any other ST streams that still have unrecovered pending_failed_ranges
        for other_name, ranges in pfr.items():
            if other_name in covered or not ranges:
                continue
            extra_windows = _merge_st_pending_windows([], ranges, max_end_dt=max_end_dt)
            if extra_windows:
                self._append_st_stream_windows(streams, other_name, extra_windows, discovered_shipping_ords=discovered_shipping_ords)

        # Refresh all 401(배송중) ordNos discovered via ST_SHIPPING + any already-stored open ordNos
        # via `orderlistalladdr` so real `dlvNo`-keyed status/invcNo stay 100% up-to-date!
        refresh_ord_nos = list(
            dict.fromkeys(
                [
                    *(o for o in discovered_shipping_ords if o),
                    *(str(o).strip() for o in (open_order_ids or ()) if str(o).strip()),
                ]
            )
        )
        if refresh_ord_nos:
            streams.append(("ST_ORDER_STATUS", self.fetch_order_status_by_ord_nos(refresh_ord_nos, stream_name="ST_ORDER_STATUS")))

        return streams

    def fetch_full_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 10,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Full 11st Day Start read: complete + packaging + shipping(401) + dlvcompleted + cancel/return/exchange claims."""
        full_streams = (
            "ST_COMPLETE",
            "ST_PACKAGING",
            "ST_SHIPPING",
            "ST_DLVCOMPLETED",
            "ST_CLAIM_CANCEL_REQ",
            "ST_CLAIM_CANCEL_DONE",
            "ST_CLAIM_CANCEL_WITHDRAW",
            "ST_CLAIM_RETURN_REQ",
            "ST_CLAIM_RETURN_DONE",
            "ST_CLAIM_RETURN_WITHDRAW",
            "ST_CLAIM_EXCHANGE_REQ",
            "ST_CLAIM_EXCHANGE_DONE",
            "ST_CLAIM_EXCHANGE_WITHDRAW",
        )
        return self._run_st_streams(
            work_date,
            full_streams,
            lookback_days=lookback_days,
            checkpoint_iso=checkpoint_iso,
            stream_checkpoints=stream_checkpoints,
            pending_failed_ranges=pending_failed_ranges,
            cutoff_kst=cutoff_kst,
            overlap_minutes=overlap_minutes,
            open_order_ids=open_order_ids,
        )

    def fetch_incremental_q_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Q incremental read for 11st: active orders + shipping(401) + pre-dispatch claims + any pending failed ranges."""
        inc_streams = (
            "ST_COMPLETE",
            "ST_PACKAGING",
            "ST_SHIPPING",
            "ST_CLAIM_CANCEL_REQ",
            "ST_CLAIM_CANCEL_DONE",
            "ST_CLAIM_CANCEL_WITHDRAW",
            "ST_CLAIM_RETURN_REQ",
            "ST_CLAIM_EXCHANGE_REQ",
        )
        return self._run_st_streams(
            work_date,
            inc_streams,
            lookback_days=lookback_days,
            checkpoint_iso=checkpoint_iso,
            stream_checkpoints=stream_checkpoints,
            pending_failed_ranges=pending_failed_ranges,
            cutoff_kst=cutoff_kst,
            overlap_minutes=overlap_minutes,
            open_order_ids=open_order_ids,
        )

    def fetch_pre_close_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 1,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        overlap_minutes: int = 5,
    ) -> list[tuple[str, ReadResult]]:
        """Pre-close freshness check for 11st (orders + active claims)."""
        return self.fetch_incremental_q_orders(
            work_date,
            lookback_days=lookback_days,
            checkpoint_iso=checkpoint_iso,
            stream_checkpoints=stream_checkpoints,
            pending_failed_ranges=pending_failed_ranges,
            pending_discovery_ids=pending_discovery_ids,
            cutoff_kst=cutoff_kst,
            overlap_minutes=overlap_minutes,
        )

    def fetch_pending_recovery_orders(
        self,
        work_date: date,
        *,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Recovery-only 11st read: replay ONLY unrecovered failed windows across all ST streams."""
        pfr = pending_failed_ranges or {}
        max_end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        streams: list[tuple[str, ReadResult]] = []
        for sname, ranges in pfr.items():
            if not ranges:
                continue
            windows = _merge_st_pending_windows([], ranges, max_end_dt=max_end_dt)
            if windows:
                self._append_st_stream_windows(streams, sname, windows)
        clean_pids = list(dict.fromkeys(str(x).strip() for x in (pending_discovery_ids or []) if str(x).strip()))
        if clean_pids:
            streams.append(("ST_ORDER_STATUS", self.fetch_order_status_by_ord_nos(clean_pids, stream_name="ST_ORDER_STATUS")))
        return streams

    def fetch_recent_orders_for_single_detail(
        self,
        work_date: date,
        *,
        lookback_days: int = 7,
        cutoff_kst: Optional[datetime] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Recent 11st complete+packaging read for Staff UI single-order live refresh fallback."""
        start_dt, end_dt = self._resolve_st_window(
            work_date,
            checkpoint_iso=None,
            cutoff_kst=cutoff_kst,
            default_lookback_days=lookback_days,
            overlap_minutes=5,
        )
        streams: list[tuple[str, ReadResult]] = []
        for ws, we in _split_7d_windows(start_dt, end_dt):
            streams.append(("ST_SINGLE_DETAIL", self._fetch_window("ST_SINGLE_DETAIL", "complete", ws, we, default_status="PAYED")))
            streams.append(("ST_SINGLE_DETAIL", self._fetch_window("ST_SINGLE_DETAIL", "packaging", ws, we, default_status="PREPARING")))
        return streams

    def _resolve_delivery_context(
        self,
        delivery_key: str,
        payload: Optional[dict[str, Any]] = None,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Optional[dict[str, Any]]:
        """Resolve `{orderId, orderIds, dlvNo, orderItems}` for a 11st `dlvNo` (supports multi-ordNo bundles, F-01)."""
        dk = str(delivery_key or "").strip()

        def _normalize_ctx(raw: dict[str, Any]) -> Optional[dict[str, Any]]:
            order_ids: list[str] = []
            for oid in (raw.get("orderIds") or []):
                s = str(oid or "").strip()
                if s and s not in order_ids:
                    order_ids.append(s)
            first_oid = str(raw.get("orderId") or raw.get("external_order_id") or "").strip()
            if first_oid and first_oid not in order_ids:
                order_ids.insert(0, first_oid)
            for oid in (raw.get("bundled_order_ids") or []):
                s = str(oid or "").strip()
                if s and s not in order_ids:
                    order_ids.append(s)

            items: list[dict[str, Any]] = []
            if isinstance(raw.get("orderItems"), list):
                for it in raw["orderItems"]:
                    if isinstance(it, dict):
                        cp = dict(it)
                        i_oid = str(cp.get("ordNo") or first_oid or "").strip()
                        if i_oid:
                            cp["ordNo"] = i_oid
                            if i_oid not in order_ids:
                                order_ids.append(i_oid)
                        items.append(cp)
            elif isinstance(raw.get("shipments"), list):
                for sh in raw["shipments"]:
                    if isinstance(sh, dict) and str(sh.get("shipmentBoxId") or sh.get("dlvNo") or "").strip() == dk:
                        s_oid = str(sh.get("orderId") or first_oid or "").strip()
                        if s_oid and s_oid not in order_ids:
                            order_ids.append(s_oid)
                        for it in (sh.get("orderItems") or []):
                            if isinstance(it, dict):
                                cp = dict(it)
                                if s_oid:
                                    cp.setdefault("ordNo", s_oid)
                                items.append(cp)

            if not order_ids:
                return None
            return {
                "orderId": order_ids[0],
                "orderIds": order_ids,
                "dlvNo": dk,
                "orderItems": items,
            }

        if order_lookup_fn is not None:
            ctx = order_lookup_fn(dk)
            if isinstance(ctx, dict):
                # R3-01: Explicit fail-closed sentinel from DB/freeze snapshot lookup MUST NOT fall back to memory cache!
                if ctx.get("bundle_mismatch"):
                    return {"bundle_mismatch": True, "dlvNo": dk, "orderIds": [], "orderItems": []}
                norm = _normalize_ctx(ctx)
                if norm is not None:
                    # F-01: Cross-check frozen bundled_order_ids from intent payload against DB context
                    if isinstance(payload, dict) and payload.get("bundled_order_ids"):
                        expected_oids = [str(x).strip() for x in payload["bundled_order_ids"] if str(x).strip()]
                        if expected_oids and set(expected_oids) != set(norm["orderIds"]):
                            norm["bundle_mismatch"] = True
                            for oid in expected_oids:
                                if oid not in norm["orderIds"]:
                                    norm["orderIds"].append(oid)
                    return norm
        if isinstance(payload, dict):
            norm = _normalize_ctx(payload)
            cached = self._dlv_meta_cache.get(dk)
            if norm is not None:
                if not norm["orderItems"] and cached:
                    c_norm = _normalize_ctx(cached)
                    if c_norm is not None:
                        norm["orderItems"] = c_norm["orderItems"]
                        for oid in c_norm["orderIds"]:
                            if oid not in norm["orderIds"]:
                                norm["orderIds"].append(oid)
                return norm
        cached = self._dlv_meta_cache.get(dk)
        return _normalize_ctx(cached) if isinstance(cached, dict) else None

    def make_confirm_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Callable[[str, dict[str, Any]], ConfirmAttemptResult]:
        """Return CloseService-compatible confirm_fn calling 11st `GET /rest/ordservices/reqpackaging/...` (ST-02-07)."""

        def _confirm(delivery_key: str, payload: dict[str, Any]) -> ConfirmAttemptResult:
            self._guard_write_allowed("ORDER_CONFIRM")
            dlv_no = str(delivery_key or "").strip()
            ctx = self._resolve_delivery_context(dlv_no, payload, order_lookup_fn)
            if not ctx or not ctx.get("orderIds"):
                return ConfirmAttemptResult("FAILED", detail="ST_MISSING_ORDER_META")
            if ctx.get("bundle_mismatch"):
                return ConfirmAttemptResult("FAILED", detail="ST_BUNDLE_ORDER_SET_MISMATCH")
            order_ids: list[str] = list(ctx["orderIds"])
            raw_items = [it for it in (ctx.get("orderItems") or []) if isinstance(it, dict)]
            if not raw_items:
                return ConfirmAttemptResult("FAILED", detail="ST_MISSING_ORDER_ITEMS_FOR_CONFIRM")

            # F-01: Verify every bundled ordNo sharing dlvNo has items before confirming
            items_by_ord: dict[str, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
            for it in raw_items:
                i_oid = str(it.get("ordNo") or order_ids[0]).strip()
                items_by_ord.setdefault(i_oid, []).append(it)
            if any(not items_by_ord.get(oid) for oid in order_ids):
                return ConfirmAttemptResult("FAILED", detail="ST_BUNDLE_INCOMPLETE_ORDER_ITEMS")

            # Per ST-02-07: reqpackaging confirms by (ordNo, dlvNo, prdNo) and auto-confirms add-on items
            # along with their main item. Call once per distinct (ordNo, main prdNo).
            call_targets: list[tuple[str, str, str, str]] = []
            for oid, o_items in items_by_ord.items():
                main_items = [it for it in o_items if str(it.get("addPrdYn") or "N").upper() != "Y"]
                targets_src = main_items if main_items else o_items
                seen_prd: set[str] = set()
                for it in targets_src:
                    seq = str(it.get("ordPrdSeq") or "").strip()
                    if not seq:
                        return ConfirmAttemptResult("FAILED", detail="ST_MISSING_ORD_PRD_SEQ")
                    prd_no = str(it.get("prdNo") or "").strip()
                    if prd_no and prd_no in seen_prd:
                        continue
                    if prd_no:
                        seen_prd.add(prd_no)
                    add_yn = "Y" if str(it.get("addPrdYn") or "N").upper() == "Y" else "N"
                    raw_add_no = _clean_11st_null(it.get("addPrdNo"))
                    add_no = "null" if (add_yn == "N" or raw_add_no in ("", "0")) else raw_add_no
                    call_targets.append((oid, seq, add_yn, add_no))

            any_confirmed = False
            for oid, seq, add_yn, add_no in call_targets:
                self._pace_live_mutation()
                url = (
                    f"{self.credentials.api_host.rstrip('/')}/rest/ordservices/reqpackaging/"
                    f"{url_quote(oid, safe='')}/{url_quote(seq, safe='')}/"
                    f"{url_quote(add_yn, safe='')}/{url_quote(add_no, safe='')}/{url_quote(dlv_no, safe='')}"
                )
                ex = RawHttpExchange(
                    method="GET",
                    url=url,
                    headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
                    body_bytes=None,
                )
                res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
                if res.status != "SUCCESS" or res.value is None:
                    # F-11: Explicit HTTP 400/401/403/404 before any partial confirm is definite FAILED;
                    # 5xx / 429 / 3xx / transport errors / post-partial errors are UNKNOWN.
                    if not any_confirmed and _is_explicit_client_4xx(res.reason):
                        return ConfirmAttemptResult("FAILED", detail=res.reason)
                    return ConfirmAttemptResult("UNKNOWN", detail=res.reason)

                rcode, rtext = _parse_11st_result_order_xml(res.value)
                if rcode == "0":
                    any_confirmed = True
                    continue
                if not any_confirmed and rcode in _ST_CONFIRM_DEFINITE_FAIL_CODES:
                    return ConfirmAttemptResult("FAILED", detail=f"ST_CONFIRM_ERR:{rcode}:{rtext}")
                # F-11: Empty/None/undocumented/-1/-3206/-3207/-1000/partial -> UNKNOWN (verify via GET!)
                tag = "ST_CONFIRM_PARTIAL" if any_confirmed else "ST_CONFIRM_UNKNOWN"
                return ConfirmAttemptResult("UNKNOWN", detail=f"{tag}:{rcode}:{rtext}")

            return ConfirmAttemptResult("CONFIRMED", detail="ST_CONFIRM_OK")

        return _confirm

    def make_confirm_reconcile_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Callable[[str], Optional[bool]]:
        """3-state GET reconcile via `orderlistalladdr/{ordNos}` (ST-02-26, F-01/F-05): True/False/None."""

        def _reconcile(delivery_key: str) -> Optional[bool]:
            dlv_no = str(delivery_key or "").strip()
            ctx = self._resolve_delivery_context(dlv_no, None, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderIds"):
                return None
            order_ids: list[str] = list(ctx["orderIds"])
            self._pace_live_mutation()
            rows, rr = self._fetch_order_status_raw(order_ids, stream_name="ST_ORDER_STATUS")
            if rr.issues or not rows:
                return None
            matched = [r for r in rows if r.get("dlvNo") == dlv_no]
            if not matched:
                return None

            # F-01 / F-05: Require every expected ordNo and every expected (ordNo, ordPrdSeq) line
            matched_ords = {r.get("ordNo", "").strip() for r in matched}
            if any(oid not in matched_ords for oid in order_ids):
                return None
            expected_lines = {
                (str(it.get("ordNo") or order_ids[0]).strip(), str(it.get("ordPrdSeq") or "").strip())
                for it in (ctx.get("orderItems") or [])
                if isinstance(it, dict) and str(it.get("ordPrdSeq") or "").strip()
            }
            if expected_lines:
                matched_lines = {(r.get("ordNo", "").strip(), r.get("ordPrdSeq", "").strip()) for r in matched}
                if not expected_lines.issubset(matched_lines):
                    return None

            stats = [r.get("ordPrdStat", "").strip() for r in matched]
            if all(st in ("301", "401", "501", "901") for st in stats):
                return True
            if all(st == "202" for st in stats):
                return False
            return None

        return _reconcile

    def make_invoice_register_fn(self) -> Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult]:
        """Return InvoiceService-compatible register_fn calling 11st `GET /rest/ordservices/reqdelivery/...` (ST-02-14)."""

        def _register(delivery_key: str, rep_tracking: str, payload: dict[str, Any]) -> InvoiceRegisterAttemptResult:
            self._guard_write_allowed("INVOICE_REGISTER")
            dlv_no = str(delivery_key or "").strip()
            track = str(rep_tracking or "").strip()
            if not dlv_no or not track:
                return InvoiceRegisterAttemptResult("FAILED", detail="ST_INVALID_DISPATCH_ARGS")
            self._pace_live_mutation()
            send_dt = datetime.now(KST).strftime("%Y%m%d%H%M")
            dlv_mthd_cd = "01"  # 택배 (ST-02-14)
            dlv_etprs_cd = self.delivery_company_code  # 00011 = 한진택배
            url = (
                f"{self.credentials.api_host.rstrip('/')}/rest/ordservices/reqdelivery/"
                f"{url_quote(send_dt, safe='')}/{url_quote(dlv_mthd_cd, safe='')}/"
                f"{url_quote(dlv_etprs_cd, safe='')}/{url_quote(track, safe='')}/{url_quote(dlv_no, safe='')}"
            )
            ex = RawHttpExchange(
                method="GET",
                url=url,
                headers={"openapikey": self.credentials.api_key, "Accept": "application/xml"},
                body_bytes=None,
            )
            res = execute_bounded_http("MUTATION_INTENT", lambda _attempt: self._to_attempt_outcome(ex))
            if res.status != "SUCCESS" or res.value is None:
                # F-11: Explicit HTTP 400/401/403/404 -> FAILED; 5xx/429/3xx/transport -> UNKNOWN
                if _is_explicit_client_4xx(res.reason):
                    return InvoiceRegisterAttemptResult("FAILED", detail=res.reason)
                return InvoiceRegisterAttemptResult("UNKNOWN", detail=res.reason)

            rcode, rtext = _parse_11st_result_order_xml(res.value)
            if rcode == "0":
                return InvoiceRegisterAttemptResult("REGISTERED", detail=f"ST_DISPATCH_OK:{rtext}")
            if rcode in _ST_DISPATCH_DEFINITE_FAIL_CODES:
                return InvoiceRegisterAttemptResult("FAILED", detail=f"ST_DISPATCH_ERR:{rcode}:{rtext}")
            # F-11: Empty/None/undocumented/-1/-3308/-3309/-3310/-3311/-3313/-1000 -> UNKNOWN (verify via GET!)
            return InvoiceRegisterAttemptResult("UNKNOWN", detail=f"ST_DISPATCH_UNKNOWN:{rcode}:{rtext}")

        return _register

    def make_invoice_reconcile_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Callable[[str, str], InvoiceReconcileOutcome]:
        """3-state GET reconcile via `orderlistalladdr/{ordNos}` (C14/F10/F-01/F-02)."""

        def _reconcile(delivery_key: str, expected_tracking: str) -> InvoiceReconcileOutcome:
            dlv_no = str(delivery_key or "").strip()
            exp_track = _clean_11st_null(expected_tracking).replace("-", "").replace(" ", "")
            ctx = self._resolve_delivery_context(dlv_no, None, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderIds"):
                det = "ST_RECONCILE_BUNDLE_MISMATCH" if (ctx and ctx.get("bundle_mismatch")) else "ST_RECONCILE_ORDNO_UNKNOWN"
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail=det)
            order_ids: list[str] = list(ctx["orderIds"])
            self._pace_live_mutation()
            rows, rr = self._fetch_order_status_raw(order_ids, stream_name="ST_ORDER_STATUS")
            if rr.issues or not rows:
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_READ_UNVERIFIABLE")
            matched = [r for r in rows if r.get("dlvNo") == dlv_no]
            if not matched:
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_DLV_NOT_FOUND")

            # F-01 / F-02: Require completeness across all bundled ordNos and expected lines
            matched_ords = {r.get("ordNo", "").strip() for r in matched}
            if any(oid not in matched_ords for oid in order_ids):
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_MISSING_BUNDLED_ORDNO")
            expected_lines = {
                (str(it.get("ordNo") or order_ids[0]).strip(), str(it.get("ordPrdSeq") or "").strip())
                for it in (ctx.get("orderItems") or [])
                if isinstance(it, dict) and str(it.get("ordPrdSeq") or "").strip()
            }
            if expected_lines:
                matched_lines = {(r.get("ordNo", "").strip(), r.get("ordPrdSeq", "").strip()) for r in matched}
                if not expected_lines.issubset(matched_lines):
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_PARTIAL_ROWS")

            # F-02: Normalize literal "null" tracking/carrier values and require full-row consistency
            row_tracks = [_clean_11st_null(r.get("invcNo")).replace("-", "").replace(" ", "") for r in matched]
            row_carriers = [_clean_11st_null(r.get("dlvEtprsCd")) for r in matched]
            stats = [r.get("ordPrdStat", "").strip() for r in matched]
            non_empty_tracks = [t for t in row_tracks if t]

            if non_empty_tracks:
                if len(non_empty_tracks) != len(row_tracks):
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_PARTIAL_TRACKING")
                unique_tracks = list(dict.fromkeys(non_empty_tracks))
                if len(unique_tracks) > 1:
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_CONFLICTING_TRACKING")
                if not all(st in ("401", "501", "901") for st in stats):
                    return InvoiceReconcileOutcome(
                        "UNVERIFIABLE",
                        detail=f"ST_RECONCILE_TRACK_IN_UNDISPATCHED_STATE:{','.join(stats)}",
                    )
                # F-02: Require EVERY matched row to carry a non-empty, mutually consistent carrier code
                non_empty_carriers = [c for c in row_carriers if c]
                if len(non_empty_carriers) != len(row_carriers):
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_MISSING_CARRIER")
                unique_carriers = set(non_empty_carriers)
                if len(unique_carriers) > 1:
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="ST_RECONCILE_CONFLICTING_CARRIERS")
                remote_carrier = next(iter(unique_carriers))
                remote_track = unique_tracks[0]
                is_our_carrier = remote_carrier == self.delivery_company_code
                if not _is_plausible_tracking_no(remote_track, require_hanjin=is_our_carrier):
                    return InvoiceReconcileOutcome(
                        "UNVERIFIABLE",
                        detail=f"ST_RECONCILE_INVALID_TRACKING_FORMAT:{remote_track}",
                    )
                if remote_track == exp_track and is_our_carrier:
                    return InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=remote_track)
                return InvoiceReconcileOutcome("EXTERNAL_MANUAL_DISPATCH", remote_tracking_no=remote_track)

            # Empty (or literal "null") tracking: ONLY NOT_REGISTERED if all lines are strictly pre-dispatch (202/301)
            if all(st in ("202", "301") for st in stats):
                return InvoiceReconcileOutcome("NOT_REGISTERED")
            return InvoiceReconcileOutcome("UNVERIFIABLE", detail=f"ST_RECONCILE_EMPTY_TRACK_IN_STATE:{','.join(stats)}")

        return _reconcile


# ===========================================================================
# Cafe24 Admin API v2 Adapter (Own Mall + MarketPlus Gmarket/Auction)
# ===========================================================================

_CF_MARKET_KO_LABELS: dict[str, str] = {
    "self": "자사몰",
    "cafe24_own": "자사몰",
    "gmarket": "G마켓",
    "auction": "옥션",
    "11st": "11번가",
    "coupang": "쿠팡",
    "smartstore": "스마트스토어",
    "interpark": "인터파크",
    "lotteon": "롯데온",
    "ssg": "SSG",
    "tmon": "티몬",
    "wemakeprice": "위메프",
}

_CF_CANCEL_DONE_CODES: frozenset[str] = frozenset({"C40", "C41", "C42", "C43", "C47", "C48", "C49"})
_CF_RETURN_DONE_CODES: frozenset[str] = frozenset({"R40", "R41", "R42", "R43"})
_CF_EXCHANGE_DONE_CODES: frozenset[str] = frozenset({"E40"})


def _cafe24_market_label_ko(market_id: str, order_place_name: str = "") -> str:
    mk = (market_id or "").strip().lower()
    if mk in _CF_MARKET_KO_LABELS:
        return _CF_MARKET_KO_LABELS[mk]
    place = (order_place_name or "").strip()
    if place:
        return place
    return mk or "자사몰"


def _is_cf_explicit_client_4xx(reason: str) -> bool:
    if _is_explicit_client_4xx(reason):
        return True
    r = str(reason or "").upper()
    return "HTTP_422" in r or "TERMINAL_HTTP_422" in r


def _parse_strict_int(val: Any) -> Optional[int]:
    """P1-05: Parse strict integer (reject bools and non-integral floats/strings like 1.9 or 0.5)."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        return None
    s = str(val).strip()
    if not s:
        return None
    if re.fullmatch(r"[+-]?\d+", s):
        return int(s)
    return None


def _map_cafe24_item_status(
    raw_order_status: Optional[str],
    *,
    paid_flag: str = "T",
    canceled_flag: str = "F",
    item: Optional[dict[str, Any]] = None,
) -> tuple[str, Optional[str]]:
    """Map Cafe24 item `order_status` + order/item safety flags into canonical status & claim.

    Fail-closed on unknown status codes (`UNKNOWN_STAT_*`) and MarketPlus cancel requests.
    """
    code = str(raw_order_status or "").strip().upper()
    it = item if isinstance(item, dict) else {}

    if str(canceled_flag or "").strip().upper() == "T":
        return "CANCELED", None

    if code in ("N00", "N02"):
        return "PAYMENT_WAITING", None
    if code == "N10":
        status, claim = "PAYED", None
    elif code == "N20":
        status, claim = "PREPARING", None
    elif code == "N21":
        status, claim = "SHIPPING_STANDBY", None
    elif code == "N22":
        status, claim = "SHIPPING_HOLD", None
    elif code == "N30":
        status, claim = "DELIVERING", None
    elif code == "N40":
        status, claim = "DELIVERED", None
    elif code == "N50":
        status, claim = "PURCHASE_DECIDED", None
    elif code in _CF_CANCEL_DONE_CODES:
        return "CANCELED", None
    elif code.startswith("C"):
        status, claim = "PAYED", "CANCEL_REQUEST"
    elif code in _CF_RETURN_DONE_CODES:
        return "RETURNED", None
    elif code.startswith("R"):
        status, claim = "PAYED", "RETURN_REQUEST"
    elif code in _CF_EXCHANGE_DONE_CODES:
        return "EXCHANGED", None
    elif code.startswith("E"):
        status, claim = "PAYED", "EXCHANGE_REQUEST"
    else:
        status, claim = f"UNKNOWN_STAT_{code or 'EMPTY'}", None

    # R2-P0-02: Unpaid guard sets status to PAYMENT_WAITING WITHOUT skipping active claim checks!
    if str(paid_flag or "").strip().upper() == "F" and status in ("PAYED", "PREPARING", "SHIPPING_STANDBY", "SHIPPING_HOLD"):
        status = "PAYMENT_WAITING"

    # Active claim guards on non-terminal items (MarketPlus cancel requests, claim_code, partial/corrupt claim_quantity)
    if status not in ("CANCELED", "RETURNED", "EXCHANGED"):
        mk_cancel = str(it.get("market_cancel_request") or "").strip().upper()
        if mk_cancel in ("T", "Y", "TRUE", "1"):
            claim = claim or "CANCEL_REQUEST"
        if str(it.get("claim_code") or "").strip():
            claim = claim or "CLAIM_REQUEST"
        raw_cq = it.get("claim_quantity")
        if raw_cq not in (None, "", 0, "0"):
            clm_qty = _parse_strict_int(raw_cq)
            if clm_qty is None or clm_qty != 0:
                claim = claim or "CLAIM_QTY_UNVERIFIED"

    return status, claim


def _max_cafe24_iso_timestamp(order: dict[str, Any], items: Sequence[dict[str, Any]]) -> Optional[str]:
    """Return latest ISO-8601 KST/UTC timestamp across Cafe24 order & items for monotonic merge."""
    best_dt: Optional[datetime] = None
    best_raw: Optional[str] = None

    def _consider(raw: Any) -> None:
        nonlocal best_dt, best_raw
        s = str(raw or "").strip()
        if not s:
            return
        dt = _parse_iso_kst(s)
        if dt is None:
            return
        if best_dt is None or dt > best_dt:
            best_dt = dt
            best_raw = s

    for k in ("order_date", "payment_date", "cancel_date", "return_confirmed_date"):
        _consider(order.get(k))
    for it in items:
        if not isinstance(it, dict):
            continue
        for k in (
            "ordered_date",
            "shipped_date",
            "delivered_date",
            "purchaseconfirmation_date",
            "cancel_date",
            "cancel_request_date",
            "return_request_date",
            "return_confirmed_date",
            "return_collected_date",
            "refund_date",
            "exchange_request_date",
            "exchange_date",
        ):
            _consider(it.get(k))
    return best_raw


def _aggregate_cf_shipment_status(
    item_pairs: Sequence[tuple[str, Optional[str]]],
) -> tuple[str, Optional[str]]:
    """Aggregate per-item (status, claim) within one Cafe24 shipping_code (fail-closed)."""
    if not item_pairs:
        return "UNKNOWN_STAT_EMPTY", None

    first_unknown: Optional[str] = None
    first_claim: Optional[str] = None
    open_statuses: list[str] = []
    hold_statuses: list[str] = []
    incompat_statuses: list[str] = []
    canceled_statuses: list[str] = []

    for st, clm in item_pairs:
        if clm and first_claim is None:
            first_claim = clm
        if st.startswith("UNKNOWN_STAT_"):
            first_unknown = first_unknown or st
        elif st in ("PAYED", "PREPARING"):
            open_statuses.append(st)
        elif st in ("SHIPPING_STANDBY", "SHIPPING_HOLD"):
            hold_statuses.append(st)
        elif st in ("CANCELED", "RETURNED", "EXCHANGED"):
            canceled_statuses.append(st)
        else:
            incompat_statuses.append(st)

    if first_unknown is not None:
        return first_unknown, first_claim
    if first_claim is not None:
        eff_st = open_statuses[0] if open_statuses else (hold_statuses[0] if hold_statuses else "PAYED")
        return eff_st, first_claim
    if open_statuses and (hold_statuses or incompat_statuses):
        return "MIXED_STATUS_HOLD", None
    if hold_statuses:
        if incompat_statuses:
            return "MIXED_STATUS_HOLD", None
        return ("SHIPPING_HOLD" if "SHIPPING_HOLD" in hold_statuses else hold_statuses[0]), None
    if open_statuses:
        return ("PAYED" if "PAYED" in open_statuses else "PREPARING"), None
    if incompat_statuses:
        for pref in ("DELIVERED", "PURCHASE_DECIDED", "DELIVERING", "PAYMENT_WAITING"):
            if pref in incompat_statuses:
                return pref, None
        return incompat_statuses[0], None
    if canceled_statuses:
        for pref in ("CANCELED", "RETURNED", "EXCHANGED"):
            if pref in canceled_statuses:
                return pref, None
        return canceled_statuses[0], None
    return "UNKNOWN_STAT_EMPTY", None


_CF_SAFE_OAUTH_ERROR_CODES: frozenset[str] = frozenset(
    {
        "invalid_request",
        "invalid_client",
        "invalid_grant",
        "unauthorized_client",
        "unsupported_grant_type",
        "invalid_scope",
        "access_denied",
        "server_error",
        "temporarily_unavailable",
    }
)

_CF_TOKEN_PATH_LOCKS_GUARD = threading.Lock()
_CF_TOKEN_PATH_LOCKS: dict[str, threading.Lock] = {}


def _get_cf_token_path_lock(cache_path: Optional[Path]) -> threading.Lock:
    key = str(cache_path.resolve()).lower() if cache_path is not None else "__in_memory__"
    with _CF_TOKEN_PATH_LOCKS_GUARD:
        lk = _CF_TOKEN_PATH_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _CF_TOKEN_PATH_LOCKS[key] = lk
        return lk


@contextmanager
def _cf_token_file_mutex(cache_path: Optional[Path]) -> Iterator[None]:
    """P1-01: Per-path in-process thread lock + cross-process advisory lock for `cafe24_tokens.json`."""
    tlock = _get_cf_token_path_lock(cache_path)
    with tlock:
        if cache_path is None:
            yield
            return
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = cache_path.with_name(cache_path.name + ".lock")
        fh = lock_path.open("a+b")
        locked = False
        try:
            deadline = time.monotonic() + 10.0
            while True:
                try:
                    if _fcntl is not None:
                        _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX | _fcntl.LOCK_NB)
                    elif _msvcrt is not None:  # pragma: no cover - Windows
                        fh.seek(0)
                        _msvcrt.locking(fh.fileno(), _msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)
            yield
        finally:
            if locked:
                try:
                    if _fcntl is not None:
                        _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)
                    elif _msvcrt is not None:  # pragma: no cover - Windows
                        fh.seek(0)
                        _msvcrt.locking(fh.fileno(), _msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
            fh.close()


def _parse_cafe24_order_to_shipments(
    order: dict[str, Any],
    *,
    expected_shop_no: Optional[int] = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    """Normalize one Cafe24 Admin API v2 order dict (with embedded items/receivers/buyer) into shipment rows.

    Supports Cafe24 own mall (`market_id == 'self'`) AND MarketPlus (`gmarket`, `auction`, etc.)
    while preserving raw exact SKU codes (M03) and C11 safe-number priority (`virtual_phone_no`).
    Enforces P1-05 (`shop_no` match), P1-06 (explicit receiver `shipping_code` match & real `order_item_code`),
    and P0-04 (order-wide monotonic `updatedAt` so sibling shipments never suppress newer claims).
    """
    if not isinstance(order, dict):
        return [], ["INVALID_RESPONSE_SHAPE"]
    order_id = str(order.get("order_id") or "").strip()
    if not order_id:
        return [], ["MISSING_ORDER_ID"]

    raw_shop_no = order.get("shop_no")
    if raw_shop_no is None or str(raw_shop_no).strip() == "":
        if expected_shop_no is not None:
            return [], ["SHOP_NO_MISMATCH"]
        shop_no = 1
    else:
        parsed_shop_no = _parse_strict_int(raw_shop_no)
        if parsed_shop_no is None or parsed_shop_no <= 0:
            return [], ["INVALID_SHOP_NO"]
        shop_no = parsed_shop_no
        if expected_shop_no is not None and shop_no != int(expected_shop_no):
            return [], ["SHOP_NO_MISMATCH"]

    raw_items = order.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        return [], ["MISSING_ITEMS"]

    raw_receivers = order.get("receivers") if isinstance(order.get("receivers"), list) else []
    recv_by_ship: dict[str, dict[str, Any]] = {}
    conflicting_recv_scs: set[str] = set()
    fallback_recv: dict[str, Any] = {}
    any_explicit_recv_sc = False
    invalid_receiver_record = False

    def _recv_sig(r: dict[str, Any]) -> tuple[str, ...]:
        return (
            str(r.get("name") or "").strip(),
            str(r.get("virtual_phone_no") or "").strip(),
            str(r.get("cellphone") or "").strip(),
            str(r.get("phone") or "").strip(),
            str(r.get("zipcode") or "").strip(),
            str(r.get("address1") or "").strip(),
            str(r.get("address2") or "").strip(),
            str(r.get("shipping_message") or "").strip(),
        )

    def _is_valid_cf_receiver(r: Any) -> bool:
        if not isinstance(r, dict) or not r:
            return False
        has_name = bool(str(r.get("name") or "").strip())
        has_contact = bool(
            str(r.get("virtual_phone_no") or "").strip()
            or str(r.get("cellphone") or "").strip()
            or str(r.get("phone") or "").strip()
        )
        has_addr = bool(str(r.get("address1") or "").strip() or str(r.get("zipcode") or "").strip())
        return has_name and (has_contact or has_addr)

    for rv in raw_receivers:
        if not isinstance(rv, dict):
            invalid_receiver_record = True
            continue
        if expected_shop_no is not None and rv.get("shop_no") is not None:
            rv_sno = _parse_strict_int(rv["shop_no"])
            if rv_sno is None or rv_sno != int(expected_shop_no):
                return [], ["SHOP_NO_MISMATCH"]
        if not fallback_recv:
            fallback_recv = rv
        sc = str(rv.get("shipping_code") or "").strip()
        if sc:
            any_explicit_recv_sc = True
            if sc in recv_by_ship:
                if _recv_sig(recv_by_ship[sc]) != _recv_sig(rv):
                    conflicting_recv_scs.add(sc)
            else:
                recv_by_ship[sc] = rv

    buyer = order.get("buyer") if isinstance(order.get("buyer"), dict) else {}
    if expected_shop_no is not None and buyer.get("shop_no") is not None:
        by_sno = _parse_strict_int(buyer["shop_no"])
        if by_sno is None or by_sno != int(expected_shop_no):
            return [], ["SHOP_NO_MISMATCH"]
    market_id = str(order.get("market_id") or "self").strip() or "self"
    market_order_no = str(order.get("market_order_no") or "").strip()
    order_place_name = str(order.get("order_place_name") or "").strip()
    order_place_id = str(order.get("order_place_id") or "").strip()
    market_seller_id = str(order.get("market_seller_id") or "").strip()
    market_label_ko = _cafe24_market_label_ko(market_id, order_place_name)
    paid_flag = str(order.get("paid") or "T").strip().upper()
    canceled_flag = str(order.get("canceled") or "F").strip().upper()

    # Group items by shipping_code (REL_06: items[].shipping_code <-> receivers[].shipping_code)
    grouped_items: dict[str, list[dict[str, Any]]] = {}
    group_order: list[str] = []
    missing_sc_groups: set[str] = set()
    sole_recv_sc = str(fallback_recv.get("shipping_code") or "").strip() if len(raw_receivers) == 1 else ""

    # R3-P1-04: Count order_item_code across ALL items (both active AND terminated!) so
    # active-vs-terminated duplicates and cross-shipment duplicates are always detected.
    all_oic_counts: dict[str, int] = {}
    for it in raw_items:
        if not isinstance(it, dict):
            return [], ["INVALID_RESPONSE_SHAPE"]
        if expected_shop_no is not None and it.get("shop_no") is not None:
            it_sno = _parse_strict_int(it["shop_no"])
            if it_sno is None or it_sno != int(expected_shop_no):
                return [], ["SHOP_NO_MISMATCH"]
        oic_all = str(it.get("order_item_code") or "").strip()
        if oic_all:
            all_oic_counts[oic_all] = all_oic_counts.get(oic_all, 0) + 1
        raw_sc = str(it.get("shipping_code") or "").strip() or sole_recv_sc
        if raw_sc:
            sc = raw_sc
        else:
            sc = order_id
            missing_sc_groups.add(sc)
        if sc not in grouped_items:
            grouped_items[sc] = []
            group_order.append(sc)
        grouped_items[sc].append(it)

    dup_oics = {c for c, cnt in all_oic_counts.items() if cnt > 1}
    raw_order_fields = {
        k: v for k, v in order.items() if k not in ("items", "receivers", "buyer")
    }
    raw_receivers_preserved = [dict(r) if isinstance(r, dict) else r for r in raw_receivers]

    shipments: list[dict[str, Any]] = []
    order_level_issues: list[str] = []
    ordered_at = str(order.get("order_date") or order.get("payment_date") or "").strip() or None
    paid_at = str(order.get("payment_date") or "").strip() or None
    # P0-04: Order-wide latest timestamp across ALL items in the order
    order_updated_at = _max_cafe24_iso_timestamp(order, raw_items) or ordered_at

    for sc in group_order:
        sc_raw_items = grouped_items[sc]
        shp_issues: list[str] = []
        if sc in missing_sc_groups:
            shp_issues.append("MISSING_SHIPPING_CODE")
        if sc in conflicting_recv_scs:
            shp_issues.append("DUPLICATE_CONFLICTING_RECEIVER")
            rv = {}
        elif sc in recv_by_ship:
            rv = recv_by_ship[sc]
            if not _is_valid_cf_receiver(rv):
                shp_issues.append("MISSING_RECEIVERS")
        elif len(raw_receivers) == 1 and not invalid_receiver_record and not any_explicit_recv_sc and len(group_order) == 1:
            rv = fallback_recv
            if not _is_valid_cf_receiver(rv):
                shp_issues.append("MISSING_RECEIVERS")
        elif not raw_receivers or invalid_receiver_record:
            shp_issues.append("MISSING_RECEIVERS")
            rv = {}
        else:
            # P1-06: Explicit receiver shipping_code(s) present but none matches `sc` -> fail-closed!
            shp_issues.append("RECEIVER_SHIPPING_CODE_MISMATCH")
            rv = {}

        norm_items: list[dict[str, Any]] = []
        status_pairs: list[tuple[str, Optional[str]]] = []
        active_trackings: list[str] = []
        active_carriers: list[str] = []

        for idx, it in enumerate(sc_raw_items, start=1):
            oic = str(it.get("order_item_code") or "").strip()
            item_no = it.get("item_no")
            seq_no = oic or (f"{order_id}-{item_no}" if item_no is not None else f"{order_id}-{idx}")
            st_mapped, clm_mapped = _map_cafe24_item_status(
                it.get("order_status"),
                paid_flag=paid_flag,
                canceled_flag=canceled_flag,
                item=it,
            )
            if st_mapped not in ("CANCELED", "RETURNED", "EXCHANGED"):
                if not oic or oic in dup_oics:
                    # P1-06 / R3-P1-03 / R3-P1-04: Real unique order_item_code is mandatory
                    shp_issues.append("MISSING_LINE_ID")
            elif oic and oic in dup_oics:
                shp_issues.append("MISSING_LINE_ID")
            status_pairs.append((st_mapped, clm_mapped))

            parsed_qty = _parse_strict_int(it.get("quantity"))
            if parsed_qty is None:
                qty = 0
                if st_mapped not in ("CANCELED", "RETURNED", "EXCHANGED"):
                    shp_issues.append("INVALID_QUANTITY")
            else:
                qty = parsed_qty
            raw_cq = it.get("claim_quantity")
            if raw_cq in (None, "", 0, "0"):
                claim_qty = 0
            else:
                parsed_cq = _parse_strict_int(raw_cq)
                claim_qty = parsed_cq if parsed_cq is not None else -1

            # Preserve exact raw SKU codes WITHOUT strip/case-fold/normalization (M03)
            raw_cvc = it.get("custom_variant_code")
            raw_cpc = it.get("custom_product_code")
            raw_mcvc = it.get("market_custom_variant_code")

            opt_parts = [
                str(it.get("option_value") or "").strip(),
                str(it.get("additional_option_value") or "").strip(),
            ]
            opt_text = " / ".join(p for p in opt_parts if p)
            trk = str(it.get("tracking_no") or "").strip()
            car_code = str(it.get("shipping_company_code") or "").strip()
            car_name = str(it.get("shipping_company_name") or "").strip()
            if st_mapped not in ("CANCELED", "RETURNED", "EXCHANGED"):
                if trk:
                    active_trackings.append(trk)
                if car_code:
                    active_carriers.append(car_code)

            norm_items.append(
                {
                    "sequenceNo": seq_no,
                    "orderItemCode": oic,
                    "itemNo": item_no,
                    "productNo": it.get("product_no"),
                    "productCode": str(it.get("product_code") or ""),
                    "variantCode": str(it.get("variant_code") or ""),
                    "custom_variant_code": raw_cvc if isinstance(raw_cvc, str) else (str(raw_cvc) if raw_cvc is not None else None),
                    "custom_product_code": raw_cpc if isinstance(raw_cpc, str) else (str(raw_cpc) if raw_cpc is not None else None),
                    "market_custom_variant_code": raw_mcvc if isinstance(raw_mcvc, str) else (str(raw_mcvc) if raw_mcvc is not None else None),
                    "marketId": market_id,
                    "marketItemNo": str(it.get("market_item_no") or "").strip(),
                    "sellerProductName": str(it.get("product_name") or "").strip(),
                    "sellerProductItemName": opt_text,
                    "shippingCount": qty,
                    "quantity": qty,
                    "claimQuantity": claim_qty,
                    "itemStatus": st_mapped,
                    "rawOrderStatus": str(it.get("order_status") or "").strip(),
                    "statusText": str(it.get("status_text") or "").strip(),
                    "claimStatus": clm_mapped,
                    "claimCode": str(it.get("claim_code") or "").strip() or None,
                    "marketCancelRequest": str(it.get("market_cancel_request") or "").strip(),
                    "trackingNo": trk,
                    "shippingCompanyCode": car_code,
                    "shippingCompanyName": car_name,
                    "shippingCode": sc,
                    "rawItem": it,
                }
            )

        shp_status, shp_claim = _aggregate_cf_shipment_status(status_pairs)
        uniq_shp_issues = list(dict.fromkeys(shp_issues))
        if uniq_shp_issues:
            # Fail-closed shipment status so bad sibling can NEVER be packed/confirmed/dispatched
            # while allowing independently healthy sibling shipments to proceed (R3-P1-03).
            shp_status = f"UNKNOWN_STAT_{uniq_shp_issues[0]}"
        updated_at = order_updated_at

        vphone = str(rv.get("virtual_phone_no") or "").strip()
        cell = str(rv.get("cellphone") or "").strip()
        tel = str(rv.get("phone") or "").strip()
        primary_phone = cell or tel
        secondary_phone = tel if (tel and tel != primary_phone) else ""

        recv_dict: dict[str, Any] = {
            "name": str(rv.get("name") or "").strip(),
            "safeNumber": vphone,
            "receiverNumber": primary_phone,
            "tel2": secondary_phone,
            "postCode": str(rv.get("zipcode") or "").strip(),
            "addr1": str(rv.get("address1") or "").strip(),
            "addr2": str(rv.get("address2") or "").strip(),
        }
        buyer_name = str(buyer.get("name") or order.get("billing_name") or "").strip()
        buyer_phone = str(buyer.get("cellphone") or buyer.get("phone") or "").strip()
        ord_dict = {
            "name": buyer_name,
            "ordererNumber": buyer_phone,
            "tel": str(buyer.get("phone") or "").strip(),
        }
        uniq_tracks = list(dict.fromkeys(active_trackings))
        uniq_carriers = list(dict.fromkeys(active_carriers))
        invoice_no = uniq_tracks[0] if len(uniq_tracks) == 1 else ""
        carrier_code_val = uniq_carriers[0] if len(uniq_carriers) == 1 else ""

        shp_dict: dict[str, Any] = {
            "orderId": order_id,
            "shipmentBoxId": sc,
            "shippingCode": sc,
            "shopNo": shop_no,
            "status": shp_status,
            "claimStatus": shp_claim,
            "shippingStatusRaw": str(order.get("shipping_status") or "").strip(),
            "paid": paid_flag,
            "canceled": canceled_flag,
            "marketId": market_id,
            "marketLabelKo": market_label_ko,
            "marketOrderNo": market_order_no,
            "orderPlaceName": order_place_name,
            "orderPlaceId": order_place_id,
            "marketSellerId": market_seller_id,
            "orderedAt": ordered_at,
            "paidAt": paid_at,
            "updatedAt": updated_at,
            "receiver": recv_dict,
            "orderer": ord_dict,
            "parcelPrintMessage": str(rv.get("shipping_message") or "").strip(),
            "invoiceNumber": invoice_no,
            "shippingCompanyCode": carrier_code_val,
            "orderItems": norm_items,
            "rawReceiver": dict(rv),
            "rawReceivers": list(raw_receivers_preserved),
            "rawBuyer": dict(buyer),
            "rawOrder": dict(raw_order_fields),
            "rawOrderMeta": {
                "shop_no": shop_no,
                "currency": order.get("currency"),
                "payment_amount": order.get("payment_amount"),
                "shipping_status": order.get("shipping_status"),
                "multiple_addresses": order.get("multiple_addresses"),
                "store_pickup": order.get("store_pickup"),
            },
        }
        if uniq_shp_issues:
            shp_dict["_cf_shipment_issues"] = uniq_shp_issues
        shipments.append(shp_dict)

    # R3-P1-03: If ALL shipments in the order have structural issues, report them at order level
    # so callers fail-closed cleanly; if at least one independent sibling shipment is healthy,
    # keep the order snapshot (bad siblings carry `_cf_shipment_issues` and `UNKNOWN_STAT_*`).
    healthy_count = sum(1 for s in shipments if not s.get("_cf_shipment_issues"))
    if healthy_count == 0:
        for s in shipments:
            order_level_issues.extend(s.get("_cf_shipment_issues") or ())
    return shipments, list(dict.fromkeys(order_level_issues))


def _build_cafe24_order_snapshot_doc(shipments: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """P0-04 / R2-P1-03 / R3-P1-07: Wrap all shipments of one Cafe24 order into one authoritative complete snapshot doc.

    Keep `claimStatus=None` at order level (storing summary in `orderClaimSummary`) so a claim on one
    sibling shipment never bleeds onto an independent normal sibling shipment, while preserving full
    raw order/buyer/receiver business fields per D01/D04/D08.
    """
    first = shipments[0]
    order_st, order_clm = _aggregate_cf_shipment_status(
        [(str(s.get("status") or ""), s.get("claimStatus")) for s in shipments]
    )
    doc: dict[str, Any] = {
        "orderId": first["orderId"],
        "shopNo": first.get("shopNo", 1),
        "status": order_st,
        "claimStatus": None,
        "orderClaimSummary": order_clm,
        "marketId": first.get("marketId", "self"),
        "marketLabelKo": first.get("marketLabelKo", "자사몰"),
        "marketOrderNo": first.get("marketOrderNo", ""),
        "orderPlaceName": first.get("orderPlaceName", ""),
        "orderPlaceId": first.get("orderPlaceId", ""),
        "marketSellerId": first.get("marketSellerId", ""),
        "orderedAt": first.get("orderedAt"),
        "paidAt": first.get("paidAt"),
        "updatedAt": first.get("updatedAt"),
        "orderer": first.get("orderer"),
        "rawOrder": first.get("rawOrder") or {},
        "rawBuyer": first.get("rawBuyer") or {},
        "rawReceivers": first.get("rawReceivers") or [],
        "_cf_complete_snapshot": True,
        "shipments": list(shipments),
    }
    return doc


def _cf_obj_has_error(obj: Any, _depth: int = 0) -> bool:
    """R2-P0-01 / R3-P0-02: Recursively detect non-empty `error` / `errors` keys (fail-closed if too deep)."""
    if _depth > 24:
        return True
    if isinstance(obj, dict):
        for k in ("error", "errors"):
            if k in obj:
                v = obj[k]
                if v is not None and v != [] and v != {} and v != "":
                    return True
        return any(_cf_obj_has_error(v, _depth + 1) for v in obj.values())
    if isinstance(obj, list):
        return any(_cf_obj_has_error(x, _depth + 1) for x in obj)
    return False


def _inspect_cf_item_codes(entry: dict[str, Any]) -> tuple[bool, bool, set[str]]:
    """P0-01: Inspect `order_item_code` and `items` fields strictly.

    Returns (field_present, is_valid_and_consistent, codes_set).
    Explicit empty lists/strings or contradictory `order_item_code` vs `items` fail closed.
    """
    has_oic = "order_item_code" in entry
    has_items = "items" in entry
    if not has_oic and not has_items:
        return False, True, set()

    oic_set: Optional[set[str]] = None
    if has_oic:
        raw_oic = entry.get("order_item_code")
        if isinstance(raw_oic, str):
            s = raw_oic.strip()
            if not s:
                return True, False, set()
            oic_set = {s}
        elif isinstance(raw_oic, list):
            if not raw_oic:
                return True, False, set()
            parsed: set[str] = set()
            for c in raw_oic:
                s = str(c or "").strip()
                if not s:
                    return True, False, set()
                parsed.add(s)
            oic_set = parsed
        else:
            return True, False, set()

    items_set: Optional[set[str]] = None
    if has_items:
        raw_items = entry.get("items")
        if not isinstance(raw_items, list) or not raw_items:
            return True, False, set()
        parsed_it: set[str] = set()
        for it in raw_items:
            if not isinstance(it, dict):
                return True, False, set()
            s = str(it.get("order_item_code") or "").strip()
            if not s:
                return True, False, set()
            parsed_it.add(s)
        items_set = parsed_it

    if oic_set is not None and items_set is not None:
        if oic_set != items_set:
            return True, False, set()
        return True, True, oic_set
    final_set = oic_set if oic_set is not None else (items_set or set())
    return True, bool(final_set), final_set


def _validate_cf_confirm_response(
    raw: RawHttpResponse,
    expected_order_id: str,
    expected_item_codes: Sequence[str] = (),
) -> tuple[str, str]:
    """P0-01 / R2-P0-01 / R3-P0-02: Strictly verify Cafe24 `PUT /api/v2/admin/orders` 2xx body.

    Insufficient confirmation evidence or mixed error+success partial responses stay `UNKNOWN`
    so GET reconciliation verifies actual server state instead of falsely marking CONFIRMED or FAILED.
    """
    try:
        body = json.loads(raw.body.decode("utf-8"))
    except Exception:
        return "UNKNOWN", "CF_CONFIRM_INVALID_JSON_BODY"
    if not isinstance(body, dict):
        return "UNKNOWN", "CF_CONFIRM_NON_OBJECT_BODY"

    matched_entries: list[dict[str, Any]] = []
    orders = body.get("orders")
    if isinstance(orders, list):
        for entry in orders:
            if isinstance(entry, dict) and str(entry.get("order_id") or "").strip() == expected_order_id:
                matched_entries.append(entry)
    ord_single = body.get("order")
    if isinstance(ord_single, dict) and str(ord_single.get("order_id") or "").strip() == expected_order_id:
        matched_entries.append(ord_single)

    if _cf_obj_has_error(body):
        if matched_entries:
            return "UNKNOWN", "CF_CONFIRM_PARTIAL_OR_AMBIGUOUS_BODY"
        return "FAILED", "CF_CONFIRM_API_ERROR_IN_BODY"

    if not matched_entries:
        if isinstance(orders, list) and orders:
            return "UNKNOWN", "CF_CONFIRM_ORDER_ID_MISSING_IN_BODY"
        return "UNKNOWN", "CF_CONFIRM_UNCONFIRMED_EMPTY_BODY"

    exp_codes = {str(c).strip() for c in expected_item_codes if str(c).strip()}
    if exp_codes:
        resp_codes: set[str] = set()
        for entry in matched_entries:
            present, valid, codes = _inspect_cf_item_codes(entry)
            if present and not valid:
                return "UNKNOWN", "CF_CONFIRM_INVALID_OR_CONFLICTING_ITEMS_IN_BODY"
            resp_codes.update(codes)
        if not resp_codes:
            return "UNKNOWN", "CF_CONFIRM_MISSING_ITEM_CODES_IN_BODY"
        if not exp_codes.issubset(resp_codes):
            return "UNKNOWN", "CF_CONFIRM_PARTIAL_ITEMS_IN_BODY"
    return "CONFIRMED", "CF_CONFIRM_OK"


def _validate_cf_shipment_response(
    raw: RawHttpResponse,
    expected_order_id: str,
    expected_shipping_code: str,
    expected_tracking: str,
    expected_carrier: str,
    expected_item_codes: Sequence[str] = (),
) -> tuple[str, str]:
    """P0-01 / R2-P0-01 / R3-P0-02: Strictly verify Cafe24 `POST /orders/{order_id}/shipments` 2xx body.

    Requires positive confirmation of shipping_code, tracking_no, shipping_company_code (and
    consistent non-empty order_item_code/items whenever present). Missing/empty/contradictory
    fields or mixed error+success bodies stay `UNKNOWN` so GET reconciliation verifies safely.
    """
    try:
        body = json.loads(raw.body.decode("utf-8"))
    except Exception:
        return "UNKNOWN", "CF_DISPATCH_INVALID_JSON_BODY"
    if not isinstance(body, dict):
        return "UNKNOWN", "CF_DISPATCH_NON_OBJECT_BODY"

    shp = body.get("shipment")
    has_shp = isinstance(shp, dict) and bool(shp)
    if _cf_obj_has_error(body):
        if has_shp:
            return "UNKNOWN", "CF_DISPATCH_PARTIAL_OR_AMBIGUOUS_BODY"
        return "FAILED", "CF_DISPATCH_API_ERROR_IN_BODY"
    if not has_shp:
        return "UNKNOWN", "CF_DISPATCH_MISSING_SHIPMENT_BODY"
    assert isinstance(shp, dict)

    resp_oid = str(shp.get("order_id") or "").strip()
    if resp_oid and resp_oid != expected_order_id:
        return "UNKNOWN", "CF_DISPATCH_ORDER_ID_MISMATCH"
    resp_sc = str(shp.get("shipping_code") or "").strip()
    if not resp_sc or (expected_shipping_code and resp_sc != expected_shipping_code):
        return "UNKNOWN", "CF_DISPATCH_SHIPPING_CODE_MISSING_OR_MISMATCH"
    resp_trk = str(shp.get("tracking_no") or "").strip().replace("-", "").replace(" ", "")
    exp_trk = str(expected_tracking or "").strip().replace("-", "").replace(" ", "")
    if not resp_trk or (exp_trk and resp_trk != exp_trk):
        return "UNKNOWN", "CF_DISPATCH_TRACKING_MISSING_OR_MISMATCH"
    resp_car = str(shp.get("shipping_company_code") or "").strip()
    if not resp_car or (expected_carrier and resp_car != expected_carrier):
        return "UNKNOWN", "CF_DISPATCH_CARRIER_MISSING_OR_MISMATCH"
    exp_codes = {str(c).strip() for c in expected_item_codes if str(c).strip()}
    if exp_codes:
        present, valid, resp_codes = _inspect_cf_item_codes(shp)
        if present:
            if not valid or not resp_codes or not exp_codes.issubset(resp_codes):
                return "UNKNOWN", "CF_DISPATCH_INVALID_OR_PARTIAL_ITEMS_IN_BODY"
    return "REGISTERED", "CF_DISPATCH_OK"


@dataclass(frozen=True)
class Cafe24Credentials:
    mall_id: str
    client_id: str
    client_secret: str = field(repr=False)
    refresh_token: str = field(default="", repr=False)
    access_token: str = field(default="", repr=False)
    redirect_uri: str = ""
    api_version: str = CF_DEFAULT_API_VERSION
    shop_no: int = 1
    token_cache_path: Optional[Path] = None
    carrier_code: str = ""
    api_host_override: str = ""

    @property
    def api_host(self) -> str:
        if self.api_host_override.strip():
            return self.api_host_override.rstrip("/")
        return f"https://{self.mall_id}.cafe24api.com"


class Cafe24ChannelAdapter:
    """Cafe24 Admin API v2 Adapter (Own Mall + MarketPlus Gmarket/Auction).

    Verified endpoints:
    - OAuth2 token refresh (rotating refresh_token): `POST /api/v2/oauth/token`
    - Orders read (own mall + MarketPlus): `GET /api/v2/admin/orders?embed=items,receivers,buyer`
    - Single order detail / GET reconcile: `GET /api/v2/admin/orders/{order_id}?embed=items,receivers,buyer`
    - Carriers lookup (Hanjin code): `GET /api/v2/admin/carriers?limit=100`
    - Order confirm (N10 -> N20): `PUT /api/v2/admin/orders` (`process_status="prepare"`)
    - Invoice register (N20 -> N30): `POST /api/v2/admin/orders/{order_id}/shipments` (`status="shipping"`)
    - Hard O10 guard: `allow_live_writes=False` blocks live network mutations with `LiveWriteNotApprovedError`.
    """

    def __init__(
        self,
        account_code: str,
        credentials: Cafe24Credentials,
        *,
        http_sender: Optional[HttpSender] = None,
        allow_live_writes: bool = False,
        sleep_fn: Callable[[float], None] = time.sleep,
        logger: Optional[WorkLogger] = None,
    ) -> None:
        self.account_code = account_code
        self.channel_prefix = "CF"
        self.credentials = credentials
        self._is_live_transport = http_sender is None
        self._sender: HttpSender = http_sender or _stdlib_http_sender()
        self.allow_live_writes = allow_live_writes
        self._sleep = sleep_fn
        self.logger: Optional[WorkLogger] = logger
        self._http_traces: dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]] = {}
        self._dlv_meta_cache: dict[str, dict[str, Any]] = {}
        self._token_lock = threading.Lock()
        self._cached_access_token: str = credentials.access_token.strip()
        self._cached_access_expires_at: Optional[datetime] = None
        self._cached_refresh_token: str = credentials.refresh_token.strip()
        self._prefer_memory_refresh: bool = False
        self._rejected_access_tokens: set[str] = set()
        self._resolved_hanjin_carrier_code: str = credentials.carrier_code.strip()
        self._last_live_req_ts: float = 0.0

    def _guard_write_allowed(self, operation: str) -> None:
        if not self.allow_live_writes:
            raise LiveWriteNotApprovedError(
                f"O10_LIVE_WRITE_BLOCKED:{self.account_code}:{operation} (allow_live_writes=False)"
            )

    def _pace_live_request(self, min_interval_sec: float = 0.35) -> None:
        if not self._is_live_transport:
            return
        now = time.monotonic()
        wait_s = min_interval_sec - (now - self._last_live_req_ts)
        if wait_s > 0:
            self._sleep(wait_s)
        self._last_live_req_ts = time.monotonic()

    def _maybe_backoff_bucket(self, headers: dict[str, str]) -> None:
        if not self._is_live_transport:
            return
        raw = headers.get("x-api-call-limit") or headers.get("X-Api-Call-Limit") or ""
        if "/" in raw:
            try:
                used_s, max_s = raw.split("/", 1)
                if int(max_s.strip()) - int(used_s.strip()) <= 3:
                    self._sleep(0.6)
            except Exception:
                pass

    def _load_token_cache_file(self, *, strict: bool = False) -> dict[str, Any]:
        cpath = self.credentials.token_cache_path
        if cpath is None or not cpath.exists():
            return {}
        try:
            obj = json.loads(cpath.read_text(encoding="utf-8"))
        except Exception as exc:
            if strict:
                raise RuntimeError(f"CF_TOKEN_CACHE_READ_FAILED:{self.account_code}") from exc
            return {}
        if not isinstance(obj, dict):
            if strict:
                raise RuntimeError(f"CF_TOKEN_CACHE_INVALID_SHAPE:{self.account_code}")
            return {}
        return obj

    def _save_token_cache_file(self, cache: dict[str, Any]) -> None:
        cpath = self.credentials.token_cache_path
        if cpath is None:
            return
        cpath.parent.mkdir(parents=True, exist_ok=True)
        tmp = cpath.with_name(f"{cpath.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        try:
            tmp.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(cpath)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    def _invalidate_cached_access_token(self, rejected_token: Optional[str] = None) -> None:
        """R2-P2-01 / R3-P1-09 / R3-P2-01: Clear rejected access_token from memory AND file cache safely."""
        with _cf_token_file_mutex(self.credentials.token_cache_path):
            if rejected_token and rejected_token.strip():
                self._rejected_access_tokens.add(rejected_token.strip())
            if self._cached_access_token:
                self._rejected_access_tokens.add(self._cached_access_token.strip())
            self._cached_access_token = ""
            self._cached_access_expires_at = None
            if self.credentials.token_cache_path is not None and self.credentials.token_cache_path.exists():
                try:
                    cache = self._load_token_cache_file(strict=True)
                except RuntimeError:
                    self._prefer_memory_refresh = True
                    return
                raw_entry = cache.get(self.account_code)
                if self._cache_entry_matches_account(raw_entry):
                    stored_at = str(raw_entry.get("access_token") or "").strip()
                    if rejected_token is None or stored_at == rejected_token.strip():
                        updated_entry = dict(raw_entry)
                        updated_entry["access_token"] = ""
                        updated_entry["expires_at"] = ""
                        cache[self.account_code] = updated_entry
                        try:
                            self._save_token_cache_file(cache)
                        except OSError:
                            self._prefer_memory_refresh = True
                            if self.logger is not None:
                                self.logger.emit(
                                    level="WARNING",
                                    category="IMPORTANT_NOTICE",
                                    phase="AUTH",
                                    account_code=self.account_code,
                                    message_ko=f"[{self.account_code}] 거절된 카페24 access_token 캐시 파일 무효화 저장에 실패했습니다.",
                                )

    def _cache_entry_matches_account(self, entry: Any) -> bool:
        """P2-03 / R2-P2-02: Require exact mall_id match and (when present) exact client_id match."""
        if not isinstance(entry, dict):
            return False
        if str(entry.get("mall_id") or "").strip() != self.credentials.mall_id:
            return False
        stored_cid = str(entry.get("client_id") or "").strip()
        if stored_cid and stored_cid != self.credentials.client_id:
            return False
        return True

    def _ensure_access_token(self, *, force_refresh: bool = False) -> str:
        with _cf_token_file_mutex(self.credentials.token_cache_path):
            now_kst = datetime.now(KST)
            if not force_refresh and self._cached_access_token and not self._prefer_memory_refresh:
                if self._cached_access_expires_at is None:
                    if not self._cached_refresh_token and self.credentials.token_cache_path is None:
                        return self._cached_access_token
                elif self._cached_access_expires_at > now_kst + timedelta(minutes=5):
                    return self._cached_access_token

            # P1-06: Validate existing token cache BEFORE calling OAuth refresh so a corrupt cache
            # never consumes/rotates the user's refresh_token before failing on save!
            cache = self._load_token_cache_file(strict=True)
            raw_entry = cache.get(self.account_code)
            entry = raw_entry if self._cache_entry_matches_account(raw_entry) else {}
            # R2-P2-02: Legacy cache entries lacking `client_id` MUST NOT reuse `access_token` directly;
            # force a 1-time OAuth refresh (which proves client_id:client_secret ownership on Cafe24)
            # and migrate the cache entry by persisting `client_id`.
            entry_has_verified_client = bool(entry and str(entry.get("client_id") or "").strip() == self.credentials.client_id)

            if not force_refresh and not self._prefer_memory_refresh and entry_has_verified_client:
                file_at = str(entry.get("access_token") or "").strip()
                file_exp = _parse_iso_kst(str(entry.get("expires_at") or "").strip())
                if file_at and file_exp is not None and file_exp > now_kst + timedelta(minutes=5):
                    self._cached_access_token = file_at
                    self._cached_access_expires_at = file_exp
                    file_rt = str(entry.get("refresh_token") or "").strip()
                    if file_rt:
                        self._cached_refresh_token = file_rt
                    return file_at

            # P1-01: When a previous cache save failed, keep the newer rotated in-memory refresh_token
            # prioritized over the stale disk entry so it is never overwritten by an invalidated token.
            if self._prefer_memory_refresh and self._cached_refresh_token:
                refresh_tok = self._cached_refresh_token
            else:
                refresh_tok = (
                    str(entry.get("refresh_token") or "").strip()
                    or self._cached_refresh_token
                    or self.credentials.refresh_token.strip()
                )
            if refresh_tok:
                basic = base64.b64encode(
                    f"{self.credentials.client_id}:{self.credentials.client_secret}".encode("utf-8")
                ).decode("ascii")
                ex = RawHttpExchange(
                    method="POST",
                    url=f"{self.credentials.api_host}/api/v2/oauth/token",
                    headers={
                        "Authorization": f"Basic {basic}",
                        "Content-Type": "application/x-www-form-urlencoded",
                    },
                    body_bytes=urlencode(
                        {"grant_type": "refresh_token", "refresh_token": refresh_tok}
                    ).encode("utf-8"),
                )
                raw = self._sender(ex)
                if 200 <= raw.status < 300:
                    try:
                        payload = json.loads(raw.body.decode("utf-8"))
                    except Exception as exc:
                        raise RuntimeError(f"CF_OAUTH_INVALID_JSON:{self.account_code}") from exc
                    new_at = str(payload.get("access_token") or "").strip()
                    if not new_at:
                        raise RuntimeError(f"CF_OAUTH_MISSING_ACCESS_TOKEN:{self.account_code}")
                    new_rt = str(payload.get("refresh_token") or refresh_tok).strip()
                    exp_str = str(payload.get("expires_at") or "").strip()
                    exp_dt = _parse_iso_kst(exp_str) or (now_kst + timedelta(minutes=110))
                    self._cached_refresh_token = new_rt
                    self._prefer_memory_refresh = True
                    # R3-P1-09: Strict re-read under mutex before saving so read/parse failure NEVER wipes sibling accounts
                    try:
                        latest_cache = self._load_token_cache_file(strict=True)
                    except RuntimeError:
                        self._cached_access_token = ""
                        self._cached_access_expires_at = None
                        raise
                    latest_cache[self.account_code] = {
                        "mall_id": self.credentials.mall_id,
                        "client_id": self.credentials.client_id,
                        "access_token": new_at,
                        "expires_at": exp_str or exp_dt.isoformat(),
                        "refresh_token": new_rt,
                        "refresh_token_expires_at": str(payload.get("refresh_token_expires_at") or ""),
                        "updated_at_kst": datetime.now(KST).isoformat(),
                    }
                    try:
                        self._save_token_cache_file(latest_cache)
                    except OSError as exc:
                        self._cached_access_token = ""
                        self._cached_access_expires_at = None
                        raise RuntimeError(f"CF_TOKEN_CACHE_SAVE_FAILED:{self.account_code}") from exc
                    self._rejected_access_tokens.discard(new_at)
                    self._cached_access_token = new_at
                    self._cached_access_expires_at = exp_dt
                    self._prefer_memory_refresh = False
                    return new_at
                # P2-01: Allowlisted OAuth error code + HTTP status ONLY (never leak raw body/secrets)
                err_code = f"HTTP_{raw.status}"
                try:
                    ep = json.loads(raw.body.decode("utf-8", errors="replace"))
                    if isinstance(ep, dict):
                        raw_ec = str(ep.get("error") or "").strip().lower()
                        if raw_ec in _CF_SAFE_OAUTH_ERROR_CODES:
                            err_code = f"HTTP_{raw.status}:{raw_ec}"
                except Exception:
                    pass
                raise RuntimeError(f"CF_OAUTH_REFRESH_FAILED:{self.account_code}:{err_code}")

            if not force_refresh and self._cached_access_token and self._cached_access_token not in self._rejected_access_tokens:
                return self._cached_access_token
            env_at = self.credentials.access_token.strip()
            if not force_refresh and env_at and env_at not in self._rejected_access_tokens:
                self._cached_access_token = env_at
                return self._cached_access_token
            raise RuntimeError(f"CF_NO_USABLE_TOKEN:{self.account_code}")

    def _auth_headers(self, token: str) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Cafe24-Api-Version": self.credentials.api_version or CF_DEFAULT_API_VERSION,
        }

    def _to_attempt_outcome(self, ex: RawHttpExchange) -> HttpAttemptOutcome:
        try:
            raw = self._sender(ex)
        except Exception:
            return HttpAttemptOutcome(status_code=503, value=None)
        self._maybe_backoff_bucket(raw.headers)
        ra_raw = raw.headers.get("retry-after")
        ra_sec = int(float(ra_raw)) if ra_raw and ra_raw.replace(".", "", 1).isdigit() else None
        return HttpAttemptOutcome(status_code=raw.status, value=raw, retry_after_seconds=ra_sec)

    def _remember_shipment_meta(self, shipments: Sequence[dict[str, Any]]) -> None:
        _MAX_META_CACHE = 2000
        for shp in shipments:
            sc = str(shp.get("shipmentBoxId") or shp.get("shippingCode") or "").strip()
            oid = str(shp.get("orderId") or "").strip()
            if not (sc and oid):
                continue
            items = [dict(it) for it in (shp.get("orderItems") or []) if isinstance(it, dict)]
            codes = [
                str(it.get("orderItemCode") or "").strip()
                for it in items
                if str(it.get("itemStatus") or "").strip().upper() not in ("CANCELED", "RETURNED", "EXCHANGED")
                and str(it.get("orderItemCode") or "").strip()
            ]
            if sc in self._dlv_meta_cache:
                del self._dlv_meta_cache[sc]
            self._dlv_meta_cache[sc] = {
                "orderId": oid,
                "shippingCode": sc,
                "shopNo": int(shp.get("shopNo") or self.credentials.shop_no or 1),
                "orderItemCodes": codes,
                "orderItems": items,
            }
            while len(self._dlv_meta_cache) > _MAX_META_CACHE:
                self._dlv_meta_cache.pop(next(iter(self._dlv_meta_cache)))

    def consume_http_traces(self) -> dict[tuple[Any, ...], list[tuple[HttpAttemptRecord, ...]]]:
        """F15: Drain recorded per-request HTTP retry attempt logs."""
        out = self._http_traces
        self._http_traces = {}
        return out

    def _record_trace(self, req: Request, logs: tuple[HttpAttemptRecord, ...]) -> None:
        key = (req.stream, req.method, tuple(req.params), tuple(req.ids))
        self._http_traces.setdefault(key, []).append(logs)

    def _cf_get_json(
        self,
        stream_name: str,
        path: str,
        params: Optional[dict[str, str]] = None,
        *,
        ids: tuple[str, ...] = (),
    ) -> tuple[Request, Optional[RawHttpResponse], Optional[dict[str, Any]], list[str]]:
        base_url = f"{self.credentials.api_host}{path}"
        param_items = tuple(sorted((k, str(v)) for k, v in (params or {}).items()))
        req = Request(
            account=self.account_code,
            stream=stream_name,
            method="GET",
            url=base_url,
            params=param_items,
            ids=ids,
        )
        query_str = urlencode(param_items) if param_items else ""
        full_url = f"{base_url}?{query_str}" if query_str else base_url

        try:
            self._ensure_access_token(force_refresh=False)
        except Exception as exc:
            return req, None, None, [f"AUTH_ERROR:{exc}"]

        captured_logs: list[HttpAttemptRecord] = []
        last_used_tok: list[str] = [""]

        def _do_call(attempt_no: int) -> HttpAttemptOutcome:
            self._pace_live_request()
            tok = self._ensure_access_token(force_refresh=False)
            last_used_tok[0] = tok
            ex = RawHttpExchange(method="GET", url=full_url, headers=self._auth_headers(tok))
            out = self._to_attempt_outcome(ex)
            captured_logs.append(
                HttpAttemptRecord(
                    attempt_no,
                    out.status_code,
                    "SUCCESS" if 200 <= out.status_code < 300 else "RETRYABLE_ERROR",
                    None if 200 <= out.status_code < 300 else f"HTTP_{out.status_code}",
                )
            )
            return out

        def _do_refresh() -> None:
            self._invalidate_cached_access_token(last_used_tok[0] or None)
            self._ensure_access_token(force_refresh=True)

        try:
            res = execute_bounded_http("READ", _do_call, refresh_auth_fn=_do_refresh)
        except Exception as exc:
            # P2-02 / R2-P2-01: Preserve HTTP 401 attempt trace AND invalidate rejected token cleanly
            if captured_logs:
                self._record_trace(req, tuple(captured_logs))
            self._invalidate_cached_access_token(last_used_tok[0] or None)
            return req, None, None, [f"AUTH_REFRESH_FAILED:{exc}"]
        self._record_trace(req, res.attempt_logs)
        if res.status != "SUCCESS" or res.value is None:
            last_st = res.attempt_logs[-1].status_code if res.attempt_logs else 503
            if last_st == 401:
                self._invalidate_cached_access_token(last_used_tok[0] or None)
            return req, None, None, [f"HTTP_{last_st or 503}:{res.reason}"]

        raw: RawHttpResponse = res.value
        try:
            parsed = json.loads(raw.body.decode("utf-8"))
        except Exception:
            return req, raw, None, ["JSON_PARSE_ERROR"]
        if not isinstance(parsed, dict):
            return req, raw, None, ["INVALID_RESPONSE_SHAPE"]
        if _cf_obj_has_error(parsed):
            # P0-02: Fail-closed on HTTP 200 GET responses carrying top-level/nested error/errors
            return req, raw, None, ["API_ERROR_IN_BODY"]
        return req, raw, parsed, []

    def _fetch_orders_date_window(
        self,
        stream_name: str,
        *,
        date_type: str,
        start_d: date,
        end_d: date,
        page_limit: int = 100,
        max_pages: int = 50,
    ) -> tuple[ReadResult, set[str]]:
        attempts: list[Attempt] = []
        sources: list[Source] = []
        issues: list[str] = []
        observed_oids: set[str] = set()
        label_ko = _stream_label_ko(stream_name)

        offset = 0
        for page_no in range(1, max_pages + 1):
            params = {
                "shop_no": str(self.credentials.shop_no),
                "date_type": date_type,
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "embed": "items,receivers,buyer",
                "limit": str(page_limit),
                "offset": str(offset),
            }
            req, raw, parsed, err_issues = self._cf_get_json(stream_name, "/api/v2/admin/orders", params)
            attempt_idx = len(attempts)
            if err_issues or parsed is None:
                issues.extend(err_issues or ["EMPTY_RESPONSE"])
                resp = Response(
                    status=raw.status if raw is not None else 503,
                    body=raw.body if raw is not None else b"",
                    received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
                )
                attempts.append(Attempt(request=req, response=resp, error=",".join(err_issues or ["EMPTY_RESPONSE"])))
                if self.logger is not None:
                    self.logger.emit(
                        level="WARNING",
                        category="GENERAL",
                        phase="QUERY",
                        account_code=self.account_code,
                        message_ko=f"[{self.account_code}] {label_ko} {page_no}페이지 조회 실패 ({','.join(err_issues)})",
                    )
                break

            orders = parsed.get("orders")
            if not isinstance(orders, list):
                issues.append("INVALID_RESPONSE_SHAPE")
                resp = Response(
                    status=raw.status if raw is not None else 200,
                    body=raw.body if raw is not None else b"",
                    received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
                )
                attempts.append(Attempt(request=req, response=resp, error="INVALID_RESPONSE_SHAPE"))
                break

            page_order_docs: list[dict[str, Any]] = []
            rejected_orders: list[dict[str, Any]] = []
            page_ship_cnt = 0
            for ord_obj in orders:
                ships, ord_issues = _parse_cafe24_order_to_shipments(
                    ord_obj, expected_shop_no=self.credentials.shop_no
                )
                if ord_issues:
                    issues.extend(ord_issues)
                    # P1-D: Preserve full raw order payload (incl. conflicting raw receivers) for api_business_results
                    rejected_orders.append({"issues": list(ord_issues), "rawOrder": ord_obj})
                    continue
                if not ships:
                    continue
                self._remember_shipment_meta(ships)
                oid_s = str(ships[0].get("orderId") or "").strip()
                if oid_s:
                    observed_oids.add(oid_s)
                page_ship_cnt += len(ships)
                # P0-04: Emit one complete authoritative order snapshot per Cafe24 order
                page_order_docs.append(_build_cafe24_order_snapshot_doc(ships))

            norm_body_obj: dict[str, Any] = {"data": page_order_docs}
            if rejected_orders:
                norm_body_obj["rejected_orders"] = rejected_orders
            norm_payload = json.dumps(norm_body_obj, ensure_ascii=False).encode("utf-8")
            resp = Response(
                status=200,
                body=norm_payload,
                received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
            )
            attempts.append(Attempt(request=req, response=resp, error=None))
            for idx, odoc in enumerate(page_order_docs):
                for shp in odoc.get("shipments") or ():
                    if isinstance(shp, dict) and shp.get("shipmentBoxId"):
                        sources.append(
                            Source(
                                attempt_index=attempt_idx,
                                object_path=f"data[{idx}]",
                                kind="CF_DELIVERY",
                                id=str(shp["shipmentBoxId"]),
                            )
                        )

            if self.logger is not None:
                self.logger.emit(
                    level="INFO",
                    category="GENERAL",
                    phase="QUERY",
                    account_code=self.account_code,
                    message_ko=f"[{self.account_code}] {label_ko} {page_no}페이지 수신 (주문 {len(orders)}건 / 배송 {page_ship_cnt}건)",
                )

            if len(orders) < page_limit:
                break
            if page_no >= max_pages:
                # P1-03: Full final page at max_pages ceiling MUST fail-closed (never silently truncate)
                issues.append("PAGE_LIMIT_EXCEEDED")
                break
            offset += page_limit

        uniq_issues = tuple(dict.fromkeys(issues))
        return (
            ReadResult(
                attempts=tuple(attempts),
                sources=tuple(sources),
                issues=uniq_issues,
                terminal=not uniq_issues,
            ),
            observed_oids,
        )

    def _fetch_order_detail_with_shipments(
        self,
        order_id: str,
        *,
        stream_name: str = "CF_SINGLE_DETAIL",
    ) -> tuple[list[dict[str, Any]], ReadResult]:
        oid = str(order_id or "").strip()
        if not oid:
            return [], ReadResult(attempts=(), sources=(), issues=("EMPTY_ORDER_ID",), terminal=False)
        path = f"/api/v2/admin/orders/{url_quote(oid, safe='')}"
        req, raw, parsed, err_issues = self._cf_get_json(
            stream_name,
            path,
            {"shop_no": str(self.credentials.shop_no), "embed": "items,receivers,buyer"},
            ids=(oid,),
        )
        if err_issues or parsed is None:
            resp = Response(
                status=raw.status if raw is not None else 503,
                body=raw.body if raw is not None else b"",
                received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
            )
            iss = tuple(err_issues or ("EMPTY_RESPONSE",))
            return [], ReadResult(
                attempts=(Attempt(request=req, response=resp, error=",".join(iss)),),
                sources=(),
                issues=iss,
                terminal=False,
            )
        ord_obj = parsed.get("order")
        if not isinstance(ord_obj, dict):
            resp = Response(
                status=raw.status if raw is not None else 200,
                body=raw.body if raw is not None else b"",
                received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
            )
            return [], ReadResult(
                attempts=(Attempt(request=req, response=resp, error="EMPTY_ORDER_DETAIL"),),
                sources=(),
                issues=("EMPTY_ORDER_DETAIL",),
                terminal=False,
            )
        # P2-05: Reject unrelated order_id response on single-order detail read
        resp_oid = str(ord_obj.get("order_id") or "").strip()
        if resp_oid != oid:
            resp = Response(
                status=raw.status if raw is not None else 200,
                body=raw.body if raw is not None else b"",
                received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
            )
            return [], ReadResult(
                attempts=(Attempt(request=req, response=resp, error="ORDER_ID_MISMATCH"),),
                sources=(),
                issues=("ORDER_ID_MISMATCH",),
                terminal=False,
            )
        ships, ord_issues = _parse_cafe24_order_to_shipments(
            ord_obj, expected_shop_no=self.credentials.shop_no
        )
        if ord_issues or not ships:
            resp = Response(
                status=raw.status if raw is not None else 200,
                body=raw.body if raw is not None else b"",
                received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
            )
            iss = tuple(ord_issues or ("EMPTY_ORDER_DETAIL",))
            return [], ReadResult(
                attempts=(Attempt(request=req, response=resp, error=",".join(iss)),),
                sources=(),
                issues=iss,
                terminal=False,
            )
        self._remember_shipment_meta(ships)
        order_doc = _build_cafe24_order_snapshot_doc(ships)
        norm_payload = json.dumps({"data": [order_doc]}, ensure_ascii=False).encode("utf-8")
        resp = Response(
            status=200,
            body=norm_payload,
            received_at=raw.received_at if raw is not None else datetime.now(timezone.utc),
        )
        sources = tuple(
            Source(
                attempt_index=0,
                object_path="data[0]",
                kind="CF_DELIVERY",
                id=str(shp["shipmentBoxId"]),
            )
            for shp in ships
            if shp.get("shipmentBoxId")
        )
        return ships, ReadResult(
            attempts=(Attempt(request=req, response=resp, error=None),),
            sources=sources,
            issues=(),
            terminal=True,
        )

    def fetch_order_detail(
        self,
        order_id: str,
        *,
        stream_name: str = "CF_SINGLE_DETAIL",
    ) -> ReadResult:
        _ships, rr = self._fetch_order_detail_with_shipments(order_id, stream_name=stream_name)
        return rr

    def _resolve_hanjin_carrier_code(self) -> Optional[str]:
        if self._resolved_hanjin_carrier_code:
            return self._resolved_hanjin_carrier_code
        _req, _resp, parsed, err_issues = self._cf_get_json(
            "CF_CARRIERS",
            "/api/v2/admin/carriers",
            {"shop_no": str(self.credentials.shop_no), "limit": "100"},
        )
        if err_issues or not isinstance(parsed, dict):
            return None
        carriers = parsed.get("carriers")
        if not isinstance(carriers, list):
            return None
        for c in carriers:
            if not isinstance(c, dict):
                continue
            if c.get("shop_no") is not None:
                c_sno = _parse_strict_int(c["shop_no"])
                if c_sno is None or c_sno != int(self.credentials.shop_no):
                    continue
            cname = str(c.get("shipping_carrier") or c.get("name") or "").strip()
            ccode = str(c.get("shipping_carrier_code") or c.get("shipping_company_code") or "").strip()
            if ccode and ("한진" in cname or "hanjin" in cname.lower()):
                self._resolved_hanjin_carrier_code = ccode
                return ccode
        return None

    def _resolve_cf_date_range(
        self,
        work_date: date,
        *,
        checkpoint_iso: Optional[str],
        cutoff_kst: Optional[datetime],
        default_lookback_days: int,
    ) -> tuple[date, date]:
        end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        end_d = end_dt.date()
        earliest_d = end_d - timedelta(days=MAX_LOOKBACK_DAYS)
        cp_dt = _parse_iso_kst(checkpoint_iso)
        if cp_dt is not None:
            # 1-day overlap so date-level boundary changes are never missed
            start_d = max(cp_dt.date() - timedelta(days=1), earliest_d)
        else:
            start_d = max(end_d - timedelta(days=min(default_lookback_days, MAX_LOOKBACK_DAYS)), earliest_d)
        if start_d > end_d:
            start_d = end_d
        return start_d, end_d

    def fetch_full_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = MAX_LOOKBACK_DAYS,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Full Cafe24 order sync (own mall + MarketPlus Gmarket/Auction) across order_date & pay_date."""
        pfr = pending_failed_ranges or {}
        end_dt = cutoff_kst.astimezone(KST) if cutoff_kst is not None else compute_kst_cutoff(work_date)
        end_d = end_dt.date()
        start_d = end_d - timedelta(days=min(max(1, lookback_days), MAX_LOOKBACK_DAYS))

        streams: list[tuple[str, ReadResult]] = []
        observed_oids: set[str] = set()
        for sname, dtype in (("CF_ORDERS_ORDER_DATE", "order_date"), ("CF_ORDERS_PAY_DATE", "pay_date")):
            for rf, rt in _merge_cp_pending_date_ranges(start_d, end_d, pfr.get(sname)):
                rr, oids_seen = self._fetch_orders_date_window(sname, date_type=dtype, start_d=rf, end_d=rt)
                streams.append((sname, rr))
                observed_oids.update(oids_seen)

        refresh_oids = [
            oid
            for oid in dict.fromkeys(
                str(x).strip() for x in [*(open_order_ids or ()), *(pending_discovery_ids or ())] if str(x).strip()
            )
            if oid not in observed_oids
        ]
        for oid in refresh_oids:
            streams.append(("CF_OPEN_REFRESH", self.fetch_order_detail(oid, stream_name="CF_OPEN_REFRESH")))
        return streams

    def fetch_incremental_q_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 3,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        """Incremental Cafe24 Q sync + refresh of open unshipped orders (catches claims/dispatches)."""
        scps = stream_checkpoints or {}
        pfr = pending_failed_ranges or {}
        streams: list[tuple[str, ReadResult]] = []
        observed_oids: set[str] = set()

        for sname, dtype in (("CF_ORDERS_ORDER_DATE", "order_date"), ("CF_ORDERS_PAY_DATE", "pay_date")):
            # P1-02: Do not borrow another stream's cursor when stream_checkpoints is explicitly provided
            cp = scps.get(sname) if stream_checkpoints is not None else checkpoint_iso
            s_d, e_d = self._resolve_cf_date_range(
                work_date, checkpoint_iso=cp, cutoff_kst=cutoff_kst, default_lookback_days=lookback_days
            )
            for rf, rt in _merge_cp_pending_date_ranges(s_d, e_d, pfr.get(sname)):
                rr, oids_seen = self._fetch_orders_date_window(sname, date_type=dtype, start_d=rf, end_d=rt)
                streams.append((sname, rr))
                observed_oids.update(oids_seen)

        refresh_oids = [
            oid
            for oid in dict.fromkeys(
                str(x).strip() for x in [*(open_order_ids or ()), *(pending_discovery_ids or ())] if str(x).strip()
            )
            if oid not in observed_oids
        ]
        for oid in refresh_oids:
            streams.append(("CF_OPEN_REFRESH", self.fetch_order_detail(oid, stream_name="CF_OPEN_REFRESH")))
        return streams

    def fetch_pre_close_orders(
        self,
        work_date: date,
        *,
        lookback_days: int = 3,
        checkpoint_iso: Optional[str] = None,
        stream_checkpoints: Optional[dict[str, Optional[str]]] = None,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
        open_order_ids: Optional[Sequence[str]] = None,
    ) -> list[tuple[str, ReadResult]]:
        return self.fetch_incremental_q_orders(
            work_date,
            lookback_days=lookback_days,
            checkpoint_iso=checkpoint_iso,
            stream_checkpoints=stream_checkpoints,
            pending_failed_ranges=pending_failed_ranges,
            pending_discovery_ids=pending_discovery_ids,
            cutoff_kst=cutoff_kst,
            open_order_ids=open_order_ids,
        )

    def fetch_pending_recovery_orders(
        self,
        work_date: date,
        *,
        pending_failed_ranges: Optional[dict[str, list[dict[str, str]]]] = None,
        pending_discovery_ids: Optional[Sequence[str]] = None,
        cutoff_kst: Optional[datetime] = None,
    ) -> list[tuple[str, ReadResult]]:
        pfr = pending_failed_ranges or {}
        streams: list[tuple[str, ReadResult]] = []
        for sname, dtype in (("CF_ORDERS_ORDER_DATE", "order_date"), ("CF_ORDERS_PAY_DATE", "pay_date")):
            ranges = pfr.get(sname) or []
            for rng in ranges:
                if not isinstance(rng, dict):
                    continue
                try:
                    rf = date.fromisoformat(str(rng.get("start") or "")[:10])
                    rt = date.fromisoformat(str(rng.get("end") or "")[:10])
                except Exception:
                    continue
                if rt >= rf:
                    rr, _ = self._fetch_orders_date_window(sname, date_type=dtype, start_d=rf, end_d=rt)
                    streams.append((sname, rr))
        for oid in dict.fromkeys(str(x).strip() for x in (pending_discovery_ids or ()) if str(x).strip()):
            streams.append(("CF_OPEN_REFRESH", self.fetch_order_detail(oid, stream_name="CF_OPEN_REFRESH")))
        return streams

    def _resolve_delivery_context(
        self,
        delivery_key: str,
        payload: Optional[dict[str, Any]] = None,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Optional[dict[str, Any]]:
        sc = str(delivery_key or "").strip()

        def _norm(raw: dict[str, Any]) -> Optional[dict[str, Any]]:
            if raw.get("bundle_mismatch"):
                return {"bundle_mismatch": True, "shippingCode": sc}
            oid = str(raw.get("orderId") or raw.get("external_order_id") or "").strip()
            items = [dict(it) for it in (raw.get("orderItems") or []) if isinstance(it, dict)]
            codes: list[str] = []
            for c in (raw.get("orderItemCodes") or []):
                s = str(c or "").strip()
                if s and s not in codes:
                    codes.append(s)
            # R3-P1-06: Only include ACTIVE items in expected orderItemCodes so canceled/returned/exchanged
            # items in partial-canceled shipments never break reconciliation against active remote items.
            for it in items:
                ist = str(it.get("itemStatus") or "").strip().upper()
                if ist in ("CANCELED", "RETURNED", "EXCHANGED"):
                    continue
                s = str(it.get("orderItemCode") or it.get("order_item_code") or "").strip()
                if s and s not in codes:
                    codes.append(s)
            if not oid:
                return None
            frozen_qtys_raw = raw.get("frozenLineQtys") or raw.get("frozen_line_qtys")
            frozen_qtys: Optional[tuple[tuple[str, int], ...]] = None
            if frozen_qtys_raw is not None:
                if not isinstance(frozen_qtys_raw, (list, tuple)) or not frozen_qtys_raw:
                    return {"bundle_mismatch": True, "shippingCode": sc}
                parsed_pairs: list[tuple[str, int]] = []
                for p in frozen_qtys_raw:
                    if not (isinstance(p, (list, tuple)) and len(p) == 2 and str(p[0]).strip()):
                        return {"bundle_mismatch": True, "shippingCode": sc}
                    q_strict = _parse_strict_int(p[1])
                    if q_strict is None or q_strict <= 0:
                        return {"bundle_mismatch": True, "shippingCode": sc}
                    parsed_pairs.append((str(p[0]).strip(), q_strict))
                frozen_qtys = tuple(sorted(parsed_pairs))
            raw_sno = raw.get("shopNo")
            if raw_sno is not None:
                sno_strict = _parse_strict_int(raw_sno)
                if sno_strict is None or sno_strict <= 0:
                    return {"bundle_mismatch": True, "shippingCode": sc}
                shop_no_val = sno_strict
            else:
                shop_no_val = int(self.credentials.shop_no or 1)
            return {
                "orderId": oid,
                "shippingCode": sc,
                "shopNo": shop_no_val,
                "orderItemCodes": codes,
                "orderItems": items,
                "frozenLineQtys": frozen_qtys,
            }

        expected_payload_oid = (
            str(payload.get("external_order_id") or payload.get("orderId") or "").strip()
            if isinstance(payload, dict)
            else ""
        )
        if order_lookup_fn is not None:
            ctx = order_lookup_fn(sc)
            if isinstance(ctx, dict):
                norm = _norm(ctx)
                if norm is not None:
                    # R3-P1-05: Reject if lookup orderId differs from frozen intent external_order_id!
                    if (
                        not norm.get("bundle_mismatch")
                        and expected_payload_oid
                        and str(norm.get("orderId") or "").strip() != expected_payload_oid
                    ):
                        return {"bundle_mismatch": True, "shippingCode": sc}
                    # R2-P0-03: Also absorb frozen_line_qtys from intent payload on initial close (before run_id closure)
                    if not norm.get("bundle_mismatch") and norm.get("frozenLineQtys") is None and isinstance(payload, dict):
                        p_norm = _norm(payload)
                        if p_norm and p_norm.get("frozenLineQtys") is not None:
                            norm["frozenLineQtys"] = p_norm["frozenLineQtys"]
                    return norm
        if isinstance(payload, dict):
            norm = _norm(payload)
            if norm is not None:
                if not norm["orderItemCodes"] and sc in self._dlv_meta_cache:
                    c_norm = _norm(self._dlv_meta_cache[sc])
                    if c_norm and c_norm["orderId"] == norm["orderId"]:
                        norm["orderItemCodes"] = c_norm["orderItemCodes"]
                        norm["orderItems"] = c_norm["orderItems"]
                return norm
        cached = self._dlv_meta_cache.get(sc)
        return _norm(cached) if isinstance(cached, dict) else None

    def _active_item_codes_from_ctx(self, ctx: dict[str, Any]) -> tuple[list[str], list[str], Optional[str]]:
        """Return (all_active_order_item_codes, n10_only_order_item_codes, block_reason_or_none)."""
        items = [it for it in (ctx.get("orderItems") or []) if isinstance(it, dict)]
        if items:
            active: list[str] = []
            n10_only: list[str] = []
            for it in items:
                ist = str(it.get("itemStatus") or "").strip().upper()
                if ist in ("CANCELED", "RETURNED", "EXCHANGED"):
                    continue
                if it.get("claimStatus") or str(it.get("marketCancelRequest") or "").strip().upper() in ("T", "Y", "TRUE", "1"):
                    return [], [], f"CF_ACTIVE_CLAIM:{it.get('claimStatus') or 'CANCEL_REQUEST'}"
                raw_cq = it.get("claimQuantity")
                if raw_cq not in (None, "", 0, "0"):
                    return [], [], "CF_CLAIM_QTY_BLOCKED"
                if ist and ist not in ("PAYED", "PREPARING", "N10", "N20"):
                    return [], [], f"CF_UNELIGIBLE_ITEM_STATUS:{ist}"
                raw_st = str(it.get("rawOrderStatus") or "").strip().upper()
                if raw_st and raw_st not in ("N10", "N20"):
                    return [], [], f"CF_UNELIGIBLE_RAW_STATUS:{raw_st}"
                if str(it.get("trackingNo") or "").strip():
                    # R3-P0-01: Block local items that already carry a tracking number
                    return [], [], "CF_LOCAL_ALREADY_HAS_TRACKING"
                code = str(it.get("orderItemCode") or it.get("order_item_code") or "").strip()
                if not code:
                    # P1-06: Fail-closed if ANY active item lacks a real order_item_code
                    return [], [], "CF_MISSING_ORDER_ITEM_CODE"
                if code in active:
                    return [], [], "CF_DUPLICATE_ORDER_ITEM_CODE"
                active.append(code)
                if raw_st == "N10" or (not raw_st and ist == "PAYED"):
                    n10_only.append(code)
            if not active:
                return [], [], "CF_NO_ACTIVE_ITEMS"
            return active, n10_only, None
        codes = [str(c).strip() for c in (ctx.get("orderItemCodes") or []) if str(c).strip()]
        if not codes:
            return [], [], "CF_MISSING_ORDER_ITEM_CODES"
        return codes, list(codes), None

    def _remote_shipment_active_composition(
        self,
        matched_shp: dict[str, Any],
    ) -> tuple[list[dict[str, Any]], tuple[tuple[str, int], ...], Optional[str]]:
        """Extract remote active items + deterministic `(orderItemCode, qty)` set and detect any claim/hold."""
        items = [it for it in (matched_shp.get("orderItems") or []) if isinstance(it, dict)]
        if not items:
            return [], (), "CF_RECONCILE_EMPTY_ITEMS"
        active_items: list[dict[str, Any]] = []
        pairs: list[tuple[str, int]] = []
        seen_codes: set[str] = set()
        for it in items:
            ist = str(it.get("itemStatus") or "").strip().upper()
            if ist in ("CANCELED", "RETURNED", "EXCHANGED"):
                continue
            if it.get("claimStatus") or str(it.get("marketCancelRequest") or "").strip().upper() in ("T", "Y", "TRUE", "1"):
                return [], (), f"CF_RECONCILE_ACTIVE_CLAIM:{it.get('claimStatus') or 'CANCEL_REQUEST'}"
            raw_cq = it.get("claimQuantity")
            if raw_cq not in (None, "", 0, "0"):
                return [], (), "CF_RECONCILE_CLAIM_QTY"
            if ist.startswith("UNKNOWN_STAT_") or ist in ("MIXED_STATUS_HOLD", "SHIPPING_HOLD", "PAYMENT_WAITING"):
                return [], (), f"CF_RECONCILE_BLOCKED_STATUS:{ist}"
            oic = str(it.get("orderItemCode") or "").strip()
            if not oic or oic in seen_codes:
                return [], (), "CF_RECONCILE_MISSING_LINE_ID"
            seen_codes.add(oic)
            raw_q = it.get("quantity") if it.get("quantity") is not None else it.get("shippingCount")
            qty = _parse_strict_int(raw_q)
            if qty is None or qty <= 0:
                return [], (), "CF_RECONCILE_INVALID_QTY"
            active_items.append(it)
            pairs.append((oic, qty))
        if not active_items:
            return [], (), "CF_RECONCILE_NO_ACTIVE_ITEMS"
        return active_items, tuple(sorted(pairs)), None

    def _live_precheck_shipment(
        self,
        order_id: str,
        shipping_code: str,
        expected_codes: Sequence[str],
        frozen_qtys: Optional[tuple[tuple[str, int], ...]],
        *,
        require_frozen_qtys: bool = True,
    ) -> tuple[Optional[list[dict[str, Any]]], Optional[str]]:
        """R2-P0-03 / R3-P0-01 / R3-P0-03 / R3-P2-02: Live single-order GET precheck verifying active composition, claims, and frozen qtys."""
        if require_frozen_qtys and not frozen_qtys:
            return None, "CF_REMOTE_MISSING_FROZEN_QTYS"
        ships, rr = self._fetch_order_detail_with_shipments(order_id, stream_name="CF_WRITE_PRECHECK")
        if rr.issues or not ships:
            return None, "CF_REMOTE_PRECHECK_READ_UNAVAILABLE"
        matched_shp = next((s for s in ships if str(s.get("shipmentBoxId") or "") == shipping_code), None)
        if not isinstance(matched_shp, dict):
            return None, "CF_REMOTE_SHIPPING_CODE_NOT_FOUND"
        if matched_shp.get("_cf_shipment_issues"):
            return None, f"CF_REMOTE_SHIPMENT_INVALID:{','.join(matched_shp['_cf_shipment_issues'])}"
        if str(matched_shp.get("paid") or "T").strip().upper() == "F" or str(matched_shp.get("canceled") or "F").strip().upper() == "T":
            return None, "CF_REMOTE_UNPAID_OR_CANCELED"
        if matched_shp.get("claimStatus"):
            return None, f"CF_REMOTE_ACTIVE_CLAIM:{matched_shp.get('claimStatus')}"
        target_items, remote_qtys, comp_err = self._remote_shipment_active_composition(matched_shp)
        if comp_err or not target_items:
            return None, comp_err or "CF_REMOTE_EMPTY_ITEMS"
        remote_codes = [str(it.get("orderItemCode") or "").strip() for it in target_items]
        if frozen_qtys is not None and remote_qtys != frozen_qtys:
            return None, "CF_REMOTE_FROZEN_QTY_MISMATCH"
        if expected_codes and set(remote_codes) != set(expected_codes):
            return None, "CF_REMOTE_ITEM_SET_MISMATCH"
        return target_items, None

    def make_confirm_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
        require_remote_precheck: bool = True,
    ) -> Callable[[str, dict[str, Any]], ConfirmAttemptResult]:
        """Return CloseService-compatible confirm_fn calling Cafe24 `PUT /api/v2/admin/orders` (`process_status='prepare'`)."""

        def _confirm(delivery_key: str, payload: dict[str, Any]) -> ConfirmAttemptResult:
            self._guard_write_allowed("ORDER_CONFIRM")
            sc = str(delivery_key or "").strip()
            ctx = self._resolve_delivery_context(sc, payload, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderId"):
                det = "CF_SNAPSHOT_MISMATCH" if (ctx and ctx.get("bundle_mismatch")) else "CF_MISSING_ORDER_META"
                return ConfirmAttemptResult("FAILED", detail=det)

            order_id = str(ctx["orderId"])
            shop_no = int(ctx.get("shopNo") or self.credentials.shop_no or 1)
            if shop_no != int(self.credentials.shop_no):
                return ConfirmAttemptResult("FAILED", detail=f"CF_SHOP_NO_MISMATCH:{shop_no}!={self.credentials.shop_no}")

            active_codes, n10_codes, block_err = self._active_item_codes_from_ctx(ctx)
            if block_err or not active_codes:
                return ConfirmAttemptResult("FAILED", detail=block_err or "CF_MISSING_ORDER_ITEM_CODES")

            frozen_qtys = ctx.get("frozenLineQtys")

            # R3-P0-01: Mandatory live remote precheck on initial N10 confirm AND resume!
            if not n10_codes or require_remote_precheck:
                remote_items, pre_err = self._live_precheck_shipment(
                    order_id, sc, active_codes, frozen_qtys, require_frozen_qtys=True
                )
                if pre_err or not remote_items:
                    if not n10_codes and pre_err == "CF_REMOTE_PRECHECK_READ_UNAVAILABLE":
                        return ConfirmAttemptResult("UNKNOWN", detail="CF_PRECHECK_UNVERIFIABLE")
                    return ConfirmAttemptResult("FAILED", detail=pre_err or "CF_REMOTE_PRECHECK_BLOCKED")
                raw_stats = [str(it.get("rawOrderStatus") or "").strip().upper() for it in remote_items]
                item_statuses = [str(it.get("itemStatus") or "").strip().upper() for it in remote_items]
                if any(st in ("N30", "N40", "N50") for st in raw_stats) or any(
                    str(it.get("trackingNo") or "").strip() for it in remote_items
                ):
                    return ConfirmAttemptResult("FAILED", detail="CF_REMOTE_ALREADY_DISPATCHED")
                if all(st == "N20" for st in raw_stats) and all(ist == "PREPARING" for ist in item_statuses):
                    return ConfirmAttemptResult("CONFIRMED", detail="CF_ALREADY_PREPARING_VERIFIED")
                if all(st in ("N10", "N20") for st in raw_stats) and all(ist in ("PAYED", "PREPARING") for ist in item_statuses):
                    n10_codes = [
                        str(it.get("orderItemCode") or "").strip()
                        for it in remote_items
                        if str(it.get("rawOrderStatus") or "").strip().upper() == "N10"
                    ]
                    if not n10_codes:
                        return ConfirmAttemptResult("CONFIRMED", detail="CF_ALREADY_PREPARING_VERIFIED")
                else:
                    return ConfirmAttemptResult("FAILED", detail=f"CF_REMOTE_UNELIGIBLE_STATE:{','.join(raw_stats)}")

            try:
                tok = self._ensure_access_token(force_refresh=False)
            except Exception as exc:
                return ConfirmAttemptResult("FAILED", detail=f"CF_AUTH_ERROR:{exc}")

            body_obj = {
                "shop_no": shop_no,
                "requests": [
                    {
                        "order_id": order_id,
                        "process_status": "prepare",
                        "order_item_code": n10_codes,
                    }
                ],
            }
            url = f"{self.credentials.api_host}/api/v2/admin/orders"
            ex = RawHttpExchange(
                method="PUT",
                url=url,
                headers=self._auth_headers(tok),
                body_bytes=json.dumps(body_obj, ensure_ascii=False).encode("utf-8"),
            )
            self._pace_live_request()
            last_raw: list[Optional[RawHttpResponse]] = [None]

            def _call_confirm(_a: int) -> HttpAttemptOutcome:
                out = self._to_attempt_outcome(ex)
                if isinstance(out.value, RawHttpResponse):
                    last_raw[0] = out.value
                return out

            res = execute_bounded_http("MUTATION_INTENT", _call_confirm)
            if res.status != "SUCCESS" or res.value is None:
                if "401" in str(res.reason):
                    self._invalidate_cached_access_token(tok)
                # P1-03: Preserve HTTP 4xx/5xx error JSON business payload in api_business_results (D08)
                err_payload: Optional[dict[str, Any]] = None
                if last_raw[0] is not None:
                    try:
                        parsed_err = json.loads(last_raw[0].body.decode("utf-8", errors="replace"))
                        if isinstance(parsed_err, dict):
                            err_payload = {"http_status": last_raw[0].status, "body": parsed_err}
                        else:
                            err_payload = {"http_status": last_raw[0].status, "body": {"raw": parsed_err}}
                    except Exception:
                        err_payload = {"http_status": last_raw[0].status}
                if _is_cf_explicit_client_4xx(res.reason):
                    return ConfirmAttemptResult("FAILED", detail=res.reason, response_payload=err_payload)
                return ConfirmAttemptResult("UNKNOWN", detail=res.reason, response_payload=err_payload)

            # P0-01 / R2-P0-01 / R3-P0-02 / P1-F: Strictly validate HTTP 2xx body AND preserve full business payload
            outcome, detail = _validate_cf_confirm_response(res.value, order_id, expected_item_codes=n10_codes)
            resp_payload: Optional[dict[str, Any]] = None
            try:
                parsed_resp = json.loads(res.value.body.decode("utf-8"))
                if isinstance(parsed_resp, dict):
                    resp_payload = parsed_resp
            except Exception:
                resp_payload = None
            return ConfirmAttemptResult(outcome, detail=detail, response_payload=resp_payload)

        return _confirm

    def make_confirm_reconcile_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Callable[[str], Optional[bool]]:
        """3-state GET reconcile via `GET /api/v2/admin/orders/{order_id}?embed=items,receivers,buyer`."""

        def _reconcile(delivery_key: str) -> Optional[bool]:
            sc = str(delivery_key or "").strip()
            ctx = self._resolve_delivery_context(sc, None, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderId"):
                return None
            order_id = str(ctx["orderId"])
            expected_codes = [str(c).strip() for c in (ctx.get("orderItemCodes") or []) if str(c).strip()]
            frozen_qtys = ctx.get("frozenLineQtys")
            target_items, pre_err = self._live_precheck_shipment(
                order_id, sc, expected_codes, frozen_qtys, require_frozen_qtys=True
            )
            if pre_err or not target_items:
                return None

            raw_stats = [str(it.get("rawOrderStatus") or "").strip().upper() for it in target_items]
            if all(st in ("N20", "N21", "N30", "N40", "N50") for st in raw_stats):
                return True
            if (
                any(st == "N10" for st in raw_stats)
                and all(st in ("N10", "N20") for st in raw_stats)
                and not any(str(it.get("trackingNo") or "").strip() for it in target_items)
            ):
                # P2-01: Mixed N10+N20 shipment with remaining N10 item(s) and no tracking means confirm not yet applied
                return False
            return None

        return _reconcile

    def make_invoice_register_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
        require_remote_precheck: bool = True,
    ) -> Callable[[str, str, dict[str, Any]], InvoiceRegisterAttemptResult]:
        """Return InvoiceService-compatible register_fn calling Cafe24 `POST /api/v2/admin/orders/{order_id}/shipments`."""

        def _register(delivery_key: str, rep_tracking: str, payload: dict[str, Any]) -> InvoiceRegisterAttemptResult:
            self._guard_write_allowed("INVOICE_REGISTER")
            sc = str(delivery_key or "").strip()
            track = str(rep_tracking or "").strip()
            if not sc or not track:
                return InvoiceRegisterAttemptResult("FAILED", detail="CF_INVALID_DISPATCH_ARGS")

            ctx = self._resolve_delivery_context(sc, payload, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderId"):
                det = "CF_SNAPSHOT_MISMATCH" if (ctx and ctx.get("bundle_mismatch")) else "CF_MISSING_ORDER_META"
                return InvoiceRegisterAttemptResult("FAILED", detail=det)

            order_id = str(ctx["orderId"])
            shop_no = int(ctx.get("shopNo") or self.credentials.shop_no or 1)
            if shop_no != int(self.credentials.shop_no):
                return InvoiceRegisterAttemptResult("FAILED", detail=f"CF_SHOP_NO_MISMATCH:{shop_no}!={self.credentials.shop_no}")

            # P0-03 / P1-06: Re-verify active pre-dispatch status (N10/N20), zero claims, and exact item codes
            active_codes, _n10, block_err = self._active_item_codes_from_ctx(ctx)
            if block_err or not active_codes:
                return InvoiceRegisterAttemptResult("FAILED", detail=block_err or "CF_MISSING_ORDER_ITEM_CODES")

            # R2-P0-03 / R2-P0-04 / R3-P0-01: Live single-order GET precheck blocks POST when remote order changed
            if require_remote_precheck:
                remote_items, pre_err = self._live_precheck_shipment(
                    order_id, sc, active_codes, ctx.get("frozenLineQtys"), require_frozen_qtys=True
                )
                if pre_err or not remote_items:
                    return InvoiceRegisterAttemptResult("FAILED", detail=pre_err or "CF_REMOTE_PRECHECK_BLOCKED")
                raw_stats = [str(it.get("rawOrderStatus") or "").strip().upper() for it in remote_items]
                item_statuses = [str(it.get("itemStatus") or "").strip().upper() for it in remote_items]
                if any(st in ("N30", "N40", "N50") for st in raw_stats) or any(
                    str(it.get("trackingNo") or "").strip() for it in remote_items
                ):
                    return InvoiceRegisterAttemptResult("FAILED", detail="CF_REMOTE_ALREADY_DISPATCHED")
                if not (
                    all(st in ("N10", "N20") for st in raw_stats)
                    and all(ist in ("PAYED", "PREPARING") for ist in item_statuses)
                ):
                    return InvoiceRegisterAttemptResult("FAILED", detail=f"CF_REMOTE_UNELIGIBLE_STATE:{','.join(raw_stats)}")

            carrier_code = self._resolve_hanjin_carrier_code()
            if not carrier_code:
                return InvoiceRegisterAttemptResult("FAILED", detail="CF_HANJIN_CARRIER_CODE_NOT_FOUND")

            try:
                tok = self._ensure_access_token(force_refresh=False)
            except Exception as exc:
                return InvoiceRegisterAttemptResult("FAILED", detail=f"CF_AUTH_ERROR:{exc}")

            body_obj = {
                "shop_no": shop_no,
                "request": {
                    "tracking_no": track,
                    "shipping_company_code": carrier_code,
                    "order_item_code": active_codes,
                    "status": "shipping",
                },
            }
            url = f"{self.credentials.api_host}/api/v2/admin/orders/{url_quote(order_id, safe='')}/shipments"
            ex = RawHttpExchange(
                method="POST",
                url=url,
                headers=self._auth_headers(tok),
                body_bytes=json.dumps(body_obj, ensure_ascii=False).encode("utf-8"),
            )
            self._pace_live_request()
            last_raw_inv: list[Optional[RawHttpResponse]] = [None]

            def _call_dispatch(_a: int) -> HttpAttemptOutcome:
                out = self._to_attempt_outcome(ex)
                if isinstance(out.value, RawHttpResponse):
                    last_raw_inv[0] = out.value
                return out

            res = execute_bounded_http("MUTATION_INTENT", _call_dispatch)
            if res.status != "SUCCESS" or res.value is None:
                if "401" in str(res.reason):
                    self._invalidate_cached_access_token(tok)
                # P1-03: Preserve HTTP 4xx/5xx error JSON business payload in api_business_results (D08)
                err_payload_inv: Optional[dict[str, Any]] = None
                if last_raw_inv[0] is not None:
                    try:
                        parsed_err_inv = json.loads(last_raw_inv[0].body.decode("utf-8", errors="replace"))
                        if isinstance(parsed_err_inv, dict):
                            err_payload_inv = {"http_status": last_raw_inv[0].status, "body": parsed_err_inv}
                        else:
                            err_payload_inv = {"http_status": last_raw_inv[0].status, "body": {"raw": parsed_err_inv}}
                    except Exception:
                        err_payload_inv = {"http_status": last_raw_inv[0].status}
                if _is_cf_explicit_client_4xx(res.reason):
                    return InvoiceRegisterAttemptResult("FAILED", detail=res.reason, response_payload=err_payload_inv)
                return InvoiceRegisterAttemptResult("UNKNOWN", detail=res.reason, response_payload=err_payload_inv)

            # P0-01 / R2-P0-01 / R3-P0-02 / P1-F: Strictly validate HTTP 2xx body AND preserve full business payload
            outcome, detail = _validate_cf_shipment_response(
                res.value, order_id, sc, track, carrier_code, expected_item_codes=active_codes
            )
            resp_payload: Optional[dict[str, Any]] = None
            try:
                parsed_resp = json.loads(res.value.body.decode("utf-8"))
                if isinstance(parsed_resp, dict):
                    resp_payload = parsed_resp
            except Exception:
                resp_payload = None
            return InvoiceRegisterAttemptResult(outcome, detail=detail, response_payload=resp_payload)

        return _register

    def make_invoice_reconcile_fn(
        self,
        *,
        order_lookup_fn: Optional[Callable[[str], Optional[dict[str, Any]]]] = None,
    ) -> Callable[[str, str], InvoiceReconcileOutcome]:
        """3-state GET reconcile via `GET /api/v2/admin/orders/{order_id}?embed=items,receivers,buyer`."""

        def _reconcile(delivery_key: str, expected_tracking: str) -> InvoiceReconcileOutcome:
            sc = str(delivery_key or "").strip()
            exp_track = str(expected_tracking or "").strip().replace("-", "").replace(" ", "")
            ctx = self._resolve_delivery_context(sc, None, order_lookup_fn)
            if not ctx or ctx.get("bundle_mismatch") or not ctx.get("orderId"):
                det = "CF_RECONCILE_SNAPSHOT_MISMATCH" if (ctx and ctx.get("bundle_mismatch")) else "CF_RECONCILE_ORD_UNKNOWN"
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail=det)

            order_id = str(ctx["orderId"])
            expected_codes = [str(c).strip() for c in (ctx.get("orderItemCodes") or []) if str(c).strip()]
            frozen_qtys = ctx.get("frozenLineQtys")
            if not frozen_qtys:
                # R3-P0-03: Non-empty frozen_line_qtys is mandatory for CF invoice reconciliation
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_MISSING_FROZEN_QTYS")
            target_items, pre_err = self._live_precheck_shipment(
                order_id, sc, expected_codes, frozen_qtys, require_frozen_qtys=True
            )
            if pre_err or not target_items:
                return InvoiceReconcileOutcome("UNVERIFIABLE", detail=pre_err or "CF_RECONCILE_READ_UNVERIFIABLE")

            row_tracks = [str(it.get("trackingNo") or "").strip().replace("-", "").replace(" ", "") for it in target_items]
            row_carriers = [str(it.get("shippingCompanyCode") or "").strip() for it in target_items]
            raw_stats = [str(it.get("rawOrderStatus") or "").strip().upper() for it in target_items]
            item_statuses = [str(it.get("itemStatus") or "").strip().upper() for it in target_items]
            non_empty_tracks = [t for t in row_tracks if t]

            if non_empty_tracks:
                if len(non_empty_tracks) != len(row_tracks):
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_PARTIAL_TRACKING")
                uniq_tracks = list(dict.fromkeys(non_empty_tracks))
                if len(uniq_tracks) > 1:
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_CONFLICTING_TRACKING")
                if not all(st in ("N30", "N40", "N50") for st in raw_stats):
                    return InvoiceReconcileOutcome(
                        "UNVERIFIABLE",
                        detail=f"CF_RECONCILE_TRACK_IN_UNDISPATCHED_STATE:{','.join(raw_stats)}",
                    )
                non_empty_carriers = [c for c in row_carriers if c]
                if len(non_empty_carriers) != len(row_carriers):
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_MISSING_CARRIER")
                uniq_carriers = set(non_empty_carriers)
                if len(uniq_carriers) > 1:
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_CONFLICTING_CARRIERS")
                remote_carrier = next(iter(uniq_carriers))
                remote_track = uniq_tracks[0]
                our_carrier = self._resolve_hanjin_carrier_code()
                if not our_carrier:
                    # P1-07: Never declare EXTERNAL_MANUAL_DISPATCH when carrier lookup itself failed!
                    return InvoiceReconcileOutcome("UNVERIFIABLE", detail="CF_RECONCILE_CARRIER_CODE_UNAVAILABLE")
                is_our_carrier = remote_carrier == our_carrier
                if not _is_plausible_tracking_no(remote_track, require_hanjin=is_our_carrier):
                    return InvoiceReconcileOutcome(
                        "UNVERIFIABLE",
                        detail=f"CF_RECONCILE_INVALID_TRACKING_FORMAT:{remote_track}",
                    )
                if remote_track == exp_track and is_our_carrier:
                    return InvoiceReconcileOutcome("CONFIRMED_OUR_INVOICE", remote_tracking_no=remote_track)
                return InvoiceReconcileOutcome("EXTERNAL_MANUAL_DISPATCH", remote_tracking_no=remote_track)

            # R2-P0-02: Require BOTH raw N10/N20 AND normalized PAYED/PREPARING before returning NOT_REGISTERED
            if all(st in ("N10", "N20") for st in raw_stats) and all(ist in ("PAYED", "PREPARING") for ist in item_statuses):
                return InvoiceReconcileOutcome("NOT_REGISTERED")
            return InvoiceReconcileOutcome("UNVERIFIABLE", detail=f"CF_RECONCILE_EMPTY_TRACK_IN_STATE:{','.join(raw_stats)}")

        return _reconcile
