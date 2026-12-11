#!/usr/bin/env bash
# End-to-end demo glue for GenLayer Mission 101 (Internet Court x Yellow).
#
#   1. Yellow --phase=setup : create the settlement room, buyer deposits
#      10 yusd, escrow 10/0. The session stays OPEN.
#   2. GenLayer dispute     : file a dispute against that room on the
#      YellowRoomCourt contract (Studio testnet), judge it, read the verdict.
#      Filed BY the buyer (contract sender check) using the CLI account
#      m101-yellow-buyer (disposable Yellow buyer key, funded with 1 test GEN).
#   3. Yellow --phase=settle: apply the REAL GenLayer verdict split to the
#      room and close it. The verdict — not a hardcoded number — decides.
#
# Requires: Yellow sandbox node up, buyer funded with >= 10 yusd (playground
# faucet), genlayer CLI with the m101-agent + m101-yellow-buyer accounts,
# Studio test GEN. Everything is testnet/sandbox. No mainnet, no real funds.
#
# Usage: ./run_demo.sh [dispute-id]
# Output: e2e-result.json in this directory + updates yellow-demo/result.json
set -u
cd "$(dirname "$0")"

DISPUTE_ID="${1:-e2e-$(date +%Y%m%d-%H%M)}"
YELLOW_DIR="$HOME/workspace/genlayer-m101/yellow-demo"
CONTRACT="0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4"
GENLAYER_PASS_FILE="$HOME/.genlayer-portal/cli-password"

log() { echo "[$(date -u +%H:%M:%SZ)] $*"; }
fail() { echo "FATAL: $*" >&2; exit 1; }

# --- fee preset (full JSON; per-method estimate-fees fails on sender-checked methods)
[ -f /tmp/gl_fees.json ] || fail "no fee preset at /tmp/gl_fees.json — run: genlayer estimate-fees --json > /tmp/gl_fees.json"
FEES_JSON="$(cat /tmp/gl_fees.json)"

# --- 1. Yellow setup phase
log "== 1. Yellow room setup (deposit 10 yusd, escrow 10/0) =="
cd "$YELLOW_DIR" || fail "yellow-demo dir missing"
npm run demo:setup || fail "yellow setup phase failed — see yellow-demo/result.json"
APP_SESSION_ID="$(python3 -c "import json; print(json.load(open('result.json'))['appSessionId'])")"
[ -n "$APP_SESSION_ID" ] || fail "no appSessionId in result.json"
log "room (appSessionId): $APP_SESSION_ID"

# --- 2. GenLayer dispute + verdict
log "== 2. GenLayer dispute on YellowRoomCourt =="
BRIEF="Write a 150-word product description for wireless earbuds. Friendly tone. Must mention battery life and Bluetooth 5.3."
DELIVERY="These earbuds suck, battery bad."
CLAIM="Delivery does not match the brief: far below 150 words, no battery life, no Bluetooth 5.3."
EVIDENCE="Seller delivered a 6-word opinion instead of the agreed 150-word product description."
# buyer/seller addresses from the Yellow .env (disposable wallets)
BUYER="$(grep '^BUYER_ADDRESS=' .env | cut -d= -f2)"
SELLER="$(grep '^SELLER_ADDRESS=' .env | cut -d= -f2)"
cd "$HOME/workspace/genlayer-m101/contract" || fail "contract dir missing"

PW="$(cat "$GENLAYER_PASS_FILE")"
genlayer account use m101-yellow-buyer >/dev/null 2>&1 || fail "cannot switch CLI account to m101-yellow-buyer"
log "filing dispute $DISPUTE_ID (as buyer $BUYER) ..."
echo "$PW" | genlayer write "$CONTRACT" file_dispute --args \
  "$DISPUTE_ID" "$APP_SESSION_ID" "$BUYER" "$SELLER" "$BRIEF" "$DELIVERY" "$CLAIM" "$EVIDENCE" "10 yusd" \
  --fees "$FEES_JSON" || fail "file_dispute failed"
log "judging dispute ..."
echo "$PW" | genlayer write "$CONTRACT" judge_dispute --args "$DISPUTE_ID" \
  --fees "$FEES_JSON" || fail "judge_dispute failed"
genlayer account use m101-agent >/dev/null 2>&1 || true
# get_verdict prints a JS-style object (not strict JSON) — parse with regex
VERDICT_OUT="$(genlayer call "$CONTRACT" get_verdict --args "$DISPUTE_ID" 2>/dev/null)"
log "verdict raw: $VERDICT_OUT"
SPLIT="$(echo "$VERDICT_OUT" | grep -oE "split_buyer_pct: [0-9]+" | grep -oE "[0-9]+")"
VERDICT_NAME="$(echo "$VERDICT_OUT" | grep -oE "verdict: '[a-z_]+'" | grep -oE "'[a-z_]+'" | tr -d "'")"
[ -n "$SPLIT" ] || fail "could not read split_buyer_pct from verdict"
SELLER_SPLIT=$((100 - SPLIT))
log "verdict: $VERDICT_NAME — split buyer $SPLIT / seller $SELLER_SPLIT"

# --- 3. Yellow settle phase with the REAL verdict
log "== 3. Yellow settle with real verdict ($SPLIT/$SELLER_SPLIT) =="
cd "$YELLOW_DIR" || fail "yellow-demo dir missing"
npm run demo:settle -- --buyer="$SPLIT" --seller="$SELLER_SPLIT" || fail "yellow settle phase failed"

# --- record
python3 - "$DISPUTE_ID" "$APP_SESSION_ID" "$VERDICT_NAME" "$SPLIT" <<'PYEOF'
import json, sys, datetime
dispute_id, app_session_id, verdict_name, split = sys.argv[1:5]
rec = {
    "demo": "genlayer-mission-101 e2e: yellow room + genlayer verdict",
    "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "disputeId": dispute_id,
    "appSessionId": app_session_id,
    "contract": "0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4",
    "verdict": verdict_name,
    "splitBuyerPct": int(split),
    "splitSellerPct": 100 - int(split),
    "yellowResult": "yellow-demo/result.json",
}
with open("e2e-result.json", "w") as f:
    json.dump(rec, f, indent=2)
print(json.dumps(rec, indent=2))
PYEOF
cp e2e-result.json "$HOME/workspace/genlayer-m101/e2e-result.json" 2>/dev/null || true
log "E2E COMPLETE — see e2e-result.json"
