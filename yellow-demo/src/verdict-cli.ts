// CLI wrapper around verdict.ts, used by demo/run_demo.sh (the bridge that
// reads the GenLayer verdict) so the percentage -> amount conversion lives
// in exactly one place.
//
// Usage: tsx src/verdict-cli.ts --buyer-pct=100 --total=10 --decimals=6
// Prints: "<buyerAmount> <sellerAmount>"  (e.g. "10 0")
import { verdictToAmounts } from './verdict.js';

const argv = process.argv.slice(2);
const arg = (name: string) => argv.find((a) => a.startsWith(`--${name}=`))?.split('=')[1];

const pctRaw = arg('buyer-pct');
const total = arg('total');
const decimals = Number(arg('decimals') ?? '6');
if (pctRaw === undefined || total === undefined) {
  console.error('usage: verdict-cli --buyer-pct=<int 0-100> --total=<room amount> [--decimals=6]');
  process.exit(2);
}
const r = verdictToAmounts(Number(pctRaw), total, decimals);
console.log(`${r.buyer.toFixed()} ${r.seller.toFixed()}`);
