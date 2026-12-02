# SUBMISSION — MintSentry (Cortensor Hackathon #5)

- **Project:** MintSentry — on-chain free-mint safety auditor
- **Builder:** @eunolaaa (GitHub: Sinmimm, sibrobro7@outlook.co.id)
- **Repo:** https://github.com/Sinmimm/cortensor-mintsentry
- **Hackathon:** https://dorahacks.io/hackathon/2418/detail
- **Status:** ready to submit except the demo video (see "Demo status" below).
  Final PR submission to the Hackathon #5 repository needs the organizer's
  repo URL (not yet published as of 2 Dec 2026 — re-check 10 + 16 Dec) and
  the user's confirmation before clicking submit.

## The workflow (one useful, repeatable workflow)

Give MintSentry any BSC contract address. It:

1. collects deterministic on-chain facts (Sourcify v2 verification, MintRadar
   screening, on-chain getters, modifier-aware privileged-function
   classification) — no model involved;
2. runs a Judge agent (OpenMinion `Agent`, `output_type` pydantic
   `AuditVerdict`/`AuditProposal`) that reasons over the facts only;
3. locks the final verdict with deterministic guardrails
   (unverified → REJECT, claimed-free-but-paid → REJECT, MintRadar red → REJECT);
4. publishes `report.md` + `facts.json` through a Publisher agent
   (`forced_tools` + `@tool(dangerous=True)` + human approval) — nothing is
   written without approval.

Repeat it for any address with one command:

```bash
python -m mintsentry.cli <0x-address> --provider openrouter \
  --model nvidia/nemotron-3-ultra-550b-a55b:free --auto-approve yes
```

**The model proposes, the rules decide.** If the Judge disagrees with the
guardrails, the difference is recorded as `model_vs_rule_delta`.

## Demo status — read this first (honest)

The demo loop in this submission is the **offline demo** (`scripts/demo_offline.sh`):
three frozen fixtures, three verdicts — WBNB **SAFE 6/8**, DOTFIELD
**CAUTION 3/8**, AFLY #63 **REJECT 0/8** — recorded in `runs/demo-*` and
`runs/e2e-*`. The facts layer, guardrails, CLI, Publisher approval path,
and probe suite are all real and tested (24/24 tests, 7/8 probes).

**There is no live model-backed demo run in this submission yet, and we do
not pretend otherwise.** The reason is measured, not assumed: on the only
hardware available to this build (a VM with 1.5 shared CPU cores), local
inference is too slow for a live Judge turn — qwen2.5:1.5b decodes
~0.3–0.47 tok/s (0/5 turns completed), and qwen2.5:0.5b, measured 2 Dec
2026, decodes ~1.5 tok/s but prompt-evaluates at ~2.8 tok/s, so a single
direct Judge call (927 input tokens) already takes **381.8 s** and an
SDK-framed turn (~2,000 tokens, ≥2 sequential calls) takes far longer than
the 5-minute bar we set. The 0.5b call did return valid structured JSON —
and its reasoning was weak in an instructive way (see below). A full SDK
Judge turn on 0.5b was also attempted (WBNB, timeout 2,400 s): 3 sequential
LLM calls over ~22 minutes, then failure with `AgentOutputValidationError`
— the model echoed the facts back instead of emitting the proposal schema
(`runs/gate1-05b-wbnb-summary.json`). So the local path fails on speed
*and* on structured-output shape through the SDK.

The intended live path is a hosted free-tier provider, which the code
already supports with no changes (`--provider openrouter|groq`, or
`--provider cortensor-portal --model oss-20b` once a Portal key exists).
**What is still needed: a hosted API key from the user** — OpenRouter
(free, https://openrouter.ai/keys) or Groq (free,
https://console.groq.com/keys). No key was created, requested, or used in
this build; no account was made. Once a key is set in the environment, the
same commands above produce the live demo, and the deferred
`provider_switch` probe can be run. Cortensor Portal access needs Discord
coordination with the hackathon team (see `research/portal-attempts.md` —
no public signup exists).

## One working example

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/demo_offline.sh   # SAFE / CAUTION / REJECT in ~2 minutes
```

Recorded outputs: `runs/demo-wbnb/report.md`, `runs/demo-dotfield/report.md`,
`runs/demo-afly63/report.md` (each with `facts.json` + `run.json`).

## Building Blocks Tested

Full table + evidence: `docs/BUILDING-BLOCKS-TESTED.md` (`blocks/REPORT.md`,
`blocks/results.json`).

| Block | Result |
|---|---|
| `subagent` | PASS (construction + timeout) |
| `Handoff` | PASS |
| `MemoryBundle` | PASS (facts round-trip) |
| `tool` policy (`min_scope`, `dangerous`) | PASS |
| `APIRuntime.submit_turn` | PASS (signature/handle); live streaming + cancel **not yet run** |
| `openminiond` daemon | PASS (`/health` 200; cold start ~40 s) |
| Local HTTP API | PASS (`/health` 200) |
| Provider switch mid-run | **DEFERRED** (needs a live provider) |

New findings: daemon `start` wrapper too impatient for cold start; tool
metadata lives on `func.tool_decl`; `subagent()` needs a config first;
provider timeout must equal turn timeout and lives under `"providers"`, not
`"models"`; Ollama `pull` stalls but direct GGUF + `ollama create` works;
local CPU inference measured not viable (see above).

## What We Learned

Full notes: `docs/WHAT-WE-LEARNED.md`. Headlines:

1. Classify privileged functions by modifier + guard clauses, never by name
   (WBNB `withdraw()` is user-facing; Boarding `withdrawLP()` is PAYEE-only).
2. A "free mint" can be paid — Boarding's on-chain `mintPrice()` is
   0.003 BNB; the H2 rule caught a real mislabel.
3. Verify crypto primitives against external golden vectors (our first
   Keccak Pi table was inverted; `owner()` selector was wrong until checked
   against `cast sig`).
4. A 0.5b model is ~3× faster at decode than a 1.5b model, but prompt-eval
   dominates a Judge turn — shrinking the model does not fix the bottleneck.
   A minimal-turn mode (no memory-extractor round trip, no 8 built-in tools
   for `output_type`-only agents) would make small local models usable.
5. The 0.5b Judge's valid JSON still proposed **CAUTION** where the
   guardrails say **SAFE 6/8** (reason: "Creation match is not 'match'" —
   factually wrong; the facts say creation match *is* `match`), with empty
   evidence. That is exactly why the rules, not the model, have the final
   word — and the delta is recorded, not hidden.
6. Portal access is a coordination problem, not a code problem: the endpoint
   is alive, the SDK wires it, but no public signup exists; a self-serve
   (even waitlisted) key page would let every builder test the hosted path.

## Video

`docs/VIDEO-SCRIPT.md` — 3-minute narrated script + shot list for the
offline demo loop, with on-screen honesty labels ("offline demo — facts
layer only, no live LLM") wherever the footage is not a live model run.
Final video recording (1–5 min) is pending the live-provider run; the
script is ready to record as soon as a hosted key is available, and can
also be recorded as-is for the offline demo.

## Reproducibility

- `openminion==0.1.24`, Python 3.12, `pip install -r requirements.txt`
- `python -m pytest tests/ -q` → 24/24 PASS
- `python -m blocks.run_probes` → 7/8 PASS, 1 DEFERRED
- No secrets in the repo (secret-scanned before push); keys live only in
  the environment, never in chat or files.
- Fixtures are frozen from live data verified 2 Dec 2026 (Sourcify v2,
  MintRadar, BSC RPC); re-freeze with `scripts/freeze_fixtures.py`.
