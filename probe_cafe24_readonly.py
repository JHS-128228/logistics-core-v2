#!/usr/bin/env python3
r"""Cafe24 Admin API v2 Read-Only Probe (Zero-Dependency Python 3 stdlib)

카페24 자사몰 + 마켓플러스(G마켓/옥션 등) 주문 응답 구조와 택배사 코드를
안전하게 확인하기 위한 100% 읽기 전용(GET) 프로브 스크립트.

지원 기능:
  - allenv.env에서 CAFE24_*(CF01) 및 CF02_*, CF03_* 멀티계정 자동 로딩
  - OAuth2 refresh_token 자동 갱신 및 회전된 새 refresh_token을
    ..\CompanyData\env\cafe24_tokens.json 에 안전하게 보관
  - 최초 1회 인가코드(authorization_code) -> 토큰 교환 헬퍼(--exchange-code) 지원
  - GET /api/v2/admin/orders?embed=items,receivers,buyer + GET /api/v2/admin/carriers
  - 개인정보 없는 구조 요약 리포트(cafe24_schema_report_*.json) 자동 생성

사용 예시 (Windows cmd):
  1) 기본 읽기 프로브 (최근 7일 주문 + 택배사 목록):
     python probe_cafe24_readonly.py --env ..\CompanyData\env\allenv.env --days 7

  2) 특정 계정만 조회 (예: CF02):
     python probe_cafe24_readonly.py --env ..\CompanyData\env\allenv.env --account CF02 --days 7

  3) 최초 1회 authorization_code 로 refresh_token 발급:
     python probe_cafe24_readonly.py --env ..\CompanyData\env\allenv.env --account CF01 --exchange-code <인가코드>
"""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any, Iterator, Optional

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows
    _fcntl = None

try:
    import msvcrt as _msvcrt
except ImportError:  # pragma: no cover - POSIX
    _msvcrt = None
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

KST = timezone(timedelta(hours=9))
DEFAULT_API_VERSION = "2026-12-01"
_SAFE_OAUTH_ERRORS = frozenset(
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


class _NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, f"REDIRECT_BLOCKED_{code}", headers, fp)


_NO_REDIRECT_OPENER = build_opener(_NoRedirectHandler())


def _safe_oauth_err_label(status: int, payload: Any) -> str:
    if isinstance(payload, dict):
        ec = str(payload.get("error") or "").strip().lower()
        if ec in _SAFE_OAUTH_ERRORS:
            return f"HTTP_{status}:{ec}"
    return f"HTTP_{status}"


# ---------------------------------------------------------------------------
# 1. .env parser & multi-account Cafe24 credential loader
# ---------------------------------------------------------------------------

def parse_env_file(path: Path) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if not k:
            continue
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        elif " #" in v:
            v = v.split(" #", 1)[0].rstrip()
        parsed[k] = v
    return parsed


def load_cafe24_accounts(env: dict[str, str]) -> list[dict[str, str]]:
    accounts: list[dict[str, str]] = []
    seen_codes: set[str] = set()

    # Primary account (CAFE24_* -> CF01 default)
    mall_id = env.get("CAFE24_MALL_ID", "").strip()
    client_id = env.get("CAFE24_CLIENT_ID", "").strip()
    client_secret = env.get("CAFE24_CLIENT_SECRET", "").strip()
    if mall_id and client_id and client_secret:
        code = env.get("CAFE24_ACCOUNT_CODE", "CF01").strip() or "CF01"
        seen_codes.add(code)
        accounts.append({
            "account_code": code,
            "mall_id": mall_id,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": env.get("CAFE24_REDIRECT_URI", "").strip(),
            "refresh_token": env.get("CAFE24_REFRESH_TOKEN", "").strip(),
            "access_token": env.get("CAFE24_ACCESS_TOKEN", "").strip(),
            "api_version": env.get("CAFE24_API_VERSION", DEFAULT_API_VERSION).strip() or DEFAULT_API_VERSION,
            "token_cache_path": env.get(f"{code}_TOKEN_CACHE_PATH", env.get("CAFE24_TOKEN_CACHE_PATH", "")).strip(),
        })

    # Numbered multi-accounts (CF02_MALL_ID, CF03_MALL_ID, ...)
    cf_codes = sorted({m.group(1) for k in env for m in [re.match(r"^(CF\d{2})_MALL_ID$", k)] if m})
    for code in cf_codes:
        if code in seen_codes:
            continue
        m_id = env.get(f"{code}_MALL_ID", "").strip()
        c_id = env.get(f"{code}_CLIENT_ID", "").strip() or client_id
        c_sec = env.get(f"{code}_CLIENT_SECRET", "").strip() or client_secret
        if m_id and c_id and c_sec:
            seen_codes.add(code)
            accounts.append({
                "account_code": code,
                "mall_id": m_id,
                "client_id": c_id,
                "client_secret": c_sec,
                "redirect_uri": env.get(f"{code}_REDIRECT_URI", env.get("CAFE24_REDIRECT_URI", "")).strip(),
                "refresh_token": env.get(f"{code}_REFRESH_TOKEN", "").strip(),
                "access_token": env.get(f"{code}_ACCESS_TOKEN", "").strip(),
                "api_version": env.get(f"{code}_API_VERSION", env.get("CAFE24_API_VERSION", DEFAULT_API_VERSION)).strip() or DEFAULT_API_VERSION,
                "token_cache_path": env.get(f"{code}_TOKEN_CACHE_PATH", "").strip(),
            })

    return accounts


# ---------------------------------------------------------------------------
# 2. Token cache (stores rotating refresh_token safely without touching allenv.env)
# ---------------------------------------------------------------------------

def load_token_cache(cache_path: Path, *, strict: bool = False) -> dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        obj = json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception as exc:
        if strict:
            raise RuntimeError(f"TOKEN_CACHE_READ_FAILED:{cache_path}") from exc
        return {}
    if not isinstance(obj, dict):
        if strict:
            raise RuntimeError(f"TOKEN_CACHE_INVALID_SHAPE:{cache_path}")
        return {}
    return obj


_TOKEN_LOCKS_GUARD = threading.Lock()
_TOKEN_LOCKS: dict[str, threading.Lock] = {}


def _get_token_path_lock(cache_path: Path) -> threading.Lock:
    key = str(cache_path.resolve()).lower()
    with _TOKEN_LOCKS_GUARD:
        lk = _TOKEN_LOCKS.get(key)
        if lk is None:
            lk = threading.Lock()
            _TOKEN_LOCKS[key] = lk
        return lk


@contextmanager
def token_file_mutex(cache_path: Path) -> Iterator[None]:
    """R2-P1-01: Shared in-process & cross-process lock matching Cafe24ChannelAdapter (`cafe24_tokens.json.lock`)."""
    tlock = _get_token_path_lock(cache_path)
    with tlock:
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


def save_token_cache(cache_path: Path, data: dict[str, Any]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_name(f"{cache_path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(cache_path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _basic_auth_header(client_id: str, client_secret: str) -> str:
    raw = f"{client_id}:{client_secret}".encode("utf-8")
    return "Basic " + base64.b64encode(raw).decode("ascii")


def oauth_token_request(
    mall_id: str,
    client_id: str,
    client_secret: str,
    form_params: dict[str, str],
) -> tuple[int, dict[str, Any]]:
    url = f"https://{mall_id}.cafe24api.com/api/v2/oauth/token"
    body = urlencode(form_params).encode("utf-8")
    req = Request(
        url,
        data=body,
        method="POST",
        headers={
            "Authorization": _basic_auth_header(client_id, client_secret),
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    try:
        with _NO_REDIRECT_OPENER.open(req, timeout=20) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw_error": raw}
    except URLError as e:
        return 0, {"network_error": str(e)}


def ensure_access_token(
    acc: dict[str, str],
    cache_path: Path,
    *,
    exchange_code: str = "",
) -> str:
    code = acc["account_code"]
    mall_id = acc["mall_id"]
    client_id = acc["client_id"]
    with token_file_mutex(cache_path):
        # P1-06: Strictly validate existing token cache BEFORE OAuth refresh so a corrupt cache
        # never consumes/rotates refresh_token prior to save failure!
        cache = load_token_cache(cache_path, strict=True)
        raw_entry = cache.get(code)
        entry = (
            raw_entry
            if isinstance(raw_entry, dict)
            and str(raw_entry.get("mall_id") or "").strip() == mall_id
            and (not str(raw_entry.get("client_id") or "").strip() or str(raw_entry.get("client_id") or "").strip() == client_id)
            else {}
        )
        entry_has_verified_client = bool(entry and str(entry.get("client_id") or "").strip() == client_id)

        if exchange_code:
            if not acc["redirect_uri"]:
                raise RuntimeError(f"[{code}] --exchange-code 사용 시 CAFE24_REDIRECT_URI (또는 {code}_REDIRECT_URI)가 필요합니다.")
            st, payload = oauth_token_request(
                mall_id,
                acc["client_id"],
                acc["client_secret"],
                {
                    "grant_type": "authorization_code",
                    "code": exchange_code.strip(),
                    "redirect_uri": acc["redirect_uri"],
                },
            )
            if st != 200 or not payload.get("access_token"):
                raise RuntimeError(f"[{code}] 인가코드 토큰 발급 실패 ({_safe_oauth_err_label(st, payload)})")
            latest = load_token_cache(cache_path, strict=True)
            latest[code] = {
                "mall_id": mall_id,
                "client_id": client_id,
                "access_token": payload["access_token"],
                "expires_at": payload.get("expires_at", ""),
                "refresh_token": payload.get("refresh_token", ""),
                "refresh_token_expires_at": payload.get("refresh_token_expires_at", ""),
                "updated_at_kst": datetime.now(KST).isoformat(),
            }
            save_token_cache(cache_path, latest)
            print(f"[{code}] 인가코드 -> 토큰 발급 성공! 캐시 저장: {cache_path}")
            return str(payload["access_token"])

        # R2-P2-02: Only reuse cached access_token when client_id is verified
        if entry_has_verified_client:
            cached_at = str(entry.get("access_token") or "").strip()
            exp_str = str(entry.get("expires_at") or "").strip()
            if cached_at and exp_str:
                try:
                    exp_dt = datetime.fromisoformat(exp_str.replace("Z", "+00:00"))
                    if exp_dt.tzinfo is None:
                        exp_dt = exp_dt.replace(tzinfo=KST)
                    if exp_dt > datetime.now(KST) + timedelta(minutes=5):
                        return cached_at
                except Exception:
                    pass

        # Refresh using freshest refresh_token (cache first, then .env)
        refresh_tok = str(entry.get("refresh_token") or acc["refresh_token"] or "").strip()
        if refresh_tok:
            st, payload = oauth_token_request(
                mall_id,
                acc["client_id"],
                acc["client_secret"],
                {
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_tok,
                },
            )
            if st == 200 and payload.get("access_token"):
                latest = load_token_cache(cache_path, strict=True)
                latest[code] = {
                    "mall_id": mall_id,
                    "client_id": client_id,
                    "access_token": payload["access_token"],
                    "expires_at": payload.get("expires_at", ""),
                    "refresh_token": payload.get("refresh_token") or refresh_tok,
                    "refresh_token_expires_at": payload.get("refresh_token_expires_at", ""),
                    "updated_at_kst": datetime.now(KST).isoformat(),
                }
                save_token_cache(cache_path, latest)
                print(f"[{code}] refresh_token 자동 갱신 완료 (새 refresh_token 캐시 반영)")
                return str(payload["access_token"])
            print(f"[{code}] 경고: refresh_token 갱신 실패 ({_safe_oauth_err_label(st, payload)})")

        if acc["access_token"]:
            return acc["access_token"]

        raise RuntimeError(
            f"[{code}] 사용 가능한 토큰이 없습니다. allenv.env에 {code}_REFRESH_TOKEN(또는 CAFE24_REFRESH_TOKEN)을 넣거나 "
            f"--exchange-code 로 최초 1회 발급하세요."
        )


# ---------------------------------------------------------------------------
# 3. Read-only GET helper & AI-safe schema summarizer (zero PII)
# ---------------------------------------------------------------------------

def cafe24_get(
    mall_id: str,
    access_token: str,
    api_version: str,
    path: str,
    params: Optional[dict[str, str]] = None,
) -> tuple[int, dict[str, Any]]:
    q = f"?{urlencode(params)}" if params else ""
    url = f"https://{mall_id}.cafe24api.com{path}{q}"
    req = Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "X-Cafe24-Api-Version": api_version,
        },
    )
    try:
        with _NO_REDIRECT_OPENER.open(req, timeout=25) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw_error": raw}
    except URLError as e:
        return 0, {"network_error": str(e)}


def _extract_schema(obj: Any, depth: int = 0) -> Any:
    """Recursively extract JSON key/type structure with ZERO real values (100% PII-safe)."""
    if depth > 6:
        return type(obj).__name__
    if isinstance(obj, dict):
        return {k: _extract_schema(v, depth + 1) for k, v in obj.items()}
    if isinstance(obj, list):
        if not obj:
            return []
        merged: dict[str, Any] = {}
        all_dicts = all(isinstance(x, dict) for x in obj[:20])
        if all_dicts:
            for item in obj[:20]:
                for k, v in item.items():
                    if k not in merged or merged[k] in ("NoneType", []):
                        merged[k] = _extract_schema(v, depth + 1)
            return [merged]
        return [_extract_schema(obj[0], depth + 1)]
    return type(obj).__name__


def build_safe_order_stats(orders: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize non-PII enum values (order_status, market_id, shipping_status, etc.)."""
    markets: dict[str, int] = {}
    statuses: dict[str, int] = {}
    item_statuses: dict[str, int] = {}
    has_custom_product_code = 0
    has_custom_variant_code = 0
    total_items = 0

    for o in orders:
        mk = str(o.get("market_id") or "CAFE24_OWN")
        markets[mk] = markets.get(mk, 0) + 1
        st = str(o.get("shipping_status") or o.get("order_status") or "UNKNOWN")
        statuses[st] = statuses.get(st, 0) + 1
        for it in (o.get("items") or []):
            if not isinstance(it, dict):
                continue
            total_items += 1
            ist = str(it.get("order_status") or it.get("status_code") or "UNKNOWN")
            item_statuses[ist] = item_statuses.get(ist, 0) + 1
            if it.get("custom_product_code"):
                has_custom_product_code += 1
            if it.get("custom_variant_code"):
                has_custom_variant_code += 1

    return {
        "order_count": len(orders),
        "total_items": total_items,
        "by_market_id": markets,
        "by_order_shipping_status": statuses,
        "by_item_order_status": item_statuses,
        "items_with_custom_product_code": has_custom_product_code,
        "items_with_custom_variant_code": has_custom_variant_code,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Cafe24 Admin API v2 읽기 전용 프로브 (자사몰 + 마켓플러스)")
    ap.add_argument("--env", default=r"..\CompanyData\env\allenv.env", help="allenv.env 경로")
    ap.add_argument("--out", default=r"..\CompanyData\probe_cafe24", help="결과 저장 폴더")
    ap.add_argument("--token-cache", default="", help="토큰 캐시 JSON 경로 (기본: env 폴더 내 cafe24_tokens.json)")
    ap.add_argument("--account", default="", help="특정 계정 코드만 실행 (예: CF01, CF02)")
    ap.add_argument("--days", type=int, default=7, help="조회 일수 (기본 7일)")
    ap.add_argument("--exchange-code", default="", help="최초 1회 OAuth authorization_code -> 토큰 교환")
    args = ap.parse_args()

    env_path = Path(args.env).resolve()
    if not env_path.exists():
        print(f"오류: env 파일을 찾을 수 없습니다 -> {env_path}")
        return 1

    env = parse_env_file(env_path)
    accounts = load_cafe24_accounts(env)
    if args.account:
        accounts = [a for a in accounts if a["account_code"].upper() == args.account.strip().upper()]

    if not accounts:
        print("오류: allenv.env에서 카페24 계정(CAFE24_MALL_ID / CF02_MALL_ID 등)을 찾지 못했습니다.")
        return 1

    if args.token_cache:
        default_cache_path = Path(args.token_cache).resolve()
    elif env.get("CAFE24_TOKEN_CACHE_PATH", "").strip():
        default_cache_path = Path(env["CAFE24_TOKEN_CACHE_PATH"].strip()).resolve()
    elif env.get("CAFE24_TOKEN_CACHE_DIR", "").strip():
        default_cache_path = (Path(env["CAFE24_TOKEN_CACHE_DIR"].strip()) / "cafe24_tokens.json").resolve()
    else:
        default_cache_path = env_path.parent / "cafe24_tokens.json"
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(KST).strftime("%Y%m%d_%H%M%S")

    end_d = datetime.now(KST).date()
    start_d = end_d - timedelta(days=max(1, args.days))

    schema_report: dict[str, Any] = {
        "generated_at_kst": datetime.now(KST).isoformat(),
        "date_range": {"start_date": start_d.isoformat(), "end_date": end_d.isoformat()},
        "privacy_check": "ZERO_PII_SCHEMA_AND_ENUM_COUNTS_ONLY",
        "accounts": {},
    }

    def _body_has_error(obj: Any) -> bool:
        if isinstance(obj, dict):
            for k in ("error", "errors"):
                v = obj.get(k)
                if v is not None and v != [] and v != {} and v != "":
                    return True
            return any(_body_has_error(v) for v in obj.values())
        if isinstance(obj, list):
            return any(_body_has_error(x) for x in obj)
        return False

    had_error = False
    for acc in accounts:
        code = acc["account_code"]
        mall_id = acc["mall_id"]
        ver = acc["api_version"]
        # P1-10: Respect per-account <CODE>_TOKEN_CACHE_PATH matching cli.py
        acc_cache_str = str(acc.get("token_cache_path") or "").strip()
        cache_path = Path(acc_cache_str).resolve() if (acc_cache_str and not args.token_cache) else default_cache_path
        print(f"\n=== [{code}] Cafe24 프로브 시작 (mall_id={mall_id}, version={ver}) ===")
        try:
            token = ensure_access_token(acc, cache_path, exchange_code=args.exchange_code)
        except Exception as exc:
            print(f"  [토큰 오류] {exc}")
            schema_report["accounts"][code] = {"error": "OAUTH_TOKEN_ERROR"}
            had_error = True
            continue

        # 1) GET /api/v2/admin/orders?embed=items,receivers,buyer
        st_ord, ord_body = cafe24_get(
            mall_id,
            token,
            ver,
            "/api/v2/admin/orders",
            params={
                "start_date": start_d.isoformat(),
                "end_date": end_d.isoformat(),
                "embed": "items,receivers,buyer",
                "limit": "100",
            },
        )
        print(f"  [GET /orders] HTTP {st_ord}")
        orders_valid = isinstance(ord_body, dict) and isinstance(ord_body.get("orders"), list) and not _body_has_error(ord_body)
        if st_ord != 200 or not orders_valid:
            had_error = True
        orders = ord_body.get("orders") if orders_valid else []
        print(f"    -> 주문 {len(orders)}건 수신")

        # 2) GET /api/v2/admin/carriers (public carrier codes incl. Hanjin — zero PII)
        st_car, car_body = cafe24_get(mall_id, token, ver, "/api/v2/admin/carriers")
        print(f"  [GET /carriers] HTTP {st_car}")
        carriers_valid = isinstance(car_body, dict) and isinstance(car_body.get("carriers"), list) and not _body_has_error(car_body)
        if st_car != 200 or not carriers_valid:
            had_error = True
        carriers = car_body.get("carriers") if carriers_valid else []
        hanjin_carriers = [
            {
                "carrier_id": c.get("carrier_id"),
                "shipping_carrier_code": c.get("shipping_carrier_code") or c.get("shipping_company_code"),
                "shipping_carrier": c.get("shipping_carrier") or c.get("name"),
            }
            for c in carriers
            if isinstance(c, dict)
            and (
                "한진" in str(c.get("shipping_carrier") or c.get("name") or "")
                or "hanjin" in str(c.get("shipping_carrier") or c.get("name") or "").lower()
            )
        ]

        # Save raw locally ONLY (DO NOT upload raw file to AI!)
        raw_path = out_dir / f"cafe24_raw_{code}_{ts}.json"
        raw_path.write_text(
            json.dumps({"orders_http": st_ord, "orders_body": ord_body, "carriers_http": st_car, "carriers_body": car_body}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"  [로컬 원본 저장(업로드 금지)] {raw_path}")

        schema_report["accounts"][code] = {
            "api_version": ver,
            "orders_http_status": st_ord,
            "carriers_http_status": st_car,
            "stats": build_safe_order_stats(orders),
            "hanjin_carriers": hanjin_carriers,
            "orders_schema": _extract_schema(ord_body),
        }

    report_path = out_dir / f"cafe24_schema_report_{ts}.json"
    report_path.write_text(json.dumps(schema_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n완료! AI 전달용 안전 스키마 리포트 (개인정보 0건):\n  {report_path}")
    return 1 if had_error else 0


if __name__ == "__main__":
    raise SystemExit(main())