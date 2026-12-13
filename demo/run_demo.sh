#!/usr/bin/env bash
# End-to-end BRIDGE for GenLayer Mission 101 (Internet Court x Yellow).
#
# This is the command that actually reads the GenLayer verdict. The
# Yellow helper it calls (yellow-demo/, `npm run demo`) is purely
# environment-driven and never talks to GenLayer.
#
#   1. Yellow --phase=setup : create the settlement room, buyer deposits
#      ROOM_AMOUNT, escrow ROOM_AMOUNT/0. The session stays OPEN.
#   2. GenLayer dispute     : file a dispute against that room on the
#      YellowRoomCourt contract (Studio testnet), judge it, read the
#      verdict. The contract returns split_buyer_pct, an integer
#      PERCENTAGE (0-100) of the room funds returned to the buyer.
#   3. Convert + settle     : convert that percentage into ASSET AMOUNTS
#      (yellow-demo/src/verdict.ts: floor at the asset's decimals,
#      remainder to the seller, allocations sum to the room total
#      exactly), then Yellow --phase=settle applies those amounts as
#      the room's final co-signed allocation and closes it.
#      A 100% buyer verdict on a 10-token room settles 10/0, never 100/0.
#
# Everything is configurable via environment; defaults run from a fresh
# clone of this repository:
#   YELLOW_DIR          Yellow helper dir      (default: ../yellow-demo)
#   CONTRACT_DIR        dir to run genlayer CLI from (default: ../contracts)
#   COURT_CONTRACT      deployed YellowRoomCourt address
#                       (default: 0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4)
#   BUYER_CLI_ACCOUNT   genlayer CLI account of the room buyer; the
#                       contract only accepts filings from buyer or seller
#                       (default: m101-yellow-buyer)
#   AGENT_CLI_ACCOUNT   CLI account to switch back to afterwards (optional)
#   GENLAYER_PASS_FILE  file holding the CLI account password
#                       (default: ~/.genlayer-portal/cli-password;
#                        or set GENLAYER_CLI_PASSWORD directly)
#   FEES_FILE           genlayer fee preset JSON
#                       (default: /tmp/gl_fees.json; create with:
#                        genlayer estimate-fees --json > /tmp/gl_fees.json)
#   ROOM_AMOUNT         room size in asset units (default: 10; must match
#                       APP_SESSION_AMOUNT in yellow-demo/.env)
#   ASSET_SYMBOL        asset symbol for the dispute record (default: yusd)
#   ASSET_DECIMALS      asset precision for the conversion (default: 6)
#
# Buyer account setup: create/import the disposable Yellow buyer key in
# the GenLayer CLI under BUYER_CLI_ACCOUNT and fund it with test GEN
# (Studio faucet), e.g.:
#   genlayer account import --name m101-yellow-buyer   # disposable key only
# The same key goes in yellow-demo/.env as BUYER_PRIVATE_KEY, with
# BUYER_ADDRESS / SELLER_ADDRESS set to the two room participants.
#
# Requires: Yellow sandbox node up, buyer funded with >= ROOM_AMOUNT
# (playground faucet), genlayer CLI, Studio test GEN.
# Everything is testnet/sandbox. No mainnet, no real funds.
#
# Usage: ./run_demo.sh [dispute-id]
# Output: e2e-result.json in this directory + updates yellow-demo/result.json
set -u
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$SCRIPT_DIR"

DISPUTE_ID="${1:-e2e-$(date +%Y%m%d-%H%M)}"
YELLOW_DIR="${YELLOW_DIR:-$REPO_DIR/yellow-demo}"
CONTRACT_DIR="${CONTRACT_DIR:-$REPO_DIR/contracts}"
CONTRACT="${COURT_CONTRACT:-0x1d72B2A04E01356ab9A5d956BCf375674EcAD0F4}"
BUYER_CLI_ACCOUNT="${BUYER_CLI_ACCOUNT:-m101-yellow-buyer}"
AGENT_CLI_ACCOUNT="${AGENT_CLI_ACCOUNT:-}"
GENLAYER_PASS_FILE="${GENLAYER_PASS_FILE:-$HOME/.genlayer-portal/cli-password}"
FEES_FILE="${FEES_FILE:-/tmp/gl_fees.json}"
ROOM_AMOUNT="${ROOM_AMOUNT:-10}"
ASSET_SYMBOL="${ASSET_SYMBOL:-yusd}"
ASSET_DECIMALS="${ASSET_DECIMALS:-6}"

log() { echo "[$(date -u +%H:%M:%SZ)] $*"; }
fail() { echo "FATAL: $*" >&2; exit 1; }

# --- fee preset (full JSON; per-method estimate-fees fails on sender-checked methods)
[ -f "$FEES_FILE" ] || fail "no fee preset at $FEES_FILE — run: genlayer estimate-fees --json > $FEES_FILE"
FEES_JSON="$(cat "$FEES_FILE")"
[ -d "$YELLOW_DIR" ] || fail "yellow-demo dir missing: $YELLOW_DIR (set YELLOW_DIR)"
[ -f "$YELLOW_DIR/.env" ] || fail "missing $YELLOW_DIR/.env — copy yellow-demo/.env.example and fill in disposable keys"

# --- 1. Yellow setup phase
log "== 1. Yellow room setup (deposit $ROOM_AMOUNT $ASSET_SYMBOL, escrow $ROOM_AMOUNT/0) =="
cd "$YELLOW_DIR" || fail "cannot cd to $YELLOW_DIR"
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
[ -n "$BUYER" ] && [ -n "$SELLER" ] || fail "BUYER_ADDRESS/SELLER_ADDRESS missing in $YELLOW_DIR/.env"
cd "$CONTRACT_DIR" || fail "contract dir missing: $CONTRACT_DIR (set CONTRACT_DIR)"

PW="${GENLAYER_CLI_PASSWORD:-}"
[ -n "$PW" ] || { [ -f "$GENLAYER_PASS_FILE" ] && PW="$(cat "$GENLAYER_PASS_FILE")"; }
[ -n "$PW" ] || fail "no CLI password: set GENLAYER_CLI_PASSWORD or GENLAYER_PASS_FILE"
genlayer account use "$BUYER_CLI_ACCOUNT" >/dev/null 2>&1 || fail "cannot switch CLI account to $BUYER_CLI_ACCOUNT"
log "filing dispute $DISPUTE_ID (as buyer $BUYER) ..."
echo "$PW" | genlayer write "$CONTRACT" file_dispute --args \
  "$DISPUTE_ID" "$APP_SESSION_ID" "$BUYER" "$SELLER" "$BRIEF" "$DELIVERY" "$CLAIM" "$EVIDENCE" "$ROOM_AMOUNT $ASSET_SYMBOL" \
  --fees "$FEES_JSON" || fail "file_dispute failed"
log "judging dispute ..."
echo "$PW" | genlayer write "$CONTRACT" judge_dispute --args "$DISPUTE_ID" \
  --fees "$FEES_JSON" || fail "judge_dispute failed"
[ -n "$AGENT_CLI_ACCOUNT" ] && genlayer account use "$AGENT_CLI_ACCOUNT" >/dev/null 2>&1 || true
# get_verdict prints a JS-style object (not strict JSON) — parse with regex
VERDICT_OUT="$(genlayer call "$CONTRACT" get_verdict --args "$DISPUTE_ID" 2>/dev/null)"
log "verdict raw: $VERDICT_OUT"
SPLIT_PCT="$(echo "$VERDICT_OUT" | grep -oE "split_buyer_pct: [0-9]+" | grep -oE "[0-9]+")"
VERDICT_NAME="$(echo "$VERDICT_OUT" | grep -oE "verdict: '[a-z_]+'" | grep -oE "'[a-z_]+'" | tr -d "'")"
[ -n "$SPLIT_PCT" ] || fail "could not read split_buyer_pct from verdict"

# --- 3. Convert the verdict PERCENTAGE to asset AMOUNTS, then settle
# Single source of truth: yellow-demo/src/verdict.ts (floor at asset
# precision, remainder to seller, total preserved exactly).
cd "$YELLOW_DIR" || fail "cannot cd to $YELLOW_DIR"
read -r BUYER_AMOUNT SELLER_AMOUNT <<EOF
$(npx tsx src/verdict-cli.ts --buyer-pct="$SPLIT_PCT" --total="$ROOM_AMOUNT" --decimals="$ASSET_DECIMALS")
EOF
[ -n "${BUYER_AMOUNT:-}" ] && [ -n "${SELLER_AMOUNT:-}" ] || fail "verdict conversion failed for pct=$SPLIT_PCT total=$ROOM_AMOUNT"
log "verdict: $VERDICT_NAME — buyer $SPLIT_PCT% of $ROOM_AMOUNT $ASSET_SYMBOL = buyer $BUYER_AMOUNT / seller $SELLER_AMOUNT $ASSET_SYMBOL"

log "== 3. Yellow settle with converted verdict amounts ($BUYER_AMOUNT/$SELLER_AMOUNT) =="
npm run demo:settle -- --buyer-pct="$SPLIT_PCT" || fail "yellow settle phase failed"

# --- record
cd "$SCRIPT_DIR"
python3 - "$DISPUTE_ID" "$APP_SESSION_ID" "$VERDICT_NAME" "$SPLIT_PCT" "$ROOM_AMOUNT" "$BUYER_AMOUNT" "$SELLER_AMOUNT" "$CONTRACT" <<'PYEOF'
import json, sys, datetime
dispute_id, app_session_id, verdict_name, split_pct, total, buyer_amt, seller_amt, contract = sys.argv[1:9]
rec = {
    "demo": "genlayer-mission-101 e2e: yellow room + genlayer verdict",
    "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "disputeId": dispute_id,
    "appSessionId": app_session_id,
    "contract": contract,
    "verdict": verdict_name,
    "splitBuyerPct": int(split_pct),
    "roomTotal": total,
    "buyerAmount": buyer_amt,
    "sellerAmount": seller_amt,
    "yellowResult": "yellow-demo/result.json",
}
with open("e2e-result.json", "w") as f:
    json.dump(rec, f, indent=2)
print(json.dumps(rec, indent=2))
PYEOF
log "E2E COMPLETE — see e2e-result.json"
