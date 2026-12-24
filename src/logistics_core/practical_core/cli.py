"""CP6 Readiness CLI Entrypoint for Logistics Core Practical (Option C).

Run via: `python -m logistics_core.practical_core <command> ...`
Zero third-party dependencies; works identically on Windows and Linux.
F06: `serve` always wires StaffWorkflowController (accounts, channel adapters, ProductMaster).
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from typing import Any, Optional, Sequence

from logistics_core.identifiers import IdentifierKind, parse_identifier
from logistics_core.product_master import CodeLookup, Component, MasterSnapshot
from logistics_core.product_packing import (
    FreightContract,
    FreightRule,
    ItemPacking,
    PackSpec,
    PackingSnapshot,
)

from .allocator import IdentifierAllocator
from .channel_adapters import (
    CF_DEFAULT_API_VERSION,
    Cafe24ChannelAdapter,
    Cafe24Credentials,
    CoupangChannelAdapter,
    CoupangCredentials,
    ElevenStChannelAdapter,
    ElevenStCredentials,
    NaverChannelAdapter,
    NaverCredentials,
)
from .db import OperationsDB
from .master_db import LegacyProductsDbRepo, SqliteProductMasterRepo, detect_master_db_schema
from .ops_safety import ActiveOwnerLockError, RuntimeOwnerLock, backup_operations_db
from .order_store import OrderDocumentStore
from .reporting import build_operational_report, export_extracted_orders_csv
from .staff_ui import ChannelAdapter, StaffAppServer, StaffWorkflowController
from .work_log import WorkLogger


class ConfigProductMasterRepo:
    """Clean read-only ProductMaster adapter loaded from workstation JSON config (no legacy boundary coupling)."""

    def __init__(
        self,
        contract: FreightContract,
        items: tuple[ItemPacking, ...],
        code_map: dict[str, CodeLookup],
        item_codes: Optional[dict[int, str]] = None,
    ) -> None:
        self._contract = contract
        self._items = items
        self._code_map = code_map
        self._item_codes: dict[int, str] = dict(item_codes or {})
        if not self._item_codes:
            for code, lookup in code_map.items():
                if lookup.status == "FOUND" and lookup.components:
                    iid = int(lookup.components[0].item_id)
                    self._item_codes.setdefault(iid, str(code))

    def item_code_map(self) -> dict[int, str]:
        return dict(self._item_codes)

    def read_codes(self, codes: tuple[str, ...], *, contract_id: Optional[int] = None) -> MasterSnapshot:
        results = tuple(
            self._code_map.get(
                c,
                CodeLookup(code=c, status="NOT_FOUND", sales_product_id=None, product_name=None, components=()),
            )
            for c in codes
        )
        return MasterSnapshot(
            identity="practical-core-config-master",
            generation=1,
            schema_version=3,
            revision_id=1,
            results=results,
            packing=PackingSnapshot(contract=self._contract, items=self._items),
        )


def _build_default_master_repo(config: dict[str, Any]) -> tuple[ConfigProductMasterRepo, int]:
    """Initialize ConfigProductMasterRepo from optional workstation JSON config."""
    contract_cfg = config.get("freight_contract") or {}
    contract_id = int(contract_cfg.get("contract_id", 1))
    bands_cfg = contract_cfg.get("bands") or [["극소", 800], ["소", 1000], ["중", 1200], ["대", 1600]]
    contract = FreightContract(
        contract_id=contract_id,
        carrier_code=str(contract_cfg.get("carrier_code", "HANJIN")),
        deduction_mm=int(contract_cfg.get("deduction_mm", 0)),
        max_size_mm=int(contract_cfg.get("max_size_mm", 1600)),
        max_weight_g=int(contract_cfg.get("max_weight_g", 20000)),
        default_band_code=str(contract_cfg.get("default_band_code", "소")),
        bands=tuple((str(b[0]), int(b[1])) for b in bands_cfg),
    )

    items: list[ItemPacking] = []
    code_map: dict[str, CodeLookup] = {}
    for idx, prod in enumerate(config.get("products") or [], start=1):
        item_id = int(prod.get("item_id", idx))
        name = str(prod.get("name", prod.get("code", f"ITEM-{idx}")))
        weight_g = int(prod.get("weight_g", 500))
        max_per_box = int(prod.get("max_per_box", 10))
        dims = tuple(prod.get("dimensions_mm", [200, 150, 100]))
        spec = PackSpec(
            quantity=1,
            is_packable=True,
            dimensions_mm=(int(dims[0]), int(dims[1]), int(dims[2])),
            weight_g=weight_g,
            invoice_name=name,
            checklist_name=name,
            recommended_material_id=None,
            recommended_material_name=str(prod.get("material_name", "표준박스")),
        )
        items.append(
            ItemPacking(
                item_id=item_id,
                manufacturer_box_qty=None,
                max_pack_qty=max_per_box,
                invoice_name=name,
                checklist_name=name,
                specs=(spec,),
                freight_rules=(),
                packing_group_id=prod.get("packing_group_id"),
                dimensions_mm=(int(dims[0]), int(dims[1]), int(dims[2])),
                weight_g=weight_g,
                category=prod.get("category"),
                storage_location=prod.get("storage_location"),
            )
        )
        comp = Component(
            item_id=item_id,
            item_name=name,
            base_unit=str(prod.get("base_unit", "EA")),
            quantity=1,
            display_order=1,
        )
        all_codes = set()
        if prod.get("code"):
            all_codes.add(str(prod["code"]))
        for _acc, sku in (prod.get("channel_codes") or {}).items():
            all_codes.add(str(sku))
        for code in all_codes:
            code_map[code] = CodeLookup(
                code=code,
                status="FOUND",
                sales_product_id=idx,
                product_name=name,
                components=(comp,),
            )

    return ConfigProductMasterRepo(contract, tuple(items), code_map), contract_id


_CHANNEL_KO_PREFIX = {"CP": "쿠팡", "NV": "네이버", "ST": "11번가", "CF": "카페24"}


def _parse_env_file(path: Path) -> dict[str, str]:
    """Parse a simple KEY=VALUE .env file (UTF-8 / UTF-8-BOM, comments, quotes)."""
    parsed: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key:
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        elif " #" in val:
            val = val.split(" #", 1)[0].rstrip()
        parsed[key] = val
    return parsed


def _find_company_data_root_for_db(db_path: Optional[str | Path]) -> Optional[Path]:
    """Return enclosing CompanyData root ONLY when db_path itself resides inside CompanyData."""
    if db_path is None:
        return None
    resolved = Path(db_path).resolve()
    for parent in resolved.parents:
        if parent.name.lower() == "companydata":
            return parent
    return None


def _load_env_map(
    *,
    env_file: Optional[str | Path] = None,
    db_path: Optional[str | Path] = None,
    allow_company_data_fallback: bool = False,
) -> tuple[dict[str, str], Optional[Path]]:
    """Build merged env map from os.environ + explicit/auto-detected single .env file.

    Path isolation (O09):
    - Never silently climbs out to `../CompanyData/env` for isolated temp/dev DB paths.
    - Checks sibling `.env` next to `db_path` first, then `cwd/.env`.
    - Checks `<CompanyData>/env/(allenv.env|logistics_core.env|.env)` ONLY when `db_path`
      is already inside a `CompanyData` directory or `allow_company_data_fallback=True`.
    """
    merged: dict[str, str] = dict(os.environ)
    loaded_path: Optional[Path] = None

    if env_file is not None:
        target = Path(env_file)
        if not target.exists():
            raise FileNotFoundError(f"ENV_FILE_NOT_FOUND:{target}")
        merged.update(_parse_env_file(target))
        loaded_path = target
    else:
        candidates: list[Path] = []
        if db_path is not None:
            db_sibling = Path(db_path).resolve().parent / ".env"
            candidates.append(db_sibling)
        cwd_env = Path.cwd() / ".env"
        if cwd_env not in candidates:
            candidates.append(cwd_env)

        company_root = _find_company_data_root_for_db(db_path)
        if company_root is None and allow_company_data_fallback:
            company_root = Path.cwd().resolve().parent / "CompanyData"
        if company_root is not None:
            company_env_dir = company_root / "env"
            for cname in ("allenv.env", "logistics_core.env", ".env"):
                ccand = company_env_dir / cname
                if ccand not in candidates:
                    candidates.append(ccand)

        for cand in candidates:
            if cand.is_file():
                merged.update(_parse_env_file(cand))
                loaded_path = cand
                break

    return merged, loaded_path


def _format_env_display_name(
    channel_prefix: str,
    account_code: str,
    *,
    explicit_display_name: str = "",
    company_name: str = "",
) -> str:
    """Build staff-friendly display name (e.g. '쿠팡01 회사상호명') while preserving account_code."""
    if explicit_display_name.strip():
        return explicit_display_name.strip()
    comp = company_name.strip()
    if comp:
        parsed = parse_identifier(account_code)
        ko_ch = _CHANNEL_KO_PREFIX.get(channel_prefix.upper(), channel_prefix.upper())
        return f"{ko_ch}{parsed.account_no:02d} {comp}"
    default_en = {"CP": "Coupang", "NV": "Naver", "ST": "11st", "CF": "Cafe24"}.get(channel_prefix.upper(), channel_prefix.upper())
    return f"{default_en} {account_code}"


def _load_adapters_and_accounts(
    db: OperationsDB,
    config: dict[str, Any],
    *,
    allow_live_writes: bool = False,
    env_map: Optional[dict[str, str]] = None,
    token_cache_dir: Optional[Path] = None,
) -> dict[str, ChannelAdapter]:
    """Register configured accounts (if absent) and construct Coupang/Naver adapters."""
    alloc = IdentifierAllocator(db)
    adapters: dict[str, ChannelAdapter] = {}

    def _ensure_account(
        channel_prefix: str,
        channel_name: str,
        account_code: str,
        display_name: str,
        *,
        external_seller_id: Optional[str] = None,
    ) -> None:
        """F12: Register or verify the EXACT configured account_code and external_seller_id."""
        parsed = parse_identifier(account_code)
        if parsed.kind is not IdentifierKind.ACCOUNT or parsed.prefix != channel_prefix:
            raise ValueError(f"INVALID_ACCOUNT_CODE_FOR_CHANNEL:{account_code}:{channel_prefix}")
        alloc.register_channel(channel_prefix, channel_name)
        with db.read_connection() as conn:
            row = conn.execute(
                "SELECT account_code, display_name, external_seller_id FROM accounts WHERE account_code = ?",
                (account_code,),
            ).fetchone()
        if row is None:
            alloc.register_account(
                channel_prefix,
                display_name,
                account_no=parsed.account_no,
                external_seller_id=external_seller_id,
            )
        else:
            if (
                external_seller_id
                and row["external_seller_id"]
                and str(row["external_seller_id"]) != str(external_seller_id)
            ):
                raise ValueError(
                    f"ACCOUNT_SELLER_MISMATCH:{account_code}:db={row['external_seller_id']}:cfg={external_seller_id}"
                )
            if display_name and str(row["display_name"] or "") != str(display_name):
                with db.write_transaction() as conn:
                    conn.execute(
                        "UPDATE accounts SET display_name = ? WHERE account_code = ?",
                        (display_name, account_code),
                    )

    for acc in config.get("accounts") or []:
        ch = str(acc.get("channel", "")).upper()
        code = str(acc["account_code"])
        name = str(acc.get("display_name", code))
        if ch == "CP":
            vid = str(acc["vendor_id"])
            _ensure_account("CP", "Coupang", code, name, external_seller_id=vid)
            creds = CoupangCredentials(
                vendor_id=vid,
                access_key=str(acc["access_key"]),
                secret_key=str(acc["secret_key"]),
            )
            adapters[code] = CoupangChannelAdapter(
                code, creds, allow_live_writes=allow_live_writes
            )
        elif ch == "NV":
            cid = str(acc.get("client_id", ""))
            _ensure_account("NV", "Naver", code, name, external_seller_id=cid or None)
            token = str(acc.get("bearer_token", ""))
            csec = str(acc.get("client_secret", ""))
            creds = NaverCredentials(
                client_id=cid,
                token_provider=(lambda t=token: t) if token else None,
                client_secret=csec or None,
            )
            adapters[code] = NaverChannelAdapter(
                code, creds, allow_live_writes=allow_live_writes
            )
        elif ch == "ST":
            api_key = str(acc.get("api_key", "")).strip()
            if api_key:
                _ensure_account("ST", "11st", code, name, external_seller_id=str(acc.get("seller_id") or "") or None)
                creds = ElevenStCredentials(api_key=api_key)
                adapters[code] = ElevenStChannelAdapter(
                    code, creds, allow_live_writes=allow_live_writes
                )
        elif ch == "CF":
            mall_id = str(acc.get("mall_id", "")).strip()
            cid = str(acc.get("client_id", "")).strip()
            csec = str(acc.get("client_secret", "")).strip()
            if mall_id and cid and csec:
                _ensure_account("CF", "Cafe24", code, name, external_seller_id=mall_id)
                raw_tcache = str(acc.get("token_cache_path") or "").strip()
                tcache = Path(raw_tcache) if raw_tcache else ((token_cache_dir / "cafe24_tokens.json") if token_cache_dir else None)
                creds = Cafe24Credentials(
                    mall_id=mall_id,
                    client_id=cid,
                    client_secret=csec,
                    refresh_token=str(acc.get("refresh_token", "")).strip(),
                    access_token=str(acc.get("access_token", "")).strip(),
                    redirect_uri=str(acc.get("redirect_uri", "")).strip(),
                    api_version=str(acc.get("api_version") or CF_DEFAULT_API_VERSION).strip() or CF_DEFAULT_API_VERSION,
                    shop_no=int(acc.get("shop_no") or 1),
                    token_cache_path=tcache,
                    carrier_code=str(acc.get("carrier_code", "")).strip(),
                )
                adapters[code] = Cafe24ChannelAdapter(
                    code, creds, allow_live_writes=allow_live_writes
                )

    # Also support single .env file / environment variables for quick local workstation startup
    env = env_map if env_map is not None else dict(os.environ)
    company_name = env.get("COMPANY_NAME", "").strip()

    cp_vid = env.get("COUPANG_VENDOR_ID", "").strip()
    cp_ak = env.get("COUPANG_ACCESS_KEY", "").strip()
    cp_sk = env.get("COUPANG_SECRET_KEY", "").strip()
    if cp_vid and cp_ak and cp_sk:
        cp_code = env.get("COUPANG_ACCOUNT_CODE", "CP01").strip() or "CP01"
        if cp_code not in adapters:
            cp_disp = _format_env_display_name(
                "CP",
                cp_code,
                explicit_display_name=env.get("COUPANG_DISPLAY_NAME", ""),
                company_name=company_name,
            )
            _ensure_account("CP", "Coupang", cp_code, cp_disp, external_seller_id=cp_vid)
            adapters[cp_code] = CoupangChannelAdapter(
                cp_code,
                CoupangCredentials(vendor_id=cp_vid, access_key=cp_ak, secret_key=cp_sk),
                allow_live_writes=allow_live_writes,
            )

    nv_tok = env.get("NAVER_BEARER_TOKEN", "").strip()
    nv_cid = env.get("NAVER_CLIENT_ID", "").strip()
    nv_csec = env.get("NAVER_CLIENT_SECRET", "").strip()
    if nv_tok or (nv_cid and nv_csec):
        nv_code = env.get("NAVER_ACCOUNT_CODE", "NV01").strip() or "NV01"
        if nv_code not in adapters:
            nv_disp = _format_env_display_name(
                "NV",
                nv_code,
                explicit_display_name=env.get("NAVER_DISPLAY_NAME", ""),
                company_name=company_name,
            )
            _ensure_account("NV", "Naver", nv_code, nv_disp, external_seller_id=nv_cid or None)
            adapters[nv_code] = NaverChannelAdapter(
                nv_code,
                NaverCredentials(
                    client_id=nv_cid,
                    token_provider=(lambda t=nv_tok: t) if nv_tok else None,
                    client_secret=nv_csec or None,
                ),
                allow_live_writes=allow_live_writes,
            )

    st_key = env.get("ELEVENST_API_KEY", "").strip()
    if st_key:
        st_code = env.get("ELEVENST_ACCOUNT_CODE", "ST01").strip() or "ST01"
        if st_code not in adapters:
            st_disp = _format_env_display_name(
                "ST",
                st_code,
                explicit_display_name=env.get("ELEVENST_DISPLAY_NAME", ""),
                company_name=company_name,
            )
            _ensure_account("ST", "11st", st_code, st_disp, external_seller_id=None)
            adapters[st_code] = ElevenStChannelAdapter(
                st_code,
                ElevenStCredentials(api_key=st_key),
                allow_live_writes=allow_live_writes,
            )

    # Optional numbered multi-account env keys in the same single .env (e.g. CP02_VENDOR_ID, NV02_CLIENT_ID, ST02_API_KEY)
    cp_codes = sorted({m.group(1) for k in env for m in [re.match(r"^(CP\d{2})_VENDOR_ID$", k)] if m})
    for code in cp_codes:
        if code in adapters:
            continue
        vid = env.get(f"{code}_VENDOR_ID", "").strip()
        ak = env.get(f"{code}_ACCESS_KEY", "").strip()
        sk = env.get(f"{code}_SECRET_KEY", "").strip()
        if vid and ak and sk:
            disp = _format_env_display_name(
                "CP",
                code,
                explicit_display_name=env.get(f"{code}_DISPLAY_NAME", ""),
                company_name=env.get(f"{code}_COMPANY_NAME", company_name),
            )
            _ensure_account("CP", "Coupang", code, disp, external_seller_id=vid)
            adapters[code] = CoupangChannelAdapter(
                code,
                CoupangCredentials(vendor_id=vid, access_key=ak, secret_key=sk),
                allow_live_writes=allow_live_writes,
            )

    nv_codes = sorted({m.group(1) for k in env for m in [re.match(r"^(NV\d{2})_(?:CLIENT_ID|BEARER_TOKEN)$", k)] if m})
    for code in nv_codes:
        if code in adapters:
            continue
        tok = env.get(f"{code}_BEARER_TOKEN", "").strip()
        cid = env.get(f"{code}_CLIENT_ID", "").strip()
        csec = env.get(f"{code}_CLIENT_SECRET", "").strip()
        if tok or (cid and csec):
            disp = _format_env_display_name(
                "NV",
                code,
                explicit_display_name=env.get(f"{code}_DISPLAY_NAME", ""),
                company_name=env.get(f"{code}_COMPANY_NAME", company_name),
            )
            _ensure_account("NV", "Naver", code, disp, external_seller_id=cid or None)
            adapters[code] = NaverChannelAdapter(
                code,
                NaverCredentials(
                    client_id=cid,
                    token_provider=(lambda t=tok: t) if tok else None,
                    client_secret=csec or None,
                ),
                allow_live_writes=allow_live_writes,
            )

    st_codes = sorted({m.group(1) for k in env for m in [re.match(r"^(ST\d{2})_API_KEY$", k)] if m})
    for code in st_codes:
        if code in adapters:
            continue
        skey = env.get(f"{code}_API_KEY", "").strip()
        if skey:
            disp = _format_env_display_name(
                "ST",
                code,
                explicit_display_name=env.get(f"{code}_DISPLAY_NAME", ""),
                company_name=env.get(f"{code}_COMPANY_NAME", company_name),
            )
            _ensure_account("ST", "11st", code, disp, external_seller_id=None)
            adapters[code] = ElevenStChannelAdapter(
                code,
                ElevenStCredentials(api_key=skey),
                allow_live_writes=allow_live_writes,
            )

    # Cafe24 primary (CAFE24_* -> CF01 default) + numbered multi-accounts (CF02_MALL_ID, CF03_MALL_ID, ...)
    # P1-E: Resolve token cache identically to probe_cafe24_readonly.py:
    #   1) <CODE>_TOKEN_CACHE_PATH (per-account override, incl. primary CF01_TOKEN_CACHE_PATH)
    #   2) CAFE24_TOKEN_CACHE_PATH
    #   3) CAFE24_TOKEN_CACHE_DIR / cafe24_tokens.json
    #   4) token_cache_dir / cafe24_tokens.json
    raw_cf_cache = env.get("CAFE24_TOKEN_CACHE_PATH", "").strip()
    raw_cf_cache_dir = env.get("CAFE24_TOKEN_CACHE_DIR", "").strip()
    if raw_cf_cache:
        default_cf_cache: Optional[Path] = Path(raw_cf_cache).resolve()
    elif raw_cf_cache_dir:
        default_cf_cache = (Path(raw_cf_cache_dir) / "cafe24_tokens.json").resolve()
    elif token_cache_dir is not None:
        default_cf_cache = (token_cache_dir / "cafe24_tokens.json").resolve()
    else:
        default_cf_cache = None
    cf_mall_id = env.get("CAFE24_MALL_ID", "").strip()
    cf_cid = env.get("CAFE24_CLIENT_ID", "").strip()
    cf_csec = env.get("CAFE24_CLIENT_SECRET", "").strip()
    cf_ver_default = env.get("CAFE24_API_VERSION", CF_DEFAULT_API_VERSION).strip() or CF_DEFAULT_API_VERSION
    cf_redir_default = env.get("CAFE24_REDIRECT_URI", "").strip()
    cf_carrier_default = (
        env.get("CAFE24_CARRIER_CODE", "").strip()
        or env.get("CAFE24_HANJIN_CARRIER_CODE", "").strip()
    )
    try:
        cf_shop_default = int(env.get("CAFE24_SHOP_NO", "1").strip() or "1")
    except ValueError:
        cf_shop_default = 1

    if cf_mall_id and cf_cid and cf_csec:
        cf_code = env.get("CAFE24_ACCOUNT_CODE", "CF01").strip() or "CF01"
        if cf_code not in adapters:
            cf_disp = _format_env_display_name(
                "CF",
                cf_code,
                explicit_display_name=env.get("CAFE24_DISPLAY_NAME", ""),
                company_name=company_name,
            )
            _ensure_account("CF", "Cafe24", cf_code, cf_disp, external_seller_id=cf_mall_id)
            raw_primary_cache = env.get(f"{cf_code}_TOKEN_CACHE_PATH", "").strip()
            primary_cf_cache = Path(raw_primary_cache).resolve() if raw_primary_cache else default_cf_cache
            adapters[cf_code] = Cafe24ChannelAdapter(
                cf_code,
                Cafe24Credentials(
                    mall_id=cf_mall_id,
                    client_id=cf_cid,
                    client_secret=cf_csec,
                    refresh_token=env.get("CAFE24_REFRESH_TOKEN", "").strip(),
                    access_token=env.get("CAFE24_ACCESS_TOKEN", "").strip(),
                    redirect_uri=cf_redir_default,
                    api_version=cf_ver_default,
                    shop_no=cf_shop_default,
                    token_cache_path=primary_cf_cache,
                    carrier_code=cf_carrier_default,
                ),
                allow_live_writes=allow_live_writes,
            )

    cf_codes = sorted({m.group(1) for k in env for m in [re.match(r"^(CF\d{2})_MALL_ID$", k)] if m})
    for code in cf_codes:
        if code in adapters:
            continue
        m_id = env.get(f"{code}_MALL_ID", "").strip()
        c_id = env.get(f"{code}_CLIENT_ID", "").strip() or cf_cid
        c_sec = env.get(f"{code}_CLIENT_SECRET", "").strip() or cf_csec
        if m_id and c_id and c_sec:
            disp = _format_env_display_name(
                "CF",
                code,
                explicit_display_name=env.get(f"{code}_DISPLAY_NAME", ""),
                company_name=env.get(f"{code}_COMPANY_NAME", company_name),
            )
            _ensure_account("CF", "Cafe24", code, disp, external_seller_id=m_id)
            raw_acc_cache = env.get(f"{code}_TOKEN_CACHE_PATH", "").strip()
            acc_cache = Path(raw_acc_cache).resolve() if raw_acc_cache else default_cf_cache
            try:
                acc_shop = int(env.get(f"{code}_SHOP_NO", str(cf_shop_default)).strip() or str(cf_shop_default))
            except ValueError:
                acc_shop = cf_shop_default
            adapters[code] = Cafe24ChannelAdapter(
                code,
                Cafe24Credentials(
                    mall_id=m_id,
                    client_id=c_id,
                    client_secret=c_sec,
                    refresh_token=env.get(f"{code}_REFRESH_TOKEN", "").strip(),
                    access_token=env.get(f"{code}_ACCESS_TOKEN", "").strip(),
                    redirect_uri=env.get(f"{code}_REDIRECT_URI", cf_redir_default).strip(),
                    api_version=env.get(f"{code}_API_VERSION", cf_ver_default).strip() or CF_DEFAULT_API_VERSION,
                    shop_no=acc_shop,
                    token_cache_path=acc_cache,
                    carrier_code=(
                        env.get(f"{code}_CARRIER_CODE", "").strip()
                        or env.get(f"{code}_HANJIN_CARRIER_CODE", "").strip()
                        or cf_carrier_default
                    ),
                ),
                allow_live_writes=allow_live_writes,
            )

    return adapters


def build_staff_server_from_cli(
    db_path: str | Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    config_path: Optional[str | Path] = None,
    master_db_path: Optional[str | Path] = None,
    export_dir: Optional[str | Path] = None,
    backup_dir: Optional[str | Path] = None,
    env_file: Optional[str | Path] = None,
    allow_live_writes: bool = False,
    acquire_owner_lock: bool = False,
    allow_company_data_fallback: bool = False,
) -> StaffAppServer:
    """F06: Build StaffAppServer with StaffWorkflowController, ProductMaster, and adapters attached."""
    owner_lock: Optional[RuntimeOwnerLock] = None
    if acquire_owner_lock:
        lock_path = Path(f"{Path(db_path).resolve()}.lock")
        owner_lock = RuntimeOwnerLock(lock_path)
        owner_lock.acquire()

    try:
        db = OperationsDB(db_path)
        logger = WorkLogger()
        config: dict[str, Any] = {}
        if config_path is not None:
            config = json.loads(Path(config_path).read_text(encoding="utf-8"))

        resolved_master_db: Optional[Path] = Path(master_db_path) if master_db_path else None
        if resolved_master_db is None:
            master_candidates: list[Path] = [
                Path(db_path).resolve().parent / "ProductMaster.db",
                Path(db_path).resolve().parent / "ProductsDB.db",
            ]
            company_root = _find_company_data_root_for_db(db_path)
            if company_root is None and allow_company_data_fallback and config_path is None:
                company_root = Path.cwd().resolve().parent / "CompanyData"
            if company_root is not None:
                for mname in ("ProductMaster.db", "ProductsDB.db"):
                    mc = company_root / "database" / mname
                    if mc not in master_candidates:
                        master_candidates.append(mc)
            for mc in master_candidates:
                if mc.is_file():
                    resolved_master_db = mc
                    break

        if resolved_master_db is not None:
            schema_kind = detect_master_db_schema(resolved_master_db)
            if schema_kind == "legacy_products":
                contract_id = int((config.get("freight_contract") or {}).get("contract_id", 1))
                master_repo = LegacyProductsDbRepo(resolved_master_db)
            else:
                # F14: Central ProductMaster.db is strictly read-only for the logistics program.
                # Never overwrite an existing central ProductMaster.db from workstation JSON config.
                if not resolved_master_db.exists() and (config.get("products") or config.get("freight_contract")):
                    rw_repo = SqliteProductMasterRepo(resolved_master_db, read_only=False)
                    contract_id = rw_repo.seed_from_config(config)
                else:
                    contract_id = int((config.get("freight_contract") or {}).get("contract_id", 1))
                master_repo = SqliteProductMasterRepo(resolved_master_db, read_only=True)
            logger.emit(
                level="INFO",
                category="GENERAL",
                phase="STARTUP",
                message_ko=f"[MASTER] 상품마스터 DB 읽기 전용 연결 완료: {resolved_master_db.name}",
            )
        else:
            master_repo, contract_id = _build_default_master_repo(config)

        env_map, loaded_env = _load_env_map(
            env_file=env_file,
            db_path=db_path,
            allow_company_data_fallback=(allow_company_data_fallback and config_path is None),
        )
        if loaded_env is not None:
            logger.emit(
                level="INFO",
                category="GENERAL",
                phase="STARTUP",
                message_ko=f"[ENV] 단일 설정 파일 로드 완료: {loaded_env.name}",
            )
        token_cache_dir = loaded_env.parent if loaded_env is not None else Path(db_path).resolve().parent
        adapters = _load_adapters_and_accounts(
            db,
            config,
            allow_live_writes=allow_live_writes,
            env_map=env_map,
            token_cache_dir=token_cache_dir,
        )

        workflow = StaffWorkflowController(
            db,
            logger,
            adapters=adapters,
            master_repo=master_repo,
            contract_id=contract_id,
            export_dir=Path(export_dir) if export_dir else None,
            backup_dir=Path(backup_dir) if backup_dir else None,
        )
        server = StaffAppServer(
            db,
            logger,
            host=host,
            port=port,
            workflow=workflow,
            owner_lock=owner_lock,
        )
        server.loaded_env_path = loaded_env
        return server
    except BaseException:
        if owner_lock is not None:
            owner_lock.release()
        raise


def run_scale_benchmark(order_count: int = 5000) -> dict[str, object]:
    """Run an isolated synthetic N-order upsert + WAL checkpoint benchmark (O12)."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "BenchmarkOps.db"
        wal_path = Path(str(db_path) + "-wal")
        db = OperationsDB(db_path)
        alloc = IdentifierAllocator(db)
        store = OrderDocumentStore(db)
        alloc.register_channel("CP", "Coupang")
        cp01 = alloc.register_account("CP", "벤치마크 계정")

        t0 = time.perf_counter()
        with db.keep_open():
            for i in range(1, order_count + 1):
                oid = f"BENCH-{i:06d}"
                doc = {
                    "orderId": oid,
                    "shipmentBoxId": f"BOX-{i:06d}",
                    "status": "ACCEPT",
                    "receiverName": f"고객{i}",
                    "receiverSafeNumber": f"0502-0000-{i % 10000:04d}",
                    "receiverPostCode": "50612",
                    "receiverAddress": "경남 양산시 강서동",
                    "orderItems": [{"externalVendorSkuCode": "SKU-COFFEE", "shippingCount": 4}],
                }
                store.upsert_order(
                    cp01.account_id,
                    oid,
                    doc,
                    source_op="BENCH_Q",
                    source_observed_at_utc="2026-12-16T01:00:00Z",
                )
        elapsed_sec = time.perf_counter() - t0

        before_db = db_path.stat().st_size if db_path.exists() else 0
        before_wal = wal_path.stat().st_size if wal_path.exists() else 0

        db.checkpoint_wal()

        after_db = db_path.stat().st_size if db_path.exists() else 0
        after_wal = wal_path.stat().st_size if wal_path.exists() else 0

        return {
            "order_count": order_count,
            "elapsed_sec": round(elapsed_sec, 3),
            "orders_per_sec": round(order_count / elapsed_sec, 1) if elapsed_sec > 0 else 0.0,
            "before_ckpt_db_bytes": before_db,
            "before_ckpt_wal_bytes": before_wal,
            "after_ckpt_db_bytes": after_db,
            "after_ckpt_wal_bytes": after_wal,
        }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m logistics_core.practical_core",
        description="Logistics Core Practical (Option C) — 로컬 운영 CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="로컬 전용(127.0.0.1) 직원 운영 웹 워크스테이션 실행")
    p_serve.add_argument("--db", required=True, help="LogisticsOperations.db 경로")
    p_serve.add_argument("--port", type=int, default=8765, help="로컬 포트 (기본 8765)")
    p_serve.add_argument("--config", default=None, help="계정/어댑터/상품마스터 JSON 설정 파일 (선택)")
    p_serve.add_argument("--master-db", default=None, help="중앙 ProductMaster.db SQLite 경로 (선택)")
    p_serve.add_argument("--env-file", default=None, help="단일 .env 파일 경로 (미지정 시 현재 폴더/DB 폴더의 .env 자동 로드)")
    p_serve.add_argument(
        "--allow-live-writes",
        action="store_true",
        default=False,
        help="실외부 채널 API 쓰기 허용 (기본 비활성화, O10 승인 필요)",
    )

    p_report = sub.add_parser("report", help="운영/출고 지표 리포트 출력 (읽기 전용)")
    p_report.add_argument("--db", required=True, help="LogisticsOperations.db 경로")
    p_report.add_argument("--account", default=None, help="특정 계정 코드 (예: CP01)")

    p_extract = sub.add_parser("extract", help="범용 주문 필드 CSV 추출 (추가 API 0회)")
    p_extract.add_argument("--db", required=True, help="LogisticsOperations.db 경로")
    p_extract.add_argument("--fields", required=True, help="쉼표 구분 필드 목록 (점 경로 지원)")
    p_extract.add_argument("--out", required=True, help="출력 CSV 파일 경로")
    p_extract.add_argument("--account", default=None, help="특정 계정 코드 (선택)")

    p_backup = sub.add_parser("backup", help="SQLite 온라인 백업 및 SHA-256 무결성 검증")
    p_backup.add_argument("--db", required=True, help="LogisticsOperations.db 경로")
    p_backup.add_argument("--out", required=True, help="백업 디렉토리 경로")
    p_backup.add_argument("--lock", default=None, help="활성 소유자 락 파일 경로 (선택)")

    p_bench = sub.add_parser("benchmark", help="격리된 임시 DB에서 N건 합성 성능/용량 계측")
    p_bench.add_argument("--orders", type=int, default=5000, help="합성 주문 건수 (기본 5000)")

    args = parser.parse_args(argv)

    if args.command == "serve":
        try:
            server = build_staff_server_from_cli(
                args.db,
                host="127.0.0.1",
                port=args.port,
                config_path=args.config,
                master_db_path=args.master_db,
                env_file=args.env_file,
                allow_live_writes=bool(args.allow_live_writes),
                acquire_owner_lock=True,
            )
        except ActiveOwnerLockError as exc:
            print(
                f"[오류] 동일한 운영 DB({args.db})를 사용 중인 다른 실행 프로세스가 이미 있습니다 ({exc}). "
                "기존 창을 닫거나 해당 프로세스를 종료한 뒤 다시 실행하세요.",
                file=sys.stderr,
            )
            return 2

        try:
            url = server.start_background()
            _loaded_env_path = getattr(server, "loaded_env_path", None)
            if _loaded_env_path is not None:
                print(f"[ENV] 설정 파일 자동 연결됨: {_loaded_env_path}")
            _mrepo = server.workflow.master_repo if server.workflow else None
            if hasattr(_mrepo, "db_path"):
                print(f"[MASTER] 상품마스터 자동 연결됨 (읽기 전용): {_mrepo.db_path}")
            print(f"[LOCAL ONLY] 직원 운영 워크스테이션 실행 중: {url} (종료: Ctrl+C)")
            while True:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        finally:
            server.stop()
        return 0

    if args.command == "report":
        db = OperationsDB(args.db)
        rep = build_operational_report(db, account_code=args.account)
        print(json.dumps(asdict(rep), ensure_ascii=False, indent=2))
        return 0

    if args.command == "extract":
        db = OperationsDB(args.db)
        fields = [f.strip() for f in args.fields.split(",") if f.strip()]
        res = export_extracted_orders_csv(db, fields, args.out, account_code=args.account)
        print(
            json.dumps(
                {
                    "file_path": str(res.file_path),
                    "row_count": res.row_count,
                    "uncollected_cell_count": res.uncollected_cell_count,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.command == "backup":
        res = backup_operations_db(args.db, args.out, owner_lock_path=args.lock)
        print(
            json.dumps(
                {
                    "status": res.status,
                    "backup_path": str(res.backup_path) if res.backup_path else None,
                    "manifest_path": str(res.manifest_path) if res.manifest_path else None,
                    "sha256": res.sha256,
                    "schema_version": res.schema_version,
                    "reason": res.reason,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if res.status == "VALID_BACKUP" else 2

    if args.command == "benchmark":
        stats = run_scale_benchmark(args.orders)
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
