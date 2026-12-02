"""Guardrail tests on FROZEN fixture facts (no network, no model).

Expected verdicts (documented reasoning in the receipt):
  wbnb      SAFE 6/8 — verified (partial "match"), MintRadar not checked,
                     withdraw() is user-facing (funds to msg.sender).
  dotfield  CAUTION 3/8 — exact_match, MintRadar kuning, live owner with
                     onlyOwner withdraw + setBaseURI + setDotToken + openMint.
  afly63    REJECT 0/8 — H1: Sourcify match None (unverified).
  triforge  SAFE 6/8 — exact_match, MintRadar not checked, operator-only
                     finalize (-1). No drain function; no-refund is a
                     financial risk (noted), not a safety theft vector.
  boarding  REJECT 0/8 — H2, REAL DATA: the fixture claim was "free mint"
                     but the on-chain mintPrice() reads 3000000000000000 wei
                     (0.003 BNB, verified via cast). The Boarding sale was
                     a PAID mint, not free — the auditor catches the lie.
                     (Its freeClaimable() lane is a separate path; the
                     claim as stated is false, so H2 fires.)
"""

import json
import os

import pytest

from mintsentry.guardrails import apply_guardrails, score_facts

FIXTURES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures")


def _load(name: str) -> dict:
    with open(os.path.join(FIXTURES, f"{name}.json"), encoding="utf-8") as fh:
        return json.load(fh)


@pytest.mark.parametrize(
    "name,verdict,score",
    [
        ("wbnb", "SAFE", 6),
        ("dotfield", "CAUTION", 3),
        ("afly63", "REJECT", 0),
        ("triforge", "SAFE", 6),
        ("boarding", "REJECT", 0),
    ],
)
def test_fixture_verdicts(name, verdict, score):
    facts = _load(name)
    ruled = score_facts(facts)
    assert ruled["verdict"] == verdict, (name, ruled)
    assert ruled["score"] == score, (name, ruled)


def test_boarding_hard_rule_h2_real_data():
    """Boarding's frozen facts carry a real H2: claim 'free mint' vs
    on-chain mintPrice 0.003 BNB (verified via cast, 2 Des 2026)."""
    facts = _load("boarding")
    assert facts["onchain"]["reads"]["mintPrice"] == 3000000000000000
    ruled = score_facts(facts)
    assert ruled["hard_rule"] == "H2-price-mismatch"
    assert ruled["verdict"] == "REJECT"


def test_afly63_hard_rule_h1():
    ruled = score_facts(_load("afly63"))
    assert ruled["hard_rule"] == "H1-unverified"


def test_model_proposal_never_overrides_rules():
    """A Judge proposing SAFE for an unverified contract loses to H1."""
    facts = _load("afly63")
    ruled = apply_guardrails(facts, {"verdict": "SAFE", "score": 8, "reasons": ["looks fine"]})
    assert ruled["verdict"] == "REJECT"
    assert ruled["score"] == 0
    assert ruled["model_vs_rule_delta"]["judge"] == "SAFE"
    assert ruled["model_vs_rule_delta"]["rule"] == "REJECT"


def test_agreeing_proposal_has_no_delta():
    facts = _load("wbnb")
    ruled = apply_guardrails(facts, {"verdict": "SAFE", "score": 6, "reasons": []})
    assert ruled["verdict"] == "SAFE"
    assert ruled["model_vs_rule_delta"] is None


def test_h2_price_mismatch():
    facts = _load("wbnb")
    facts = json.loads(json.dumps(facts))
    facts["claim"] = "free mint"
    facts["onchain"]["reads"]["mintPrice"] = 3000000000000000  # 0.003 BNB
    ruled = score_facts(facts)
    assert ruled["verdict"] == "REJECT"
    assert ruled["hard_rule"] == "H2-price-mismatch"


def test_h3_mintradar_red():
    facts = _load("wbnb")
    facts = json.loads(json.dumps(facts))
    facts["mintradar"]["checked"] = True
    facts["mintradar"]["label"] = "merah"
    ruled = score_facts(facts)
    assert ruled["verdict"] == "REJECT"
    assert ruled["hard_rule"] == "H3-mintradar-red"


def test_renounced_owner_revives_score():
    """Owner 0x0 + onlyOwner withdraw => controls are dead code (+2)."""
    facts = _load("dotfield")
    facts = json.loads(json.dumps(facts))
    facts["onchain"]["reads"]["owner"] = "0x0000000000000000000000000000000000000000"
    ruled = score_facts(facts)
    assert ruled["score"] == 5  # 3 + 2
    assert ruled["verdict"] == "CAUTION"


def test_wbnb_withdraw_is_user_facing():
    facts = _load("wbnb")
    withdraw = [c for c in facts["controls"] if c["function"] == "withdraw"]
    assert len(withdraw) == 1
    assert withdraw[0]["access"] == "user"
    assert withdraw[0]["kind"] == "dana"


def test_dotfield_controls_are_owner_only():
    facts = _load("dotfield")
    by_fn = {c["function"]: c for c in facts["controls"]}
    for fn in ("withdraw", "setBaseURI", "setDotToken", "openMint"):
        assert by_fn[fn]["access"] == "owner", fn
