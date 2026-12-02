# MintSentry audit — `0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c`

**FINAL VERDICT: SAFE** (score 6/8)

Collected: 2026-12-02T10:56:33Z UTC (5.8s) · chain BSC (56)

## Facts

- Sourcify: match `match` (creation `match`, runtime `match`, verified 2024-08-08T13:04:34Z)
  - https://sourcify.dev/server/v2/contract/56/0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c
- MintRadar: not_checked (HTTP 404)
  - https://datt.my/data/kontrak/0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c.json
- ABI functions: 11
- on-chain `name`: `None`
- on-chain `symbol`: `None`
- on-chain `totalSupply`: `1525654512639035767736061`

## Privileged functions (modifier-aware)

- `withdraw()` — dana — access `user` — funds go to msg.sender (user-facing withdraw)

## Scoring (deterministic guardrails)

- -1 — Sourcify match is 'match', not exact_match
- -1 — MintRadar did not check this contract (HTTP 404 = not checked)

## Judge proposal (advisory only)

- no model run (offline mode) — verdict is rules-only

## Evidence

- Sourcify: https://sourcify.dev/server/v2/contract/56/0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c
- MintRadar: https://datt.my/data/kontrak/0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c.json
- Explorer: https://bscscan.com/address/0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c

_MintSentry: the model proposes, the rules decide. Re-check the links above before minting._
