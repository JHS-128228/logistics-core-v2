#!/usr/bin/env python3
"""11번가 Open API 읽기 전용 전체 엔드포인트 실측 프로브 (상태 변경 0회).

검증 목적:
  - 공식 문서와 실제 11번가 서버 응답의 차이(HTTPS 지원, XML 루트/네임스페이스,
    빈 문자열 vs 리터럴 "null", 실제 태그 유무, ordPrdStat/클레임 상태 코드)를
    추측 없이 100% 읽기 전용(GET)으로 실측합니다.
  - 발주확인(reqpackaging)·발송처리(reqdelivery) 등 쓰기 API는 절대 호출하지 않습니다.

사용법 (Windows cmd / PowerShell, 프로젝트 루트 기준):
    .venv\\Scripts\\python.exe scripts\\probe_11st_readonly.py
    .venv\\Scripts\\python.exe scripts\\probe_11st_readonly.py --days 7 --claim-days 30
    .venv\\Scripts\\python.exe scripts\\probe_11st_readonly.py --ord-no 20261222000000001

출력 위치 (Git 레포 외부 폴더):
    ..\\CompanyData\\probe_11st\\11st_raw_YYYYMMDD_HHMMSS.json           (로컬 전용 원본, 공유 금지)
    ..\\CompanyData\\probe_11st\\11st_sanitized_YYYYMMDD_HHMMSS.json     (개인정보 마스킹본)
    ..\\CompanyData\\probe_11st\\11st_schema_report_YYYYMMDD_HHMMSS.json (비식별 태그·null·코드 요약본)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

KST = timezone(timedelta(hours=9))

# 100% 읽기 전용 주문 조회 GET 엔드포인트 (최대 7일)
ORDER_READ_ENDPOINTS: list[tuple[str, str]] = [
    ("complete", "https://api.11st.co.kr/rest/ordservices/complete/{start}/{end}"),
    ("packaging", "https://api.11st.co.kr/rest/ordservices/packaging/{start}/{end}"),
    ("dlvcompleted", "https://api.11st.co.kr/rest/ordservices/dlvcompleted/{start}/{end}"),
]

# 100% 읽기 전용 클레임 조회 GET 엔드포인트 (최대 30일)
CLAIM_READ_ENDPOINTS: list[tuple[str, str]] = [
    ("cancelorders", "https://api.11st.co.kr/rest/claimservice/cancelorders/{start}/{end}"),
    ("canceledorders", "https://api.11st.co.kr/rest/claimservice/canceledorders/{start}/{end}"),
    ("withdrawcanceledorders", "https://api.11st.co.kr/rest/claimservice/withdrawcanceledorders/{start}/{end}"),
    ("returnorders", "https://api.11st.co.kr/rest/claimservice/returnorders/{start}/{end}"),
    ("returnedorders", "https://api.11st.co.kr/rest/claimservice/returnedorders/{start}/{end}"),
    ("retractretorders", "https://api.11st.co.kr/rest/claimservice/retractretorders/{start}/{end}"),
    ("exchangeorders", "https://api.11st.co.kr/rest/claimservice/exchangeorders/{start}/{end}"),
    ("exchangedorders", "https://api.11st.co.kr/rest/claimservice/exchangedorders/{start}/{end}"),
    ("retractexcorders", "https://api.11st.co.kr/rest/claimservice/retractexcorders/{start}/{end}"),
]

# 단건/상태 조회 GET 엔드포인트 템플릿
TARGETED_READ_ENDPOINTS: list[tuple[str, str]] = [
    ("complete_by_ordno", "https://api.11st.co.kr/rest/ordservices/complete/{single_ord_no}"),
    ("orderlistalladdr", "https://api.11st.co.kr/rest/claimservice/orderlistalladdr/{multi_ord_nos}"),
    ("orderlistall", "https://api.11st.co.kr/rest/claimservice/orderlistall/{multi_ord_nos}"),
]

_XML_DECL_RE = re.compile(r"^\s*<\?xml[^?]*\?>\s*", re.IGNORECASE)
_XML_UNBOUND_PREFIX_RE = re.compile(r"<(/?)[A-Za-z_][A-Za-z0-9_.-]*:")
_FIRST_OPEN_TAG_RE = re.compile(r"<[A-Za-z_][^>]{0,240}>")

# 개인정보/식별값 마스킹 대상 키워드 (소문자 부분 일치)
_PII_KEY_HINTS = (
    "nm",
    "name",
    "tel",
    "phone",
    "hp",
    "mobile",
    "addr",
    "post",
    "zip",
    "mail",
    "email",
    "id",
    "no",
    "memo",
    "msg",
    "req",
    "rcvr",
    "ordr",
    "buyer",
    "dlv",
    "invc",
    "url",
    "rsn",
    "cont",
)

# 구조·상태·코드 확인을 위해 원문 그대로 유지할 비식별 enum/코드 필드
_SAFE_KEEP_KEYS = {
    "ordprdstat",
    "ordprdstatnm",
    "ordstat",
    "ordstatnm",
    "ordqty",
    "ordcnqty",
    "clmreqqty",
    "dlvcsttype",
    "bmdlvcsttype",
    "bndldlvyn",
    "addprdyn",
    "dlvmthdcd",
    "dlvetprscd",
    "dlvcomcd",
    "dlvcomnm",
    "ordcnstatcd",
    "ordcnmnbdcd",
    "ordcnrsncd",
    "clmstat",
    "clmreqrsn",
    "gbldlvyn",
    "typeadd",
    "result_code",
    "result_text",
    "resultcode",
    "resultmessage",
}

# 스키마 요약 리포트에서 distinct enum 값을 수집할 안전한 비식별 코드 필드
_SCHEMA_ENUM_FIELDS = {
    "ordPrdStat",
    "ordPrdStatNm",
    "dlvMthdCd",
    "dlvEtprsCd",
    "addPrdYn",
    "bndlDlvYN",
    "gblDlvYn",
    "ordCnStatCd",
    "ordCnMnbdCd",
    "clmStat",
    "ordQty",
    "ordCnQty",
    "clmReqQty",
    "typeAdd",
}


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[override]
        return None


def parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
            v = v[1:-1]
        elif " #" in v:
            v = v.split(" #", 1)[0].rstrip()
        out[k] = v
    return out


def decode_xml_bytes(raw: bytes, content_type: str = "") -> tuple[str, str]:
    head = raw[:200].decode("ascii", errors="ignore")
    encodings: list[str] = []
    m_ct = re.search(r"charset\s*=\s*([A-Za-z0-9_\-]+)", content_type or "", re.IGNORECASE)
    if m_ct:
        cs = m_ct.group(1).strip().lower()
        if cs in ("euc-kr", "euckr", "ks_c_5601-1987"):
            encodings.extend(["cp949", "euc-kr"])
        else:
            encodings.append(cs)
    m_xml = re.search(r'encoding=["\']([^"\']+)["\']', head, re.IGNORECASE)
    if m_xml:
        cs = m_xml.group(1).strip().lower()
        if cs in ("euc-kr", "euckr"):
            encodings.extend(["cp949", "euc-kr"])
        else:
            encodings.append(cs)
    for fb in ("cp949", "euc-kr", "utf-8"):
        if fb not in encodings:
            encodings.append(fb)
    for enc in encodings:
        try:
            return raw.decode(enc), enc
        except Exception:
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8-replace"


def strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def xml_elem_to_obj(elem: ET.Element) -> Any:
    children = list(elem)
    if not children:
        return "" if elem.text is None else elem.text
    grouped: dict[str, list[Any]] = {}
    for ch in children:
        key = strip_ns(ch.tag)
        grouped.setdefault(key, []).append(xml_elem_to_obj(ch))
    result: dict[str, Any] = {}
    for k, vals in grouped.items():
        result[k] = vals[0] if len(vals) == 1 else vals
    return result


def mask_value(key: str, val: Any) -> Any:
    if isinstance(val, dict):
        return {k: mask_value(k, v) for k, v in val.items()}
    if isinstance(val, list):
        return [mask_value(key, item) for item in val]
    if not isinstance(val, str):
        return val
    s = val.strip()
    if not s:
        return ""
    if s.lower() == "null":
        return "null"
    lk = key.lower()
    if lk in _SAFE_KEEP_KEYS:
        return s
    if re.fullmatch(r"\d{4}[-/.]\d{2}[-/.]\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?", s):
        return s
    if any(h in lk for h in _PII_KEY_HINTS):
        if s.isdigit():
            return f"<NUM:{len(s)}digits>"
        return f"<MASKED:{len(s)}chars>"
    return f"<STR:{len(s)}chars>"


def _extract_order_rows(parsed: Any) -> list[dict[str, Any]]:
    if not isinstance(parsed, dict):
        return []
    for _root_k, root_v in parsed.items():
        if not isinstance(root_v, dict):
            continue
        orders = root_v.get("order")
        if isinstance(orders, dict):
            return [orders]
        if isinstance(orders, list):
            return [x for x in orders if isinstance(x, dict)]
    return []


def _extract_meta(parsed: Any) -> dict[str, str]:
    out: dict[str, str] = {}
    if not isinstance(parsed, dict):
        return out
    for _root_k, root_v in parsed.items():
        if not isinstance(root_v, dict):
            continue
        for mk in ("result_code", "resultCode", "result_text", "resultMessage"):
            if mk in root_v and isinstance(root_v[mk], str):
                out[mk] = root_v[mk].strip()
    return out


def summarize_endpoint_schema(ep: dict[str, Any], *, masked_url: str) -> dict[str, Any]:
    """Build 100% PII-free schema summary for an endpoint response."""
    rows = _extract_order_rows(ep.get("parsed"))
    meta = _extract_meta(ep.get("parsed"))
    fields: dict[str, dict[str, Any]] = {}
    for row in rows:
        for k, v in row.items():
            st = fields.setdefault(
                k,
                {
                    "present": 0,
                    "empty": 0,
                    "literal_null": 0,
                    "populated": 0,
                    "has_leading_or_trailing_space": 0,
                },
            )
            st["present"] += 1
            if isinstance(v, str):
                if v != v.strip() and v.strip():
                    st["has_leading_or_trailing_space"] += 1
                sv = v.strip()
                if sv == "":
                    st["empty"] += 1
                elif sv.lower() == "null":
                    st["literal_null"] += 1
                else:
                    st["populated"] += 1
                    if k in _SCHEMA_ENUM_FIELDS:
                        vals = st.setdefault("distinct_values", [])
                        if sv not in vals and len(vals) < 30:
                            vals.append(sv)
            else:
                st["populated"] += 1

    # Check multi-ordNo sharing same dlvNo & multi-line same dlvNo (PII-free structural counts)
    dlv_to_ords: dict[str, set[str]] = {}
    dlv_line_counts: dict[str, int] = {}
    for row in rows:
        dlv = str(row.get("dlvNo") or "").strip()
        ord_no = str(row.get("ordNo") or "").strip()
        if dlv:
            dlv_line_counts[dlv] = dlv_line_counts.get(dlv, 0) + 1
            if ord_no:
                dlv_to_ords.setdefault(dlv, set()).add(ord_no)

    return {
        "url_pattern": masked_url,
        "http_status": ep.get("http_status"),
        "redirect_location": ep.get("redirect_location"),
        "content_type": ep.get("content_type"),
        "decoded_encoding": ep.get("decoded_encoding"),
        "raw_byte_len": ep.get("raw_byte_len"),
        "first_open_tag": ep.get("first_open_tag"),
        "root_tag_local": ep.get("root_tag_local"),
        "unbound_prefix_fallback": ep.get("unbound_prefix_fallback"),
        "parse_error": ep.get("parse_error"),
        "error": ep.get("error"),
        "meta": meta,
        "row_count": len(rows),
        "distinct_dlv_count": len(dlv_line_counts),
        "multi_line_dlv_count": sum(1 for c in dlv_line_counts.values() if c > 1),
        "multi_ordno_shared_dlv_count": sum(1 for s in dlv_to_ords.values() if len(s) > 1),
        "fields": dict(sorted(fields.items())),
    }


def fetch_endpoint(url: str, api_key: str, timeout: int = 20) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "openapikey": api_key,
            "Accept": "application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    ctx = ssl.create_default_context()
    opener = urllib.request.build_opener(
        _NoRedirectHandler(),
        urllib.request.HTTPSHandler(context=ctx),
    )
    redirect_loc: str | None = None
    try:
        with opener.open(req, timeout=timeout) as resp:
            status = int(resp.status)
            raw = resp.read()
            ctype = resp.headers.get("Content-Type", "")
            redirect_loc = resp.headers.get("Location")
    except urllib.error.HTTPError as e:
        status = int(e.code)
        raw = e.read() if e.fp else b""
        ctype = e.headers.get("Content-Type", "") if e.headers else ""
        redirect_loc = e.headers.get("Location") if e.headers else None
    except Exception as e:
        return {
            "url": url,
            "http_status": None,
            "redirect_location": None,
            "error": f"{type(e).__name__}: {e}",
            "parsed": None,
        }

    xml_text, dec_enc = decode_xml_bytes(raw, ctype)
    clean_xml = _XML_DECL_RE.sub("", xml_text)
    m_tag = _FIRST_OPEN_TAG_RE.search(clean_xml)
    first_open_tag = m_tag.group(0) if m_tag else None

    parsed: Any = None
    root_tag_local: str | None = None
    parse_error: str | None = None
    unbound_fallback = False
    try:
        root = ET.fromstring(clean_xml)
        root_tag_local = strip_ns(root.tag)
        parsed = {root_tag_local: xml_elem_to_obj(root)}
    except ET.ParseError as e:
        if "unbound prefix" in str(e).lower():
            try:
                stripped = _XML_UNBOUND_PREFIX_RE.sub(r"<\1", clean_xml)
                root = ET.fromstring(stripped)
                root_tag_local = strip_ns(root.tag)
                parsed = {root_tag_local: xml_elem_to_obj(root)}
                unbound_fallback = True
            except Exception as e2:
                parse_error = f"{type(e2).__name__}: {e2}"
        else:
            parse_error = f"{type(e).__name__}: {e}"
    except Exception as e:
        parse_error = f"{type(e).__name__}: {e}"

    return {
        "url": url,
        "http_status": status,
        "redirect_location": redirect_loc,
        "content_type": ctype,
        "decoded_encoding": dec_enc,
        "raw_byte_len": len(raw),
        "first_open_tag": first_open_tag,
        "root_tag_local": root_tag_local,
        "unbound_prefix_fallback": unbound_fallback,
        "parse_error": parse_error,
        "parsed": parsed,
        "raw_preview_300": xml_text[:300] if parse_error else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="11번가 Open API 읽기 전용 전체 엔드포인트 실측 프로브")
    parser.add_argument(
        "--env-file",
        default=str(Path("..") / "CompanyData" / "env" / "allenv.env"),
        help="allenv.env 경로 (기본: ..\\CompanyData\\env\\allenv.env)",
    )
    parser.add_argument(
        "--env-key",
        default="ELEVENST_API_KEY",
        help="사용할 API 키 환경변수명 (기본: ELEVENST_API_KEY, 예: ST02_API_KEY)",
    )
    parser.add_argument(
        "--out-dir",
        default=str(Path("..") / "CompanyData" / "probe_11st"),
        help="결과 JSON 저장할 외부 폴더 (기본: ..\\CompanyData\\probe_11st)",
    )
    parser.add_argument("--days", type=int, default=7, help="주문 조회 일수 (기본 7일, 최대 7일)")
    parser.add_argument("--claim-days", type=int, default=30, help="클레임 조회 일수 (기본 30일, 최대 30일)")
    parser.add_argument("--start", default=None, help="주문 시작시각 YYYYMMDDHHmm (선택)")
    parser.add_argument("--end", default=None, help="종료시각 YYYYMMDDHHmm (선택)")
    parser.add_argument(
        "--ord-no",
        action="append",
        default=[],
        help="단건/상태조회 테스트할 주문번호 직접 지정 (여러 번 지정 가능, 미지정 시 조회된 주문에서 자동 추출)",
    )
    parser.add_argument("--max-target-ords", type=int, default=5, help="orderlistalladdr 자동 조회 최대 주문수 (기본 5)")
    args = parser.parse_args(argv)

    env_path = Path(args.env_file)
    if not env_path.is_file():
        print(f"[오류] env 파일을 찾을 수 없습니다: {env_path.resolve()}", file=sys.stderr)
        return 1

    env_map = parse_env_file(env_path)
    api_key = (env_map.get(args.env_key) or os.environ.get(args.env_key) or "").strip()
    if not api_key:
        print(f"[오류] {env_path} 에서 {args.env_key} 를 찾을 수 없습니다.", file=sys.stderr)
        return 1

    now_kst = datetime.now(KST)
    ord_days = max(1, min(int(args.days), 7))
    claim_days = max(1, min(int(args.claim_days), 30))
    end_str = args.end or now_kst.strftime("%Y%m%d%H%M")
    ord_start_str = args.start or (now_kst - timedelta(days=ord_days)).strftime("%Y%m%d%H%M")
    claim_start_str = (now_kst - timedelta(days=claim_days)).strftime("%Y%m%d%H%M")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = now_kst.strftime("%Y%m%d_%H%M%S")

    results: dict[str, Any] = {
        "probed_at_kst": now_kst.isoformat(timespec="seconds"),
        "order_window": {"start": ord_start_str, "end": end_str, "days": ord_days},
        "claim_window": {"start": claim_start_str, "end": end_str, "days": claim_days},
        "endpoints": {},
    }
    masked_urls: dict[str, str] = {}

    def _run_one(name: str, url: str, masked_url: str) -> None:
        print(f"[조회 중] {name}: {masked_url}")
        ep = fetch_endpoint(url, api_key)
        results["endpoints"][name] = ep
        masked_urls[name] = masked_url
        st = ep.get("http_status")
        rows = _extract_order_rows(ep.get("parsed"))
        meta = _extract_meta(ep.get("parsed"))
        err = ep.get("parse_error") or ep.get("error")
        extra = f"rows={len(rows)}"
        if meta.get("result_code"):
            extra += f", result_code={meta['result_code']}"
        if ep.get("unbound_prefix_fallback"):
            extra += ", unbound_prefix_fallback=True"
        if ep.get("redirect_location"):
            extra += f", redirect={ep['redirect_location']}"
        print(f"  -> HTTP {st} ({extra})" + (f" [오류: {err}]" if err else " OK"))

    # 1) 주문 조회 3종
    for name, tmpl in ORDER_READ_ENDPOINTS:
        url = tmpl.format(start=ord_start_str, end=end_str)
        _run_one(name, url, tmpl.format(start="<START>", end="<END>"))

    # 2) 클레임 조회 9종
    for name, tmpl in CLAIM_READ_ENDPOINTS:
        url = tmpl.format(start=claim_start_str, end=end_str)
        _run_one(name, url, tmpl.format(start="<CSTART>", end="<END>"))

    # 3) 조회된 주문에서 서로 다른 상태의 실제 ordNo 자동 수집 (최대 max_target_ords건)
    target_ords: list[str] = []
    for explicit in args.ord_no:
        for part in str(explicit).split(","):
            s = part.strip()
            if s and s not in target_ords:
                target_ords.append(s)

    max_targets = max(1, min(int(args.max_target_ords), 20))
    for ep_name in ("complete", "packaging", "dlvcompleted", "canceledorders", "cancelorders", "returnorders", "exchangeorders"):
        if len(target_ords) >= max_targets:
            break
        for row in _extract_order_rows(results["endpoints"].get(ep_name, {}).get("parsed")):
            oid = str(row.get("ordNo") or "").strip()
            if oid and oid not in target_ords:
                target_ords.append(oid)
                break  # 각 상태군에서 최소 1건씩 우선 확보

    # 남는 슬롯이 있으면 추가 주문번호 보충
    for ep_name in ("complete", "packaging", "dlvcompleted", "canceledorders"):
        if len(target_ords) >= max_targets:
            break
        for row in _extract_order_rows(results["endpoints"].get(ep_name, {}).get("parsed")):
            oid = str(row.get("ordNo") or "").strip()
            if oid and oid not in target_ords:
                target_ords.append(oid)
                if len(target_ords) >= max_targets:
                    break

    if target_ords:
        single_ord = urllib.parse.quote(target_ords[0], safe="")
        multi_ords = urllib.parse.quote(",".join(target_ords), safe=",")
        for name, tmpl in TARGETED_READ_ENDPOINTS:
            url = tmpl.format(single_ord_no=single_ord, multi_ord_nos=multi_ords)
            m_url = tmpl.format(
                single_ord_no="<ORD_NO:1>",
                multi_ord_nos=f"<ORD_NOS:{len(target_ords)}>",
            )
            _run_one(name, url, m_url)
    else:
        print("[안내] 조회된 주문번호가 없어 단건/상태조회(complete/{ordNo}, orderlistalladdr)를 건너뜁니다.")
        print("       특정 주문번호를 확인하려면 --ord-no <주문번호> 옵션을 지정해 실행하세요.")

    # 1) 원본 JSON (로컬 전용 — DummiFyle 입력용, 절대 직접 공유 금지)
    raw_file = out_dir / f"11st_raw_{ts}.json"
    raw_file.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2) 마스킹본 JSON
    sanitized = {
        "probed_at_kst": results["probed_at_kst"],
        "order_window": results["order_window"],
        "claim_window": results["claim_window"],
        "endpoints": {
            name: {
                **{
                    k: (mask_value(k, v) if k == "parsed" else v)
                    for k, v in ep.items()
                    if k not in ("url", "raw_preview_300")
                },
                "url_pattern": masked_urls.get(name, ""),
                "raw_preview_300": "<OMITTED_IN_SANITIZED>" if ep.get("raw_preview_300") else None,
            }
            for name, ep in results["endpoints"].items()
        },
    }
    sanitized_file = out_dir / f"11st_sanitized_{ts}.json"
    sanitized_file.write_text(json.dumps(sanitized, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3) 완전 비식별 스키마 요약 리포트 (태그명·null 패턴·HTTP상태·코드값만 포함, 개인정보 0건)
    schema_report = {
        "probed_at_kst": results["probed_at_kst"],
        "order_window_days": ord_days,
        "claim_window_days": claim_days,
        "targeted_ord_count": len(target_ords),
        "endpoints": {
            name: summarize_endpoint_schema(ep, masked_url=masked_urls.get(name, ""))
            for name, ep in results["endpoints"].items()
        },
    }
    schema_file = out_dir / f"11st_schema_report_{ts}.json"
    schema_file.write_text(json.dumps(schema_report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n[완료] 외부 폴더에 저장됨 (쓰기 API 호출 0회):")
    print(f"  - 원본(로컬 전용·DummiFyle 입력용, 공유 금지): {raw_file.resolve()}")
    print(f"  - 마스킹본                                  : {sanitized_file.resolve()}")
    print(f"  - 완전 비식별 스키마 리포트(바로 공유 가능) : {schema_file.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
