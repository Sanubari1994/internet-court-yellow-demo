// Verdict percentage -> asset amounts conversion.
//
// The GenLayer contract returns `split_buyer_pct`: an INTEGER percentage
// (0-100) of the room funds that go back to the buyer. Yellow allocations
// are ASSET AMOUNTS, not percentages. Passing the percentage through as an
// amount (100 instead of 10 for a full refund of a 10-token room) is the
// bug this module exists to prevent.
//
// Defined precision and rounding:
// - Amounts are quantized to the asset's decimals (yusd: 6).
// - Buyer amount = floor(total * pct / 100) at that precision
//   (rounded DOWN, never up, so the buyer can never receive more than
//   the verdict percentage of the room).
// - Seller amount = total - buyer amount, exactly. The sub-precision
//   remainder therefore goes to the seller and the two allocations
//   always sum to the room total, to the last unit.
import { Decimal } from 'decimal.js';

export interface VerdictAmounts {
  buyer: Decimal;
  seller: Decimal;
  buyerPct: number;
  total: Decimal;
  decimals: number;
}

export function verdictToAmounts(
  buyerPct: number,
  total: Decimal | string,
  decimals = 6,
): VerdictAmounts {
  if (!Number.isInteger(buyerPct) || buyerPct < 0 || buyerPct > 100) {
    throw new Error(`split_buyer_pct must be an integer 0-100, got ${buyerPct}`);
  }
  if (!Number.isInteger(decimals) || decimals < 0 || decimals > 36) {
    throw new Error(`asset decimals must be an integer 0-36, got ${decimals}`);
  }
  const roomTotal = new Decimal(total);
  if (!roomTotal.isFinite() || roomTotal.isNegative()) {
    throw new Error(`room total must be a finite non-negative amount, got ${total}`);
  }
  // The room total itself must be representable at the asset precision,
  // otherwise no allocation pair can both respect the precision and sum
  // to the total.
  if (!roomTotal.equals(roomTotal.toDecimalPlaces(decimals, Decimal.ROUND_DOWN))) {
    throw new Error(
      `room total ${roomTotal.toFixed()} has more precision than the asset (${decimals} decimals)`,
    );
  }
  const buyer = roomTotal
    .times(buyerPct)
    .dividedBy(100)
    .toDecimalPlaces(decimals, Decimal.ROUND_DOWN);
  const seller = roomTotal.minus(buyer);
  if (!buyer.plus(seller).equals(roomTotal)) {
    // Unreachable by construction; kept as a hard invariant check.
    throw new Error(`allocation ${buyer}+${seller} does not preserve room total ${roomTotal}`);
  }
  return { buyer, seller, buyerPct, total: roomTotal, decimals };
}
