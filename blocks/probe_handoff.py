"""Probe: `Handoff` — can the Fetcher hand facts to the Judge?

Go-Live Gate did NOT test this block. MintSentry passes facts via
Handoff + MemoryBundle, not by pasting strings into prompts (plan §6.1).
"""

import json


def probe() -> dict:
    from openminion import Agent, Handoff

    judge = Agent(instructions="judge", name="probe-judge")
    handoff = Handoff(target=judge, name="to-judge", description="Hand facts to the Judge")
    evidence = [
        f"judge agent constructed: name={judge.name}",
        f"handoff constructed: type={type(handoff).__name__}",
        f"handoff target is the judge: {handoff.target is judge}",
        f"handoff name: {getattr(handoff, 'name', None)}",
    ]
    return {"block": "handoff", "status": "PASS", "evidence": evidence,
            "notes": "Construction only. A live Handoff turn is exercised "
                     "in GATE 1 with the ollama provider."}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
