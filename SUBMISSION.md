# Mission 101 submission — Internet Court × Yellow (DRAFT, ready to paste)

Submit via the Portal in the browser: **Mission 101 → Submit** (route
`/mission/101`). API submission is blocked by reCAPTCHA (same as Mission 104),
so this is pasted by hand.

## Payload

- **contribution_type:** 41 (Projects)
- **mission:** 101
- **title:** Internet Court × Yellow — a settlement-room dispute settled by GenLayer validators
- **notes:** (paste the text below)

## Notes (paste into the submission)

Two AI agents trade inside a Yellow settlement room. The buyer deposits 10
yusd; the seller delivers a 150-word product description off-chain. When the
delivery does not match the brief, either side files a dispute to the
YellowRoomCourt intelligent contract on GenLayer Studio. Independent GenLayer
validators read the brief, the delivery and both sides' evidence in natural
language and return a verdict with a split (buyer_wins / seller_wins / split
+ split_buyer_pct). The demo harness applies that verdict as the room's final
co-signed allocation and closes the room. GenLayer decides the money; Yellow
holds and releases it. Neither side can settle unilaterally (quorum 2/2).

Verified end-to-end on Studio testnet (chain 61999): dispute demo-001 was
judged by validator consensus — verdict buyer_wins, split_buyer_pct 100 —
because the delivery ("These earbuds suck, battery bad.") failed the brief
(150 words, battery life, Bluetooth 5.3). Contract:
0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4, deploy tx
0x4f98ccf9c27dbdfce4b722c9ee192b3e7fde93f047010ed3d1d90f1b4be4eeef.

The Yellow side is implemented with the official @yellow-org/sdk v1
(faucet → home channel → app session → deposit → escrow → verdict split →
close) and is reproducible with `npm run demo` / `./demo/run_demo.sh`.
Note: the Yellow sandbox node returned HTTP 503 during the build window
(2026-12-11), so the live room run is re-attempted automatically and the
recording will be refreshed with the live session data when the node is back.
The GenLayer verdict above is live and verified; nothing in the demo is
simulated on the GenLayer side.

## Evidence items

1. **Public repo** — `REPO_URL_HERE` (create the repo first, see below)
   - Code: `contracts/yellow_room_court.py`, `yellow-demo/` (SDK flow),
     `demo/run_demo.sh` (end-to-end glue), `video/demo-45s.mp4`.
2. **Demo video (45s max)** — `REPO_URL_HERE/blob/main/video/demo-45s.mp4`
   (41s, shows all three logos: Internet Court, GenLayer, Yellow).
3. **Contract on Studio explorer** —
   https://explorer-studio.genlayer.com/address/0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4

## What the user must do (repo is the blocker)

The repo must be public under the user's GitHub (**Sanubari1994**) — Muse has
no GitHub access and will not create a repo under any other account.

Fastest path (5 minutes):
1. On github.com/Sanubari1994, create a new public repo named
   `internet-court-yellow-demo` (no README, no .gitignore — the content is
   ready locally).
2. Upload the prepared content from `~/workspace/genlayer-m101/repo/`
   (README.md, contracts/, yellow-demo/, demo/, video/demo-45s.mp4,
   .gitignore) — via the web UI "uploading an existing file" or
   `git push` from a local clone.
3. Copy the repo URL into the two `REPO_URL_HERE` placeholders above.
4. If the Yellow sandbox is back by then, the live session id / tx from
   `yellow-demo/result.json` and `e2e-result.json` should be added to the
   notes; otherwise submit with the outage note as written.

## Video hosting

The video lives in the repo (`video/demo-45s.mp4`, 41s, 5.5 MB) — no separate
host needed. If the Portal form wants a streamable link instead, post the
video on X from @0xsanubari and use that post URL as evidence item 2.
