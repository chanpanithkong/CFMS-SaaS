"""
The arithmetic of a bill, without a database: discounts, offers, service charge and tax.

An order at the till is priced with what is published now (pos_engine.recalculate_check). A sale made without internet is
priced with the snapshot its tablet had (offline.py). Both use this one function. The tablet has the same rules in
frontoffice/src/lib/offline/pricing.ts; tests/test_offline_pricing.py compares the two.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import ROUND_FLOOR, Decimal
from typing import Any

from app.services.common import q_money

ZERO = Decimal("0.00")


@dataclass
class BillLine:
    gross: Decimal
    quantity: Decimal
    category: str | None
    # Approved discounts and complimentary items; never more than the gross amount
    own_discount: Decimal = ZERO


@dataclass
class OfferRule:
    code: str
    amount: Decimal
    stacking_code: str
    eligibility: dict[str, Any]
    starts_at: datetime | None
    ends_at: datetime | None


@dataclass
class ChargeRule:
    charge_type: str
    rate: Decimal
    basis: str
    tax_mode: str


@dataclass
class Bill:
    subtotal: Decimal
    discount: Decimal
    service: Decimal
    exclusive_tax: Decimal
    inclusive_tax: Decimal
    line_discounts: list[Decimal]
    offers: list[str] = field(default_factory=list)

    @property
    def discounted_net(self) -> Decimal:
        return q_money(self.subtotal - self.discount)

    @property
    def tax(self) -> Decimal:
        return q_money(self.exclusive_tax + self.inclusive_tax)

    @property
    def total(self) -> Decimal:
        return q_money(self.discounted_net + self.service + self.exclusive_tax)


def _utc(value: datetime | None) -> datetime | None:
    return value if value is None or value.tzinfo else value.replace(tzinfo=timezone.utc)


def distribute_exact_minor_units(total_amount: Decimal, weights: list[Decimal]) -> list[Decimal]:
    """
    FR-058 / FR-059 / NFR-31 / TS-074:
    Distribute total_amount across items/children proportionally without losing a single $0.01 minor unit.
    Example: $10.00 across [1, 1, 1] -> [3.33, 3.33, 3.34]; $1.00 across [1, 1, 1] -> [0.33, 0.33, 0.34].
    """
    n = len(weights)
    if n == 0:
        return []
    target = q_money(total_amount, "0.01")
    total_w = sum(weights, Decimal("0"))
    if total_w <= Decimal("0"):
        weights = [Decimal("1") for _ in range(n)]
        total_w = Decimal(n)

    shares: list[Decimal] = []
    allocated = Decimal("0.00")
    # The last share with a weight takes the remainder, so a zero-value share never receives a stray cent.
    last_idx = max(i for i in range(n) if weights[i] > Decimal("0"))
    for idx in range(n):
        if idx == last_idx:
            shares.append(q_money(target - allocated, "0.01"))
        else:
            raw_share = (target * weights[idx] / total_w).quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
            shares.append(raw_share)
            allocated += raw_share
    return shares


def _promotion(lines: list[BillLine], left: list[Decimal], subtotal: Decimal, offers: list[OfferRule], channel: str, at: datetime) -> tuple[Decimal, list[str]]:
    """FR-021, FR-022: an EXCLUSIVE offer never combines with another one, the rest add up; the guest gets the better result."""
    stackable: list[tuple[str, Decimal]] = []
    exclusive: list[tuple[str, Decimal]] = []
    for off in offers:
        starts, ends = _utc(off.starts_at), _utc(off.ends_at)
        # Half-open window [starts_at, ends_at): excluded when at >= ends_at (AC-022)
        if (starts and at < starts) or (ends and at >= ends):
            continue
        rules = off.eligibility or {}
        if rules.get("channels") and channel not in rules["channels"]:
            continue
        categories = [c.lower() for c in rules.get("categories", [])]
        units = sum((ln.quantity for ln, rest in zip(lines, left) if rest > 0 and (not categories or (ln.category is not None and ln.category.lower() in categories))), Decimal("0"))
        if units < Decimal(str(rules.get("min_qty", 1))):
            continue
        amount = q_money(off.amount)
        if rules.get("discount_type") == "percent":
            amount = q_money((subtotal - sum((ln.own_discount for ln in lines), ZERO)) * off.amount / Decimal("100"))
        (exclusive if off.stacking_code == "EXCLUSIVE" else stackable).append((off.code, amount))
    discount, codes = sum((a for _, a in stackable), ZERO), [c for c, _ in stackable]
    if exclusive:
        best_code, best = max(exclusive, key=lambda o: o[1])
        if best >= discount:
            discount, codes = best, [best_code]
    return discount, codes


def price_bill(lines: list[BillLine], offers: list[OfferRule], charges: list[ChargeRule], channel: str, at: datetime) -> Bill:
    """`offers` in the order of their amount, the highest first."""
    subtotal = sum((ln.gross for ln in lines), ZERO)
    left = [max(ZERO, ln.gross - ln.own_discount) for ln in lines]
    promotion, codes = _promotion(lines, left, subtotal, offers, channel, at)
    shares = distribute_exact_minor_units(min(promotion, sum(left, ZERO)), left)
    discounts = [q_money(ln.own_discount + share) for ln, share in zip(lines, shares)]
    bill = Bill(subtotal, sum(discounts, ZERO), ZERO, ZERO, ZERO, discounts, codes)

    # FR-023, FR-024, TS-076
    net = bill.discounted_net
    for ch in charges:
        if ch.charge_type == "service":
            bill.service += q_money(net * ch.rate)
    for ch in charges:
        if ch.charge_type == "tax":
            basis = net + bill.service if ch.basis in {"service_inclusive", "net_plus_service"} else net
            if ch.tax_mode == "inclusive":
                # FR-024 / AC-024: $11.00 inclusive at 10% -> $10.00 net + $1.00 tax
                bill.inclusive_tax += q_money(basis - basis / (Decimal("1") + ch.rate))
            else:
                bill.exclusive_tax += q_money(basis * ch.rate)
    return bill
