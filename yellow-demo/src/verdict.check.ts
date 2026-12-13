// Checks for the verdict percentage -> asset amount conversion.
// Run: npm run check:verdict   (no network, no keys, no Yellow node needed)
//
// Covers the three cases the reviewer asked for on the documented
// 10-token room, plus edge cases: odd splits, sub-unit totals, maximum
// asset precision, invalid percentages, and a full 0-100 sweep proving
// the allocations always sum to the room total exactly.
import { Decimal } from 'decimal.js';
import { verdictToAmounts } from './verdict.js';

let passed = 0;
function check(name: string, pct: number, total: string, decimals: number, wantBuyer: string, wantSeller: string) {
  const r = verdictToAmounts(pct, total, decimals);
  const ok =
    r.buyer.equals(new Decimal(wantBuyer)) &&
    r.seller.equals(new Decimal(wantSeller)) &&
    r.buyer.plus(r.seller).equals(new Decimal(total));
  if (!ok) {
    console.error(`FAIL ${name}: pct=${pct} total=${total} -> buyer=${r.buyer} seller=${r.seller}, want ${wantBuyer}/${wantSeller}`);
    process.exit(1);
  }
  passed++;
  console.log(`ok ${name}: ${pct}% of ${total} -> buyer ${r.buyer.toFixed()} / seller ${r.seller.toFixed()}`);
}
function checkThrows(name: string, fn: () => unknown) {
  try {
    fn();
  } catch {
    passed++;
    console.log(`ok ${name}: rejected as expected`);
    return;
  }
  console.error(`FAIL ${name}: expected an error, got none`);
  process.exit(1);
}

// The three reviewer cases on the documented 10 yusd room (6 decimals).
check('full buyer refund', 100, '10', 6, '10', '0');
check('full seller payment', 0, '10', 6, '0', '10');
check('partial split 70/30', 70, '10', 6, '7', '3');

// Odd splits and precision edges.
check('partial split 33/67', 33, '10', 6, '3.3', '6.7');
check('1% of 10', 1, '10', 6, '0.1', '9.9');
check('33% of 0.000003 (floor, remainder to seller)', 33, '0.000003', 6, '0.000000', '0.000003');
check('67% of 0.000003', 67, '0.000003', 6, '0.000002', '0.000001');
check('50% of 10.000001 (odd last unit to seller)', 50, '10.000001', 6, '5.000000', '5.000001');
check('99% of 123.456789', 99, '123.456789', 6, '122.222221', '1.234568');
check('zero room', 50, '0', 6, '0', '0');
check('18-decimal asset, 33%', 33, '1', 18, '0.33', '0.67');
check('0-decimal asset, 33% of 10', 33, '10', 0, '3', '7');

// Invalid inputs must be rejected, never silently settled.
checkThrows('pct above 100', () => verdictToAmounts(101, '10', 6));
checkThrows('negative pct', () => verdictToAmounts(-1, '10', 6));
checkThrows('fractional pct', () => verdictToAmounts(33.5, '10', 6));
checkThrows('negative total', () => verdictToAmounts(50, '-10', 6));
checkThrows('total beyond asset precision', () => verdictToAmounts(50, '10.0000001', 6));

// Sweep: every integer percentage, several totals; total always preserved
// and buyer share never exceeds the verdict percentage.
for (const total of ['10', '0.000001', '999.999999', '3.141593']) {
  for (let pct = 0; pct <= 100; pct++) {
    const r = verdictToAmounts(pct, total, 6);
    if (!r.buyer.plus(r.seller).equals(new Decimal(total))) {
      console.error(`FAIL sweep: pct=${pct} total=${total} buyer=${r.buyer} seller=${r.seller}`);
      process.exit(1);
    }
    if (r.buyer.greaterThan(new Decimal(total).times(pct).dividedBy(100))) {
      console.error(`FAIL sweep overpay: pct=${pct} total=${total} buyer=${r.buyer}`);
      process.exit(1);
    }
  }
}
passed++;
console.log('ok sweep: pct 0-100 x 4 totals, allocations always sum to the room total, buyer never overpaid');

console.log(`\nALL ${passed} VERDICT CHECKS PASSED`);
