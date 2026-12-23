#!/usr/bin/env python3
r"""API 문서 수집기 (Zero-Dependency Python 3 stdlib)

로그인 필요한 API센터(11번가, 카페24, ESM+, 네이버, 쿠팡 등) 문서를
AI에 바로 넘기기 좋은 깔끔한 Markdown(.md)으로 수집·변환하는 로컬 도구.

지원 모드 3가지:
  1) cdp      : 이미 로그인해 둔 크롬/엣지(--remote-debugging-port=9222)에 붙어서
                - --auto-menu : 좌측 트리 메뉴(+ 전체보기 자동 펼침) -> 우측 상단 탭까지 2단 자동 클릭 수집!
                - --sections  : 특정 좌측 대분류만 필터링 (예: --sections "주문,취소교환반품")
                - --append    : 같은 폴더에 덮어쓰지 않고 번호 이어서 누적 저장 + 전체 합본 갱신
  2) url      : 로그인 불필요한 공개 API 문서를 직접 크롤링
  3) html-dir : 브라우저에서 Ctrl+S로 저장한 HTML 폴더를 한 번에 Markdown으로 변환

사용 예시 (Windows cmd):
  [1단계] 디버깅 포트 연 크롬 실행 후 API센터 로그인 & 개발가이드 열기:
    start "" "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 --user-data-dir="C:\Temp\chrome_apidoc2"

  [2단계-A] 11번가 '주문' + '취소교환반품'의 왼쪽 메뉴 + 오른쪽 상단 탭 전부 자동 수집:
    python api_doc_crawler.py cdp --auto-menu --sections "주문,취소교환반품" --max-pages 100 --delay 0.7 --out ..\CompanyData\api_docs\11st_all

  [2단계-B] 11번가 전체 메뉴 + 상단 탭 전부 자동 수집:
    python api_doc_crawler.py cdp --auto-menu --max-pages 200 --delay 0.7 --out ..\CompanyData\api_docs\11st_all
"""
from __future__ import annotations

import argparse
import base64
from collections import deque
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import socket
import struct
import time
from typing import Any, Optional
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


# ---------------------------------------------------------------------------
# 1. HTML -> AI-friendly Markdown converter (stdlib HTMLParser)
# ---------------------------------------------------------------------------

_SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "iframe", "canvas", "template"})
_NOISE_TAGS = frozenset({"nav", "footer"})


class _DocHTMLToMarkdown(HTMLParser):
    """Converts documentation HTML into clean Markdown preserving headings, tables, and code blocks."""

    def __init__(self, *, skip_nav_footer: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_nav_footer = skip_nav_footer
        self._skip_depth = 0
        self._in_pre = False
        self._in_code = False
        self._in_table = False
        self._in_row = False
        self._in_cell = False
        self._table_rows: list[list[str]] = []
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []
        self._list_stack: list[tuple[str, int]] = []
        self._heading_level: int = 0
        self._out: list[str] = []
        self._title: str = ""
        self._in_title = False
        self.links: list[str] = []

    def _emit(self, text: str) -> None:
        if self._in_cell:
            self._cur_cell.append(text)
        else:
            self._out.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if t == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("javascript:", "mailto:", "tel:", "#")):
                self.links.append(href)

        if t in _SKIP_TAGS or (self._skip_nav_footer and t in _NOISE_TAGS):
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return

        if t == "title":
            self._in_title = True
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading_level = int(t[1])
            self._emit(f"\n\n{'#' * self._heading_level} ")
        elif t == "p":
            self._emit("\n\n")
        elif t == "br":
            self._emit("  \n" if not self._in_cell else " / ")
        elif t == "hr":
            self._emit("\n\n")
        elif t == "pre":
            self._in_pre = True
            self._emit("\n\n```\n")
        elif t == "code":
            if not self._in_pre:
                self._in_code = True
                self._emit("`")
        elif t == "ul":
            self._list_stack.append(("ul", 0))
            self._emit("\n")
        elif t == "ol":
            self._list_stack.append(("ol", 0))
            self._emit("\n")
        elif t == "li":
            indent = "  " * max(0, len(self._list_stack) - 1)
            if self._list_stack and self._list_stack[-1][0] == "ol":
                kind, idx = self._list_stack[-1]
                idx += 1
                self._list_stack[-1] = (kind, idx)
                self._emit(f"\n{indent}{idx}. ")
            else:
                self._emit(f"\n{indent}- ")
        elif t == "table":
            self._in_table = True
            self._table_rows = []
        elif t == "tr" and self._in_table:
            self._in_row = True
            self._cur_row = []
        elif t in ("th", "td") and self._in_row:
            self._in_cell = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _SKIP_TAGS or (self._skip_nav_footer and t in _NOISE_TAGS):
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth > 0:
            return

        if t == "title":
            self._in_title = False
            return

        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading_level = 0
            self._emit("\n\n")
        elif t == "p":
            self._emit("\n\n")
        elif t == "pre":
            self._in_pre = False
            self._emit("\n```\n\n")
        elif t == "code":
            if self._in_code and not self._in_pre:
                self._in_code = False
                self._emit("`")
        elif t in ("ul", "ol"):
            if self._list_stack:
                self._list_stack.pop()
            self._emit("\n")
        elif t in ("th", "td") and self._in_cell:
            cell_txt = " ".join("".join(self._cur_cell).split())
            cell_txt = cell_txt.replace("|", "\\|")
            self._cur_row.append(cell_txt)
            self._cur_cell = []
            self._in_cell = False
        elif t == "tr" and self._in_row:
            if any(c.strip() for c in self._cur_row):
                self._table_rows.append(self._cur_row)
            self._cur_row = []
            self._in_row = False
        elif t == "table" and self._in_table:
            self._in_table = False
            if self._table_rows:
                max_cols = max(len(r) for r in self._table_rows)
                norm = [r + [""] * (max_cols - len(r)) for r in self._table_rows]
                lines = [
                    "| " + " | ".join(norm[0]) + " |",
                    "| " + " | ".join(["---"] * max_cols) + " |",
                ]
                for row in norm[1:]:
                    lines.append("| " + " | ".join(row) + " |")
                self._out.append("\n\n" + "\n".join(lines) + "\n\n")
            self._table_rows = []

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self._title += data
            return
        if self._in_pre:
            self._emit(data)
        else:
            collapsed = re.sub(r"[ \t\r\n]+", " ", data)
            if collapsed.strip():
                self._emit(collapsed)
            elif collapsed and (self._out or self._cur_cell):
                self._emit(" ")

    def result(self) -> tuple[str, str]:
        raw = "".join(self._out)
        cleaned = re.sub(r"\n{3,}", "\n\n", raw).strip()
        return self._title.strip(), cleaned


def html_to_markdown(html_text: str) -> tuple[str, str, list[str]]:
    parser = _DocHTMLToMarkdown(skip_nav_footer=True)
    parser.feed(html_text)
    parser.close()
    title, md = parser.result()
    return title, md, parser.links


# ---------------------------------------------------------------------------
# 2. Secret / PII Masking (ON by default for safe AI sharing)
# ---------------------------------------------------------------------------

_SECRET_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(openapikey\s*[:=]\s*['\"]?)([A-Za-z0-9_\-]{12,})(['\"]?)", re.I), r"\1[MASKED_API_KEY]\3"),
    (re.compile(r"(Authorization\s*:\s*Bearer\s+)([A-Za-z0-9._\-]{12,})", re.I), r"\1[MASKED_TOKEN]"),
    (re.compile(r"((?:access_key|secret_key|client_secret|api_key)\s*[:=]\s*['\"]?)([A-Za-z0-9_\-+/=]{12,})(['\"]?)", re.I), r"\1[MASKED_SECRET]\3"),
    (re.compile(r"\b01[016789]-?\d{3,4}-?\d{4}\b"), "[MASKED_PHONE]"),
    (re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"), "[MASKED_EMAIL]"),
]


def mask_sensitive_text(text: str) -> str:
    out = text
    for pat, repl in _SECRET_PATTERNS:
        out = pat.sub(repl, out)
    return out


# ---------------------------------------------------------------------------
# 3. Minimal RFC 6455 WebSocket + Chrome DevTools Protocol (CDP) Client
# ---------------------------------------------------------------------------

class _SimpleCDPClient:
    """Zero-dependency RFC 6455 WebSocket client for localhost Chrome DevTools Protocol."""

    def __init__(self, ws_url: str, timeout: float = 20.0) -> None:
        parsed = urlparse(ws_url)
        if parsed.scheme != "ws":
            raise ValueError(f"Only ws:// localhost CDP URLs are supported: {ws_url}")
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query

        self._sock = socket.create_connection((host, port), timeout=timeout)
        self._buf = bytearray()
        self._msg_id = 0

        key = base64.b64encode(os.urandom(16)).decode("ascii")
        handshake = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self._sock.sendall(handshake.encode("ascii"))
        header_bytes = self._read_until(b"\r\n\r\n")
        if b"101 " not in header_bytes.split(b"\r\n", 1)[0]:
            raise RuntimeError(f"CDP WebSocket handshake failed: {header_bytes[:200]!r}")

    def close(self) -> None:
        try:
            self._sock.close()
        except Exception:
            pass

    def _read_exact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self._sock.recv(65536)
            if not chunk:
                raise ConnectionError("CDP WebSocket closed unexpectedly")
            self._buf.extend(chunk)
        out = bytes(self._buf[:n])
        del self._buf[:n]
        return out

    def _read_until(self, delim: bytes) -> bytes:
        while True:
            idx = self._buf.find(delim)
            if idx != -1:
                end = idx + len(delim)
                out = bytes(self._buf[:end])
                del self._buf[:end]
                return out
            chunk = self._sock.recv(4096)
            if not chunk:
                raise ConnectionError("CDP handshake closed unexpectedly")
            self._buf.extend(chunk)

    def _send_frame(self, payload: bytes, opcode: int = 0x1) -> None:
        mask_key = os.urandom(4)
        length = len(payload)
        header = bytearray([0x80 | opcode])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask_key)
        masked = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(bytes(header) + masked)

    def _recv_message(self) -> str:
        fragments: list[bytes] = []
        while True:
            b1, b2 = self._read_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._read_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._read_exact(8))[0]
            mask_key = self._read_exact(4) if masked else b""
            data = self._read_exact(length)
            if masked:
                data = bytes(b ^ mask_key[i % 4] for i, b in enumerate(data))
            if opcode == 0x8:
                raise ConnectionError("CDP WebSocket closed by browser")
            if opcode == 0x9:
                self._send_frame(data, opcode=0xA)
                continue
            if opcode == 0xA:
                continue
            fragments.append(data)
            if fin:
                return b"".join(fragments).decode("utf-8", errors="replace")

    def call(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        self._msg_id += 1
        req_id = self._msg_id
        msg = {"id": req_id, "method": method, "params": params or {}}
        self._send_frame(json.dumps(msg, ensure_ascii=False).encode("utf-8"))
        while True:
            raw = self._recv_message()
            obj = json.loads(raw)
            if obj.get("id") == req_id:
                if "error" in obj:
                    raise RuntimeError(f"CDP error on {method}: {obj['error']}")
                return obj.get("result", {})


_CDP_EXTRACT_JS = r"""
(() => {
  const collectMain = (doc) => {
    const links = Array.from(doc.querySelectorAll("a[href]")).map(a => a.href).filter(Boolean);
    const body = doc.body || doc.documentElement;
    if (!body) return { title: doc.title || "", html: "", links };

    // Clone body and remove chrome (header, footer, nav, sidebar) so only actual doc content remains
    const clone = body.cloneNode(true);
    const removeSel = [
      "header", "footer", "nav", "aside", "script", "style", "noscript", "svg",
      ".lnb", ".snb", ".sidebar", ".gnb", "#header", "#footer", "#lnb", "#snb", "#gnb",
      "[class*='left_menu']", "[class*='leftMenu']", "[class*='side_menu']", "[class*='breadcrumb']"
    ];
    for (const sel of removeSel) {
      try {
        clone.querySelectorAll(sel).forEach(el => el.remove());
      } catch (e) {}
    }

    // Grab breadcrumb/title from original DOM before stripping
    const titleEl = doc.querySelector("h1, h2, h3, .tit, .title, .location, .breadcrumb");
    const rawHeading = titleEl ? (titleEl.innerText || "").replace(/\s+/g, " ").trim() : "";

    // Prefer largest specific content container if available
    const preferred = [
      "#content", "#contents", ".content", ".contents", ".api_content", ".guide_content", "main"
    ];
    let target = clone;
    for (const sel of preferred) {
      const el = clone.querySelector(sel);
      if (el && (el.innerText || "").trim().length > 80) {
        target = el;
        break;
      }
    }
    return { title: rawHeading || doc.title || "", html: target.innerHTML || "", links };
  };
  const main = collectMain(document);
  const iframeHtmls = [];
  const allLinks = new Set(main.links);
  for (const fr of Array.from(document.querySelectorAll("iframe"))) {
    try {
      if (fr.contentDocument && fr.contentDocument.body) {
        const sub = collectMain(fr.contentDocument);
        if (sub.html && sub.html.trim()) iframeHtmls.push(sub.html);
        for (const l of sub.links) allLinks.add(l);
      }
    } catch (e) {}
  }
  return JSON.stringify({
    url: location.href,
    title: main.title,
    html: main.html + (iframeHtmls.length ? "\n<hr>\n" + iframeHtmls.join("\n<hr>\n") : ""),
    links: Array.from(allLinks)
  });
})()
"""

# Expand '+ 전체보기' button in left sidebar (e.g., 11st Open API Center)
_CDP_EXPAND_ALL_SIDEBAR_JS = r"""
(() => {
  const btns = Array.from(document.querySelectorAll("a, button, span"));
  for (const el of btns) {
    const t = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    if (t.includes("전체보기") || t === "+ 전체보기" || t === "전체펼치기") {
      try { el.click(); return t; } catch (e) {}
    }
  }
  return "";
})()
"""

# Find ONLY leaf sub-menu links in the LEFT sidebar (x < 340px, y > 100px), avoiding top nav & duplicates
_CDP_FIND_LEFT_MENU_JS = r"""
((args) => {
  const customSelector = args.customSelector || "";
  const sectionFilter = (args.sections || []).map(s => s.trim().toLowerCase()).filter(Boolean);
  const badText = /^(로그인|로그아웃|회원가입|고객센터|공지사항|서비스 소개|API 관리|개발 가이드|홈|home|top|닫기|이전|다음|KOR|ENG|\+?\s*전체보기|전체닫기|11번가)$/i;

  const els = customSelector
    ? Array.from(document.querySelectorAll(customSelector))
    : Array.from(document.querySelectorAll("aside a, .lnb a, .snb a, .sidebar a, [class*='lnb'] a, [class*='snb'] a, [class*='left'] a, [class*='menu'] a, [id*='lnb'] a, [id*='menu'] a"));

  const seen = new Set();
  const items = [];
  for (const el of els) {
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    if (!rect || rect.width === 0 || rect.height === 0) continue;
    // Left sidebar geometry check when using automatic discovery
    if (!customSelector && (rect.left > 340 || rect.top < 110)) continue;

    const text = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    if (!text || text.length < 2 || text.length > 60 || badText.test(text)) continue;

    // Skip accordion parent headers that contain '+' or '-' toggle icons or have nested <ul>
    const li = el.closest("li");
    if (!customSelector && li && li.querySelector("ul, ol")) {
      // This is a category header (e.g. 상품, 주문, 취소교환반품), not a leaf item
      continue;
    }

    // Determine parent section name if nested inside a category <li>
    let sectionName = "";
    if (li && li.parentElement) {
      const parentLi = li.parentElement.closest("li");
      if (parentLi) {
        const pLink = parentLi.querySelector(":scope > a, :scope > button, :scope > span, :scope > div");
        if (pLink) {
          sectionName = (pLink.innerText || pLink.textContent || "").replace(/[+\-\s]+/g, " ").trim();
        }
      }
    }

    if (sectionFilter.length > 0) {
      const hay = (sectionName + " " + text).toLowerCase();
      if (!sectionFilter.some(f => hay.includes(f))) continue;
    }

    const href = (el.getAttribute("href") || "").trim();
    const onclick = (el.getAttribute("onclick") || "").trim();
    if (!href && !onclick) continue;

    const key = text + "|" + href + "|" + onclick;
    if (seen.has(key)) continue;
    seen.add(key);
    items.push({ section: sectionName, text, href, onclick });
  }
  return JSON.stringify(items);
})
"""

# Click a specific left sidebar item by exact (text, href, onclick)
_CDP_CLICK_LINK_EXACT_JS = r"""
((target) => {
  const els = Array.from(document.querySelectorAll("a, button"));
  for (const el of els) {
    const text = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    const href = (el.getAttribute("href") || "").trim();
    const onclick = (el.getAttribute("onclick") || "").trim();
    if (text === target.text && href === target.href && onclick === target.onclick) {
      el.click();
      return true;
    }
  }
  return false;
})
"""

# Find inner horizontal tabs in the RIGHT main content area (x >= 240px, y between 140px and 520px)
_CDP_FIND_RIGHT_TABS_JS = r"""
(() => {
  const badText = /^(KOR|ENG|이전|다음|목록|전체보기|로그인|로그아웃|서비스 소개|API 관리|개발 가이드|고객센터)$/i;
  const tabSelectors = [
    ".tab a", ".tabs a", ".tab_menu a", ".tabMenu a", "[class*='tab'] a",
    "[class*='tab'] button", "[role='tab']", "ul[class*='tab'] li a"
  ];
  const seen = new Set();
  const tabs = [];

  const consider = (el) => {
    const rect = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    if (!rect || rect.width < 30 || rect.height < 18 || rect.height > 75) return;
    if (rect.left < 220 || rect.top < 140 || rect.top > 560) return;
    const text = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
    if (!text || text.length < 2 || text.length > 60 || badText.test(text)) return;
    const href = (el.getAttribute("href") || "").trim();
    const onclick = (el.getAttribute("onclick") || "").trim();
    if (!href && !onclick && el.tagName.toLowerCase() !== "button") return;
    const key = text + "|" + href + "|" + onclick;
    if (seen.has(key)) return;
    seen.add(key);
    tabs.push({ text, href, onclick });
  };

  for (const sel of tabSelectors) {
    try {
      for (const el of document.querySelectorAll(sel)) consider(el);
    } catch (e) {}
  }

  // Fallback: detect any horizontal grid/list of 2+ sibling links near top of main content (like 11st tab boxes)
  if (tabs.length === 0) {
    for (const ul of document.querySelectorAll("ul, table")) {
      const rect = ul.getBoundingClientRect ? ul.getBoundingClientRect() : null;
      if (!rect || rect.left < 220 || rect.top < 150 || rect.top > 450 || rect.height > 220) continue;
      const links = Array.from(ul.querySelectorAll("a, button"));
      if (links.length >= 2 && links.length <= 30) {
        for (const el of links) consider(el);
      }
      if (tabs.length > 0) break;
    }
  }

  return JSON.stringify(tabs);
})()
"""


def _pick_cdp_target(port: int, tab_filter: str = "") -> dict[str, Any]:
    with urlopen(f"http://127.0.0.1:{port}/json", timeout=5) as resp:
        targets = json.loads(resp.read().decode("utf-8"))
    pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
    if not pages:
        raise RuntimeError(f"포트 {port}에서 열려 있는 브라우저 탭을 찾지 못했습니다.")
    if tab_filter:
        ft = tab_filter.lower()
        for p in pages:
            if ft in (p.get("url", "").lower() + " " + p.get("title", "").lower()):
                return p
    return pages[0]


# ---------------------------------------------------------------------------
# 4. File saving helpers (supports --append & full _ALL_MERGED.md rebuild)
# ---------------------------------------------------------------------------

def _safe_filename(index: int, title: str, url_or_name: str) -> str:
    base = re.sub(r"[^\w가-힣\-]+", "_", (title or url_or_name).strip()).strip("_")
    if not base:
        base = "page"
    base = base[:50]
    short_hash = hashlib.sha1(url_or_name.encode("utf-8", errors="ignore")).hexdigest()[:6]
    return f"{index:03d}_{base}_{short_hash}.md"


def _next_file_index(out_dir: Path) -> int:
    max_idx = 0
    if out_dir.exists():
        for p in out_dir.glob("*.md"):
            if p.name == "_ALL_MERGED.md":
                continue
            m = re.match(r"^(\d{3,})_", p.name)
            if m:
                max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def _write_outputs(
    out_dir: Path,
    pages: list[tuple[str, str, str]],
    *,
    mask_secrets: bool,
    append: bool = False,
) -> None:
    """Write individual .md files plus one combined _ALL_MERGED.md."""
    out_dir.mkdir(parents=True, exist_ok=True)
    start_idx = _next_file_index(out_dir) if append else 1

    existing_hashes: set[str] = set()
    if append:
        for p in sorted(out_dir.glob("*.md")):
            if p.name == "_ALL_MERGED.md":
                continue
            existing_hashes.add(hashlib.sha1(p.read_bytes()).hexdigest())

    saved_now = 0
    cur_idx = start_idx
    for source_label, title, md_body in pages:
        body = mask_sensitive_text(md_body) if mask_secrets else md_body
        clean_title = (mask_sensitive_text(title) if mask_secrets else title) or source_label
        doc_text = f"# {clean_title}\n\n- Source: `{source_label}`\n\n{body}\n"
        doc_hash = hashlib.sha1(doc_text.encode("utf-8")).hexdigest()
        if append and doc_hash in existing_hashes:
            continue
        existing_hashes.add(doc_hash)
        fname = _safe_filename(cur_idx, clean_title, source_label)
        (out_dir / fname).write_text(doc_text, encoding="utf-8")
        print(f"  [저장] {fname} ({len(doc_text):,} chars)")
        cur_idx += 1
        saved_now += 1

    all_md_files = sorted(
        p for p in out_dir.glob("*.md")
        if p.name != "_ALL_MERGED.md"
    )
    merged_parts = [p.read_text(encoding="utf-8") for p in all_md_files]
    merged_path = out_dir / "_ALL_MERGED.md"
    merged_path.write_text("\n\n========================================\n\n".join(merged_parts), encoding="utf-8")
    print(f"\n완료! 이번 실행 {saved_now}개 저장 (폴더 누적 총 {len(all_md_files)}개) -> {out_dir}")
    print(f"통합 파일 (AI에 바로 업로드 가능): {merged_path}")


# ---------------------------------------------------------------------------
# 5. Commands: cdp / url / html-dir
# ---------------------------------------------------------------------------

def _normalize_url(u: str) -> str:
    parsed = urlparse(u)
    return parsed._replace(fragment="").geturl()


def _default_prefix(start_url: str) -> str:
    p = urlparse(start_url)
    parent = p.path.rsplit("/", 1)[0] if "/" in p.path else ""
    return f"{p.scheme}://{p.netloc}{parent}"


def run_cdp_mode(args: argparse.Namespace) -> int:
    target = _pick_cdp_target(args.port, args.tab_filter)
    ws_url = target["webSocketDebuggerUrl"]
    print(f"[CDP 연결] 탭: {target.get('title') or '(제목없음)'} | {target.get('url')}")
    client = _SimpleCDPClient(ws_url, timeout=25.0)
    try:
        client.call("Page.enable")
        client.call("Runtime.enable")

        def _eval_json(expr: str) -> Any:
            res = client.call("Runtime.evaluate", {"expression": expr, "returnByValue": True})
            val = res.get("result", {}).get("value", "null")
            return json.loads(val) if isinstance(val, str) else val

        def _extract_current() -> dict[str, Any]:
            return _eval_json(_CDP_EXTRACT_JS) or {}

        if args.start_url:
            client.call("Page.navigate", {"url": args.start_url})
            time.sleep(args.wait_render)

        first = _extract_current()
        start_url = _normalize_url(first.get("url") or args.start_url or target.get("url", ""))

        collected: list[tuple[str, str, str]] = []
        seen_md_hashes: set[str] = set()

        def _add_snapshot(label: str, title_hint: str, snap: dict[str, Any]) -> bool:
            _t, md, _ = html_to_markdown(snap.get("html", ""))
            if not md.strip():
                return False
            h = hashlib.sha1(md.encode("utf-8")).hexdigest()
            if h in seen_md_hashes:
                return False
            seen_md_hashes.add(h)
            title = title_hint or snap.get("title") or _t or label
            collected.append((label, title, md))
            return True

        def _click_or_navigate(item: dict[str, Any], base_url: str) -> None:
            click_expr = f"({_CDP_CLICK_LINK_EXACT_JS})({json.dumps(item, ensure_ascii=False)})"
            res = client.call("Runtime.evaluate", {"expression": click_expr, "returnByValue": True})
            clicked = bool(res.get("result", {}).get("value"))
            if not clicked:
                raw_href = item.get("href", "")
                if raw_href and not raw_href.startswith(("javascript:", "#")):
                    client.call("Page.navigate", {"url": urljoin(base_url, raw_href)})

        if args.current_only:
            _add_snapshot(start_url, first.get("title") or "", first)
            _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
            return 0

        if args.auto_menu:
            # Fast, exact BFS mode for query-param guide pages (e.g. OpenApiGuide.tmall?categoryNo=...&apiSeq=...)
            if "OpenApiGuide" in start_url or "apiSeq=" in start_url or "categoryNo=" in start_url:
                base_parsed = urlparse(start_url)
                same_page_prefix = f"{base_parsed.scheme}://{base_parsed.netloc}{base_parsed.path}"
                sections_list = [s.strip().lower() for s in (args.sections or "").split(",") if s.strip()]

                # Expand left sidebar '+ 전체보기' once so all categoryNo links are in DOM
                client.call("Runtime.evaluate", {"expression": _CDP_EXPAND_ALL_SIDEBAR_JS, "returnByValue": True})
                time.sleep(0.8)

                harvest_js = r"""
                (() => {
                  const out = [];
                  for (const a of Array.from(document.querySelectorAll("a[href]"))) {
                    const href = a.href || "";
                    const text = (a.innerText || a.textContent || "").replace(/\s+/g, " ").trim();
                    if (href && text && !href.startsWith("javascript:")) {
                      out.push({ href, text });
                    }
                  }
                  return JSON.stringify(out);
                })()
                """

                # Also extract onclick JS links like goGuide(categoryNo, apiSeq) or similar
                harvest_onclick_js = r"""
                (() => {
                  const out = [];
                  for (const el of Array.from(document.querySelectorAll("a, button, li"))) {
                    const oc = el.getAttribute("onclick") || "";
                    const text = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
                    if (oc && text && text.length <= 60) {
                      const m = oc.match(/\(\s*['"]?(\d+)['"]?\s*,\s*['"]?(\d+)['"]?\s*\)/);
                      if (m) out.push({ cat: m[1], seq: m[2], text });
                    }
                  }
                  return JSON.stringify(out);
                })()
                """

                visited_urls: set[str] = set()
                queue: deque[tuple[str, str]] = deque([(start_url, first.get("title") or "시작페이지")])
                print(f"[스마트 BFS 수집] 기준 경로: {same_page_prefix} (최대 {args.max_pages}페이지)")

                def _canon_guide_url(u: str) -> str:
                    # Strip default KOR param (apiSpecType=1) so categoryNo=38 and categoryNo=38&apiSpecType=1 merge
                    u = re.sub(r"([?&])apiSpecType=1(&|$)", lambda m: m.group(1) if m.group(2) == "&" else "", u)
                    return u.rstrip("?&")

                def _enqueue_from_current() -> None:
                    raw_links = _eval_json(harvest_js) or []
                    for lk in raw_links:
                        raw_u = _normalize_url(lk.get("href", ""))
                        if not raw_u.startswith(same_page_prefix):
                            continue
                        if "apiSpecType=2" in raw_u:
                            continue
                        u = _canon_guide_url(raw_u)
                        if u in visited_urls:
                            continue
                        label = lk.get("text", "")
                        if any(u == qu for qu, _ in queue):
                            continue
                        queue.append((u, label))
                    raw_oc = _eval_json(harvest_onclick_js) or []
                    for oc in raw_oc:
                        u = f"{same_page_prefix}?categoryNo={oc['cat']}&apiSeq={oc['seq']}"
                        if u in visited_urls or any(u == qu for qu, _ in queue):
                            continue
                        queue.append((u, oc.get("text", "")))

                # Inner horizontal tab finder & clicker (works for <a>, <button>, <li>, onclick, javascript:, etc.)
                find_inner_tabs_js = r"""
                (() => {
                  const skip = /^(KOR|ENG|이전|다음|목록|전체보기|\+?\s*전체보기|전체닫기|로그인|로그아웃|서비스 소개|API 관리|개발 가이드|고객센터|11번가)$/i;
                  // Candidate containers: explicit tab lists OR the first <ul>/<table> above the '1. ' API heading
                  const containers = [];
                  for (const sel of [".tab_list", ".tabList", ".tab_menu", ".tabMenu", ".tabs", ".tab", "[class*='tab']", "[role='tablist']"]) {
                    try {
                      for (const el of document.querySelectorAll(sel)) {
                        const r = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
                        if (r && r.width > 200 && r.height > 20 && r.height < 260) {
                          // Exclude left sidebar
                          if (el.closest(".lnb, .snb, .sidebar, #lnb, #snb, aside, nav")) continue;
                          containers.push(el);
                        }
                      }
                    } catch (e) {}
                  }
                  const seen = new Set();
                  const tabs = [];
                  const pickFrom = (root) => {
                    const els = Array.from(root.querySelectorAll("a, button, li"));
                    for (let i = 0; i < els.length; i++) {
                      const el = els[i];
                      // If <li> contains <a> or <button>, prefer the inner clickable element
                      if (el.tagName === "LI" && el.querySelector("a, button")) continue;
                      const txt = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
                      if (!txt || txt.length < 2 || txt.length > 60 || skip.test(txt)) continue;
                      if (seen.has(txt)) continue;
                      seen.add(txt);
                      tabs.push({ text: txt });
                    }
                  };
                  for (const c of containers) {
                    pickFrom(c);
                    if (tabs.length >= 2) break;
                  }
                  return JSON.stringify(tabs);
                })()
                """

                click_inner_tab_js = r"""
                ((targetText) => {
                  const candidates = Array.from(document.querySelectorAll("a, button, li"));
                  for (const el of candidates) {
                    if (el.closest(".lnb, .snb, .sidebar, #lnb, #snb, aside, nav")) continue;
                    if (el.tagName === "LI" && el.querySelector("a, button")) continue;
                    const txt = (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim();
                    if (txt === targetText) {
                      el.click();
                      return true;
                    }
                  }
                  return false;
                })
                """

                # Seed queue from current page
                _enqueue_from_current()
                is_first = True
                try:
                    while queue and len(collected) < args.max_pages:
                        cur_u, label = queue.popleft()
                        if cur_u in visited_urls:
                            continue
                        visited_urls.add(cur_u)

                        if is_first:
                            snap = first
                            is_first = False
                        else:
                            print(f"  [카테고리 {len(collected)+1}/{args.max_pages}] {label} -> {cur_u.split('?')[-1]}")
                            client.call("Page.navigate", {"url": cur_u})
                            time.sleep(args.wait_render)
                            snap = _extract_current()
                            _enqueue_from_current()
                            if args.delay > 0:
                                time.sleep(args.delay)

                        raw_t = (snap.get("title") or "").strip()
                        if not raw_t or raw_t == "개발가이드 | 11번가 OPEN API":
                            title_str = label or cur_u
                        else:
                            title_str = f"{label} - {raw_t}" if label and label not in raw_t else raw_t

                        if sections_list:
                            hay = (title_str + " " + label).lower()
                            if not any(s in hay for s in sections_list):
                                continue

                        if _add_snapshot(cur_u, title_str, snap):
                            print(f"    + 기본 탭 저장 (누적 {len(collected)}건): {title_str[:60]}")

                        # Click every horizontal inner tab inside this category page!
                        inner_tabs = _eval_json(find_inner_tabs_js) or []
                        if len(inner_tabs) >= 2:
                            print(f"    [내부 탭 {len(inner_tabs)}개 발견] 순회...")
                        for t_idx, t_obj in enumerate(inner_tabs, 1):
                            if len(collected) >= args.max_pages:
                                break
                            t_txt = t_obj.get("text", "")
                            if not t_txt:
                                continue
                            try:
                                c_expr = f"({click_inner_tab_js})({json.dumps(t_txt, ensure_ascii=False)})"
                                clicked = bool(client.call("Runtime.evaluate", {"expression": c_expr, "returnByValue": True}).get("result", {}).get("value"))
                                if not clicked:
                                    continue
                                time.sleep(args.wait_render)
                                t_snap = _extract_current()
                                t_url = _normalize_url(t_snap.get("url") or cur_u)
                                t_title = f"{label} > {t_txt}" if label else t_txt
                                if _add_snapshot(f"{t_url} | {t_title}", t_title, t_snap):
                                    print(f"      + [탭 {t_idx}/{len(inner_tabs)}] 저장 완료 (누적 {len(collected)}건): {t_txt}")
                                else:
                                    print(f"      - [탭 {t_idx}/{len(inner_tabs)}] 중복 생략: {t_txt}")
                                if args.delay > 0:
                                    time.sleep(args.delay)
                            except Exception as exc:
                                print(f"      ! [탭 오류] {t_txt} ({exc})")
                finally:
                    # Save everything collected so far even if user presses Ctrl+C!
                    if collected:
                        _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
                return 0

            # Step 1: Expand '+ 전체보기' in left sidebar if present
            exp_res = client.call("Runtime.evaluate", {"expression": _CDP_EXPAND_ALL_SIDEBAR_JS, "returnByValue": True})
            exp_txt = exp_res.get("result", {}).get("value", "")
            if exp_txt:
                print(f"[좌측 전체 펼치기] '{exp_txt}' 클릭 완료")
                time.sleep(0.8)

            sections_list = [s.strip() for s in (args.sections or "").split(",") if s.strip()]
            find_left_expr = (
                f"({_CDP_FIND_LEFT_MENU_JS})("
                f"{json.dumps({'customSelector': args.menu_selector or '', 'sections': sections_list}, ensure_ascii=False)})"
            )
            left_items: list[dict[str, Any]] = _eval_json(find_left_expr) or []
            print(f"[2단 자동 수집] 좌측 하위 메뉴 {len(left_items)}개 발견 (최대 {args.max_pages}페이지 수집)")

            visited_tab_keys: set[str] = set()

            # If no left menu items found, still sweep inner tabs of current page
            if not left_items:
                left_items = [{"section": "", "text": first.get("title") or "현재페이지", "href": "", "onclick": "", "_noop": True}]

            for l_idx, l_item in enumerate(left_items, 1):
                if len(collected) >= args.max_pages:
                    break
                sec_prefix = f"{l_item['section']} > " if l_item.get("section") else ""
                l_label = f"{sec_prefix}{l_item['text']}"
                print(f"\n[좌측 {l_idx}/{len(left_items)}] {l_label}")

                if not l_item.get("_noop"):
                    try:
                        _click_or_navigate(l_item, start_url)
                        time.sleep(args.wait_render)
                    except Exception as exc:
                        print(f"  [좌측 이동 실패] {l_label} ({exc})")
                        continue

                snap = _extract_current()
                cur_u = _normalize_url(snap.get("url") or start_url)
                if _add_snapshot(f"{cur_u} | {l_label}", l_label, snap):
                    print(f"  + 기본 화면 수집 완료 (누적 {len(collected)}건)")

                # Step 2: Sweep all horizontal tabs inside this left section!
                right_tabs: list[dict[str, Any]] = _eval_json(_CDP_FIND_RIGHT_TABS_JS) or []
                if right_tabs:
                    print(f"  [우측 상단 탭 {len(right_tabs)}개 발견] 순회 시작...")
                for t_idx, t_item in enumerate(right_tabs, 1):
                    if len(collected) >= args.max_pages:
                        break
                    t_key = f"{l_label}|{t_item['text']}|{t_item['href']}|{t_item['onclick']}"
                    if t_key in visited_tab_keys:
                        continue
                    visited_tab_keys.add(t_key)
                    t_title = f"{l_label} > {t_item['text']}"
                    try:
                        _click_or_navigate(t_item, cur_u)
                        time.sleep(args.wait_render)
                        t_snap = _extract_current()
                        t_url = _normalize_url(t_snap.get("url") or cur_u)
                        added = _add_snapshot(f"{t_url} | {t_title}", t_title, t_snap)
                        status_txt = f"수집 완료 (누적 {len(collected)}건)" if added else "중복 생략"
                        print(f"    [탭 {t_idx}/{len(right_tabs)}] {t_item['text']} -> {status_txt}")
                        if args.delay > 0:
                            time.sleep(args.delay)
                    except Exception as exc:
                        print(f"    [탭 건너뜀] {t_item['text']} ({exc})")

            _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
            return 0

        # Standard link-following crawl
        prefix = args.url_prefix or _default_prefix(start_url)
        visited: set[str] = set()
        queue: deque[str] = deque([start_url])
        print(f"[링크 크롤링] prefix={prefix} | max_pages={args.max_pages} | delay={args.delay}s")
        is_first_page = True
        while queue and len(collected) < args.max_pages:
            cur_url = queue.popleft()
            if cur_url in visited:
                continue
            visited.add(cur_url)

            if is_first_page:
                snap = first
                is_first_page = False
            else:
                print(f"  [이동 {len(collected)+1}/{args.max_pages}] {cur_url}")
                client.call("Page.navigate", {"url": cur_url})
                time.sleep(args.wait_render)
                snap = _extract_current()
                if args.delay > 0:
                    time.sleep(args.delay)

            _add_snapshot(cur_url, snap.get("title") or "", snap)

            for raw_link in snap.get("links") or []:
                nxt = _normalize_url(urljoin(cur_url, raw_link))
                if nxt not in visited and nxt.startswith(prefix):
                    if not any(nxt.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".gif", ".zip", ".pdf", ".css", ".js")):
                        queue.append(nxt)

        _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
        return 0
    finally:
        client.close()


def run_url_mode(args: argparse.Namespace) -> int:
    start_url = _normalize_url(args.start_url)
    prefix = args.url_prefix or _default_prefix(start_url)
    visited: set[str] = set()
    queue: deque[str] = deque([start_url])
    collected: list[tuple[str, str, str]] = []

    print(f"[공개 URL 크롤링] start={start_url} | prefix={prefix} | max_pages={args.max_pages}")
    while queue and len(collected) < args.max_pages:
        cur_url = queue.popleft()
        if cur_url in visited:
            continue
        visited.add(cur_url)
        try:
            req = Request(cur_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urlopen(req, timeout=15) as resp:
                ctype = resp.headers.get("Content-Type", "")
                raw = resp.read()
            m = re.search(r"charset=([A-Za-z0-9_\-]+)", ctype, re.I)
            enc = m.group(1) if m else "utf-8"
            try:
                html_text = raw.decode(enc)
            except Exception:
                html_text = raw.decode("cp949", errors="replace")
        except Exception as exc:
            print(f"  [건너뜀] {cur_url} ({exc})")
            continue

        title, md, links = html_to_markdown(html_text)
        if md.strip():
            collected.append((cur_url, title or cur_url, md))
            print(f"  [수집 {len(collected)}/{args.max_pages}] {title or cur_url}")

        for raw_link in links:
            nxt = _normalize_url(urljoin(cur_url, raw_link))
            if nxt not in visited and nxt.startswith(prefix):
                if not any(nxt.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".gif", ".zip", ".pdf", ".css", ".js")):
                    queue.append(nxt)

        if args.delay > 0 and queue:
            time.sleep(args.delay)

    _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
    return 0


def run_html_dir_mode(args: argparse.Namespace) -> int:
    src_dir = Path(args.html_dir)
    if not src_dir.exists():
        raise FileNotFoundError(f"폴더를 찾을 수 없습니다: {src_dir}")
    html_files = sorted(
        p for p in src_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in (".html", ".htm")
    )
    if not html_files:
        print(f"HTML 파일이 없습니다: {src_dir}")
        return 1

    collected: list[tuple[str, str, str]] = []
    for p in html_files:
        raw = p.read_bytes()
        html_text = None
        for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
            try:
                html_text = raw.decode(enc)
                break
            except Exception:
                continue
        if html_text is None:
            html_text = raw.decode("utf-8", errors="replace")
        title, md, _ = html_to_markdown(html_text)
        rel = p.relative_to(src_dir).as_posix()
        collected.append((rel, title or p.stem, md))

    _write_outputs(Path(args.out), collected, mask_secrets=not args.no_mask, append=args.append)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="로그인 API센터/웹 문서를 AI용 Markdown으로 수집하는 Zero-Dependency 크롤러"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    p_cdp = sub.add_parser("cdp", help="로그인해 둔 크롬/엣지(--remote-debugging-port=9222)에 연결해 수집")
    p_cdp.add_argument("--port", type=int, default=9222, help="크롬 디버깅 포트 (기본 9222)")
    p_cdp.add_argument("--tab-filter", default="", help="특정 탭 URL/제목 일부로 탭 선택")
    p_cdp.add_argument("--start-url", default="", help="지정 시 해당 URL로 이동 후 수집 시작")
    p_cdp.add_argument("--url-prefix", default="", help="하위 크롤링 허용 URL 접두사 (기본: 현재 경로)")
    p_cdp.add_argument("--current-only", action="store_true", help="현재 열려있는 1페이지만 저장")
    p_cdp.add_argument("--auto-menu", action="store_true", help="좌측 트리 메뉴(+ 전체보기) -> 우측 상단 탭까지 2단 자동 클릭 수집")
    p_cdp.add_argument("--sections", default="", help="--auto-menu 시 수집할 좌측 대분류 쉼표 구분 (예: '주문,취소교환반품')")
    p_cdp.add_argument("--menu-selector", default="", help="--auto-menu용 좌측 메뉴 CSS 선택자 직접 지정 (생략 시 자동 탐색)")
    p_cdp.add_argument("--max-pages", type=int, default=120, help="최대 수집 페이지 수 (기본 120)")
    p_cdp.add_argument("--wait-render", type=float, default=1.0, help="페이지 렌더링 대기 초 (기본 1.0)")
    p_cdp.add_argument("--delay", type=float, default=0.6, help="페이지 간 매너 딜레이 초 (기본 0.6)")
    p_cdp.add_argument("--append", action="store_true", help="기존 폴더에 덮어쓰지 않고 번호 이어서 누적 저장")
    p_cdp.add_argument("--out", required=True, help="Markdown 저장 폴더")
    p_cdp.add_argument("--no-mask", action="store_true", help="API키/연락처 자동 마스킹 끄기")

    p_url = sub.add_parser("url", help="로그인 불필요한 공개 문서 직접 크롤링")
    p_url.add_argument("start_url", help="시작 URL")
    p_url.add_argument("--url-prefix", default="", help="하위 크롤링 허용 URL 접두사")
    p_url.add_argument("--max-pages", type=int, default=50, help="최대 수집 페이지 수 (기본 50)")
    p_url.add_argument("--delay", type=float, default=0.8, help="요청 간 딜레이 초 (기본 0.8)")
    p_url.add_argument("--append", action="store_true", help="기존 폴더에 덮어쓰지 않고 누적 저장")
    p_url.add_argument("--out", required=True, help="Markdown 저장 폴더")
    p_url.add_argument("--no-mask", action="store_true", help="API키/연락처 자동 마스킹 끄기")

    p_dir = sub.add_parser("html-dir", help="Ctrl+S로 저장한 HTML 폴더를 Markdown으로 일괄 변환")
    p_dir.add_argument("html_dir", help="HTML 파일들이 들어있는 폴더")
    p_dir.add_argument("--append", action="store_true", help="기존 폴더에 덮어쓰지 않고 누적 저장")
    p_dir.add_argument("--out", required=True, help="Markdown 저장 폴더")
    p_dir.add_argument("--no-mask", action="store_true", help="API키/연락처 자동 마스킹 끄기")

    return p


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "cdp":
        return run_cdp_mode(args)
    if args.cmd == "url":
        return run_url_mode(args)
    if args.cmd == "html-dir":
        return run_html_dir_mode(args)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())