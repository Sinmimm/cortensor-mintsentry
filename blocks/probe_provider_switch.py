"""Probe: mid-run provider switch.

Go-Live Gate did NOT test this block. Switching the model/provider in the
middle of a run needs a LIVE provider, so this probe is DEFERRED to GATE 1
by design — it is listed here so the suite does not silently forget it.
"""

import json


def probe() -> dict:
    return {
        "block": "provider_switch",
        "status": "DEFERRED",
        "evidence": [
            "needs a live provider (ollama server + model) — GATE 1",
            "planned test: start a Judge run on ollama, switch model/provider mid-run, record whether the run continues or restarts cleanly",
        ],
        "notes": "Not a failure. Do not mark PASS without a live run.",
    }


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
