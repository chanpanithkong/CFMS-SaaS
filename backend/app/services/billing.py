"""
M19: what a company pays the operator. Everything here runs on the control plane; a company has only the right to read.

Renewal = base price + extra outlets + extras, then tax once on the sum (BR-SUB-02). A larger plan counts at once and costs
the difference for the days that are left; a smaller one waits for the end of the period (BR-SUB-03). A payment counts only
when a billing officer or the provider's signature confirms it (BR-SUB-04). An issued invoice is never edited (BR-SUB-06).
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.tenancy import enter_tenant, leave_tenant, utc
from app.models.iam_mnu_prc import Notification, Outlet, Tenant
from app.models.platform import (
    Addon, BillingProfile, CreditNote, DunningEvent, LifecycleEvent, Plan, PlatformInvoice, PlatformInvoiceLine, PlatformNumber, PlatformPayment, PlatformUser, Subscription, SubscriptionAddon,
)
from app.services.common import q_money
from app.services.company import change_status
from app.services.entitlements import LIMITS, limits_with, owners, used_places
from app.services.platform_audit import record_platform_event

logger = logging.getLogger("cfms.billing")

METHODS = ("bank_transfer", "khqr", "card")
CYCLES = ("monthly", "annual")
# A year costs ten monthly prices. The plan itself has its own yearly price
MONTHS_IN_PRICE = {"monthly": 1, "annual": 10}
MONTHS = {"monthly": 1, "annual": 12}
OPEN = ("issued", "partially_paid", "overdue")
# The draft of the next invoice is ready so many days before the period begins. A billing officer can issue it early
DRAFT_DAYS = 7
CREDIT_REASONS = ("service_credit", "billing_error", "goodwill")
ZERO = Decimal("0.00")


def billing_day(now: datetime) -> date:
    """All dates of invoices are those of the operator, whatever the time zone of the company."""
    return now.astimezone(ZoneInfo(settings.DEFAULT_ZONE)).date()


def next_period(start: date, cycle: str, day: int = 0) -> date:
    """The first day after a period. `day` keeps the 31st: 31 January, 28 February, 31 March."""
    year, month = divmod(start.year * 12 + start.month - 1 + MONTHS[cycle], 12)
    return date(year, month + 1, min(day or start.day, monthrange(year, month + 1)[1]))


async def lock_subscription(db: AsyncSession, tenant_id: uuid.UUID) -> Subscription:
    """Everything about the money of one company happens one after the other."""
    await enter_tenant(db, tenant_id)
    row = (await db.execute(select(Subscription).where(Subscription.tenant_id == tenant_id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "This company has no subscription.")
    return row


async def _tenant(db: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    return (await db.execute(select(Tenant).where(Tenant.id == tenant_id).with_for_update().execution_options(populate_existing=True))).scalar_one()


async def _plan(db: AsyncSession, plan_id: uuid.UUID) -> Plan:
    return (await db.execute(select(Plan).where(Plan.id == plan_id))).scalar_one()


async def number(db: AsyncSession, kind: str, day: date) -> str:
    """INV-2027-000042: one series for all companies, without gaps between committed documents."""
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    stmt = dialect.insert(PlatformNumber).values(series=f"{kind}-{day.year}", last_value=1)
    value = (await db.execute(stmt.on_conflict_do_update(index_elements=["series"], set_={"last_value": PlatformNumber.last_value + 1}).returning(PlatformNumber.last_value))).scalar_one()
    return f"{kind}-{day.year}-{value:06d}"


async def tell_owner(db: AsyncSession, tenant_id: uuid.UUID, title: str, message: str, severity: str = "info", href: str = "/subscription/invoices") -> int:
    people = await owners(db, tenant_id)
    for user_id in people:
        db.add(Notification(tenant_id=tenant_id, user_id=user_id, severity=severity, category="billing", title=title[:200], message=message, href=href))
    return len(people)


# ─── Prices ────────────────────────────────────────────────────────────────

@dataclass
class Line:
    description: str
    quantity: Decimal
    unit_price: Decimal
    total: Decimal


@dataclass
class Amounts:
    lines: list[Line]
    subtotal: Decimal
    tax_rate: Decimal
    tax: Decimal
    total: Decimal


def add_up(lines: list[Line], tax_rate: Decimal | None = None) -> Amounts:
    """Each line to the cent, then the sum, then tax once on the sum."""
    rate = settings.SUBSCRIPTION_TAX_RATE if tax_rate is None else tax_rate
    subtotal = sum((line.total for line in lines), ZERO)
    tax = q_money(subtotal * rate)
    return Amounts(lines, subtotal, rate, tax, subtotal + tax)


def plan_price(plan: Plan, cycle: str, outlets: int) -> Decimal:
    """Base price and extra outlets for one period, without the extras."""
    base = plan.monthly_price if cycle == "monthly" else plan.annual_price
    return base + max(0, outlets - plan.included_outlets) * plan.extra_outlet_price * MONTHS_IN_PRICE[cycle]


def by_quotation(plan: Plan) -> bool:
    return plan.monthly_price == 0 and plan.annual_price == 0


async def period_lines(db: AsyncSession, tenant_id: uuid.UUID, plan: Plan, cycle: str, outlets: int) -> list[Line]:
    """The lines of one full period: plan, extra outlets, and one line for each kind of extra (AC-154, AC-157)."""
    base, each = (plan.monthly_price if cycle == "monthly" else plan.annual_price), plan.extra_outlet_price * MONTHS_IN_PRICE[cycle]
    lines = [] if by_quotation(plan) else [Line(f"{plan.code.title()} plan, {cycle}", Decimal(1), base, q_money(base))]
    extra = 0 if by_quotation(plan) else max(0, outlets - plan.included_outlets)
    if extra and each:
        lines.append(Line("Extra outlets", Decimal(extra), each, q_money(each * extra)))
    bought = await db.execute(
        select(SubscriptionAddon, Addon).join(Addon, Addon.id == SubscriptionAddon.addon_id).where(SubscriptionAddon.tenant_id == tenant_id, SubscriptionAddon.ended_at.is_(None)).order_by(Addon.code)
    )
    for row, addon in bought.tuples():
        price = addon.monthly_price * MONTHS_IN_PRICE[cycle]
        if price:
            lines.append(Line(addon.name, Decimal(row.quantity), price, q_money(price * row.quantity)))
    return lines


async def open_outlets(db: AsyncSession, tenant_id: uuid.UUID) -> int:
    return max(1, (await db.execute(select(func.count()).select_from(Outlet).where(Outlet.tenant_id == tenant_id, Outlet.active.is_(True)).execution_options(all_outlets=True))).scalar_one())


async def _next_terms(db: AsyncSession, sub: Subscription) -> tuple[Plan, str, int]:
    """What the next period is billed for. An outlet that was opened meanwhile is billed from then on."""
    plan = await _plan(db, sub.pending_plan_id or sub.plan_id)
    return plan, sub.pending_cycle or sub.billing_cycle, max(sub.pending_outlets or sub.outlet_quantity, await open_outlets(db, sub.tenant_id))


# ─── Invoices ──────────────────────────────────────────────────────────────

async def lines_of(db: AsyncSession, invoice_id: uuid.UUID) -> list[PlatformInvoiceLine]:
    return list((await db.execute(select(PlatformInvoiceLine).where(PlatformInvoiceLine.parent_id == invoice_id).order_by(PlatformInvoiceLine.line_no))).scalars())


async def write_lines(db: AsyncSession, invoice: PlatformInvoice, amounts: Amounts) -> None:
    if invoice.status != "draft":
        raise AppError(409, "INVALID_STATE", "An issued invoice is never edited. Make a credit note.")
    invoice.subtotal, invoice.tax_rate, invoice.tax_amount, invoice.total = amounts.subtotal, amounts.tax_rate, amounts.tax, amounts.total
    await db.execute(delete(PlatformInvoiceLine).where(PlatformInvoiceLine.parent_id == invoice.id).execution_options(synchronize_session=False))
    for i, line in enumerate(amounts.lines, 1):
        db.add(PlatformInvoiceLine(tenant_id=invoice.tenant_id, parent_id=invoice.id, line_no=i, description=line.description[:200], quantity=line.quantity, unit_price=line.unit_price, line_total=line.total))
    await db.flush()


async def new_invoice(
    db: AsyncSession, sub: Subscription, kind: str, start: date, end: date, plan: Plan, cycle: str, outlets: int, amounts: Amounts, today: date, by: uuid.UUID | None = None,
) -> PlatformInvoice:
    invoice = PlatformInvoice(
        tenant_id=sub.tenant_id, created_by=by, doc_no=f"DRAFT-{uuid.uuid4().hex[:10].upper()}", status="draft", subscription_id=sub.id, period_start=start, period_end=end, invoice_type=kind,
        plan_id=plan.id, billing_cycle=cycle, outlet_quantity=outlets, currency=plan.currency, tax_rate=amounts.tax_rate, amount_paid=ZERO,
    )
    db.add(invoice)
    await db.flush()
    await write_lines(db, invoice, amounts)
    return invoice


async def profile_of(db: AsyncSession, tenant_id: uuid.UUID) -> BillingProfile:
    """Made from the company profile when it is needed for the first time."""
    row = (await db.execute(select(BillingProfile).where(BillingProfile.tenant_id == tenant_id))).scalar_one_or_none()
    if row is None:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one()
        row = BillingProfile(tenant_id=tenant_id, billing_name=(tenant.legal_name or tenant.name)[:200], billing_email=tenant.email or "", tax_id=tenant.tax_id or None, preferred_method="bank_transfer")
        db.add(row)
        await db.flush()
    return row


async def issue(db: AsyncSession, invoice: PlatformInvoice, today: date, actor: PlatformUser | None = None) -> None:
    """From here on nothing on it changes, so the names and the riel rate of today are kept with it."""
    if invoice.status != "draft":
        raise AppError(409, "INVALID_STATE", f"An invoice that is {invoice.status} cannot be issued.")
    if invoice.total <= 0:
        raise AppError(409, "NOTHING_TO_PAY", "This invoice has no amount.")
    profile, tenant = await profile_of(db, invoice.tenant_id), (await db.execute(select(Tenant).where(Tenant.id == invoice.tenant_id))).scalar_one()
    # Only issued invoices take a number, so the series has no gaps
    invoice.doc_no, invoice.status, invoice.issued_on = await number(db, "INV", today), "issued", today
    # Issued early, it is still due only after the period has begun
    invoice.due_on = max(today, invoice.period_start if invoice.invoice_type == "renewal" else today) + timedelta(days=settings.INVOICE_DUE_DAYS)
    invoice.printed = {
        "operator": {"name": settings.OPERATOR_NAME or settings.PROJECT_NAME, "address": settings.OPERATOR_ADDRESS, "tax_id": settings.OPERATOR_TAX_ID, "payment": settings.PAYMENT_INSTRUCTIONS},
        "client": {"name": profile.billing_name, "email": profile.billing_email, "tax_id": profile.tax_id or "", "address": tenant.address},
        "khr_rate": f"{tenant.usd_to_khr_rate:.0f}", "khr_rate_date": today.isoformat(),
    }
    invoice.row_version += 1
    await db.flush()
    await record_platform_event(db, actor, "INVOICE_ISSUED", invoice.tenant_id, {"invoice": invoice.doc_no, "total": invoice.total, "due_on": invoice.due_on})
    await tell_owner(db, invoice.tenant_id, f"Invoice {invoice.doc_no}: {invoice.currency} {invoice.total}", f"Please pay it by {invoice.due_on.isoformat()}. The invoice and the ways to pay are under Plan & Invoices.")
    # What is left of earlier credit notes pays first
    for note in (await db.execute(select(CreditNote).where(CreditNote.tenant_id == invoice.tenant_id, CreditNote.status == "issued", CreditNote.applied < CreditNote.net_amount + CreditNote.tax_amount).order_by(CreditNote.issued_on))).scalars().all():
        await _apply_credit(db, note, invoice)


async def void(db: AsyncSession, invoice: PlatformInvoice, reason: str, actor: PlatformUser | None = None) -> None:
    if invoice.status not in {"draft", "issued"} or invoice.amount_paid > 0:
        raise AppError(409, "INVALID_STATE", "Only an invoice without any payment can be voided. Make a credit note instead.")
    waiting = (await db.execute(select(PlatformPayment.id).where(PlatformPayment.invoice_id == invoice.id, PlatformPayment.status.in_(["pending", "review"])).limit(1))).first()
    if waiting:
        raise AppError(409, "PAYMENT_WAITING", "A payment for this invoice waits for its confirmation. Decide about it first.")
    invoice.status, invoice.void_reason = "voided", reason[:300]
    invoice.row_version += 1
    await record_platform_event(db, actor, "INVOICE_VOIDED", invoice.tenant_id, {"invoice": invoice.doc_no, "reason": reason})
    await db.flush()


async def _renewal(db: AsyncSession, sub: Subscription, start: date) -> PlatformInvoice | None:
    return (
        await db.execute(select(PlatformInvoice).where(PlatformInvoice.subscription_id == sub.id, PlatformInvoice.invoice_type == "renewal", PlatformInvoice.period_start == start, PlatformInvoice.status != "voided"))
    ).scalar_one_or_none()


async def prepare_renewal(db: AsyncSession, sub: Subscription, today: date) -> PlatformInvoice | None:
    """FR-157, FR-158: the draft for the next period. While it is a draft it follows every change of the subscription."""
    plan, cycle, outlets = await _next_terms(db, sub)
    amounts = add_up(await period_lines(db, sub.tenant_id, plan, cycle, outlets))
    invoice = await _renewal(db, sub, sub.period_end)
    if invoice is not None and invoice.status != "draft":
        return invoice
    if amounts.total <= 0:
        # A contract without a list price is invoiced by hand
        if invoice is not None:
            await void(db, invoice, "Nothing to pay")
        return None
    end = next_period(sub.period_end, cycle, sub.billing_day)
    if invoice is None:
        return await new_invoice(db, sub, "renewal", sub.period_end, end, plan, cycle, outlets, amounts, today)
    have = [(line.description, line.quantity, line.unit_price, line.line_total) for line in await lines_of(db, invoice.id)]
    if have != [(line.description, line.quantity, line.unit_price, line.total) for line in amounts.lines] or invoice.tax_rate != amounts.tax_rate or invoice.period_end != end:
        invoice.plan_id, invoice.billing_cycle, invoice.outlet_quantity, invoice.period_end = plan.id, cycle, outlets, end
        invoice.row_version += 1
        await write_lines(db, invoice, amounts)
    return invoice


async def _drop_next(db: AsyncSession, sub: Subscription, reason: str) -> None:
    """Before a change: an unpaid invoice for the next period is made again; a paid one stands. A draft follows by itself."""
    invoice = await _renewal(db, sub, sub.period_end)
    if invoice is None or (invoice.status == "draft" and reason != "Cancelled"):
        return
    if invoice.status in {"draft", "issued"} and invoice.amount_paid == 0:
        await void(db, invoice, reason)
        return
    raise AppError(409, "NEXT_PERIOD_PAID", f"The period from {sub.period_end.isoformat()} is paid already. You can change this from that day on.", details={"from": sub.period_end.isoformat()})


# ─── Subscribe and change (FR-156, FR-159, FR-160, FR-166) ─────────────────

@dataclass
class Offer:
    kind: str  # subscribe | upgrade | scheduled | keep
    plan: Plan
    cycle: str
    outlets: int
    amounts: Amounts
    period_start: date
    period_end: date
    effective_on: date


async def _wanted(db: AsyncSession, sub: Subscription, ask: dict[str, Any]) -> tuple[Plan, str, int]:
    plan = await _plan(db, sub.plan_id)
    if ask.get("plan_code") and ask["plan_code"] != plan.code:
        found = (await db.execute(select(Plan).where(Plan.code == str(ask["plan_code"]), Plan.published_at.is_not(None), Plan.retired_at.is_(None)).order_by(Plan.version.desc()).limit(1))).scalar_one_or_none()
        if found is None:
            raise AppError(404, "NOT_FOUND", "This plan is not offered.")
        plan = found
    cycle = str(ask.get("billing_cycle") or sub.billing_cycle)
    if cycle not in CYCLES:
        raise AppError(422, "VALIDATION_ERROR", "Choose to pay monthly or yearly.", details={"field": "billing_cycle"})
    text = str(ask.get("outlets") or max(sub.outlet_quantity, await open_outlets(db, sub.tenant_id)))
    if not text.isdigit() or not 1 <= int(text) <= 1000:
        raise AppError(422, "VALIDATION_ERROR", "Enter how many outlets you have.", details={"field": "outlets"})
    return plan, cycle, int(text)


def _count(value: int, plural: str) -> str:
    return f"{value} {plural[:-1] if value == 1 else plural}"


async def _refuse_too_small(db: AsyncSession, sub: Subscription, plan: Plan, outlets: int) -> None:
    """AC-160: no plan that is smaller than what is in use. The message names the first limit that is too low."""
    limits = await limits_with(db, sub.tenant_id, plan.id, outlets)
    used = await used_places(db, sub.tenant_id)
    if limits["max_outlets"] is not None and outlets > limits["max_outlets"]:
        raise AppError(409, "PLAN_LIMIT_REACHED", f"The limit of this plan is {_count(limits['max_outlets'], 'outlets')} and you need {outlets}.", details={"entitlement": "max_outlets", "limit": limits["max_outlets"], "used": outlets})
    if outlets < used["max_outlets"]:
        raise AppError(409, "PLAN_LIMIT_REACHED", f"You have {used['max_outlets']} open outlets. Close one first or keep paying for it.", details={"entitlement": "max_outlets", "limit": outlets, "used": used["max_outlets"]})
    for code, name in LIMITS.items():
        if limits[code] is not None and used[code] > limits[code]:
            raise AppError(409, "PLAN_LIMIT_REACHED", f"The limit of this plan is {_count(limits[code], name)} and you use {used[code]}.", details={"entitlement": code, "limit": limits[code], "used": used[code]})


async def offer(db: AsyncSession, sub: Subscription, ask: dict[str, Any], now: datetime, by_operator: bool = False) -> Offer:
    """What a choice costs and when it counts. The same function makes the preview and the change, so they cannot differ."""
    today = billing_day(now)
    plan, cycle, outlets = await _wanted(db, sub, ask)
    present = await _plan(db, sub.plan_id)
    if not by_operator and (by_quotation(plan) or (by_quotation(present) and sub.status not in {"trialing", "expired"})):
        raise AppError(409, "BY_QUOTATION", "This plan has a price by agreement. Write a ticket and we will make you an offer.")
    await _refuse_too_small(db, sub, plan, outlets)
    if sub.status in {"trialing", "expired"}:
        # The trial goes on to its last day; the first paid period follows it
        start = max(today, billing_day(utc(sub.trial_ends_at)) if sub.trial_ends_at and sub.status == "trialing" else today)
        return Offer("subscribe", plan, cycle, outlets, add_up(await period_lines(db, sub.tenant_id, plan, cycle, outlets)), start, next_period(start, cycle), start)
    if sub.status != "active":
        raise AppError(409, "INVALID_STATE", {
            "past_due": "Pay the overdue invoice first. Then you can change the plan.", "cancelling": "The subscription ends soon. Resume it first.",
        }.get(sub.status, "This subscription has ended. Write a ticket if you want to come back."), details={"status": sub.status})
    if today >= sub.period_end:
        raise AppError(409, "RENEWAL_RUNNING", "A new period begins today. Try again in a few minutes.")
    old, new = plan_price(present, sub.billing_cycle, sub.outlet_quantity), plan_price(plan, sub.billing_cycle, outlets)
    changes_now = plan.id != sub.plan_id or outlets != sub.outlet_quantity
    if changes_now and (new > old or (by_operator and by_quotation(plan))):
        days = (sub.period_end - sub.period_start).days
        # Paid before the trial is over: the whole period is still ahead
        left = min(days, (sub.period_end - today).days)
        lines = []
        for name, count, price, sign in ((plan.code, outlets, new, 1), (present.code, sub.outlet_quantity, old, -1)):
            if price:
                share = q_money(price * left / days)
                text = f"{name.title()} plan with {count} outlet{'s' if count > 1 else ''}, {left} of {days} days"
                lines.append(Line(text if sign > 0 else f"Unused: {text}", (Decimal(sign * left) / days).quantize(Decimal("0.0001")), price, sign * share))
        if by_quotation(plan):
            lines = []
        return Offer("upgrade", plan, cycle, outlets, add_up(lines), today, sub.period_end, today)
    amounts = add_up(await period_lines(db, sub.tenant_id, plan, cycle, outlets))
    return Offer("scheduled" if changes_now or cycle != sub.billing_cycle else "keep", plan, cycle, outlets, amounts, sub.period_end, next_period(sub.period_end, cycle, sub.billing_day), sub.period_end)


async def show_offer(db: AsyncSession, sub: Subscription, found: Offer) -> dict[str, Any]:
    """The preview: the exact charge now and what every later period costs."""
    later = found.amounts if found.kind != "upgrade" else add_up(await period_lines(db, sub.tenant_id, found.plan, found.cycle, found.outlets))
    due_now = found.kind in {"subscribe", "upgrade"}
    return {
        "kind": found.kind, "plan_code": found.plan.code, "billing_cycle": found.cycle, "outlets": found.outlets, "currency": found.plan.currency, "effective_on": found.effective_on,
        "period_start": found.period_start, "period_end": found.period_end, "charge": show_amounts(found.amounts) if due_now else show_amounts(add_up([])), "per_period": show_amounts(later),
    }


def show_amounts(a: Amounts) -> dict[str, Any]:
    return {
        "lines": [{"description": x.description, "quantity": x.quantity, "unit_price": x.unit_price, "line_total": x.total} for x in a.lines],
        "subtotal": a.subtotal, "tax_rate": a.tax_rate, "tax_amount": a.tax, "total": a.total,
    }


async def change_plan(db: AsyncSession, sub: Subscription, ask: dict[str, Any], now: datetime, by: uuid.UUID | None, by_operator: bool = False) -> tuple[Offer, PlatformInvoice | None]:
    """FR-156, FR-159, FR-160. `total` is the amount on the screen; another one is refused instead of charged."""
    found, today = await offer(db, sub, ask, now, by_operator), billing_day(now)
    due_now = found.amounts.total if found.kind in {"subscribe", "upgrade"} else ZERO
    if not by_operator and q_money(ask.get("total") or 0) != due_now:
        raise AppError(409, "PRICE_CHANGED", "The price has changed. Reload the page and look at it again.")
    invoice = None
    if found.kind == "subscribe":
        for old in (await db.execute(select(PlatformInvoice).where(PlatformInvoice.subscription_id == sub.id, PlatformInvoice.status.in_(["draft", *OPEN])))).scalars().all():
            # An earlier order that nobody paid
            await void(db, old, "Ordered again")
        if found.amounts.total > 0:
            invoice = await new_invoice(db, sub, "renewal", found.period_start, found.period_end, found.plan, found.cycle, found.outlets, found.amounts, today, by)
            await issue(db, invoice, today)
        else:
            await _begin(db, sub, found.plan, found.cycle, found.outlets, found.period_start, found.period_end)
            await _open_again(db, await _tenant(db, sub.tenant_id), now)
    elif found.kind == "upgrade":
        await _drop_next(db, sub, "The plan has changed")
        if found.amounts.total > 0:
            invoice = await new_invoice(db, sub, "change", today, sub.period_end, found.plan, sub.billing_cycle, found.outlets, found.amounts, today, by)
            await issue(db, invoice, today)
        sub.plan_id, sub.outlet_quantity, sub.pending_plan_id, sub.pending_outlets = found.plan.id, found.outlets, None, None
        sub.pending_cycle = found.cycle if found.cycle != sub.billing_cycle else None
    else:
        await _drop_next(db, sub, "The plan has changed")
        sub.pending_plan_id = found.plan.id if found.plan.id != sub.plan_id else None
        sub.pending_outlets = found.outlets if found.outlets != sub.outlet_quantity else None
        sub.pending_cycle = found.cycle if found.cycle != sub.billing_cycle else None
    sub.updated_by = by
    sub.row_version += 1
    await db.flush()
    return found, invoice


async def _begin(db: AsyncSession, sub: Subscription, plan: Plan, cycle: str, outlets: int, start: date, end: date) -> None:
    """The first paid period. Nothing of the trial is touched (AC-156)."""
    sub.status, sub.plan_id, sub.billing_cycle, sub.outlet_quantity = "active", plan.id, cycle, outlets
    # Until then the trial goes on, so its days are not lost
    sub.period_start, sub.period_end, sub.billing_day = start, end, start.day
    sub.pending_plan_id = sub.pending_cycle = sub.pending_outlets = None
    sub.row_version += 1
    await db.flush()


async def cancel(db: AsyncSession, sub: Subscription, now: datetime, reason: str) -> None:
    """FR-166: full service until the end of the paid period."""
    if sub.status != "active":
        raise AppError(409, "INVALID_STATE", {
            "trialing": "There is nothing to cancel: the trial ends by itself and costs nothing.",
            "past_due": "An invoice is overdue. Pay it and then cancel. Without a payment the workspace closes by itself.",
        }.get(sub.status, "This subscription has ended already."), details={"status": sub.status})
    await _drop_next(db, sub, "Cancelled")
    sub.status, sub.row_version = "cancelling", sub.row_version + 1
    sub.pending_plan_id = sub.pending_cycle = sub.pending_outlets = None
    await db.flush()


async def resume(db: AsyncSession, sub: Subscription, now: datetime) -> None:
    if sub.status != "cancelling" or billing_day(now) >= sub.period_end:
        raise AppError(409, "INVALID_STATE", "Only a cancelled subscription can be resumed, and only before its last day.", details={"status": sub.status})
    sub.status, sub.row_version = "active", sub.row_version + 1
    await db.flush()


async def new_trial(db: AsyncSession, sub: Subscription, now: datetime, days: int, actor: PlatformUser, reason: str) -> None:
    """BR-SUB-01: a company has one trial. Another one needs a decision of the operator with a reason."""
    if sub.status not in {"trialing", "expired"}:
        raise AppError(409, "INVALID_STATE", "Only a company that has not subscribed yet can get another trial.", details={"status": sub.status})
    if not 1 <= days <= settings.TRIAL_DAYS:
        raise AppError(422, "VALIDATION_ERROR", f"A trial has 1 to {settings.TRIAL_DAYS} days.", details={"field": "days"})
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Give a reason.")
    start = max(now, utc(sub.trial_ends_at)) if sub.status == "trialing" and sub.trial_ends_at else now
    sub.status, sub.trial_ends_at, sub.trial_notice = "trialing", start + timedelta(days=days), None
    sub.period_end, sub.row_version = billing_day(sub.trial_ends_at), sub.row_version + 1
    tenant = await _tenant(db, sub.tenant_id)
    if tenant.pending_status or tenant.status_now(now) == "suspended":
        await change_status(db, tenant, "trial", "support", reason, actor.id, now)
    await record_platform_event(db, actor, "TRIAL_EXTENDED", sub.tenant_id, {"days": days, "until": sub.trial_ends_at, "reason": reason})


# ─── Payments (FR-161, FR-162, FR-164) ─────────────────────────────────────

def left_to_pay(invoice: PlatformInvoice) -> Decimal:
    return invoice.total - invoice.amount_paid if invoice.status in OPEN else ZERO


async def lock_invoice(db: AsyncSession, invoice_id: uuid.UUID) -> PlatformInvoice:
    row = (await db.execute(select(PlatformInvoice).where(PlatformInvoice.id == invoice_id).with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Invoice not found.")
    return row


async def add_payment(
    db: AsyncSession, invoice: PlatformInvoice, method: str, amount: Any, reference: str, evidence: str | None, now: datetime, by: uuid.UUID | None,
) -> PlatformPayment:
    """Written down, and it counts for nothing until a billing officer has compared it with the bank (BR-SUB-04)."""
    if method not in METHODS:
        raise AppError(422, "VALIDATION_ERROR", "Choose how you paid.", details={"field": "method"})
    if invoice.status not in OPEN:
        raise AppError(409, "INVALID_STATE", f"This invoice is {invoice.status}.")
    try:
        value = q_money(amount)
        fits = value.is_finite() and ZERO < value <= left_to_pay(invoice)
    except (ArithmeticError, ValueError):
        fits = False
    if not fits:
        raise AppError(422, "VALIDATION_ERROR", f"Enter an amount above zero and at most {invoice.currency} {left_to_pay(invoice)}.", details={"field": "amount"})
    if not evidence and not reference:
        raise AppError(422, "EVIDENCE_REQUIRED", "Add the transfer slip or the number of the transfer.")
    waiting = (await db.execute(select(func.count()).select_from(PlatformPayment).where(PlatformPayment.invoice_id == invoice.id, PlatformPayment.status == "pending"))).scalar_one()
    if waiting >= 5:
        raise AppError(409, "PAYMENT_WAITING", "Several payments for this invoice wait for their confirmation already.")
    row = PlatformPayment(
        tenant_id=invoice.tenant_id, created_by=by, doc_no=await number(db, "PAY", billing_day(now)), status="pending", invoice_id=invoice.id, method=method, amount=value,
        currency=invoice.currency, reference=reference[:120], evidence_ref=evidence,
    )
    db.add(row)
    await db.flush()
    return row


async def _settle(db: AsyncSession, invoice: PlatformInvoice, amount: Decimal, now: datetime) -> None:
    """Money or a credit arrives. A late invoice stays overdue until all of it is paid."""
    invoice.amount_paid += amount
    if invoice.amount_paid >= invoice.total:
        invoice.status, invoice.paid_at = "paid", now
    elif invoice.status == "issued":
        invoice.status = "partially_paid"
    invoice.row_version += 1
    await db.flush()
    if invoice.status == "paid":
        await _after_paid(db, invoice, now)


async def _after_paid(db: AsyncSession, invoice: PlatformInvoice, now: datetime) -> None:
    sub, tenant, today = await lock_subscription(db, invoice.tenant_id), await _tenant(db, invoice.tenant_id), billing_day(now)
    if sub.status in {"trialing", "expired"} and invoice.invoice_type == "renewal":
        start, end = invoice.period_start, invoice.period_end
        await _begin(db, sub, await _plan(db, invoice.plan_id), invoice.billing_cycle, invoice.outlet_quantity, start, end)
        await _open_again(db, tenant, now)
        return
    late = (await db.execute(select(PlatformInvoice.id).where(PlatformInvoice.tenant_id == invoice.tenant_id, PlatformInvoice.status == "overdue").limit(1))).first()
    if late:
        return
    if sub.status == "past_due":
        sub.status, sub.row_version = "active", sub.row_version + 1
        if sub.period_end < today:
            # Closed days are not billed: the next period begins today
            sub.period_end, sub.billing_day = today, today.day
    await _open_again(db, tenant, now)


async def _open_again(db: AsyncSession, tenant: Tenant, now: datetime) -> None:
    """FR-164: in the same moment in which the money is confirmed. A stop for another reason, such as abuse, stays."""
    stopped = {"restricted", "suspended"}
    if (tenant.pending_status or tenant.status) in stopped:
        why = (await db.execute(select(LifecycleEvent.reason_code).where(LifecycleEvent.tenant_id == tenant.id, LifecycleEvent.to_status.in_(stopped)).order_by(LifecycleEvent.created_at.desc()).limit(1))).scalar_one_or_none()
        if why not in {"payment", "trial_end"}:
            return
    if tenant.pending_status in {"restricted", "suspended"} and tenant.status_now(now) != tenant.pending_status:
        await change_status(db, tenant, "active", "payment", now=now)
    if tenant.status_now(now) in {"trial", "past_due", "restricted", "suspended"}:
        await change_status(db, tenant, "active", "payment", now=now)


async def confirm(db: AsyncSession, payment: PlatformPayment, invoice: PlatformInvoice, now: datetime, actor: PlatformUser | None, amount: Any = None) -> None:
    """`amount` = what really arrived, if it differs from what the company wrote."""
    if payment.status not in {"pending", "review"}:
        raise AppError(409, "INVALID_STATE", f"This payment is {payment.status}.")
    value = q_money(amount) if amount not in (None, "") else payment.amount
    if invoice.status not in OPEN or not ZERO < value <= left_to_pay(invoice):
        raise AppError(409, "AMOUNT_MISMATCH", f"{invoice.currency} {left_to_pay(invoice)} is left to pay on this invoice.", details={"left": str(left_to_pay(invoice))})
    if payment.currency != invoice.currency and amount in (None, ""):
        raise AppError(409, "AMOUNT_MISMATCH", f"This payment is in {payment.currency}. Enter what it is worth in {invoice.currency}.")
    if actor and not payment.evidence_ref and not payment.reference and not payment.provider_event_key:
        raise AppError(409, "EVIDENCE_REQUIRED", "There is no slip and no number of the transfer.")
    before = f"{payment.currency} {payment.amount}"
    payment.status, payment.amount, payment.currency, payment.confirmed_by, payment.decided_at = "confirmed", value, invoice.currency, actor.id if actor else None, now
    payment.row_version += 1
    await db.flush()
    await _settle(db, invoice, value, now)
    await record_platform_event(db, actor, "PAYMENT_CONFIRMED", payment.tenant_id, {"payment": payment.doc_no, "invoice": invoice.doc_no, "written": before, "confirmed": value, "left": left_to_pay(invoice)})
    text = "The invoice is paid. Thank you." if invoice.status == "paid" else f"{invoice.currency} {left_to_pay(invoice)} is still open."
    await tell_owner(db, payment.tenant_id, f"Payment of {invoice.currency} {value} for {invoice.doc_no} confirmed", text)


async def reject(db: AsyncSession, payment: PlatformPayment, invoice: PlatformInvoice, now: datetime, actor: PlatformUser, reason: str) -> None:
    if payment.status not in {"pending", "review"}:
        raise AppError(409, "INVALID_STATE", f"This payment is {payment.status}.")
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Give a reason. The company reads it.")
    payment.status, payment.note, payment.confirmed_by, payment.decided_at = "rejected", reason[:300], actor.id, now
    payment.row_version += 1
    await record_platform_event(db, actor, "PAYMENT_REJECTED", payment.tenant_id, {"payment": payment.doc_no, "invoice": invoice.doc_no, "reason": reason})
    await tell_owner(db, payment.tenant_id, f"Payment for {invoice.doc_no} not accepted", reason, "warning")


async def ingest(db: AsyncSession, event: dict[str, Any], now: datetime) -> tuple[PlatformPayment, bool]:
    """FR-162: called with a verified signature. The same event counts once, also when five copies arrive together."""
    key = str(event.get("event_key") or "")[:120]
    found = (
        await db.execute(select(PlatformInvoice.id, PlatformInvoice.tenant_id).join(Tenant, Tenant.id == PlatformInvoice.tenant_id).where(PlatformInvoice.doc_no == str(event.get("provider_ref") or ""), Tenant.code == str(event.get("merchant_code") or "")))
    ).first()
    if found is None or not key:
        raise AppError(404, "NOT_FOUND", "There is no such invoice of this company.")
    await lock_subscription(db, found.tenant_id)
    invoice = await lock_invoice(db, found.id)
    known = (await db.execute(select(PlatformPayment).where(PlatformPayment.provider_event_key == key))).scalar_one_or_none()
    if known is not None:
        return known, False
    amount, currency = q_money(event.get("amount") or 0), str(event.get("currency") or "").upper()[:3]
    if amount <= 0:
        raise AppError(422, "VALIDATION_ERROR", "The amount must be above zero.")
    row = PlatformPayment(
        tenant_id=invoice.tenant_id, doc_no=await number(db, "PAY", billing_day(now)), status="pending", invoice_id=invoice.id, method=str(event.get("method") if event.get("method") in METHODS else "khqr"),
        amount=amount, currency=currency, provider_event_key=key, reference=key,
    )
    db.add(row)
    await db.flush()
    if currency == invoice.currency and amount == left_to_pay(invoice):
        await confirm(db, row, invoice, now, None)
    else:
        row.status, row.note = "review", f"{invoice.currency} {left_to_pay(invoice)} was expected"
        await record_platform_event(db, None, "PAYMENT_TO_REVIEW", row.tenant_id, {"payment": row.doc_no, "invoice": invoice.doc_no, "arrived": f"{currency} {amount}", "expected": f"{invoice.currency} {left_to_pay(invoice)}"})
    return row, True


# ─── Credit notes (FR-165) ─────────────────────────────────────────────────

async def draft_credit(db: AsyncSession, invoice: PlatformInvoice, reason: str, net: Any, note: str, today: date, actor: PlatformUser) -> CreditNote:
    if invoice.status not in {*OPEN, "paid"}:
        raise AppError(409, "INVALID_STATE", "Only an issued invoice can be credited.")
    if reason not in CREDIT_REASONS or not note:
        raise AppError(422, "REASON_REQUIRED", "Choose a reason and explain it.")
    try:
        amount = q_money(net)
    except (ArithmeticError, ValueError):
        amount = ZERO
    tax = q_money(amount * invoice.tax_rate)
    given = (await db.execute(select(func.coalesce(func.sum(CreditNote.net_amount + CreditNote.tax_amount), 0)).where(CreditNote.invoice_id == invoice.id))).scalar_one()
    if amount <= 0 or q_money(given) + amount + tax > invoice.total:
        raise AppError(422, "CREDIT_TOO_HIGH", f"All credits together can be at most {invoice.currency} {invoice.total}, with tax.", details={"field": "net_amount", "given": str(q_money(given))})
    row = CreditNote(
        tenant_id=invoice.tenant_id, created_by=actor.id, doc_no=await number(db, "CRN", today), status="draft", invoice_id=invoice.id, reason_code=reason, note=note[:300], net_amount=amount, tax_amount=tax, applied=ZERO,
    )
    db.add(row)
    await db.flush()
    await record_platform_event(db, actor, "CREDIT_NOTE_PREPARED", invoice.tenant_id, {"credit_note": row.doc_no, "invoice": invoice.doc_no, "total": amount + tax, "reason": reason})
    return row


async def _apply_credit(db: AsyncSession, note: CreditNote, invoice: PlatformInvoice) -> None:
    part = min(note.net_amount + note.tax_amount - note.applied, left_to_pay(invoice))
    if part > 0:
        note.applied += part
        await db.flush()
        await _settle(db, invoice, part, datetime.now(timezone.utc))


async def decide_credit(db: AsyncSession, note: CreditNote, invoice: PlatformInvoice, action: str, today: date, actor: PlatformUser) -> None:
    step = {"approve": ("draft", "approved"), "issue": ("approved", "issued")}[action]
    if note.status != step[0]:
        raise AppError(409, "INVALID_STATE", f"This credit note is {note.status}.")
    if action == "approve":
        if note.created_by == actor.id:
            raise AppError(403, "SELF_APPROVAL", "Another billing officer must approve this credit note.")
        note.approved_by = actor.id
    note.status = step[1]
    note.row_version += 1
    if action == "issue":
        note.issued_on = today
        await db.flush()
        await _apply_credit(db, note, invoice)
        total = note.net_amount + note.tax_amount
        await tell_owner(db, note.tenant_id, f"Credit note {note.doc_no}: {invoice.currency} {total}", f"For invoice {invoice.doc_no}. What is not used now lowers your next invoice.")
    await record_platform_event(db, actor, f"CREDIT_NOTE_{step[1].upper()}", note.tenant_id, {"credit_note": note.doc_no, "invoice": invoice.doc_no})
    await db.flush()


# ─── The overdue schedule (FR-163, BR-SUB-05) ──────────────────────────────

STEPS = {"remind_1": 1, "remind_3": 3, "remind_7": 7, "restrict": 15, "suspend": 30, "close": 90}
_LADDER = ("active", "past_due", "restricted", "suspended", "closed")
_LEADS_TO = {"restrict": "restricted", "suspend": "suspended", "close": "closed"}
_TEXTS = {
    "remind": "Please pay {left}. Nothing changes yet. Without a payment settings become read-only on {restrict}.",
    "restrict": "You can go on selling, but settings cannot be changed. Without a payment new sales stop on {suspend}. {left} is open.",
    "suspend": "New sales stop at the end of this trading day. The owner can still sign in to pay and to look at the data. {left} is open.",
    "close": "The workspace is closed. Write to us if you want to come back.",
}


def paused_so_far(invoice: PlatformInvoice, today: date) -> int:
    """Days of a pause do not count. One that lasts beyond today counts with the days that have passed."""
    running = 0
    if invoice.pause_from and invoice.pause_until:
        running = max(0, (min(today, invoice.pause_until + timedelta(days=1)) - invoice.pause_from).days)
    return invoice.paused_days + running


def step_dates(invoice: PlatformInvoice) -> dict[str, date]:
    """When each step comes. A pause moves the ones that are still ahead."""
    whole = (invoice.pause_until - invoice.pause_from).days + 1 if invoice.pause_from and invoice.pause_until else 0
    return {code: invoice.due_on + timedelta(days=days + invoice.paused_days + whole) for code, days in STEPS.items()} if invoice.due_on else {}


async def steps_done(db: AsyncSession, invoice_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[DunningEvent]]:
    found: dict[uuid.UUID, list[DunningEvent]] = {}
    for e in (await db.execute(select(DunningEvent).where(DunningEvent.invoice_id.in_(invoice_ids)))).scalars():
        found.setdefault(e.invoice_id, []).append(e)
    return {k: sorted(v, key=lambda e: STEPS[e.step_code]) for k, v in found.items()}


async def pause(db: AsyncSession, invoice: PlatformInvoice, until: date, reason: str, today: date, actor: PlatformUser) -> None:
    if invoice.status != "overdue":
        raise AppError(409, "INVALID_STATE", "Only the schedule of an overdue invoice can be paused.")
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Give a reason.")
    if not today <= until <= today + timedelta(days=90):
        raise AppError(422, "VALIDATION_ERROR", "Choose a day within the next 90 days.", details={"field": "until"})
    invoice.paused_days = paused_so_far(invoice, today)
    invoice.pause_from, invoice.pause_until, invoice.pause_reason = today, until, reason[:300]
    invoice.row_version += 1
    await record_platform_event(db, actor, "OVERDUE_SCHEDULE_PAUSED", invoice.tenant_id, {"invoice": invoice.doc_no, "until": until, "reason": reason})
    await db.flush()


async def _climb(db: AsyncSession, tenant: Tenant, target: str, now: datetime) -> bool:
    """One status after the other, each at the end of a trading day. False = it goes on at the next run."""
    while True:
        # A change that is due counts already; change_status writes it down
        status = tenant.status_now(now)
        planned = tenant.pending_status if tenant.pending_status and status != tenant.pending_status else None
        if planned == target or status not in _LADDER or _LADDER.index(status) >= _LADDER.index(target):
            return True
        if planned:
            return False
        await change_status(db, tenant, _LADDER[_LADDER.index(status) + 1], "payment", now=now)


async def _follow_up(db: AsyncSession, sub: Subscription, tenant: Tenant, now: datetime) -> list[DunningEvent]:
    """Every step once, on its day. After a standstill only the last reminder goes out, not all of them together."""
    today, made = billing_day(now), []
    if sub.status in {"trialing", "expired"}:
        # The first order is an offer: without a payment there is no subscription, and nothing to follow up
        return made
    late = (
        await db.execute(select(PlatformInvoice).where(PlatformInvoice.subscription_id == sub.id, PlatformInvoice.status.in_(OPEN), PlatformInvoice.due_on < today).order_by(PlatformInvoice.due_on).with_for_update())
    ).scalars().all()
    done = await steps_done(db, [i.id for i in late])
    for invoice in late:
        if invoice.status != "overdue":
            invoice.status = "overdue"
            invoice.row_version += 1
            if sub.status == "active":
                sub.status, sub.row_version = "past_due", sub.row_version + 1
            await _climb(db, tenant, "past_due", now)
        days = (today - invoice.due_on).days
        counted = days - paused_so_far(invoice, today)
        if invoice.pause_from and invoice.pause_until and invoice.pause_from <= today <= invoice.pause_until:
            continue
        have = {e.step_code for e in done.get(invoice.id, [])}
        due = [code for code, after in STEPS.items() if counted >= after and code not in have]
        reminders, dates = [c for c in due if c.startswith("remind")], step_dates(invoice)
        left = f"{invoice.currency} {left_to_pay(invoice)}"
        for code in due:
            if code in _LEADS_TO and not await _climb(db, tenant, _LEADS_TO[code], now):
                break
            silent = code in reminders and (code != reminders[-1] or len(due) > len(reminders))
            heard = 0
            if not silent:
                title = f"Invoice {invoice.doc_no} is {days} day{'s' if days != 1 else ''} overdue"
                text = _TEXTS[code.split("_")[0]].format(left=left, restrict=dates["restrict"].isoformat(), suspend=dates["suspend"].isoformat())
                heard = await tell_owner(db, invoice.tenant_id, title, text, "warning" if code in reminders else "critical")
            event = DunningEvent(tenant_id=invoice.tenant_id, created_at=now, invoice_id=invoice.id, step_code=code, days_overdue=days, delivery_status="skipped" if silent else "delivered" if heard else "failed")
            db.add(event)
            made.append(event)
            await db.flush()
            await record_platform_event(db, None, "OVERDUE_STEP", invoice.tenant_id, {"invoice": invoice.doc_no, "step": code, "days_overdue": days})
            if code == "close" and sub.status == "past_due":
                sub.status, sub.row_version = "cancelled", sub.row_version + 1
    return made


# ─── The daily job for one company ─────────────────────────────────────────

TRIAL_NOTICES = (7, 3, 1)
# After the trial or the last paid day the data stays so long, and the owner can sign in to look at it
KEEP_DAYS = 30


async def _trial(db: AsyncSession, sub: Subscription, tenant: Tenant, now: datetime) -> None:
    if sub.trial_ends_at is None:
        return
    today, end = billing_day(now), utc(sub.trial_ends_at)
    if sub.status == "trialing" and now < end:
        left = (billing_day(end) - today).days
        due = [d for d in TRIAL_NOTICES if left <= d and (sub.trial_notice is None or d < sub.trial_notice)]
        if due and left > 0:
            sub.trial_notice = min(due)
            await tell_owner(db, sub.tenant_id, f"Your trial ends in {left} day{'s' if left != 1 else ''}", f"Choose a plan before {billing_day(end).isoformat()}. All your data stays as it is.", "warning", "/subscription")
    elif sub.status == "trialing":
        sub.status, sub.row_version = "expired", sub.row_version + 1
        if tenant.status_now(now) == "trial" and not tenant.pending_status:
            await change_status(db, tenant, "suspended", "trial_end", now=now)
        await tell_owner(db, sub.tenant_id, "Your trial has ended", f"New sales stop at the end of this trading day. Choose a plan to go on; your data stays for {KEEP_DAYS} days.", "critical", "/subscription")
        await record_platform_event(db, None, "TRIAL_ENDED", sub.tenant_id, {})
    elif sub.status == "expired" and now >= end + timedelta(days=KEEP_DAYS) and tenant.status_now(now) == "suspended":
        await change_status(db, tenant, "closed", "trial_end", now=now)
        await record_platform_event(db, None, "TRIAL_WORKSPACE_CLOSED", sub.tenant_id, {})


async def _renew(db: AsyncSession, sub: Subscription, today: date) -> None:
    while sub.status in {"active", "past_due"}:
        if (sub.period_end - today).days > DRAFT_DAYS:
            return
        invoice = await prepare_renewal(db, sub, today)
        if today < sub.period_end:
            return
        if invoice is not None and invoice.status == "draft":
            await issue(db, invoice, today)
        plan, cycle, outlets = await _next_terms(db, sub)
        if invoice is not None:
            # What was invoiced counts, also if an outlet was opened after the invoice went out
            plan, cycle, outlets = await _plan(db, invoice.plan_id), invoice.billing_cycle, invoice.outlet_quantity
        sub.billing_day = sub.billing_day or sub.period_end.day
        sub.period_start, sub.period_end = sub.period_end, next_period(sub.period_end, cycle, sub.billing_day)
        sub.plan_id, sub.billing_cycle, sub.outlet_quantity = plan.id, cycle, outlets
        sub.pending_plan_id = sub.pending_cycle = sub.pending_outlets = None
        sub.row_version += 1
        await db.flush()


async def run_company(db: AsyncSession, tenant_id: uuid.UUID, now: datetime) -> list[DunningEvent]:
    """Everything that is due today. Running it again changes nothing (AC-158)."""
    sub = await lock_subscription(db, tenant_id)
    tenant, today = await _tenant(db, tenant_id), billing_day(now)
    if tenant.status_now(now) in {"provisioning", "closed", "erased"}:
        return []
    await _trial(db, sub, tenant, now)
    if sub.status == "cancelling" and today >= sub.period_end:
        sub.status, sub.row_version = "cancelled", sub.row_version + 1
        if tenant.status_now(now) == "active" and not tenant.pending_status:
            await change_status(db, tenant, "closing", "client_request", now=now)
        await tell_owner(db, tenant_id, "Your subscription has ended", f"New sales stop at the end of this trading day. Your data stays for {KEEP_DAYS} days.", "critical", "/subscription")
        await record_platform_event(db, None, "SUBSCRIPTION_ENDED", tenant_id, {})
    elif sub.status == "cancelled" and tenant.status_now(now) == "closing" and today >= sub.period_end + timedelta(days=KEEP_DAYS):
        await change_status(db, tenant, "closed", "client_request", now=now)
        await record_platform_event(db, None, "TENANT_CLOSED", tenant_id, {"after": "cancellation"})
    elif tenant.status_now(now) not in {"suspended", "closing"}:
        # No new period while nobody can work
        await _renew(db, sub, today)
    events = await _follow_up(db, sub, tenant, now)
    await db.flush()
    return events


async def companies_to_bill(db: AsyncSession) -> list[uuid.UUID]:
    return list((await db.execute(select(Subscription.tenant_id).join(Tenant, Tenant.id == Subscription.tenant_id).where(Tenant.status.not_in(["provisioning", "closed", "erased"])).order_by(Subscription.tenant_id))).scalars())


async def run_all(db: AsyncSession, now: datetime) -> dict[str, int]:
    """Company after company, each saved on its own. A fault at one never stops the others."""
    done = {"companies": 0, "steps": 0, "failed": 0}
    for tenant_id in await companies_to_bill(db):
        try:
            done["steps"] += len(await run_company(db, tenant_id, now))
            await db.commit()
            done["companies"] += 1
        except Exception:
            logger.exception("Billing failed for company %s; it runs again shortly.", tenant_id)
            await db.rollback()
            done["failed"] += 1
    leave_tenant(db)
    return done


# ─── What the pages show ───────────────────────────────────────────────────

def show_invoice(i: PlatformInvoice, plan: Plan | None = None) -> dict[str, Any]:
    late = (billing_day(datetime.now(timezone.utc)) - i.due_on).days if i.due_on and i.status in OPEN else 0
    return {
        "id": i.id, "tenant_id": i.tenant_id, "doc_no": i.doc_no if i.status != "draft" and i.issued_on else None, "status": i.status, "invoice_type": i.invoice_type, "plan_code": plan.code if plan else None,
        "billing_cycle": i.billing_cycle, "outlets": i.outlet_quantity, "period_start": i.period_start, "period_end": i.period_end, "currency": i.currency, "subtotal": i.subtotal, "tax_rate": i.tax_rate,
        "tax_amount": i.tax_amount, "total": i.total, "amount_paid": i.amount_paid, "left": left_to_pay(i), "issued_on": i.issued_on, "due_on": i.due_on, "paid_at": i.paid_at, "days_overdue": max(0, late),
        "void_reason": i.void_reason, "pause_until": i.pause_until if i.status == "overdue" else None, "pause_reason": i.pause_reason, "row_version": i.row_version,
    }


async def invoice_detail(db: AsyncSession, invoice: PlatformInvoice) -> dict[str, Any]:
    payments = (await db.execute(select(PlatformPayment).where(PlatformPayment.invoice_id == invoice.id).order_by(PlatformPayment.created_at))).scalars()
    notes = (await db.execute(select(CreditNote).where(CreditNote.invoice_id == invoice.id).order_by(CreditNote.created_at))).scalars()
    return {
        **show_invoice(invoice, await _plan(db, invoice.plan_id)), "printed": invoice.printed,
        "lines": [{"description": x.description, "quantity": x.quantity, "unit_price": x.unit_price, "line_total": x.line_total} for x in await lines_of(db, invoice.id)],
        "payments": [show_payment(p) for p in payments], "credit_notes": [show_credit(n) for n in notes],
    }


def show_payment(p: PlatformPayment) -> dict[str, Any]:
    return {
        "id": p.id, "tenant_id": p.tenant_id, "doc_no": p.doc_no, "invoice_id": p.invoice_id, "status": p.status, "method": p.method, "amount": p.amount, "currency": p.currency, "reference": p.reference,
        "has_slip": p.evidence_ref is not None, "from_provider": p.provider_event_key is not None, "note": p.note, "created_at": utc(p.created_at), "decided_at": p.decided_at, "row_version": p.row_version,
    }


def show_credit(n: CreditNote) -> dict[str, Any]:
    return {
        "id": n.id, "tenant_id": n.tenant_id, "doc_no": n.doc_no, "invoice_id": n.invoice_id, "status": n.status, "reason_code": n.reason_code, "note": n.note, "net_amount": n.net_amount, "tax_amount": n.tax_amount,
        "total": n.net_amount + n.tax_amount, "applied": n.applied, "created_by": n.created_by, "approved_by": n.approved_by, "issued_on": n.issued_on, "created_at": utc(n.created_at), "row_version": n.row_version,
    }


def next_step(invoice: PlatformInvoice, done: list[DunningEvent]) -> dict[str, Any]:
    have = {e.step_code for e in done}
    code = next((c for c in STEPS if c not in have), None)
    return {"last_step": done[-1].step_code if done else None, "next_step": code, "next_on": step_dates(invoice).get(code) if code else None}


async def show_subscription(db: AsyncSession, sub: Subscription, now: datetime) -> dict[str, Any]:
    """The page of the owner: plan, renewal, next amount and what is planned."""
    plan, pending = await _plan(db, sub.plan_id), await _plan(db, sub.pending_plan_id) if sub.pending_plan_id else None
    upcoming = None
    if sub.status in {"active", "past_due"}:
        after, cycle, outlets = await _next_terms(db, sub)
        amounts = add_up(await period_lines(db, sub.tenant_id, after, cycle, outlets))
        upcoming = {"date": sub.period_end, "period_end": next_period(sub.period_end, cycle, sub.billing_day), "plan_code": after.code, "billing_cycle": cycle, "outlets": outlets, "currency": after.currency, **show_amounts(amounts)}
    return {
        "id": sub.id, "status": sub.status, "plan_code": plan.code, "plan_version": plan.version, "by_quotation": by_quotation(plan), "billing_cycle": sub.billing_cycle, "outlets": sub.outlet_quantity,
        "open_outlets": await open_outlets(db, sub.tenant_id), "currency": plan.currency, "period_start": sub.period_start, "period_end": sub.period_end, "trial_ends_at": utc(sub.trial_ends_at) if sub.trial_ends_at else None,
        "trial_days_left": max(0, (billing_day(utc(sub.trial_ends_at)) - billing_day(now)).days) if sub.trial_ends_at and sub.status == "trialing" else None,
        "pending": {"plan_code": pending.code if pending else plan.code, "billing_cycle": sub.pending_cycle or sub.billing_cycle, "outlets": sub.pending_outlets or sub.outlet_quantity, "from": sub.period_end}
        if sub.pending_plan_id or sub.pending_cycle or sub.pending_outlets else None,
        "next_invoice": upcoming, "row_version": sub.row_version,
    }
