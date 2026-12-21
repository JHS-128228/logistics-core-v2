"""Real-time Korean progress & technical event logger (O01~O04).

- Emits Korean progress entries immediately via live callback (no end-only batch dump).
- Single event object serves both Work Log (Korean summary) and Technical Log (codes/details).
- Separates normal summaries (GENERAL) from important alerts (IMPORTANT_NOTICE).
- Scrubs secret tokens, API keys, passwords, and Bearer headers from both details and text.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import threading
from typing import Any, Callable, Optional

from .schema import utc_now_iso

_SECRET_KEYS = frozenset({"password", "secret", "token", "authorization", "api_key", "secret_key"})
_INLINE_SECRET_RE = re.compile(
    r"(?i)(\b(?:[a-z0-9_]*(?:password|secret|token|api_key|authorization)[a-z0-9_]*)\s*[=:]\s*|\bBearer\s+)([^\s,;\"']+)"
)


def _scrub_text(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    return _INLINE_SECRET_RE.sub(r"\1[REDACTED]", text)


def _scrub_details(details: Optional[dict[str, Any]]) -> dict[str, Any]:
    if not details:
        return {}
    clean: dict[str, Any] = {}
    for k, v in details.items():
        if any(sk in str(k).lower() for sk in _SECRET_KEYS):
            clean[k] = "[REDACTED]"
        elif isinstance(v, str):
            clean[k] = _scrub_text(v)
        else:
            clean[k] = v
    return clean


@dataclass(frozen=True)
class WorkLogEntry:
    timestamp_utc: str
    level: str  # 'INFO' | 'WARNING' | 'ERROR'
    category: str  # 'GENERAL' | 'IMPORTANT_NOTICE'
    phase: str  # 'DAY_START' | 'CARRYOVER' | 'QUERY' | 'STORAGE' | 'SUMMARY'
    message_ko: str
    account_code: Optional[str] = None
    work_code: Optional[str] = None
    execution_code: Optional[str] = None
    request_code: Optional[str] = None
    next_action_ko: Optional[str] = None
    details: dict[str, Any] = field(default_factory=dict)


class WorkLogger:
    """Thread-safe real-time collector & streamer for unified Work/Technical log entries."""

    def __init__(self, on_log: Optional[Callable[[WorkLogEntry], None]] = None, *, max_entries: int = 2000) -> None:
        self._on_log = on_log
        self._max_entries = max(100, int(max_entries))
        self._lock = threading.Lock()
        self.entries: list[WorkLogEntry] = []

    def emit(
        self,
        *,
        level: str,
        phase: str,
        message_ko: str,
        category: str = "GENERAL",
        account_code: Optional[str] = None,
        work_code: Optional[str] = None,
        execution_code: Optional[str] = None,
        request_code: Optional[str] = None,
        next_action_ko: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> WorkLogEntry:
        entry = WorkLogEntry(
            timestamp_utc=utc_now_iso(),
            level=level,
            category=category,
            phase=phase,
            message_ko=_scrub_text(message_ko) or "",
            account_code=account_code,
            work_code=work_code,
            execution_code=execution_code,
            request_code=request_code,
            next_action_ko=_scrub_text(next_action_ko),
            details=_scrub_details(details),
        )
        with self._lock:
            self.entries.append(entry)
            if len(self.entries) > self._max_entries:
                del self.entries[:-self._max_entries]
        if self._on_log is not None:
            self._on_log(entry)
        return entry

    def snapshot(self) -> list[WorkLogEntry]:
        with self._lock:
            return list(self.entries)


    def clear_notices(self) -> int:
        """Clear in-memory IMPORTANT_NOTICE entries from the UI panel (DB history untouched)."""
        with self._lock:
            before = len(self.entries)
            self.entries = [e for e in self.entries if e.category != "IMPORTANT_NOTICE"]
            return before - len(self.entries)

    def important_notices(self) -> list[WorkLogEntry]:
        with self._lock:
            return [e for e in self.entries if e.category == "IMPORTANT_NOTICE"]


STATUS_KO_MAP: dict[str, str] = {
    "SUCCESS": "완료",
    "PARTIAL": "부분 완료",
    "FAILED": "실패",
    "REJECTED": "반려",
    "HELD": "보류",
    "BLOCKED": "보류",
    "UNKNOWN": "미확인",
    "NOOP": "처리 대상 없음",
    "RUNNING": "진행 중",
    "VALID_BACKUP": "정상 완료",
    "PUBLISHED": "생성 완료",
}


def status_label_ko(status: Optional[str]) -> str:
    if not status:
        return "알 수 없음"
    return STATUS_KO_MAP.get(str(status).upper(), str(status))


def explain_error_ko(code_or_detail: Optional[str]) -> tuple[str, str, bool]:
    """Map technical error codes/details into (cause_ko, next_action_ko, auto_recoverable).

    Reuses existing WorkLogger fields (message_ko, next_action_ko, details) without any new error DB.
    """
    raw = str(code_or_detail or "").upper()
    if any(k in raw for k in ("NO_ADAPTER_CONFIGURED", "WORKFLOW_NOT_ATTACHED")):
        return (
            "선택한 계정의 쇼핑몰 API 어댑터가 연결되어 있지 않습니다.",
            "계정 API 키 및 어댑터 설정을 확인한 뒤 프로그램을 다시 시작하세요.",
            False,
        )
    if "UNKNOWN_ACCOUNT_CODE" in raw:
        return (
            "선택한 계정 정보를 로컬 DB에서 찾을 수 없습니다.",
            "화면을 새로고침한 뒤 등록된 계정을 다시 선택하세요.",
            False,
        )
    if "PRODUCT_MASTER_NOT_CONFIGURED" in raw:
        return (
            "상품 마스터 DB가 연결되어 있지 않아 포장 계산을 실행할 수 없습니다.",
            "상품 마스터 DB 경로 설정을 확인한 뒤 다시 시작하세요.",
            False,
        )
    if "LIVE_WRITE" in raw:
        return (
            "실제 쇼핑몰 쓰기(발주확인·송장등록) 승인이 비활성화되어 있습니다.",
            "실운영 쓰기 승인 설정을 확인한 뒤 다시 실행하세요.",
            False,
        )
    if any(k in raw for k in ("401", "403", "UNAUTHORIZED", "FORBIDDEN", "AUTH", "TOKEN", "SIGNATURE", "CREDENTIAL")):
        return (
            "쇼핑몰 인증 정보(API 키 또는 토큰)가 거부되었습니다.",
            "API 키·토큰 및 권한 설정을 확인한 뒤 다시 실행하세요.",
            False,
        )
    if "FAILED_ATTEMPTS" in raw:
        return (
            "일부 조회 구간이 통신 지연 또는 요청 한도로 실패하여 자동 복구 대상에 기록했습니다.",
            "조회(Q)를 실행하면 미완료 구간만 자동으로 다시 조회합니다.",
            True,
        )
    if any(k in raw for k in ("429", "RATE_LIMIT", "TOO_MANY")):
        return (
            "쇼핑몰 API 요청 한도(429)에 도달했습니다.",
            "잠시 기다린 뒤 같은 작업을 다시 실행하세요. (미완료 구간은 자동 복구 대상에 기록됩니다.)",
            True,
        )
    if any(k in raw for k in ("500", "502", "503", "504", "TIMEOUT", "NETWORK", "CONNECTION", "RETRY_BUDGET", "RESET")):
        return (
            "쇼핑몰 서버가 일시적으로 응답하지 않거나 통신이 지연되었습니다.",
            "잠시 후 같은 작업을 다시 실행하거나 '상태 재확인 및 재개' 기능을 실행하세요.",
            True,
        )
    if any(k in raw for k in ("UNMAPPED", "NOT_FOUND", "PACK", "MASTER", "SKU")):
        return (
            "상품 마스터에 등록되지 않았거나 포장 규칙을 적용할 수 없는 상품이 있습니다.",
            "상품 마스터에서 해당 상품코드와 포장 규격을 등록·수정한 뒤 체크리스트를 다시 생성하세요.",
            False,
        )
    if any(k in raw for k in ("HANJIN", "CSV", "REJECT", "FILE")):
        return (
            "한진 파일 생성 또는 송장결과 파일 반영 중 일치하지 않는 항목이 발생했습니다.",
            "한진 파일의 Run 번호·배송번호·박스 순번을 확인한 뒤 다시 반영하세요.",
            False,
        )
    if any(k in raw for k in ("SQLITE", "LOCK", "DISK", "BACKUP", "DATABASE", "DB_")):
        return (
            "로컬 DB 저장 또는 백업 중 오류가 발생했습니다.",
            "다른 프로그램의 파일 잠금이나 디스크 여유 공간을 확인한 뒤 다시 시도하세요.",
            False,
        )
    if any(k in raw for k in ("PRE_CLOSE", "UNVERIFIED")):
        return (
            "마감 전 최신 주문 상태 확인이 완료되지 않아 해당 배송의 발주확인을 보류했습니다.",
            "주문조회(Q)를 다시 실행해 최신 상태를 확인한 뒤 마감을 진행하세요.",
            True,
        )
    if any(k in raw for k in ("UNKNOWN", "UNVERIFIABLE")):
        return (
            "쇼핑몰 응답이 확인되지 않아 실제 반영 여부를 확정할 수 없습니다.",
            "임의로 재전송하지 말고 '상태 재확인 및 재개' 기능을 실행하세요.",
            False,
        )
    return (
        "작업 처리 중 예기치 않은 오류가 발생했습니다.",
        "아래 기술 정보를 확인하거나 잠시 후 같은 작업을 다시 시도하세요.",
        False,
    )
