# MintSentry blocks/ probe results

7/8 PASS (0 BLOCKED, 1 DEFERRED, 0 FAIL)

## subagent — PASS

- config already exists (from a previous probe run)
- parent agent constructed: name=probe-parent
- subagent constructed: type=Agent name=probe-fetcher
- subagent is an Agent: True
- timeout_seconds accepted: 120

Construction only (no model run). A live run of the subagent is exercised in GATE 1 with the ollama provider.

## handoff — PASS

- judge agent constructed: name=probe-judge
- handoff constructed: type=Handoff
- handoff target is the judge: True
- handoff name: to-judge

Construction only. A live Handoff turn is exercised in GATE 1 with the ollama provider.

## memory_bundle — PASS

- bundle constructed: type=MemoryBundle
- bundle version: mintsentry-facts/1
- items round-trip: True
- facts address round-trip: True
- metadata round-trip: True

Construction + serialization round-trip only. A live delegated-memory run is exercised in GATE 1.

## tool_policy — PASS

- read-only tool attrs: {'name': 'probe_read', 'dangerous': False, 'min_scope': 'READ_ONLY', 'idempotent': True, 'description': 'read-only probe', 'tags': ()}
- dangerous tool attrs: {'name': 'probe_write', 'dangerous': True, 'min_scope': 'WRITE_SAFE', 'idempotent': False, 'description': 'dangerous write probe', 'tags': ()}
- dangerous flag distinguishes the two: True

The dangerous flag is carried on the tool object. Whether the runtime actually PROMPTS before running it is verified live in GATE 1 (approval_callback path). If the flag is not visible here, the probe reports FAIL and the Publisher must not be trusted on this alone.

## submit_turn — PASS

- submit_turn signature: (self, *, payload: dict[str, object]) -> openminion.services.runtime.ingress.types.RuntimeTurnHandle
- RuntimeTurnHandle importable: True
- run_turn signature: (self, *, payload: dict[str, object], request_id: str | None = None, progress_callback: Optional[Callable[[object], NoneType]] = None, approval_callback: typing.Any | None = None, cancel_event: typing.Any | None = None, trusted_subagent_context: typing.Any | None = None) -> dict[str, object]
- runtime constructed from config: type=APIRuntime

Construction + signature verified. LIVE submit_turn streaming + cancel test is GATE 1 (needs ollama server + model).

## daemon — PASS

- openminiond binary exists: True
- openminion binary exists: True
- config already exists (from a previous probe run)
- daemon /health -> {"status":"ok","ok":true,"timestamp_utc":"2026-12-02T11:01:48.926825+00:00","agent":"openminion","provider":"ollama","default_channel":"console","counts":{"ok":11,"warn":1,"fail":0},"readiness_by_group":{"channels":{"ok":2,"warn":0,"fail":0,"total":2},"config":{"ok":1,"warn":0,"fail":0,"total":1},"p

Foreground openminiond serve became healthy (cold start ~40s on this VM). The `daemon start` wrapper is TOO IMPATIENT for a cold start — that is a wrapper-timeout finding, not a daemon failure. Daemon stopped after the probe.

## http_api — PASS

- config already exists (from a previous probe run)
- api run --help exit=0
- api run flags: --host HOST  Bind host (default: config.gateway.host) --port PORT  Bind port (default: config.gateway.port)
- server responded: GET /health -> HTTP 200

Server started on localhost and answered /health. Full API surface (turn submission over HTTP) is GATE 1.

## provider_switch — DEFERRED

- needs a live provider (ollama server + model) — GATE 1
- planned test: start a Judge run on ollama, switch model/provider mid-run, record whether the run continues or restarts cleanly

Not a failure. Do not mark PASS without a live run.
