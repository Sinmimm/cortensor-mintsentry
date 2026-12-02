"""MintSentry facts layer — DETERMINISTIC, no model involved.

Collects verifiable on-chain facts for one BSC contract address:
  1. Sourcify v2 (plain endpoint; `?fields=stdJson` is INVALID — see AGENTS.md)
  2. MintRadar JSON (LOWERCASE address; HTTP 404 = NOT CHECKED, not clean)
  3. On-chain reads via JSON-RPC eth_call (no-arg getters from the ABI)

Control classification is MODIFIER-AWARE (the WBNB lesson): a function
whose name contains "withdraw" is only a risk if its access control lets a
privileged party move other people's funds. We read the verified source and
classify each control function:
  - "owner"    : onlyOwner / onlyRole / onlyAdmin modifier
  - "fixed"    : require(msg.sender == <state var / immutable>) — restricted
                 to a fixed address (e.g. immutable PAYEE, operator)
  - "public"   : no access restriction found in the function
  - "user"     : no restriction AND funds go to msg.sender (e.g. WBNB
                 withdraw) — user-facing, NOT a control
  - "unknown"  : no verified source to inspect

Every fact is recorded with its source URL / RPC so a reviewer can re-check
it by hand. Nothing here calls a model.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

import requests

from .keccak import selector

BSC_RPC_URLS = [
    "https://bsc-dataseed1.bnbchain.org",
    "https://bsc-dataseed2.bnbchain.org",
    "https://bsc-dataseed3.bnbchain.org",
]

SOURCIFY_V2 = "https://sourcify.dev/server/v2/contract/56/{address}"
MINTRADAR_JSON = "https://datt.my/data/kontrak/{address}.json"

# Function-name keywords that mark a function as a potential control.
# (Classification always checks access control afterwards.)
CONTROL_KEYWORDS = {
    "withdraw": "dana",        # moves funds out
    "sweep": "dana",
    "rescue": "dana",
    "setprice": "economics",   # changes mint economics
    "setmintopen": "economics",
    "setmintprice": "economics",
    "openmint": "economics",
    "setfee": "economics",
    "setcap": "economics",
    "setmaxsupply": "economics",
    "setdeadline": "economics",
    "setbaseuri": "metadata",  # changes rules / metadata
    "seturi": "metadata",
    "setdottoken": "metadata",
    "settoken": "metadata",
    "pause": "pause",          # can freeze the contract
    "finalize": "finalize",    # operator closes the sale
    "setowner": "ownership",
    "transferownership": "ownership",
    "renounceownership": "ownership",
    "setpayee": "economics",
}

_HTTP = requests.Session()
_HTTP.headers.update({"User-Agent": "MintSentry/0.1 (facts layer; +https://github.com/Sinmimm/cortensor-mintsentry)"})


def _http_get_json(url: str, timeout: int = 30) -> tuple[int, Any]:
    resp = _HTTP.get(url, timeout=timeout)
    try:
        return resp.status_code, resp.json()
    except ValueError:
        return resp.status_code, None


# ---------------------------------------------------------------- Sourcify

def sourcify_check(address: str) -> dict:
    """Plain v2 endpoint for match status; ?fields=abi / ?fields=sources for data."""
    address = address.lower()
    out: dict[str, Any] = {
        "source": SOURCIFY_V2.format(address=address),
        "match": None,
        "creation_match": None,
        "runtime_match": None,
        "verified_at": None,
        "contract_name": None,
        "abi": [],
        "sources": {},
        "error": None,
    }
    try:
        status, data = _http_get_json(out["source"])
        if status != 200 or not isinstance(data, dict):
            out["error"] = f"HTTP {status}"
            return out
        out["match"] = data.get("match")
        out["creation_match"] = data.get("creationMatch")
        out["runtime_match"] = data.get("runtimeMatch")
        out["verified_at"] = data.get("verifiedAt")
    except Exception as exc:  # network error — recorded, not swallowed as "clean"
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    if out["match"] is None:
        return out
    try:
        _, abi_data = _http_get_json(out["source"] + "?fields=abi")
        if isinstance(abi_data, dict):
            out["abi"] = abi_data.get("abi", []) or []
            out["contract_name"] = abi_data.get("name")
        _, src_data = _http_get_json(out["source"] + "?fields=sources")
        if isinstance(src_data, dict):
            out["sources"] = src_data.get("sources", {}) or {}
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


# ---------------------------------------------------------------- MintRadar

def mintradar_check(address: str) -> dict:
    """MintRadar JSON endpoint. 404 = NOT CHECKED (never 'clean')."""
    address = address.lower()
    url = MINTRADAR_JSON.format(address=address)
    out: dict[str, Any] = {
        "source": url,
        "http_status": None,
        "checked": False,
        "label": None,
        "findings": [],
        "privileged_functions": [],
        "error": None,
    }
    try:
        status, data = _http_get_json(url)
    except Exception as exc:
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out
    out["http_status"] = status
    if status == 404:
        out["label"] = "not_checked"
        return out
    if status != 200 or not isinstance(data, dict):
        out["error"] = f"HTTP {status}"
        return out
    out["checked"] = True
    out["label"] = data.get("label")
    out["findings"] = data.get("findings", []) or []
    out["privileged_functions"] = data.get("privileged_functions", []) or []
    return out


# ---------------------------------------------------------------- on-chain reads

def _eth_call(rpc_url: str, to: str, data: str) -> str | None:
    payload = {
        "jsonrpc": "2.0",
        "method": "eth_call",
        "params": [{"to": to, "data": data}, "latest"],
        "id": 1,
    }
    resp = _HTTP.post(rpc_url, json=payload, timeout=30)
    body = resp.json()
    if "error" in body:
        return None
    return body.get("result")


def _decode(abi_type: str, raw: str | None) -> Any:
    if raw is None or raw == "0x":
        return None
    try:
        b = bytes.fromhex(raw[2:])
    except ValueError:
        return None
    if abi_type == "address":
        return "0x" + b[-20:].hex()
    if abi_type == "bool":
        return b[-1] != 0
    if abi_type.startswith("uint") or abi_type.startswith("int"):
        return int.from_bytes(b[-32:], "big", signed=abi_type.startswith("int"))
    return raw


def _noarg_calls(abi: list[dict]) -> list[tuple[str, str, str]]:
    """No-arg view/pure functions we know how to read: (name, signature, out_type)."""
    wanted = {
        "owner": "address",
        "totalSupply": "uint256",
        "totalMinted": "uint256",
        "mintPrice": "uint256",
        "price": "uint256",
        "deadline": "uint256",
        "saleStart": "uint256",
        "name": "string",
        "symbol": "string",
    }
    calls = []
    for entry in abi:
        if entry.get("type") != "function":
            continue
        name = entry.get("name", "")
        if name not in wanted:
            continue
        inputs = entry.get("inputs", []) or []
        if inputs:
            continue
        outputs = entry.get("outputs", []) or []
        if not outputs:
            continue
        calls.append((name, f"{name}()", outputs[0].get("type", "uint256")))
    return calls


def onchain_reads(address: str, abi: list[dict]) -> dict:
    """Best-effort no-arg getter reads. A failed read is recorded as None,
    never as 0 — 0 is a real value, None means 'could not read'."""
    address = address.lower()
    out: dict[str, Any] = {"rpc_url": None, "reads": {}, "errors": []}
    if not abi:
        return out
    for rpc_url in BSC_RPC_URLS:
        try:
            got_any = False
            for name, sig, out_type in _noarg_calls(abi):
                raw = _eth_call(rpc_url, address, selector(sig))
                if raw is not None:
                    got_any = True
                out["reads"][name] = (
                    _decode(out_type, raw) if out_type in ("address", "bool") or out_type.startswith(("uint", "int")) else None
                )
            if got_any:
                out["rpc_url"] = rpc_url
                return out
        except Exception as exc:
            out["errors"].append(f"{rpc_url}: {type(exc).__name__}")
    return out


# ---------------------------------------------------------------- control classification

_FN_SIG_RE = re.compile(
    r"function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^)]*\)\s*"
    r"(?:external|public|internal|private)?\s*"
    r"([^{;]*)\{",
    re.DOTALL,
)


def _function_access(source: str, fn_name: str) -> tuple[str, str]:
    """Return (access, evidence) for one function in verified source.

    access: owner | fixed | public | user | unknown
    """
    m = re.search(
        r"function\s+" + re.escape(fn_name) + r"\s*\([^)]*\)[^{]*\{",
        source,
    )
    if m is None:
        return "unknown", "function not found in verified source"
    header = m.group(0)
    if re.search(r"\bonlyOwner\b|\bonlyRole\b|\bonlyAdmin\b|\bonlyOperator\b", header):
        return "owner", header.strip()[:160]
    # require(msg.sender == X) / if (msg.sender != X) revert ... inside the
    # first ~600 chars of the body
    body = source[m.end():m.end() + 600]
    req = re.search(
        r"(?:require\s*\(\s*|if\s*\(\s*)msg\.sender\s*(==|!=)\s*([A-Za-z_][A-Za-z0-9_]*)",
        body,
    )
    if req:
        return "fixed", f"msg.sender {req.group(1)} {req.group(2)} (restricted to fixed address)"
    if re.search(r"msg\.sender\.transfer\s*\(", body):
        return "user", "funds go to msg.sender (user-facing withdraw)"
    if re.search(r"\btransfer\s*\(\s*msg\.sender", body):
        return "user", "funds go to msg.sender (user-facing)"
    return "public", "no access restriction found in header/body"


def classify_controls(abi: list[dict], sources: dict) -> list[dict]:
    """Classify every ABI function whose name matches a control keyword."""
    main_source = ""
    for _fname, content in sources.items():
        text = content.get("content", "") if isinstance(content, dict) else content
        if isinstance(text, str) and "function " in text:
            main_source += "\n" + text
    controls = []
    for entry in abi:
        if entry.get("type") != "function":
            continue
        # View/pure getters (finalized, paused, mintOpen, ...) cannot move
        # funds or change rules — they are not controls.
        if entry.get("stateMutability") in ("view", "pure"):
            continue
        name = entry.get("name", "")
        kind = None
        for keyword, k in CONTROL_KEYWORDS.items():
            if keyword in name.lower():
                kind = k
                break
        if kind is None:
            continue
        access, evidence = _function_access(main_source, name) if main_source else ("unknown", "no verified source")
        controls.append({
            "function": name,
            "kind": kind,
            "access": access,
            "evidence": evidence,
        })
    return controls


# ---------------------------------------------------------------- top-level collection

def collect_facts(address: str, claim: str | None = None) -> dict:
    """Collect the full facts dict for one contract. Deterministic: the same
    address + the same chain state yields the same facts (modulo RPC)."""
    address = address.lower()
    started = time.time()
    sourcify = sourcify_check(address)
    mintradar = mintradar_check(address)
    reads = onchain_reads(address, sourcify.get("abi", []))
    controls = classify_controls(sourcify.get("abi", []), sourcify.get("sources", {}))
    facts: dict[str, Any] = {
        "address": address,
        "chain_id": 56,
        "claim": claim,
        "collected_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "collect_seconds": round(time.time() - started, 2),
        "sourcify": {
            "match": sourcify["match"],
            "creation_match": sourcify["creation_match"],
            "runtime_match": sourcify["runtime_match"],
            "verified_at": sourcify["verified_at"],
            "contract_name": sourcify["contract_name"],
            "source": sourcify["source"],
            "error": sourcify["error"],
        },
        "mintradar": {
            "http_status": mintradar["http_status"],
            "checked": mintradar["checked"],
            "label": mintradar["label"],
            "findings": mintradar["findings"],
            "privileged_functions": mintradar["privileged_functions"],
            "source": mintradar["source"],
            "error": mintradar["error"],
        },
        "onchain": reads,
        "controls": controls,
        "abi_function_count": len([e for e in sourcify.get("abi", []) if e.get("type") == "function"]),
    }
    return facts


def save_facts(facts: dict, path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(facts, fh, indent=2, sort_keys=True)


def load_facts(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
