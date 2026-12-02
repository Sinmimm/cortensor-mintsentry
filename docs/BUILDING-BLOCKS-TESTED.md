# Building Blocks Tested — MintSentry (OpenMinion 0.1.24)

Environment: Python 3.12.3, `openminion==0.1.24`, VM 1.5 shared cores,
~1.4 GiB free RAM. Probe suite: `blocks/run_probes.py` → `blocks/REPORT.md`
(full evidence) and `blocks/results.json`.

## Summary

| Building block | Result | Evidence |
|---|---|---|
| `subagent` (construction, timeout) | **PASS** | Parent + fetcher agents construct; `timeout_seconds=120` accepted |
| `Handoff` (Judge target) | **PASS** | `Handoff` constructs, target is the Judge agent |
| `MemoryBundle` (facts round-trip) | **PASS** | Version `mintsentry-facts/1`; address + items + metadata round-trip |
| `tool` policy (`min_scope`, `dangerous`) | **PASS** | Read-only vs dangerous attrs distinct; dangerous flag carried on tool object |
| `APIRuntime.submit_turn` (signature/streaming handle) | **PASS** | Signature verified; `RuntimeTurnHandle` importable. **Live streaming + cancel NOT yet run** — needs a live provider (GATE 1) |
| `openminiond` daemon | **PASS** | Foreground serve healthy: `/health` 200, `ok=11, warn=1, fail=0`. Cold start ~40 s on this VM |
| Local HTTP API | **PASS** | Server started on localhost; `GET /health` → 200 |
| Provider switch mid-run | **DEFERRED** | Needs a live provider; planned: start Judge on one provider, switch mid-run, record continue vs restart |

**7/8 PASS, 0 FAIL, 1 DEFERRED.** No block was marked PASS on a live run
that did not happen — construction-only probes say so explicitly in
`blocks/REPORT.md`.

## Findings (new — not claimed by Go-Live Gate)

1. **Daemon `start` wrapper is too impatient for a cold start.** `openminiond`
   needs ~40 s on this VM (DB migration + 106 tools); the wrapper declares
   failure and kills a healthy daemon. Workaround used by the probe: run
   `openminiond serve` in the foreground and poll `/health` until 200.
   Repro: `blocks/probe_daemon.py`.
2. **Tool metadata lives on `func.tool_decl`** (a `ToolDecl`), not as plain
   function attributes. `MemoryBundle` is a plain class, not pydantic —
   access `.items` / `.version` / `.metadata` directly.
3. **`Agent()` is lazily constructed, but `subagent()` needs a config first.**
   Probes must run `config init` in an isolated home before constructing a
   subagent, or construction fails.
4. **Provider timeout must equal turn timeout.** The provider block lives
   under `"providers"` in `agents.json` (NOT `"models"` — patching `"models"`
   silently does nothing). Default provider timeout is 60 s; a 900 s provider
   timeout fires inside a 1,200 s turn and the SDK retries into the same wall
   (observed: `POST /api/chat` 500 at exactly 15m0s). Fixed in `mintsentry/cli.py`
   (`make_runtime` raises the provider timeout from `--timeout`).
5. **Ollama `pull` stalls; direct GGUF + `ollama create` works.** `registry.ollama.ai`
   answers HEAD 200 via curl, but the Ollama server hangs at "pulling manifest"
   for >4 min with no log. Downloading the GGUF from HuggingFace and running
   `ollama create` from a Modelfile bypasses the registry auth flow entirely.
   Verified for qwen2.5:1.5b and qwen2.5:0.5b (SHA256 checked against the HF
   file listing: 0.5b Q4_K_M `74a4da8c…a9db`, 491,400,032 bytes).
6. **Local CPU inference is not viable for a live Judge turn here — measured.**
   qwen2.5:1.5b: decode ~0.3–0.47 tok/s; one Judge turn needs ≥2 sequential
   LLM calls × ~16 min; a full end-to-end run ~50–60 min and fragile against
   service restarts (2 of 5 attempts died on restarts). qwen2.5:0.5b:
   decode ~1.52 tok/s, prompt-eval ~2.8 tok/s on a 927-token Judge prompt — so a
   ~2,000-token SDK turn still needs ~15 min of prefill alone. See
   `docs/WHAT-WE-LEARNED.md` for the full numbers. This is a measurement,
   not a complaint: the same code runs unchanged on a hosted free-tier
   provider (`--provider openrouter|groq`).
7. **The 0.5b model also fails the SDK turn on output shape.** Full Judge
   turn (WBNB, timeout 2,400 s): 3 sequential LLM calls over ~22 min, then
   `AgentOutputValidationError` — the model echoed the facts dict instead
   of emitting the `AuditProposal` schema. The same model emits valid JSON
   via direct Ollama `/api/chat` with `format: schema`, so the gap is the
   SDK's unconstrained output path (confirms Go-Live Gate finding #4 on
   0.1.24). Timeline: `runs/gate1-05b-wbnb-summary.json`.

## Confirmations of Go-Live Gate findings (0.1.24, new evidence)

- Read-only tools need explicit `min_scope="READ_ONLY"` — tags alone do not
  change the default `WRITE_SAFE` scope (their finding #1, confirmed in our
  `tool_policy` probe).
- `output_type` is not enforced on the model by schema-in-instructions alone;
  MintSentry puts the schema in the user message and validates with pydantic
  on receipt (their finding #4, same behavior in 0.1.24).

## Not tested yet (honest gaps)

- Live `submit_turn` streaming + cancel; live `Handoff` turn; live delegated
  memory run; live provider switch. All four need a live model-backed run
  (GATE 1) — they are the reason the demo runs on a hosted provider, and
  they will be re-probed the moment a hosted key is available.
- Cortensor Portal inference (`cortensor-portal`, `oss-20b`): the endpoint is
  alive (401 without a key), but no key path exists without team coordination
  — see `research/portal-attempts.md`.
