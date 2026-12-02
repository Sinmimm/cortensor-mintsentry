# Portal access attempts — Cortensor Portal (`CORTENSOR_API_KEY`)

Date: 2 Dec 2026 (Stage 2). Question: how does a hackathon builder obtain
a `CORTENSOR_API_KEY` for the OpenMinion `cortensor-portal` provider
(`https://api.cortensor.app/v1`, model `oss-20b`)?

## What is verified

1. **The hosted Portal is alive.** `GET https://api.cortensor.app/v1/models`
   without an Authorization header → **HTTP 401 in ~1–3 s**:
   `{"error":{"message":"Bearer <redacted> key is required.","type":"authentication_error","code":"missing_api_key"}}`
   (probed 2 Dec, twice). `GET https://api.cortensor.app/` → 404.
   The service answers fast; only the key is missing.
2. **The SDK already wires it.** `openminion==0.1.24`:
   `cortensor-portal`, `base_url=https://api.cortensor.app/v1`,
   `credential_env=CORTENSOR_API_KEY`, recommended model `oss-20b`,
   `requires_credential=true`.
3. **The official docs do NOT explain how to get a key.** The OpenMinion
   providers page (read 2 Dec 2026) lists Cortensor Portal as an
   "experimental" provider — "Portal remains experimental while its hosted
   service is slow or unavailable. Choose another configured provider when
   you need a reliable hosted baseline." — and gives no signup link. The
   Cortensor example config in the same page uses the *local router*
   (`http://127.0.0.1:8080/api/v2/completions`), not the Portal.
4. **The hackathon page does NOT explain how to get a key either.**
   https://dorahacks.io/hackathon/2418/detail says: "Portal gives builders a
   hosted path to Cortensor-backed inference. **Portal is optional for
   qualification** while access and capacity are limited." / "Gemma4 testing
   requires coordination with the hackathon team" / "Join the Cortensor
   Discord for announcements, questions, and access coordination." /
   "Participants without access will not be penalized." No signup URL, no
   key-issuing page, no email contact is listed. ("Portal and Gemma4 access
   coordination: TBD".)
5. **Web search finds no public signup page.** Searches on 2 Dec 2026 for
   "Cortensor Portal API key signup", "CORTENSOR_API_KEY how to get", and
   "cortensor.network developers API" return only unrelated products
   (Corti, Cortex, CortexDB) plus the OpenMinion docs and the Go-Live Gate
   article. The Go-Live Gate author also only writes that their project "is
   set up for the Cortensor Portal with one command
   (`setup --provider cortensor-portal`)" — setup, not key issuance.
6. **The Cortensor docs v2 hackathon page** (docs-v2.cortensor.network,
   read 2 Dec 2026) describes integration patterns and a submission
   checklist, but contains no Portal signup or key instructions.

## Conclusion

**There is no self-serve path to a `CORTENSOR_API_KEY` that a builder can
complete alone.** The only documented route is coordination with the
hackathon team via the Cortensor Discord — which needs a human (the user)
to join Discord and ask. No account was created, no key was requested or
obtained, and no key from any other source was used.

## Exact steps still needed from the user (if Portal is wanted)

1. Join the Cortensor Discord (link on the hackathon page) and ask the
   hackathon team for Portal access / a `CORTENSOR_API_KEY` for Hackathon #5.
2. If a key is issued, save it to the environment only
   (e.g. a mode-600 file outside the repo, `export CORTENSOR_API_KEY=...`),
   never in chat or in the repo.
3. Then run one live turn with no code change:
   `python -m mintsentry.cli <address> --provider cortensor-portal --model oss-20b ...`
   and re-run the deferred `provider_switch` probe.

Until then the demo runs on a hosted free-tier provider (OpenRouter or
Groq), which the hackathon explicitly allows and which the code already
supports with the same flags.
