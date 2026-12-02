"""MintSentry blocks/ probe suite.

Each probe_* module tests one OpenMinion SDK block that the Go-Live Gate
competitor did NOT test (plan §6.3). Probes are honest: a probe that needs
a live model provider is marked BLOCKED (provider) until GATE 1, never
faked with echo.

Run all:  python -m blocks.run_probes
Results:  blocks/results.json + blocks/REPORT.md
"""

import json
import os
import subprocess
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PROBES = [
    "probe_subagent",
    "probe_handoff",
    "probe_memory",
    "probe_tool_policy",
    "probe_submit_turn",
    "probe_daemon",
    "probe_http_api",
    "probe_provider_switch",
]


def run_all() -> list[dict]:
    results = []
    for name in PROBES:
        mod = __import__(f"blocks.{name}", fromlist=["probe"])
        try:
            result = mod.probe()
        except Exception as exc:  # noqa: BLE001 — probe must never crash the suite
            result = {
                "block": name.replace("probe_", ""),
                "status": "FAIL",
                "evidence": [f"{type(exc).__name__}: {exc}"],
                "notes": traceback.format_exc(limit=3),
            }
        result.setdefault("block", name.replace("probe_", ""))
        results.append(result)
        print(f"[{result['status']:8}] {result['block']}")
        for ev in result.get("evidence", []):
            print(f"           - {ev}")
    return results


def main() -> int:
    here = os.path.dirname(os.path.abspath(__file__))
    results = run_all()
    with open(os.path.join(here, "results.json"), "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2, sort_keys=True)
    lines = ["# MintSentry blocks/ probe results", ""]
    passed = sum(1 for r in results if r["status"] == "PASS")
    lines.append(f"{passed}/{len(results)} PASS "
                 f"({sum(1 for r in results if r['status'] == 'BLOCKED')} BLOCKED, "
                 f"{sum(1 for r in results if r['status'] == 'DEFERRED')} DEFERRED, "
                 f"{sum(1 for r in results if r['status'] == 'FAIL')} FAIL)")
    lines.append("")
    for r in results:
        lines.append(f"## {r['block']} — {r['status']}")
        lines.append("")
        for ev in r.get("evidence", []):
            lines.append(f"- {ev}")
        if r.get("notes"):
            lines.append("")
            lines.append(r["notes"])
        lines.append("")
    with open(os.path.join(here, "REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    print(f"\nWrote blocks/results.json + blocks/REPORT.md ({passed}/{len(results)} PASS)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
