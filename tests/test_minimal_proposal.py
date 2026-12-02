"""Tests for the minimal Judge proposal (AuditProposal).

The minimal proposal exists so a slow local CPU provider can finish a
Judge run inside the turn timeout: ~40-60 tokens instead of ~500.
Reasons/evidence come from the deterministic guardrails, not the model.
"""

import json

import pytest

from mintsentry.guardrails import apply_guardrails
from mintsentry.models import AuditProposal


def test_minimal_proposal_parses():
    p = AuditProposal.model_validate_json(
        '{"verdict": "SAFE", "score": 6, "confidence": "medium"}'
    )
    assert p.verdict == "SAFE"
    assert p.score == 6


def test_minimal_proposal_rejects_bad_verdict():
    with pytest.raises(ValueError):
        AuditProposal.model_validate(
            {"verdict": "MAYBE", "score": 5, "confidence": "low"}
        )


def test_minimal_proposal_schema_is_smaller():
    # The schema itself is only slightly smaller (descriptions dominate),
    # but the minimal schema has half the properties — and a minimal
    # example OUTPUT is ~5x shorter than a full one. Output size is what
    # the turn timeout cares about.
    minimal = AuditProposal.model_json_schema()
    full = __import__("mintsentry.models", fromlist=["AuditVerdict"]).AuditVerdict
    full_schema = full.model_json_schema()
    assert len(minimal["properties"]) == 3
    assert len(full_schema["properties"]) == 6
    minimal_out = len(json.dumps({"verdict": "SAFE", "score": 6, "confidence": "medium"}))
    full_out = len(json.dumps({
        "verdict": "SAFE", "score": 6,
        "reasons": ["a", "b", "c"],
        "evidence": ["https://sourcify.dev/server/v2/contract/56/0xbb4c", "https://bscscan.com/address/0xbb4c"],
        "next_steps": ["verify on BscScan"],
        "confidence": "medium",
    }))
    assert minimal_out < full_out // 3


def test_guardrails_accept_minimal_proposal():
    facts = {
        "address": "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c",
        "sourcify": {"match": "match"},
        "mintradar": {"checked": False, "label": "not_checked"},
        "onchain": {"reads": {}},
        "controls": [{"function": "withdraw", "kind": "dana", "access": "user"}],
        "claim": None,
    }
    ruled = apply_guardrails(
        facts, {"verdict": "SAFE", "score": 6, "confidence": "medium"}
    )
    assert ruled["verdict"] == "SAFE"
    assert ruled["model_vs_rule_delta"] is None
