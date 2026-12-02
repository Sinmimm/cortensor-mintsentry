"""MintSentry guardrails — DETERMINISTIC verdict rules.

The model proposes; the rules decide. `apply_guardrails` takes the facts
(and optionally the Judge model's proposal) and returns the FINAL verdict.
The Judge's proposal is recorded verbatim, and any disagreement between the
model and the rules is recorded as a finding — never silently overridden.

Scoring (start at 8, bands: 6-8 SAFE, 3-5 CAUTION, 0-2 REJECT):
  Sourcify match:
    exact_match            0
    "match" / partial      -1   (verified source, metadata differs)
  MintRadar:
    checked, green/clean   0
    checked, kuning        -1
    not checked (HTTP 404) -1   (unknown, not clean — never 0)
    checked, other label   -1
  Controls (per function, access-aware):
    dana / owner-restricted withdraw-like        -2
    dana / fixed-address restricted              -1
    dana / public (anyone can call)              -3
    dana / user-facing (funds to msg.sender)      0  (not a control)
    economics / owner-restricted, each           -1 (cap -2 per run)
    metadata  / owner-restricted, each           -1 (cap -1 per run)
    pause     / owner-restricted                 -1
    finalize  / restricted                       -1
    ownership changes (transfer/renounce)         0  (noted only)
  Owner renounced (owner() == 0x0) with controls present: +2 (dead code),
  score capped at 8.

Hard rules (override the score):
  H1  Sourcify match is None            -> REJECT, score 0 (unverified)
  H2  claimed free, on-chain price > 0  -> REJECT, score 0 (price mismatch)
  H3  MintRadar label is red            -> REJECT, score 0 (red flag)
"""

from __future__ import annotations

from typing import Any

SCORE_START = 8
ZERO_ADDRESS = "0x0000000000000000000000000000000000000000"

VERDICT_ORDER = {"REJECT": 0, "CAUTION": 1, "SAFE": 2}


def verdict_from_score(score: int) -> str:
    if score >= 6:
        return "SAFE"
    if score >= 3:
        return "CAUTION"
    return "REJECT"


def _control_deductions(controls: list[dict]) -> list[dict]:
    deductions: list[dict] = []
    econ_used = 0
    meta_used = 0
    for ctrl in controls:
        fn = ctrl["function"]
        kind = ctrl["kind"]
        access = ctrl["access"]
        if kind == "dana":
            if access == "owner":
                deductions.append({"points": -2, "reason": f"owner-only withdraw-like: {fn}()"})
            elif access == "fixed":
                deductions.append({"points": -1, "reason": f"fixed-address withdraw-like: {fn}()"})
            elif access == "public":
                deductions.append({"points": -3, "reason": f"public withdraw-like (anyone can call): {fn}()"})
            # "user" and "unknown": 0 points, but "unknown" is noted
            if access == "unknown":
                deductions.append({"points": 0, "reason": f"control {fn}() access unknown (no verified source)"})
        elif kind == "economics":
            if access in ("owner", "fixed") and econ_used < 2:
                deductions.append({"points": -1, "reason": f"privileged economics control: {fn}() ({access})"})
                econ_used += 1
        elif kind == "metadata":
            if access in ("owner", "fixed") and meta_used < 1:
                deductions.append({"points": -1, "reason": f"privileged metadata control: {fn}() ({access})"})
                meta_used += 1
        elif kind == "pause":
            if access in ("owner", "fixed"):
                deductions.append({"points": -1, "reason": f"privileged pause: {fn}() ({access})"})
        elif kind == "finalize":
            if access in ("owner", "fixed"):
                deductions.append({"points": -1, "reason": f"privileged finalize/close: {fn}() ({access})"})
    return deductions


def score_facts(facts: dict) -> dict:
    """Pure function: facts -> {score, verdict, deductions, hard_rule}."""
    deductions: list[dict] = []
    hard_rule: str | None = None

    sourcify = facts.get("sourcify", {})
    mintradar = facts.get("mintradar", {})
    onchain = facts.get("onchain", {}).get("reads", {})
    controls = facts.get("controls", [])

    match = sourcify.get("match")
    if match is None:
        return {
            "score": 0,
            "verdict": "REJECT",
            "deductions": [{"points": 0, "reason": "H1: contract NOT VERIFIED on Sourcify"}],
            "hard_rule": "H1-unverified",
        }
    if match == "exact_match":
        pass
    else:  # "match" / "partial_match" / anything else non-null
        deductions.append({"points": -1, "reason": f"Sourcify match is '{match}', not exact_match"})

    label = mintradar.get("label")
    if label in ("merah", "red"):
        return {
            "score": 0,
            "verdict": "REJECT",
            "deductions": [{"points": 0, "reason": "H3: MintRadar red flag"}],
            "hard_rule": "H3-mintradar-red",
        }
    if mintradar.get("checked") and label in ("hijau", "green", "clean"):
        pass
    elif mintradar.get("checked") and label == "kuning":
        deductions.append({"points": -1, "reason": "MintRadar label kuning (owner controls flagged)"})
    else:
        deductions.append({"points": -1, "reason": "MintRadar did not check this contract (HTTP 404 = not checked)"})

    deductions.extend(_control_deductions(controls))

    # Claimed free but on-chain price > 0 -> hard reject.
    claim = (facts.get("claim") or "").lower()
    if "free" in claim:
        price = onchain.get("mintPrice", onchain.get("price"))
        if isinstance(price, int) and price > 0:
            return {
                "score": 0,
                "verdict": "REJECT",
                "deductions": [{"points": 0, "reason": f"H2: claimed free but on-chain mint price is {price} wei"}],
                "hard_rule": "H2-price-mismatch",
            }

    score = SCORE_START + sum(d["points"] for d in deductions)

    # Owner renounced: privileged controls are dead code.
    owner = onchain.get("owner")
    if owner == ZERO_ADDRESS and any(c["access"] in ("owner", "fixed") for c in controls):
        score = min(SCORE_START, score + 2)
        deductions.append({"points": +2, "reason": "owner() is 0x0 (renounced) — privileged controls are dead code"})

    score = max(0, min(SCORE_START, score))
    return {
        "score": score,
        "verdict": verdict_from_score(score),
        "deductions": deductions,
        "hard_rule": hard_rule,
    }


def apply_guardrails(facts: dict, judge_proposal: dict | None = None) -> dict:
    """Final verdict. The model proposes; the rules decide.

    judge_proposal (if given) is the Judge Agent's raw output:
      {"verdict": ..., "score": ..., "reasons": [...], ...}
    The final verdict/score ALWAYS come from the rules. A disagreement is
    recorded as `model_vs_rule_delta` — that delta itself is a finding
    (where did the model try to override the facts?).
    """
    ruled = score_facts(facts)
    result: dict[str, Any] = {
        "address": facts.get("address"),
        "verdict": ruled["verdict"],
        "score": ruled["score"],
        "deductions": ruled["deductions"],
        "hard_rule": ruled["hard_rule"],
        "judge_proposal": judge_proposal,
        "model_vs_rule_delta": None,
    }
    if judge_proposal:
        jv = judge_proposal.get("verdict")
        js = judge_proposal.get("score")
        if jv is not None and jv != ruled["verdict"]:
            result["model_vs_rule_delta"] = {
                "field": "verdict",
                "judge": jv,
                "rule": ruled["verdict"],
                "note": "model proposed a different verdict than the deterministic rules; rules win",
            }
        elif isinstance(js, int) and js != ruled["score"]:
            result["model_vs_rule_delta"] = {
                "field": "score",
                "judge": js,
                "rule": ruled["score"],
                "note": "model proposed a different score than the deterministic rules; rules win",
            }
    return result
