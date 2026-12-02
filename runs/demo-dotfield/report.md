# MintSentry audit — `0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c`

**FINAL VERDICT: CAUTION** (score 3/8)

Collected: 2026-12-02T10:56:35Z UTC (2.34s) · chain BSC (56)

## Facts

- Sourcify: match `exact_match` (creation `exact_match`, runtime `exact_match`, verified 2026-11-18T11:31:44Z)
  - https://sourcify.dev/server/v2/contract/56/0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c
- MintRadar: kuning (HTTP 200)
  - https://datt.my/data/kontrak/0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c.json
  - finding [OWNER_UBAH] setBaseURI: The owner can change the rules with setBaseURI().
  - finding [OWNER_UBAH] setDotToken: The owner can change the rules with setDotToken().
  - finding [OWNER_DANA] withdraw: The owner can withdraw funds with withdraw().
  - finding [AGENT_ID] : Agent ID mint: only wallets holding a Binance Agent ID can take part.
- ABI functions: 59
- on-chain `name`: `None`
- on-chain `owner`: `0x85d04d08301a9e9e0efac0b5fa9c874e8f546bd2`
- on-chain `symbol`: `None`
- on-chain `totalMinted`: `2149`

## Privileged functions (modifier-aware)

- `openMint()` — economics — access `owner` — function openMint() external onlyOwner {
- `renounceOwnership()` — ownership — access `owner` — function renounceOwnership() public virtual onlyOwner {
- `setBaseURI()` — metadata — access `owner` — function setBaseURI(string calldata uri) external onlyOwner {
- `setDotToken()` — metadata — access `owner` — function setDotToken(address token) external onlyOwner {
- `transferOwnership()` — ownership — access `owner` — function transferOwnership(address newOwner) public virtual onlyOwner {
- `withdraw()` — dana — access `owner` — function withdraw() external onlyOwner {

## Scoring (deterministic guardrails)

- -1 — MintRadar label kuning (owner controls flagged)
- -1 — privileged economics control: openMint() (owner)
- -1 — privileged metadata control: setBaseURI() (owner)
- -2 — owner-only withdraw-like: withdraw()

## Judge proposal (advisory only)

- no model run (offline mode) — verdict is rules-only

## Evidence

- Sourcify: https://sourcify.dev/server/v2/contract/56/0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c
- MintRadar: https://datt.my/data/kontrak/0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c.json
- Explorer: https://bscscan.com/address/0xffc521d504f20bd7bcd0871b9b39ba9501f5db2c

_MintSentry: the model proposes, the rules decide. Re-check the links above before minting._
