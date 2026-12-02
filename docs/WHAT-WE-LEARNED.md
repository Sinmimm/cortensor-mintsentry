# What We Learned — MintSentry (OpenMinion 0.1.24)

## 1. Name-based classification lies; modifier-aware classification works

WBNB's `withdraw()` looks like an owner drain by name — but the source proves
it is user-facing (`msg.sender.transfer`, zero `onlyOwner` hits). Boarding's
`withdrawLP()` has no `onlyOwner` yet is restricted to an immutable PAYEE
(`if (msg.sender != PAYEE)`). TRIFORGE's `finalize()` is operator-only via an
`if (msg.sender != operator)` guard. **Lesson: classify privileged functions
by modifier + guard clauses in source, never by name alone.** This is the
single most valuable correctness finding in the build — it changed three
verdicts.

## 2. A "free mint" can be paid — check the price on-chain

Boarding was circulating as a free mint. `mintPrice()` on-chain reads
0.003 BNB. The H2 hard rule (claimed free + on-chain price > 0 → REJECT)
caught a real, live mislabel — not a hypothetical. Any auditor that trusts
the claim instead of the getter is wrong by construction.

## 3. Keccak tables: verify selectors against `cast sig`, not against your own code

Our first pure-Python Keccak used an inverse Pi permutation table; `owner()`
came out as `0xa79dad48` instead of `0x8da5cb5b` and every `eth_call`
returned nothing. The bug was invisible until a cross-check against an
independent tool. **Lesson: every crypto primitive needs an external
golden test vector, checked in CI** (`tests/test_keccak.py` now does this).

## 4. Local CPU inference: measured, not viable for a live turn (this VM)

| Model | Decode | Prompt-eval | One Judge turn (SDK, ≥2 calls) |
|---|---|---|---|
| qwen2.5:1.5b Q4_K_M | ~0.3–0.47 tok/s | — | ≥2 × ~16 min; full run ~50–60 min; 0/5 attempts completed (2 killed by service restarts) |
| qwen2.5:0.5b Q4_K_M | **1.52 tok/s** (71 tok / 46.7 s eval) | **~2.8 tok/s** (927-token Judge prompt: ~335 s prefill of a 381.8 s call) | Direct Judge call (bypassing SDK): **381.8 s**, valid JSON, weak reasoning (CAUTION vs guardrail SAFE — see §8 below). SDK turn (~2,000 tokens, ≥2 calls): far beyond the 5-min bar — NOT viable |

The 0.5b model is ~3× faster at decode than the 1.5b, but prompt-eval —
not decode — dominates a Judge turn, because the SDK wraps the call in
~2,000 tokens of framing. Shrinking the model does not fix the bottleneck.
**Product feedback for OpenMinion:** a "minimal turn" mode that skips the
memory-extractor round trip and the 8 built-in tools for `output_type`-only
agents would cut prefill by an order of magnitude and make small local
models usable. The `num_predict` cap works as documented (verified: cap 5
→ `eval_count: 5`, `done_reason: length`).

**The full SDK Judge turn on 0.5b failed on output shape, not just speed.**
WBNB, 2 Dec 2026, timeout 2,400 s: facts in 4.81 s, then 3 sequential LLM
calls (17:45, 17:53, 18:00 — each 200 OK), and after ~22 min the turn died
with `AgentOutputValidationError`: the model echoed the facts dict back
(`{'match': 'match', 'creat...3bc095c', 'error': None}`) instead of
emitting an `AuditProposal` with `verdict`/`score`. No report was written,
exit code 1 (full timeline: `runs/gate1-05b-wbnb-summary.json`). The same
model *did* emit valid JSON when called directly via Ollama `/api/chat`
with `format: schema` — so the gap is the SDK's unconstrained output path,
confirming Go-Live Gate finding #4 on 0.1.24 with a new, smaller model:
schema-in-instructions is not enforcement, and a small model that cannot
be constrained will echo its input. A `format`/grammar constraint passed
through to the provider would fix this class of failure.

## 5. Timeouts must match, and config keys must be exact

- Provider timeout (default 60 s) must equal the turn timeout, or the
  provider aborts mid-turn and the SDK retries into the same wall.
- The provider block lives under `"providers"`, not `"models"` — patching
  the wrong key fails silently. A config schema validator that warns on
  unknown top-level keys would have saved two 20-minute attempts.
- `httpx` in the SDK (`trust_env=True`) chokes on a `NO_PROXY` value
  containing a bracketed IPv6 literal (`[::1]`) — sanitize it before the
  SDK builds its client.

## 6. The daemon is healthy; its starter is impatient

Cold start of `openminiond` takes ~40 s on a small VM. The `daemon start`
wrapper treats that as failure and kills a healthy process. Poll `/health`
instead of trusting the wrapper's exit code.

## 7. Portal access is a coordination problem, not a code problem

The Cortensor Portal endpoint is alive and fast (401 in ~1–3 s without a
key), and the SDK already wires `cortensor-portal` → `https://api.cortensor.app/v1`
with model `oss-20b`. But there is **no public signup page** for
`CORTENSOR_API_KEY` anywhere in the docs, the hackathon page, or search
results; the hackathon page says to join Discord "for announcements,
questions, and access coordination" and that Portal is optional for
qualification. **Feedback:** a self-serve key page (even waitlisted) would
let every builder actually test the hosted path the hackathon encourages.
Details: `research/portal-attempts.md`.

## 8. The design that survived: model proposes, rules decide

Every shortcut we considered — letting the Judge set the verdict, trusting
the "free mint" claim, classifying by function name — produced a wrong
answer on real data at least once. The architecture that survived is the
boring one: deterministic facts, a model that only reasons over those facts,
deterministic guardrails with the final word, and a human approval in front
of anything that writes. That is also what makes the agent provider-swappable:
the model is the least trusted part, so OpenRouter, Groq, Portal, or a local
model can be swapped with one flag. The clearest proof came from the 0.5b
model itself: its one valid Judge answer proposed **CAUTION** where the
guardrails say **SAFE 6/8**, on a factually wrong reason ("Creation match is
not 'match'" — the facts say creation match *is* `match`) and with empty
evidence. The delta was recorded as `model_vs_rule_delta`, and the user
still got SAFE.
