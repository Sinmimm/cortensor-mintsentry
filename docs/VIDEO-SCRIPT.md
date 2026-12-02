# VIDEO SCRIPT — MintSentry demo (3 minutes, narrated)

Record from a terminal + the report files. On-screen honesty labels are
part of the script — never show offline footage as a live model run.

## 0:00–0:20 — Hook (terminal, repo README on screen)

> "Every day I audit free-mint contracts by hand before minting. MintSentry
> is an OpenMinion agent that does that audit — facts on-chain, verdict
> you can check — in one command."

Show: `https://github.com/Sinmimm/cortensor-mintsentry`.

## 0:20–0:50 — The workflow (diagram / README architecture)

> "Three agents. A Fetcher collects facts — Sourcify verification, MintRadar,
> on-chain prices — with no model at all. A Judge reasons over those facts
> only, and returns a structured verdict. Then deterministic guardrails lock
> the final answer, and a Publisher writes the report only after a human
> approves. The model proposes. The rules decide."

## 0:50–2:10 — Demo loop (record `bash scripts/demo_offline.sh` live)

Run the three fixtures, one by one, showing each verdict line and report:

1. **WBNB — SAFE 6/8.** "Verified on Sourcify. Its `withdraw()` looks
   dangerous by name, but the source proves it sends funds to the caller —
   user-facing, not an owner drain."
2. **DOTFIELD — CAUTION 3/8.** "Verified, but a live owner holds onlyOwner
   `withdraw`, `setBaseURI`, `setDotToken` and `openMint`. Mint with your
   eyes open."
3. **AFLY #63 — REJECT 0/8.** "Unverified on Sourcify. Hard rule H1 —
   unverified means reject, whatever anyone says."

**On-screen label during this whole section (burned in, not just spoken):**
"OFFLINE DEMO — deterministic facts layer only; no live LLM in this run."
Say it aloud too: "This loop runs on frozen facts, no model — the guardrails
and reports are real, the Judge call is not in this footage."

## 2:10–2:40 — The honest part (terminal, `docs/WHAT-WE-LEARNED.md`)

> "What broke? Local inference. On this small VM the 1.5-billion-parameter
> model decodes at a third of a token per second, and the half-billion one
> still needs six minutes for a single Judge call — we measured it. So the
> live demo runs on a hosted free tier — OpenRouter or Groq — with the exact
> same command, one flag different. And the small model's one valid answer
> still got a fact wrong, which is why the rules, not the model, have the
> final word."

## 2:40–3:00 — Close (repo + SUBMISSION.md on screen)

> "MintSentry: facts from the chain, a model that reasons over them, rules
> that decide, and a human in front of anything that writes. Repo and
> submission notes are linked below."

## Shot list / checklist before recording

- [ ] Terminal font large enough to read at 1080p; `scripts/demo_offline.sh`
      runs clean end-to-end (verified 2 Dec 2026, ~2 min for 3 contracts).
- [ ] `runs/demo-*/report.md` open in a second pane for the verdict close-ups.
- [ ] On-screen "OFFLINE DEMO" label visible for the whole demo section.
- [ ] If a hosted key becomes available first: record the live loop instead
      (`--provider openrouter --model nvidia/nemotron-3-ultra-550b-a55b:free`),
      keep the same script, and change the label to "LIVE MODEL RUN —
      provider + model + duration on screen". Do NOT reuse offline footage
      with a live label.
- [ ] Final length 1–5 minutes; export MP4; upload (YouTube unlisted) and
      paste the link into SUBMISSION.md before the PR.
