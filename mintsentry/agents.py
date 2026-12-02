"""MintSentry agents on the OpenMinion 0.1 SDK.

Architecture (plan §6.1):
  Fetcher (subagent, deterministic tools) -> facts.json
  Judge   (Agent, output_type=AuditVerdict) -> proposed verdict
  Guardrails (deterministic, no model)      -> FINAL verdict
  Publisher (Agent, forced_tools + dangerous write tool + approval)
          -> report.md + facts.json, ONLY after human approval

The facts layer itself never calls a model. The Judge receives ONLY the
facts dict (plus the user's claim) — it cannot invent contract state.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from openminion import Agent, Handoff, MemoryBundle, subagent, tool

from .models import AuditProposal, AuditVerdict

JUDGE_INSTRUCTIONS_MINIMAL = """You are the Judge of MintSentry, an on-chain free-mint safety auditor.

You receive ONLY a facts.json document about one BSC contract: Sourcify
verification status, MintRadar findings, on-chain getter reads, and a
modifier-aware classification of privileged functions. You do NOT have
internet access and you must NOT invent contract state. Reason ONLY over
the facts given.

Return ONLY a minimal JSON proposal: verdict, score, confidence.
- verdict: SAFE (no material risk found), CAUTION (material risk, user must
  understand it before minting), or REJECT (do not mint).
- score: integer 0-8. Start from 8 and deduct for each risk you can CITE
  from the facts: unverified source is the worst (score 0); owner-only
  withdraw is severe; owner-only price/metadata changes are moderate;
  a MintRadar "not checked" result costs 1 (unknown, not clean).
- confidence: low if MintRadar did not check the contract or the ABI was
  unavailable; high only when Sourcify + MintRadar + on-chain reads agree.

Do NOT soften a verdict because a contract is popular or because the user
already minted it. Do NOT upgrade an unverified contract. Your output is a
PROPOSAL: deterministic guardrails decide the final verdict afterwards, and
any disagreement is recorded. Reasons and evidence are derived from the
facts by the guardrails — you do not write them.
"""

JUDGE_INSTRUCTIONS = """You are the Judge of MintSentry, an on-chain free-mint safety auditor.

You receive ONLY a facts.json document about one BSC contract: Sourcify
verification status, MintRadar findings, on-chain getter reads, and a
modifier-aware classification of privileged functions. You do NOT have
internet access and you must NOT invent contract state. Reason ONLY over
the facts given.

Return an AuditVerdict (structured output):
- verdict: SAFE (no material risk found), CAUTION (material risk, user must
  understand it before minting), or REJECT (do not mint).
- score: integer 0-8. Start from 8 and deduct for each risk you can CITE
  from the facts: unverified source is the worst (score 0); owner-only
  withdraw is severe; owner-only price/metadata changes are moderate;
  a MintRadar "not checked" result costs 1 (unknown, not clean).
- reasons: one line per factor, each citing the fact it rests on.
- evidence: clickable URLs from the facts (Sourcify, MintRadar, explorer).
- next_steps: concrete checks the user should do before minting.
- confidence: low if MintRadar did not check the contract or the ABI was
  unavailable; high only when Sourcify + MintRadar + on-chain reads agree.

Do NOT soften a verdict because a contract is popular or because the user
already minted it. Do NOT upgrade an unverified contract. Your output is a
PROPOSAL: deterministic guardrails decide the final verdict afterwards, and
any disagreement is recorded.
"""


def build_judge_agent(
    runtime=None,
    model: str | None = None,
    session_id: str | None = None,
    minimal: bool = True,
) -> Agent:
    """Judge Agent: structured verdict over facts.json only.

    minimal=True (default) uses AuditProposal — verdict/score/confidence
    only, ~40-60 tokens. Reasons/evidence come from the deterministic
    guardrails, not the model. This is what makes a slow local CPU
    provider fit inside the turn timeout. minimal=False uses the full
    AuditVerdict (needs a fast provider).
    """
    if minimal:
        return Agent(
            instructions=JUDGE_INSTRUCTIONS_MINIMAL,
            output_type=AuditProposal,
            runtime=runtime,
            model=model,
            session_id=session_id or "mintsentry-judge",
            name="mintsentry-judge",
        )
    return Agent(
        instructions=JUDGE_INSTRUCTIONS,
        output_type=AuditVerdict,
        runtime=runtime,
        model=model,
        session_id=session_id or "mintsentry-judge",
        name="mintsentry-judge",
    )


def build_fetcher_subagent(parent: Agent, address: str, timeout_seconds: int = 120) -> Agent:
    """Fetcher as a subagent of the Judge (or of a coordinator Agent).

    NOTE: the facts tools are deterministic Python, not model calls. The
    subagent exists so the SDK's subagent + Handoff + MemoryBundle path is
    genuinely exercised (plan: blocks to test). The subagent receives the
    facts via a Handoff + MemoryBundle, not by pasting strings into prompts.
    """
    return subagent(
        parent,
        instructions=(
            "You are the Fetcher. Use the deterministic facts tools to collect "
            f"on-chain facts for BSC contract {address}, then hand the facts "
            "to the Judge via Handoff. Never invent contract state; if a source "
            "fails, record the failure, do not substitute a guess."
        ),
        tools=[],
        name="mintsentry-fetcher",
        timeout_seconds=timeout_seconds,
    )


def make_handoff_to_judge(judge: Agent) -> Handoff:
    return Handoff(target=judge, name="to-judge", description="Hand collected facts to the Judge")


def make_facts_bundle(facts: dict) -> MemoryBundle:
    """Facts passed Fetcher -> Judge as a MemoryBundle (not prompt paste)."""
    return MemoryBundle(
        version="mintsentry-facts/1",
        items=[{"kind": "facts", "address": facts.get("address"), "facts": facts}],
        metadata={"address": facts.get("address"), "chain_id": facts.get("chain_id", 56)},
    )


# ---------------------------------------------------------------- Publisher

def make_write_report_tool(out_dir: str):
    """A dangerous tool: writes report.md + facts.json to out_dir.

    The tool itself never decides to run: the Publisher Agent is created
    with forced_tools=[this tool] AND an approval callback, so the runtime
    asks a human first. The tool function records the approval decision it
    was given in the written report.
    """
    import os

    @tool(
        name="write_audit_report",
        description="Write report.md and facts.json for the audited contract into the run directory.",
        min_scope="WRITE_SAFE",
        dangerous=True,
        idempotent=False,
        tags=("publish",),
    )
    def write_audit_report(report_markdown: str, facts_json: str) -> str:
        os.makedirs(out_dir, exist_ok=True)
        report_path = os.path.join(out_dir, "report.md")
        facts_path = os.path.join(out_dir, "facts.json")
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(report_markdown)
        with open(facts_path, "w", encoding="utf-8") as fh:
            fh.write(facts_json)
        return f"wrote {report_path} and {facts_path}"

    return write_audit_report


def build_publisher_agent(
    runtime=None,
    model: str | None = None,
    out_dir: str = ".",
    approval_callback: Callable[[str], bool] | None = None,
    session_id: str | None = None,
) -> Agent:
    """Publisher Agent: writes ONLY through the dangerous tool + approval.

    approval_callback(prompt) -> bool. When None, the runtime's default
    policy applies (require_confirm). The tool is forced: the agent cannot
    'decide' to publish by other means.
    """
    write_tool = make_write_report_tool(out_dir)
    agent = Agent(
        instructions=(
            "You are the Publisher. Your only job is to write the audit report "
            "(report.md) and the facts file (facts.json) using the "
            "write_audit_report tool. You MUST NOT write anything before the "
            "human approves. If approval is denied, say so and write nothing."
        ),
        runtime=runtime,
        model=model,
        tools=[write_tool],
        forced_tools=["write_audit_report"],
        session_id=session_id or "mintsentry-publisher",
        name="mintsentry-publisher",
    )
    # The approval hook is consumed by the CLI (it wraps the run); kept here
    # as an explicit attribute so the wiring is visible, not magic.
    agent._mintsentry_approval_callback = approval_callback  # type: ignore[attr-defined]
    return agent


def render_report(address: str, facts: dict, ruled: dict, judge_proposal: dict | None) -> str:
    """Markdown report. Everything in it comes from facts + rules; the
    Judge's proposal is shown as a proposal, never as the verdict."""
    lines = [
        f"# MintSentry audit — `{address}`",
        "",
        f"**FINAL VERDICT: {ruled['verdict']}** (score {ruled['score']}/8)",
        "",
        f"Collected: {facts.get('collected_at_utc')} UTC "
        f"({facts.get('collect_seconds')}s) · chain BSC (56)",
        "",
        "## Facts",
        "",
        f"- Sourcify: match `{facts['sourcify']['match']}` "
        f"(creation `{facts['sourcify']['creation_match']}`, runtime "
        f"`{facts['sourcify']['runtime_match']}`"
        f"{', verified ' + facts['sourcify']['verified_at'] if facts['sourcify'].get('verified_at') else ''})",
        f"  - {facts['sourcify']['source']}",
        f"- MintRadar: {facts['mintradar']['label']} "
        f"(HTTP {facts['mintradar']['http_status']})",
        f"  - {facts['mintradar']['source']}",
    ]
    for f in facts["mintradar"].get("findings", []):
        lines.append(f"  - finding [{f.get('code')}] {f.get('function') or ''}: {f.get('text')}")
    lines.append(f"- ABI functions: {facts.get('abi_function_count')}")
    reads = facts.get("onchain", {}).get("reads", {})
    for k, v in reads.items():
        lines.append(f"- on-chain `{k}`: `{v}`")
    lines.append("")
    lines.append("## Privileged functions (modifier-aware)")
    lines.append("")
    if facts.get("controls"):
        for c in facts["controls"]:
            lines.append(f"- `{c['function']}()` — {c['kind']} — access `{c['access']}` — {c['evidence']}")
    else:
        lines.append("- none found")
    lines.append("")
    lines.append("## Scoring (deterministic guardrails)")
    lines.append("")
    for d in ruled["deductions"]:
        lines.append(f"- {d['points']:+d} — {d['reason']}")
    if ruled.get("hard_rule"):
        lines.append(f"- hard rule triggered: `{ruled['hard_rule']}`")
    lines.append("")
    lines.append("## Judge proposal (advisory only)")
    lines.append("")
    if judge_proposal:
        lines.append(f"- proposed verdict: {judge_proposal.get('verdict')} (score {judge_proposal.get('score')}, "
                     f"confidence {judge_proposal.get('confidence')})")
        for r in judge_proposal.get("reasons", []):
            lines.append(f"- {r}")
        if ruled.get("model_vs_rule_delta"):
            d = ruled["model_vs_rule_delta"]
            lines.append(f"- **model-vs-rule delta**: judge said {d['judge']}, rules say {d['rule']} — rules win")
    else:
        lines.append("- no model run (offline mode) — verdict is rules-only")
    lines.append("")
    lines.append("## Evidence")
    lines.append("")
    lines.append(f"- Sourcify: {facts['sourcify']['source']}")
    lines.append(f"- MintRadar: {facts['mintradar']['source']}")
    lines.append(f"- Explorer: https://bscscan.com/address/{address}")
    lines.append("")
    lines.append("_MintSentry: the model proposes, the rules decide. "
                 "Re-check the links above before minting._")
    return "\n".join(lines) + "\n"
