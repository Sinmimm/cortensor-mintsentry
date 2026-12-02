# MintSentry — on-chain free-mint safety auditor

Built with the **OpenMinion 0.1 Python SDK** for **Cortensor Hackathon #5**
(DoraHacks). One agent, one repeatable workflow: give it a BSC contract
address and it returns a structured verdict — **SAFE / CAUTION / REJECT** —
with a 0–8 score, reasons, and clickable on-chain evidence.

> **The model proposes, the rules decide.** The verdict and score that reach
> the user always come from deterministic guardrails (`mintsentry/guardrails.py`).
> If the Judge model proposes something else, the difference is recorded as
> `model_vs_rule_delta` — never silently overwritten.

## Architecture

```
facts (deterministic, no model) -> Judge (Agent, output_type pydantic)
    -> guardrails (deterministic, FINAL) -> Publisher (forced dangerous tool + approval)
```

1. **Fetcher (subagent)** — deterministic tools (plain Python, no model)
   collect facts: Sourcify v2 match status, contract name + ABI, owner
   controls classified **modifier-aware** (reads `onlyOwner` / guard clauses
   in source, not just function names), MintRadar JSON, and on-chain getter
   reads (`mintPrice`, `totalSupply`, …) via BSC RPC. Facts land in
   `facts.json` (raw + normalized).
2. **Judge (`Agent`, `output_type=AuditVerdict`)** — reasons over `facts.json`
   only and returns verdict + score + reasons + evidence + next steps.
3. **Guardrails (deterministic)** — hard rules lock the final verdict:
   unverified contract → REJECT 0 (H1); claimed "free" but on-chain mint
   price > 0 → REJECT 0 (H2); MintRadar red → REJECT (H3).
4. **Publisher (`Agent`, `forced_tools` + `@tool(dangerous=True)` +
   `approval_callback`)** — writes `report.md` + `facts.json` ONLY after a
   human approves (interactive y/N, or `--auto-approve yes|no` for CI).

Facts travel Fetcher → Judge via `subagent` + `Handoff` + `MemoryBundle`,
not by pasting strings into a prompt.

## Quick start

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt

# offline demo (no model) — frozen facts, rules-only verdict
.venv/bin/python -m mintsentry.cli 0xbb4Cdb9Cbd36B01Bd1cBaEBF2De08d9173bC095c \
  --offline fixtures/wbnb.json --auto-approve yes --out runs/demo-wbnb

# online (model-backed) — needs a hosted provider key in the environment,
# NEVER in the repo or chat. Free tiers:
#   OpenRouter:  OPENROUTER_API_KEY from https://openrouter.ai/keys
#                --provider openrouter --model nvidia/nemotron-3-ultra-550b-a55b:free
#   Groq:        GROQ_API_KEY from https://console.groq.com/keys
#                --provider groq --model llama-3.3-70b-versatile
#   Cortensor Portal: CORTENSOR_API_KEY --provider cortensor-portal --model oss-20b
#                (access is coordinated with the hackathon team via Discord;
#                 see research/portal-attempts.md — no public signup exists)
.venv/bin/python -m mintsentry.cli 0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c \
  --provider openrouter --model nvidia/nemotron-3-ultra-550b-a55b:free \
  --auto-approve yes --out runs/gate1-dotfield

# tests + probe suite
.venv/bin/python -m pytest tests/ -q
.venv/bin/python -m blocks.run_probes
```

## Demo fixtures (verified live 2 Dec 2026, then frozen)

| Fixture | Contract | Verdict | Why |
|---|---|---|---|
| `wbnb` | `0xbb4C…095c` | **SAFE 6/8** | Sourcify `match`, MintRadar not checked, `withdraw()` is user-facing (funds to `msg.sender`) — not an owner control |
| `dotfield` | `0xffc5…db2c` | **CAUTION 3/8** | `exact_match`, MintRadar yellow, live owner `0x85D0…` with onlyOwner `withdraw` + `setBaseURI` + `setDotToken` + `openMint` |
| `afly63` | `0xcee4…d1d3` | **REJECT 0/8** | **H1**: Sourcify match `None` (unverified) |
| `triforge` | `0x3dbd…8431` | **SAFE 6/8** | `exact_match`, `finalize()` operator-only (−1), no drain function |
| `boarding` | `0x7739…2d30` | **REJECT 0/8** | **H2, real data**: claimed "free mint" vs on-chain `mintPrice()` 0.003 BNB — this sale is PAID |

Run all three demo verdicts: `bash scripts/demo_offline.sh` (see `runs/e2e-*`
for the recorded outputs).

## Scoring (start at 8; SAFE 6–8, CAUTION 3–5, REJECT 0–2)

- Sourcify: `exact_match` 0; `match`/partial −1
- MintRadar: green 0; yellow −1; not checked (404) −1; red → **H3 REJECT**
- Controls (access-aware): owner-only withdraw −2; fixed-address withdraw −1;
  public withdraw −3; user-facing withdraw 0; economics −1 (cap −2);
  metadata −1 (cap −1); pause −1; finalize −1
- Renounced owner (`owner() == 0x0`) → +2 (controls become dead code)
- **H1** unverified → REJECT 0 · **H2** claimed free but on-chain price > 0 → REJECT 0

## What we found (honest status, 2 Dec 2026)

- `pytest tests/` — **24/24 PASS** (keccak 5, guardrails 11, CLI wiring 4,
  minimal proposal 4). Offline E2E: **3/3** verdict categories green.
- `blocks/` probe suite — **7/8 PASS**, 1 DEFERRED (`provider_switch`, needs
  a live provider). Details: `docs/BUILDING-BLOCKS-TESTED.md`.
- **Local CPU inference is NOT viable for a live Judge turn on this VM**
  (1.5 shared cores): qwen2.5:1.5b decodes ~0.3–0.47 tok/s and one Judge turn
  needs ≥2 sequential LLM calls × ~16 min; qwen2.5:0.5b, measured 2 Dec
  2026, decodes **1.52 tok/s** (71 tokens / 46.7 s) but prompt-evaluates at
  **~2.8 tok/s**, so a single direct Judge call (927 input tokens, bypassing
  the SDK) already takes **381.8 s** — and it returned valid JSON with weak
  reasoning (proposed CAUTION where the guardrails say SAFE; see
  `runs/judge-repro-05b-output.json`). An SDK-framed turn (~2,000 tokens,
  ≥2 sequential calls) is far beyond the 5-minute bar — and the one full
  SDK Judge turn attempted on 0.5b (WBNB, timeout 2,400 s) failed after
  ~22 min / 3 LLM calls with `AgentOutputValidationError`: the model echoed
  the facts back instead of emitting the proposal schema (timeline:
  `runs/gate1-05b-wbnb-summary.json`). Measured numbers:
  `docs/WHAT-WE-LEARNED.md` + `runs/judge-repro-05b-output.json`.
  **The demo therefore runs on a hosted free-tier provider** (OpenRouter or
  Groq) once a key is set in the environment — the code path is identical,
  only `--provider/--model` changes. No echo runs are presented as demos.
- **Cortensor Portal access**: the hosted Portal is alive
  (`GET /v1/models` → 401 "Bearer key is required", ~1–3 s), but there is
  **no public signup page** for `CORTENSOR_API_KEY`; access is coordinated
  with the hackathon team via Discord and Portal is explicitly optional for
  qualification ("participants without access will not be penalized").
  See `research/portal-attempts.md`.

## Layout

| Path | Contents |
|---|---|
| `mintsentry/` | `keccak.py` (pure-Python Keccak-256) · `facts.py` (Sourcify/MintRadar/RPC) · `guardrails.py` (deterministic scoring) · `models.py` (`AuditVerdict` pydantic) · `agents.py` (Judge/Fetcher/Publisher) · `cli.py` |
| `tests/` | 24 offline tests |
| `blocks/` | Probe suite for 8 OpenMinion building blocks + `REPORT.md` |
| `fixtures/` | Frozen facts for 5 real contracts |
| `scripts/` | `freeze_fixtures.py`, `repro_judge.py` (+ `repro_judge_05b.py`), `demo_offline.sh` |
| `runs/e2e-*` | Recorded offline E2E outputs (report + facts + run metadata) |
| `docs/` | `BUILDING-BLOCKS-TESTED.md`, `WHAT-WE-LEARNED.md` |
| `research/` | `portal-attempts.md` (how Portal access was investigated) |

## Submission

See `SUBMISSION.md` (workflow, demo, building blocks tested, what we learned).
Hackathon: https://dorahacks.io/hackathon/2418/detail — deadline 19 Dec 2026
14:59 WIB. Submit = PR to the dedicated Hackathon #5 repository (URL to be
announced by the organizers; re-checked 2 Dec 2026 — not yet published).
