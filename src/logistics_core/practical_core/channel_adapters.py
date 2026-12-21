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
from dataclasses import dataclass, field
import time
from datetime import date, datetime, timedelta, timezone
import hashlib
import hmac
import json
from typing import Any, Callable, Optional, Sequence
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen

from logistics_core.channel_reads import CP_STATES, CoupangReads, NaverReads, ReadResult, Request, Response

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


def _stdlib_http_sender(timeout_s: float = 30.0) -> HttpSender:
    """Zero-dependency stdlib urllib HTTP sender (no automatic redirect/retry)."""
    def _send(ex: RawHttpExchange) -> RawHttpResponse:
        req = UrlRequest(ex.url, data=ex.body_bytes, headers=ex.headers, method=ex.method)
        try:
            with urlopen(req, timeout=timeout_s) as resp:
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
