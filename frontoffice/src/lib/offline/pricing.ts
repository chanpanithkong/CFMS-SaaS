/**
 * The arithmetic of a bill without the server: the same rules as backend/app/services/pricing.py.
 * tests/test_offline_pricing.py runs both on the same bills. No imports here, so that test can run this file directly.
 *
 * Amounts are whole numbers (BigInt), never floats: cents for money, and a fixed scale for prices and rates.
 */
export interface SnapshotOffer {
  code: string;
  amount: string;
  stacking_code: string;
  eligibility: { channels?: string[]; categories?: string[]; min_qty?: number | string; discount_type?: string };
  starts_at: string | null;
  ends_at: string | null;
}

export interface SnapshotCharge {
  charge_type: string;
  rate: string;
  basis: string;
  tax_mode: string;
}

/** One line: the price with its options, as text with up to 4 decimals. */
export interface PricedLine {
  prices: string[];
  quantity: number;
  category: string;
}

export interface Bill {
  subtotal: string;
  discount: string;
  service: string;
  tax: string;
  total: string;
  /** What the guest pays for each line, after its discount. */
  nets: string[];
}

const PRICE = 4;
const RATE = 8;

/** "1.25" as a whole number of 10^-places. */
export function units(text: string | number, places: number): bigint {
  const [, sign, whole, rest = ''] = /^(-?)(\d*)(?:\.(\d*))?$/.exec(String(text)) ?? [];
  if (whole === undefined) throw new Error(`Not a number: ${text}`);
  const value = BigInt(whole + rest.padEnd(places, '0').slice(0, places) || '0');
  return sign ? -value : value;
}

/** Half up, away from zero, as the server rounds. */
function divide(value: bigint, by: bigint): bigint {
  const half = (value < 0n ? -value : value) * 2n + by;
  const result = half / (by * 2n);
  return value < 0n ? -result : result;
}

export function text(cents: bigint): string {
  const abs = (cents < 0n ? -cents : cents).toString().padStart(3, '0');
  return `${cents < 0n ? '-' : ''}${abs.slice(0, -2)}.${abs.slice(-2)}`;
}

const sum = (values: bigint[]) => values.reduce((a, b) => a + b, 0n);
const min = (a: bigint, b: bigint) => (a < b ? a : b);

/** Shares an amount out by weight; the last line that has a value takes the cents that are left. */
function share(total: bigint, weights: bigint[]): bigint[] {
  const all = sum(weights);
  const used = all > 0n ? weights : weights.map(() => 1n);
  const whole = all > 0n ? all : BigInt(weights.length);
  const last = used.findLastIndex((w) => w > 0n);
  let given = 0n;
  const shares = used.map((w, i) => {
    if (i >= last) return 0n;
    const part = (total * w) / whole;
    given += part;
    return part;
  });
  shares[last] = total - given;
  // Lines after the last one with a value are worth nothing and get nothing
  return shares;
}

export function priceBill(lines: PricedLine[], offers: SnapshotOffer[], charges: SnapshotCharge[], channel: string, at: number): Bill {
  const gross = lines.map((l) => divide(sum(l.prices.map((p) => units(p, PRICE))) * BigInt(l.quantity), 100n));
  const subtotal = sum(gross);

  // An EXCLUSIVE offer never combines with another one, the rest add up; the guest gets the better result
  let stacked = 0n;
  let exclusive = -1n;
  for (const offer of offers) {
    if ((offer.starts_at && at < Date.parse(offer.starts_at)) || (offer.ends_at && at >= Date.parse(offer.ends_at))) continue;
    const rules = offer.eligibility ?? {};
    if (rules.channels?.length && !rules.channels.includes(channel)) continue;
    const wanted = (rules.categories ?? []).map((c) => c.toLowerCase());
    const count = lines.reduce((n, l, i) => (gross[i] > 0n && (!wanted.length || wanted.includes(l.category.toLowerCase())) ? n + l.quantity : n), 0);
    if (count < Number(rules.min_qty ?? 1)) continue;
    const amount = units(offer.amount, PRICE);
    const value = rules.discount_type === 'percent' ? divide(subtotal * amount, 1_000_000n) : divide(amount, 100n);
    if (offer.stacking_code === 'EXCLUSIVE') exclusive = exclusive < value ? value : exclusive;
    else stacked += value;
  }
  const discounts = lines.length ? share(min(exclusive >= 0n && exclusive >= stacked ? exclusive : stacked, subtotal), gross) : [];
  const discount = sum(discounts);
  const net = subtotal - discount;

  const one = 10n ** BigInt(RATE);
  const service = sum(charges.filter((c) => c.charge_type === 'service').map((c) => divide(net * units(c.rate, RATE), one)));
  let inside = 0n;
  let onTop = 0n;
  for (const c of charges) {
    if (c.charge_type !== 'tax') continue;
    const basis = ['service_inclusive', 'net_plus_service'].includes(c.basis) ? net + service : net;
    const rate = units(c.rate, RATE);
    if (c.tax_mode === 'inclusive') inside += divide(basis * rate, one + rate);
    else onTop += divide(basis * rate, one);
  }
  return {
    subtotal: text(subtotal),
    discount: text(discount),
    service: text(service),
    tax: text(inside + onTop),
    total: text(net + service + onTop),
    nets: gross.map((g, i) => text(g - discounts[i])),
  };
}
