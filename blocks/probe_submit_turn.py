"""Probe: `APIRuntime.submit_turn` (streaming + cancel path).

Go-Live Gate did NOT test this block. Stage 1 verifies construction +
signature; the LIVE streaming/cancel run needs a provider (GATE 1).
"""

import inspect
import json
import os


def probe() -> dict:
    from openminion import APIRuntime
    from openminion.services.runtime.ingress.types import RuntimeTurnHandle

    config_path = "/tmp/om-probe-stage1/.openminion/agents.json"
    home_root = "/tmp/om-probe-stage1"
    evidence = [
        f"submit_turn signature: {inspect.signature(APIRuntime.submit_turn)}",
        f"RuntimeTurnHandle importable: {RuntimeTurnHandle is not None}",
        f"run_turn signature: {inspect.signature(APIRuntime.run_turn)}",
    ]
    if not os.path.exists(config_path):
        return {"block": "submit_turn", "status": "BLOCKED",
                "evidence": evidence + ["no ollama config at /tmp/om-probe-stage1 — rerun the config probe"],
                "notes": "Runtime construction needs a config file."}
    try:
        runtime = APIRuntime.from_config_path(config_path, home_root=home_root)
        evidence.append(f"runtime constructed from config: type={type(runtime).__name__}")
        try:
            runtime.close()
        except Exception:
            pass
        return {"block": "submit_turn", "status": "PASS", "evidence": evidence,
                "notes": "Construction + signature verified. LIVE submit_turn "
                         "streaming + cancel test is GATE 1 (needs ollama "
                         "server + model)."}
    except Exception as exc:  # noqa: BLE001 — recorded, not raised
        return {"block": "submit_turn", "status": "FAIL",
                "evidence": evidence + [f"runtime construction failed: {type(exc).__name__}: {exc}"],
                "notes": "Investigate before GATE 1."}


if __name__ == "__main__":
    print(json.dumps(probe(), indent=2))
