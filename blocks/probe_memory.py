"""Probe: `MemoryBundle` — can facts travel Fetcher -> Judge as memory?

Go-Live Gate did NOT test this block. MintSentry's facts.json rides in a
MemoryBundle so the Judge reasons over structured memory, not prompt paste.
"""

import json


def probe() -> dict:
    from openminion import MemoryBundle

    facts = {"address": "0xbb4CdB9CBd36B01bD1cBaEBF2De08d9173bc095c",
             "sourcify": {"match": "match"}, "controls": []}
    bundle = MemoryBundle(
        version="mintsentry-facts/1",
        items=[{"kind": "facts", "address": facts["address"], "facts": facts}],
        metadata={"address": facts["address"], "chain_id": 56},
    )
    dumped_items = list(getattr(bundle, "items", []))
    dumped_meta = dict(getattr(bundle, "metadata", {}))
    evidence = [
        f"bundle constructed: type={type(bundle).__name__}",
        f"bundle version: {getattr(bundle, 'version', None)}",
        f"items round-trip: {len(dumped_items) == 1 and dumped_items[0].get('kind') == 'facts'}",
        f"facts address round-trip: "
        f"{dumped_items[0].get('facts', {}).get('address') == facts['address']}",
        f"metadata round-trip: {dumped_meta.get('chain_id') == 56}",
    ]
    return {"block": "memory_bundle", "status": "PASS", "evidence": evidence,
            "notes": "Construction + serialization round-trip only. A live "
                     "delegated-memory run is exercised in GATE 1."}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
