"""Freeze live facts for the Stage-1 fixtures.

Fixtures (all verified live 2 Des 2026 before freezing):
  wbnb      0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c  SAFE expected (6/8)
  dotfield  0xFfC521D504F20bd7bCd0871B9B39BA9501F5dB2C  CAUTION expected (3/8)
  afly63    0xcee4d4711fce7d6d0d77e61c7a407f8ddfd4d1d3  REJECT expected (H1)
Extras (guardrail matrix):
  triforge  0x3dbd64f8b210ff192a3769a4d71454ca130b8431  SAFE expected (6/8)
  boarding  0x773960d02fef889d3d93ed1db4ad94bab80f2d30  SAFE expected (6/8)

Usage: python -m scripts.freeze_fixtures
Writes fixtures/*.json (facts only — no model output).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mintsentry.facts import collect_facts, save_facts  # noqa: E402

FIXTURES = {
    "wbnb": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
    "dotfield": "0xFfC521D504F20bd7bCd0871B9B39BA9501F5dB2C",
    "afly63": "0xcee4d4711fce7d6d0d77e61c7a407f8ddfd4d1d3",
    "triforge": "0x3dbd64f8b210ff192a3769a4d71454ca130b8431",
    "boarding": "0x773960d02fef889d3d93ed1db4ad94bab80f2d30",
}


def main() -> int:
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures")
    os.makedirs(out_dir, exist_ok=True)
    for name, address in FIXTURES.items():
        print(f"[freeze] {name} {address} ...", flush=True)
        facts = collect_facts(address, claim="free mint")
        path = os.path.join(out_dir, f"{name}.json")
        save_facts(facts, path)
        print(f"  -> {path} (sourcify={facts['sourcify']['match']} "
              f"mintradar={facts['mintradar']['label']} controls={len(facts['controls'])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
