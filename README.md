# Internet Court × Yellow — Settlement-Room Dispute Judge

**GenLayer Mission 101 — Internet Court: Partner Demo Lab**

Two AI agents trade inside a [Yellow](https://www.yellow.org/) settlement room.
When they disagree about a delivery, [GenLayer](https://genlayer.com/)'s
[Internet Court](https://internetcourt.org/) decides the money — and only the
verdict decides the final split of the room.

## Status (2026-12-11, honest)

| Piece | Status |
|---|---|
| `YellowRoomCourt` contract on Studio | ✅ Deployed + E2E-verified (dispute demo-001 judged `buyer_wins`, split 100) |
| Yellow sandbox flow (`yellow-demo/`) | ✅ Code complete, follows the official v1 lifecycle example; **live run blocked — the sandbox Nitronode returns HTTP 503** (verified 2026-12-11 15:14–15:25 UTC, node + playground both down). A monitor retries every 15 min until 2026-12-12 23:59 UTC and runs the demo the moment the node is back. |
| Funding (yusd) | ⚠️ The v1 faucet API does not exist (404); the only faucet is inside the sandbox playground UI (also 503). When the node returns, fund the buyer via the playground faucet, then run `./demo/run_demo.sh`. |
| Demo video (41s) | ✅ Built (`video/demo-45s.mp4`, narration included). Shows the real GenLayer verdict + the Yellow flow as implemented. It will be re-rendered with the live Yellow session id once the live run completes. |
| Public repo | ⏳ Content ready here; the repo itself must be created under the user's GitHub (Sanubari1994) — see `SUBMISSION.md`. |
| Portal submission (mission 101) | ⏳ Draft ready in `SUBMISSION.md`; submit in the browser (API is blocked by reCAPTCHA). |

## The idea in one paragraph

A buyer agent hires a seller agent for a small job (in the demo: a 150-word
product description). The buyer deposits the payment (10 ytest.USD) into a
Yellow settlement room shared by both agents. The seller delivers off-chain.
If the buyer says the delivery does not match the brief, either side files a
dispute to the `YellowRoomCourt` intelligent contract on GenLayer Studio,
with the brief, the delivery, and both sides' evidence. Independent GenLayer
validators read the evidence in natural language and return a verdict:

```json
{"verdict": "buyer_wins" | "seller_wins" | "split",
 "split_buyer_pct": 0-100,
 "reasoning": "..."}
```

`split_buyer_pct` is the percentage of the room funds returned to the buyer.
The demo harness reads the verdict and applies it as the room's final
co-signed allocation, then closes the room. **GenLayer decides the money;
Yellow holds and releases it. Neither side can settle unilaterally.**

## Architecture

```
Buyer agent ──┐
              ├─ Yellow settlement room (off-chain, co-signed)
Seller agent ─┘        │ deposit 10 ytest.USD
                       │ dispute? ──► YellowRoomCourt (GenLayer Studio)
                       │                validators judge the evidence
                       │                verdict + split_buyer_pct
                       └─► final allocation = verdict split ──► close room
```

| Piece | Where it lives | What it does |
|---|---|---|
| `contracts/yellow_room_court.py` | GenLayer Studio, chain 61999 | Stores disputes, runs the validator-judged verdict, stores the split |
| `yellow-demo/` | Node.js, `@yellow-org/sdk` v1 | Yellow sandbox: faucet, app session, deposit, operate, close |
| `demo/run_demo.sh` | Shell + GenLayer CLI | Glue: runs the whole flow end-to-end and prints every step |

## Two commands, do not confuse them

- **`yellow-demo/` (`npm run demo`) is the environment-driven Yellow
  helper.** It never reads GenLayer. Its split comes from
  `VERDICT_BUYER` / `VERDICT_SELLER` in `.env`, which are **asset
  amounts** (default 7 / 3 of the 10-token room), not percentages.
- **`demo/run_demo.sh` is the end-to-end bridge.** It is the only
  command that reads the GenLayer verdict: it files and judges the
  dispute, reads `split_buyer_pct` (an integer **percentage**, 0-100),
  converts it to asset amounts, and settles the room with those amounts.

### Verdict percentage -> asset amounts (corrected)

The contract returns a percentage; Yellow allocations are amounts. The
conversion lives in `yellow-demo/src/verdict.ts` and is the single
source of truth used by both the bridge and the settle phase:

- Amounts are quantized to the asset's decimals (`ASSET_DECIMALS`,
  yusd = 6).
- Buyer amount = `floor(roomTotal * split_buyer_pct / 100)` at that
  precision (rounded down, so the buyer never receives more than the
  verdict percentage).
- Seller amount = `roomTotal - buyerAmount`, exactly. The
  sub-precision remainder goes to the seller, so the two allocations
  always sum to the room total to the last unit.
- A 100% buyer verdict on the documented 10-token room settles
  **10 / 0** (previously the bridge passed the percentage through and
  the room rightly rejected 100 / 0).

Checks (no network or keys needed):

```bash
cd yellow-demo && npm install && npm run check:verdict
# full buyer refund 100% of 10 -> 10/0, full seller payment 0% -> 0/10,
# partial 70/30 -> 7/3, odd splits, precision edges, invalid inputs,
# and a 0-100 sweep proving the total is always preserved
```

### Running the bridge from a fresh clone

```bash
git clone https://github.com/Sanubari1994/internet-court-yellow-demo
cd internet-court-yellow-demo/yellow-demo
cp .env.example .env   # disposable buyer/seller keys + addresses
npm install
cd .. && ./demo/run_demo.sh
```

All paths and accounts are configurable via environment variables
(`YELLOW_DIR`, `CONTRACT_DIR`, `COURT_CONTRACT`, `BUYER_CLI_ACCOUNT`,
`GENLAYER_PASS_FILE` / `GENLAYER_CLI_PASSWORD`, `FEES_FILE`,
`ROOM_AMOUNT`, `ASSET_SYMBOL`, `ASSET_DECIMALS`); see the header of
`demo/run_demo.sh`. The buyer CLI account is the disposable Yellow
buyer key imported into the GenLayer CLI and funded with test GEN —
the contract only accepts dispute filings from the room's buyer or
seller. The deployed court defaults to
`0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4` on Studio (chain 61999).


## The contract

`YellowRoomCourt` (Python, GenLayer runner v0.4, pin
`py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`).

- `file_dispute(dispute_id, room_id, buyer, seller, brief, delivery, buyer_claim, seller_evidence, amount)` — only the buyer or the seller of the room can file.
- `judge_dispute(dispute_id)` — runs the judge as a nondeterministic call with a **custom validator**: the validator independently re-runs the same judge prompt; the two runs must agree on **both** money-deciding fields (identical `verdict`, `split_buyer_pct` within 10 points). The stored split is the leader's value, accepted only inside that agreed band.
- `get_dispute(dispute_id)` / `get_verdict(dispute_id)` — read-only views.

Deployed on Studio testnet (chain 61999):

- **Contract:** `0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4`
- **Deploy tx:** `0x4f98ccf9c27dbdfce4b722c9ee192b3e7fde93f047010ed3d1d90f1b4be4eeef`
- **Explorer:** https://explorer-studio.genlayer.com/address/0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4

## Verified end-to-end run (2026-12-11)

Dispute `demo-001` (test data, not the demo room):

- Brief: 150-word product description for wireless earbuds, friendly tone, must mention battery life and Bluetooth 5.3.
- Delivery: *"These earbuds suck, battery bad."*
- Verdict: **`buyer_wins`, `split_buyer_pct: 100`** — validators agreed the delivery failed the brief.
- Reasoning: *"The delivery failed to meet the brief's requirements of a 150-word product description mentioning battery life and Bluetooth 5.3, instead providing an unrelated short opinion."*

## Run it yourself

### 1. The contract

```bash
npm install -g genlayer            # CLI 0.40.3+
genlayer network set studionet
genlayer account create --name demo
genlayer deploy --contract contracts/yellow_room_court.py --fees "$(genlayer estimate-fees --json)"
```

### 2. The Yellow room (sandbox, no real funds)

```bash
cd yellow-demo
npm install
cp .env.example .env   # disposable buyer/seller keys are generated on first run
npm run demo           # faucet -> session -> deposit -> dispute -> verdict -> close
```

### 3. The full demo

```bash
./demo/run_demo.sh     # Yellow room + GenLayer dispute + verdict + final split
```

## Reproducibility

Everything runs on public test infrastructure: GenLayer Studio testnet
(chain 61999, no funding needed — fees are quoted per transaction) and the
Yellow sandbox node (`wss://nitronode-sandbox.yellow.org/v1/ws`, test
`ytest.USD` from the sandbox faucet). No mainnet, no real funds.

## Submission

GenLayer Portal Mission 101 — *Internet Court: Partner Demo Lab*,
contribution type Projects. Demo video (45s): `video/demo-45s.mp4`.

## License

MIT.
