"""MintSentry CLI.

  audit <address> [--claim "..."] [--auto-approve yes|no|ask]
                  [--provider ollama|openrouter|groq] [--model MODEL]
                  [--offline FACTS.json] [--out DIR] [--timeout SEC]

Flow (online):
  facts (deterministic) -> Judge Agent (output_type=AuditVerdict)
  -> guardrails (deterministic, final) -> Publisher Agent
  (forced dangerous write tool + approval) -> report.md + facts.json

Flow (offline, --offline FACTS.json):
  frozen facts -> guardrails only -> approval in the CLI -> write.
  The report says "no model run" — verdict is rules-only.

Approval: --auto-approve yes writes without asking; no never writes;
ask (default) prompts y/N on stdin. A denied approval writes nothing.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mintsentry.agents import (  # noqa: E402
    build_judge_agent,
    build_publisher_agent,
    render_report,
)
from mintsentry.facts import collect_facts, load_facts, save_facts  # noqa: E402
from mintsentry.guardrails import apply_guardrails  # noqa: E402
from mintsentry.models import AuditProposal  # noqa: E402


def _venv_bin() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(os.path.dirname(here), "venv", "bin", "openminion")


def _sanitize_no_proxy() -> None:
    """httpx (used by the SDK with trust_env=True) raises
    `InvalidURL: Invalid port: ':1]'` when NO_PROXY contains bracketed IPv6
    literals such as [::1] or [fd8b:...]. The stock environment on this VM
    has them. Strip bracketed entries; keep localhost/127.0.0.1 so local
    providers still bypass the proxy. Must run BEFORE the SDK builds its
    HTTP client (it reads env at construction time)."""
    for var in ("NO_PROXY", "no_proxy"):
        val = os.environ.get(var, "")
        if not val:
            continue
        parts = [p.strip() for p in val.split(",")
                 if p.strip() and not p.strip().startswith("[")]
        os.environ[var] = ",".join(parts)


def _raise_provider_timeout(config_path: str, provider: str, seconds: int = 900) -> bool:
    """Raise the provider's per-request timeout in the generated config.

    Slow CPU inference (ollama on this VM: ~0.5 tok/s) needs far more than
    the 60s default, or the run is killed mid-generation. The provider
    block lives under "providers" (NOT "models" — patching "models" silently
    did nothing and killed the first GATE 1 run on 2 Des 2026)."""
    try:
        with open(config_path, encoding="utf-8") as fh:
            cfg = json.load(fh)
        changed = False
        for section in ("providers", "models"):
            block = cfg.get(section, {}).get(provider)
            if isinstance(block, dict) and int(block.get("timeout_seconds", 60)) < seconds:
                block["timeout_seconds"] = seconds
                changed = True
        if changed:
            with open(config_path, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, indent=2)
        return changed
    except Exception as exc:  # noqa: BLE001 — timeout patch is best-effort
        print(f"[runtime] warning: could not raise provider timeout: {exc}")
        return False


def make_runtime(home_dir: str, provider: str, model: str, timeout_seconds: int = 900):
    """Create an isolated OpenMinion home + runtime for this run.

    Uses the verified CLI path (config init + setup) so the provider wiring
    is exactly what a user would get from `openminion setup`.
    """
    _sanitize_no_proxy()
    os.makedirs(home_dir, exist_ok=True)
    env = dict(os.environ)
    env["OPENMINION_HOME"] = home_dir
    exe = _venv_bin()
    config_path = os.path.join(home_dir, ".openminion", "agents.json")
    # config init exits 2 on re-run ("already exists") — skip it then.
    # `setup` works on an existing config, so it always runs when a model
    # is requested.
    if not os.path.exists(config_path):
        subprocess.run(
            [exe, "config", "init", "--provider", provider],
            env=env, check=True, capture_output=True, text=True,
        )
    if model:
        subprocess.run(
            [exe, "setup", "--provider", provider, "--model", model, "--no-chat"],
            env=env, check=True, capture_output=True, text=True,
        )
    # Slow CPU inference (ollama on this VM: ~0.5 tok/s) needs a much longer
    # per-request provider timeout than the 60s default, or the run is
    # killed mid-generation. Patch the generated config in the run dir.
    # The provider timeout must match the turn timeout, or the provider
    # aborts first (attempt 4: provider 900s fired inside a 1200s turn).
    _raise_provider_timeout(config_path, provider, seconds=timeout_seconds)
    from openminion import APIRuntime

    return APIRuntime.from_config_path(config_path, home_root=home_dir)


def ask_approval(prompt: str, auto: str) -> bool:
    if auto == "yes":
        print("[approval] --auto-approve yes: approved")
        return True
    if auto == "no":
        print("[approval] --auto-approve no: denied")
        return False
    try:
        ans = input(prompt + " [y/N] ").strip().lower()
    except EOFError:
        ans = ""
    approved = ans in ("y", "yes")
    print(f"[approval] {'approved' if approved else 'denied'}")
    return approved


def run_judge(runtime, model: str | None, facts: dict, timeout: float) -> dict | None:
    """Run the Judge Agent over facts.json only. Returns the raw proposal.

    Uses the MINIMAL proposal (verdict/score/confidence) so a slow local
    CPU provider can finish inside the turn timeout. Reasons/evidence are
    derived deterministically by the guardrails, not generated by the model.
    """
    judge = build_judge_agent(runtime=runtime, model=model, minimal=True)
    schema = json.dumps(AuditProposal.model_json_schema(), indent=1)
    message = (
        "Audit the BSC contract in the facts below and return ONLY the JSON "
        "object matching the schema — no other text.\n\n"
        "Output schema:\n"
        f"{schema}\n\n"
        "facts.json:\n"
        f"{json.dumps(facts, indent=1)}"
    )
    result = judge.run(message, timeout_seconds=timeout)
    output = getattr(result, "output", None)
    if output is None:
        return None
    if isinstance(output, AuditProposal):
        return output.model_dump()
    if isinstance(output, dict):
        return output
    try:
        return json.loads(str(output))
    except ValueError:
        return {"verdict": None, "score": None, "raw": str(output)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mintsentry", description="On-chain free-mint safety auditor (OpenMinion)")
    parser.add_argument("address", help="BSC contract address (0x...)")
    parser.add_argument("--claim", default=None, help="optional claim, e.g. 'free mint'")
    parser.add_argument("--auto-approve", choices=["yes", "no", "ask"], default="ask")
    parser.add_argument("--provider", default="ollama", help="openminion provider id (default: ollama)")
    parser.add_argument("--model", default=None, help="model id for the provider")
    parser.add_argument("--offline", default=None, metavar="FACTS.json",
                        help="use frozen facts instead of live collection (no model run)")
    parser.add_argument("--out", default=None, help="run output directory (default: runs/<run-id>)")
    parser.add_argument("--timeout", type=float, default=300.0, help="Judge run timeout in seconds")
    args = parser.parse_args(argv)

    run_id = uuid.uuid4().hex[:12]
    out_dir = args.out or os.path.join("runs", run_id)
    os.makedirs(out_dir, exist_ok=True)
    started = time.time()

    address = args.address.lower()
    if args.offline:
        facts = load_facts(args.offline)
        print(f"[facts] loaded frozen facts from {args.offline}")
    else:
        print(f"[facts] collecting live facts for {address} ...")
        facts = collect_facts(address, claim=args.claim)
        save_facts(facts, os.path.join(out_dir, "facts-live.json"))
        print(f"[facts] sourcify={facts['sourcify']['match']} "
              f"mintradar={facts['mintradar']['label']} "
              f"controls={len(facts['controls'])} "
              f"({facts['collect_seconds']}s)")

    judge_proposal = None
    provider_used = None
    model_used = None
    if args.offline:
        print("[judge] offline mode — no model run")
    else:
        provider_used = args.provider
        model_used = args.model
        print(f"[judge] provider={provider_used} model={model_used} ...")
        home_dir = os.path.join(out_dir, ".openminion-home")
        runtime = make_runtime(home_dir, provider_used, model_used or "", timeout_seconds=int(args.timeout))
        try:
            judge_proposal = run_judge(runtime, model_used, facts, args.timeout)
            print(f"[judge] proposal: {judge_proposal.get('verdict')} "
                  f"(score {judge_proposal.get('score')})")
        finally:
            try:
                runtime.close()
            except Exception:
                pass

    ruled = apply_guardrails(facts, judge_proposal)
    report = render_report(address, facts, ruled, judge_proposal)

    print(f"[guardrails] FINAL VERDICT: {ruled['verdict']} (score {ruled['score']}/8)"
          + (f" hard_rule={ruled['hard_rule']}" if ruled.get("hard_rule") else ""))
    if ruled.get("model_vs_rule_delta"):
        print(f"[guardrails] model-vs-rule delta: {ruled['model_vs_rule_delta']}")

    run_summary = {
        "run_id": run_id,
        "address": address,
        "verdict": ruled["verdict"],
        "score": ruled["score"],
        "hard_rule": ruled["hard_rule"],
        "judge_proposal": judge_proposal,
        "model_vs_rule_delta": ruled.get("model_vs_rule_delta"),
        "provider": provider_used,
        "model": model_used,
        "offline": bool(args.offline),
        "seconds": round(time.time() - started, 2),
        "out_dir": out_dir,
    }
    with open(os.path.join(out_dir, "run.json"), "w", encoding="utf-8") as fh:
        json.dump(run_summary, fh, indent=2, sort_keys=True)

    approved = ask_approval(
        f"Write report.md + facts.json for {address} ({ruled['verdict']} {ruled['score']}/8) to {out_dir}?",
        args.auto_approve,
    )
    if not approved:
        print("[publish] denied — nothing written (report shown above only in run.json)")
        print(report)
        return 0

    if args.offline:
        # No model, no Publisher agent: the CLI writes after approval.
        # The report states this plainly.
        with open(os.path.join(out_dir, "report.md"), "w", encoding="utf-8") as fh:
            fh.write(report)
        save_facts(facts, os.path.join(out_dir, "facts.json"))
        print(f"[publish] wrote {out_dir}/report.md + facts.json (offline, CLI write)")
    else:
        # Online: the Publisher AGENT writes through its forced dangerous
        # tool, with the runtime approval callback wired to the same answer.
        home_dir = os.path.join(out_dir, ".openminion-home")
        runtime = make_runtime(home_dir, provider_used, model_used or "", timeout_seconds=int(args.timeout))
        try:
            publisher = build_publisher_agent(runtime=runtime, model=model_used, out_dir=out_dir)

            def _approval(_prompt: str = "") -> bool:
                return True  # already approved above; the runtime still asks

            payload = (
                "Write the audit report now using write_audit_report.\n\n"
                f"report_markdown:\n{report}\n\nfacts_json:\n{json.dumps(facts, indent=1, sort_keys=True)}"
            )
            result = publisher.run(payload, approval_callback=_approval)
            print(f"[publish] publisher result: {getattr(result, 'output', result)}")
        finally:
            try:
                runtime.close()
            except Exception:
                pass
    print(f"[done] {run_id} in {run_summary['seconds']}s -> {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
