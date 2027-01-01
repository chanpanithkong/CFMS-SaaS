"""
M18: what the plan of a company includes.

Effective limit = the approved exception while it lasts, otherwise the limit of the plan plus the add-ons (BR-PLN-02).
A feature without a row in the plan is not included (FR-148). Selling is never refused because of a plan (BR-PLN-03):
the modules a sale needs are part of every plan, and the number of orders is only advice.
"""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.tenancy import current_tenant_id, utc
from app.models.flr_ord_kds import Order
from app.models.iam_mnu_prc import Grant, Notification, Outlet, Tenant, Terminal, User
from app.models.platform import Addon, EntitlementOverride, Plan, PlanFeature, Subscription, SubscriptionAddon, UsageCounter

# Counted, and checked when a record is made. The message names them in the plural.
LIMITS = {"max_outlets": "outlets", "max_terminals": "terminals", "max_users": "staff accounts"}
# Growth gives 5 terminals and 25 staff accounts for each outlet
PER_OUTLET = {"terminals_per_outlet": "max_terminals", "users_per_outlet": "max_users"}
ADVISED_ORDERS = "advised_orders_month"
NUMBERS = (*LIMITS, *PER_OUTLET, ADVISED_ORDERS)
# Without these nobody could sell, get paid or close the day
SELLING = ("IAM", "MNU", "PRC", "FLR", "ORD", "KDS", "BIL", "PAY", "FIN", "RPT")
OPTIONAL = ("REC", "INV", "PUR", "CNT", "CRM", "DLV")
OFFLINE = "offline_mode"
# Sold as part of a plan, but built in a later phase
LATER = ("module.DEV", "single_sign_on")
SWITCHES = (*(f"module.{m}" for m in (*SELLING, *OPTIONAL)), OFFLINE, *LATER)
FEATURE_CODES = (*NUMBERS, *SWITCHES)


@dataclass
class Entitlements:
    subscription: Subscription | None
    plan: Plan | None
    limits: dict[str, int | None]
    advised_orders: int | None
    modules: set[str]
    period_start: date
    period_end: date


def _add_months(day: date, months: int) -> date:
    """31 January and one month is 28 February."""
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def period_of(start: date, today: date) -> tuple[date, date]:
    """The month of the subscription in which `today` lies. Months are counted from its first day."""
    months = max(0, (today.year - start.year) * 12 + today.month - start.month)
    if _add_months(start, months) > today and months:
        months -= 1
    return _add_months(start, months), _add_months(start, months + 1)


async def _features(db: AsyncSession, plan_id: uuid.UUID) -> dict[str, PlanFeature]:
    return {f.feature_code: f for f in (await db.execute(select(PlanFeature).where(PlanFeature.plan_id == plan_id))).scalars()}


async def subscribed(db: AsyncSession, tenant_id: uuid.UUID) -> tuple[Subscription | None, Plan | None]:
    row = (await db.execute(select(Subscription, Plan).join(Plan, Plan.id == Subscription.plan_id).where(Subscription.tenant_id == tenant_id))).first()
    return (row[0], row[1]) if row else (None, None)


async def modules_in_plan(db: AsyncSession, tenant_id: uuid.UUID) -> set[str]:
    """Asked at every request, so it is one short query."""
    rows = await db.execute(
        select(PlanFeature.feature_code)
        .join(Subscription, Subscription.plan_id == PlanFeature.plan_id)
        .where(Subscription.tenant_id == tenant_id, PlanFeature.is_enabled.is_(True), PlanFeature.feature_code.like("module.%"))
    )
    return {*SELLING, *(code.removeprefix("module.") for code in rows.scalars())}


async def in_plan(db: AsyncSession, tenant_id: uuid.UUID, code: str) -> bool:
    row = await db.execute(
        select(PlanFeature.id).join(Subscription, Subscription.plan_id == PlanFeature.plan_id)
        .where(Subscription.tenant_id == tenant_id, PlanFeature.is_enabled.is_(True), PlanFeature.feature_code == code).limit(1)
    )
    return row.first() is not None


def _number(features: dict[str, PlanFeature], code: str) -> int | None:
    row = features.get(code)
    return 0 if row is None or not row.is_enabled else row.limit_value


async def limits_with(db: AsyncSession, tenant_id: uuid.UUID, plan_id: uuid.UUID, outlets: int, features: dict[str, PlanFeature] | None = None) -> dict[str, int | None]:
    """The limits of a company with this plan and so many outlets, its extras included."""
    if features is None:
        features = await _features(db, plan_id)
    limits: dict[str, int | None] = {code: _number(features, code) for code in LIMITS}
    for per_outlet, code in PER_OUTLET.items():
        if per_outlet in features and code not in features:
            each = _number(features, per_outlet)
            limits[code] = None if each is None else each * max(1, outlets)
    bought = await db.execute(
        select(Addon.feature_code, func.sum(Addon.quantity_step * SubscriptionAddon.quantity))
        .join(SubscriptionAddon, SubscriptionAddon.addon_id == Addon.id)
        .where(SubscriptionAddon.tenant_id == tenant_id, SubscriptionAddon.ended_at.is_(None))
        .group_by(Addon.feature_code)
    )
    for code, extra in bought.tuples():
        if limits.get(code) is not None:
            limits[code] = (limits[code] or 0) + int(extra)
    return limits


async def used_places(db: AsyncSession, tenant_id: uuid.UUID) -> dict[str, int]:
    return {code: (await db.execute(_used(code, tenant_id))).scalar_one() for code in LIMITS}


async def entitlements(db: AsyncSession, tenant_id: uuid.UUID, now: datetime | None = None) -> Entitlements:
    now = now or datetime.now(timezone.utc)
    subscription, plan = await subscribed(db, tenant_id)
    if subscription is None or plan is None:
        # Never the case after start-up (provisioning.ensure_subscriptions). Nothing is included then, but selling goes on.
        return Entitlements(None, None, {code: 0 for code in LIMITS}, None, set(SELLING), now.date().replace(day=1), _add_months(now.date().replace(day=1), 1))
    features = await _features(db, plan.id)
    limits = await limits_with(db, tenant_id, plan.id, (await db.execute(_used("max_outlets", tenant_id))).scalar_one(), features)
    exceptions = await db.execute(
        select(EntitlementOverride)
        .where(EntitlementOverride.tenant_id == tenant_id, EntitlementOverride.status == "approved", EntitlementOverride.expires_at > now)
        .order_by(EntitlementOverride.approved_at)
    )
    for row in exceptions.scalars():
        limits[row.feature_code] = row.limit_value
    start, end = period_of(subscription.period_start, now.date())
    return Entitlements(subscription, plan, limits, _number(features, ADVISED_ORDERS) if ADVISED_ORDERS in features else None, await modules_in_plan(db, tenant_id), start, end)


def _used(code: str, tenant_id: uuid.UUID) -> Any:
    """The records that take a place. One that is closed, retired or disabled frees it."""
    if code == "max_outlets":
        stmt = select(func.count()).select_from(Outlet).where(Outlet.tenant_id == tenant_id, Outlet.active.is_(True))
    elif code == "max_terminals":
        stmt = select(func.count()).select_from(Terminal).where(Terminal.tenant_id == tenant_id, Terminal.enabled.is_(True), Terminal.revoked_at.is_(None))
    else:
        stmt = select(func.count()).select_from(User).where(User.tenant_id == tenant_id, User.enabled.is_(True))
    return stmt.execution_options(all_outlets=True)


async def _lock_counter(db: AsyncSession, tenant_id: uuid.UUID, code: str, period_start: date) -> UsageCounter:
    """Makes the counter if it is missing and holds its row until the end of the transaction."""
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    now = datetime.now(timezone.utc)
    await db.execute(
        dialect.insert(UsageCounter)
        .values(id=uuid.uuid4(), tenant_id=tenant_id, created_at=now, updated_at=now, row_version=1, feature_code=code, period_start=period_start, used_value=0, peak_value=0, warned_percent=0)
        .on_conflict_do_update(index_elements=["tenant_id", "feature_code", "period_start"], set_={"updated_at": now})
    )
    return (
        await db.execute(
            select(UsageCounter)
            .where(UsageCounter.tenant_id == tenant_id, UsageCounter.feature_code == code, UsageCounter.period_start == period_start)
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def take_place(db: AsyncSession, code: str, now: datetime | None = None) -> None:
    """FR-149. Call it before the record is added, in the same transaction: a second request waits here until the first is saved."""
    tenant_id = current_tenant_id(db)
    await db.flush()
    start = (await entitlements(db, tenant_id, now)).period_start
    counter = await _lock_counter(db, tenant_id, code, start)
    # Read again behind the lock, because an add-on or an exception may have ended meanwhile
    limit = (await entitlements(db, tenant_id, now)).limits[code]
    used = (await db.execute(_used(code, tenant_id))).scalar_one()
    if limit is not None and used + 1 > limit:
        raise _reached(code, limit, used)
    counter.used_value, counter.peak_value = used + 1, max(counter.peak_value, used + 1)


def _reached(code: str, limit: int, used: int, message: str = "") -> AppError:
    return AppError(
        409, "PLAN_LIMIT_REACHED", message or f"Your plan includes {limit} {LIMITS[code]}. Free one place, add an extra or choose a larger plan.",
        details={"entitlement": code, "limit": limit, "used": used},
    )


async def refuse_beyond_limit(db: AsyncSession, code: str, record: Any) -> None:
    """BR-PLN-02: after a limit went down, the newest records above it can only be read or retired. Nothing is deleted."""
    tenant_id = current_tenant_id(db)
    limit = (await entitlements(db, tenant_id)).limits[code]
    if limit is None:
        return
    model = type(record)
    counts = {"max_outlets": lambda: Outlet.active.is_(True), "max_users": lambda: User.enabled.is_(True)}.get(code, lambda: Terminal.enabled.is_(True) & Terminal.revoked_at.is_(None))()
    ids = list((await db.execute(select(model.id).where(model.tenant_id == tenant_id, counts).order_by(model.created_at, model.id).execution_options(all_outlets=True))).scalars())
    if record.id in ids[limit:]:
        raise _reached(code, limit, len(ids), f"Your plan includes {limit} {LIMITS[code]}. This one is above the limit, so it can only be viewed or retired.")


async def recount(db: AsyncSession, now: datetime | None = None) -> None:
    """Writes the present use of everything that is counted. Runs with the regular checks, and after a place was freed."""
    tenant_id = current_tenant_id(db)
    now = now or datetime.now(timezone.utc)
    await db.flush()
    have = await entitlements(db, tenant_id, now)
    orders = (
        await db.execute(
            select(func.count()).select_from(Order).where(Order.tenant_id == tenant_id, Order.status != "cancelled", Order.business_date >= have.period_start, Order.business_date < have.period_end)
            .execution_options(all_outlets=True)
        )
    ).scalar_one()
    for code in (*LIMITS, ADVISED_ORDERS):
        counter = await _lock_counter(db, tenant_id, code, have.period_start)
        used = orders if code == ADVISED_ORDERS else (await db.execute(_used(code, tenant_id))).scalar_one()
        counter.used_value, counter.peak_value = used, max(counter.peak_value, used)
        await _warn(db, have, counter)
    await db.flush()


async def _warn(db: AsyncSession, have: Entitlements, counter: UsageCounter) -> None:
    """FR-151, FR-152: one notice at 80% and one at 100% in a period. The order volume is advice, so it gets one notice above 100%."""
    advice = counter.feature_code == ADVISED_ORDERS
    limit = have.advised_orders if advice else have.limits[counter.feature_code]
    if not limit or counter.used_value == limit == 1:  # "one outlet" is full from the first day, that is no news
        return
    percent = counter.used_value * 100 // limit
    reached = (100 if counter.used_value > limit else 0) if advice else 100 if percent >= 100 else 80 if percent >= 80 else 0
    if reached <= counter.warned_percent:
        return
    counter.warned_percent = reached
    if advice:
        title = f"More orders than your plan advises ({have.period_start.isoformat()})"
        message = f"{counter.used_value:,} orders since {have.period_start.isoformat()}; the plan is meant for about {limit:,} a month. You can go on selling without any limit."
    else:
        title = f"{counter.used_value} of {limit} {LIMITS[counter.feature_code]} in use"
        message = "The limit of your plan is reached. Add an extra or choose a larger plan before you need another one." if reached == 100 else "You are close to the limit of your plan."
    for user_id in await owners(db, counter.tenant_id):
        db.add(Notification(tenant_id=counter.tenant_id, user_id=user_id, severity="warning", category="plan", title=title, message=message, href="/subscription/usage"))


async def owners(db: AsyncSession, tenant_id: uuid.UUID, roles: tuple[str, ...] = ("OWN",)) -> list[uuid.UUID]:
    from app.core.deps import grant_is_effective

    now = datetime.now(timezone.utc)
    rows = (
        await db.execute(
            select(Grant).join(User, User.id == Grant.user_id)
            .where(Grant.tenant_id == tenant_id, Grant.role_code.in_(roles), Grant.active.is_(True), User.enabled.is_(True)).execution_options(all_outlets=True)
        )
    ).scalars()
    return sorted({g.user_id for g in rows if grant_is_effective(g, now)}, key=str)


async def usage_summary(db: AsyncSession, tenant_id: uuid.UUID) -> dict[str, Any]:
    """The page of the owner. Current use is counted now; the peak comes from the counters."""
    have = await entitlements(db, tenant_id)
    peaks = {
        c.feature_code: c for c in (await db.execute(select(UsageCounter).where(UsageCounter.tenant_id == tenant_id, UsageCounter.period_start == have.period_start))).scalars()
    }
    meters = []
    for code in (*LIMITS, ADVISED_ORDERS):
        used = peaks[code].used_value if code in peaks else 0
        if code != ADVISED_ORDERS:
            used = (await db.execute(_used(code, tenant_id))).scalar_one()
        limit = have.advised_orders if code == ADVISED_ORDERS else have.limits[code]
        meters.append({
            "code": code, "used": used, "peak": max(used, peaks[code].peak_value if code in peaks else 0), "limit": limit, "advice_only": code == ADVISED_ORDERS,
            "percent": round(used * 100 / limit) if limit else None,
        })
    plan = have.plan
    return {
        "plan": {
            "code": plan.code, "version": plan.version, "monthly_price": plan.monthly_price, "annual_price": plan.annual_price, "currency": plan.currency,
            "included_outlets": plan.included_outlets, "extra_outlet_price": plan.extra_outlet_price,
        } if plan else None,
        "status": have.subscription.status if have.subscription else None, "trial_ends_at": have.subscription.trial_ends_at if have.subscription else None,
        "period_start": have.period_start, "period_end": have.period_end, "meters": meters,
        "modules": [{"code": m, "included": m in have.modules} for m in (*SELLING, *OPTIONAL)],
    }


def end_of_day(day: date, zone: str) -> datetime:
    """An exception until 30 April is over on 1 May at 00:00 where the company is (TS-105)."""
    return datetime.combine(day + timedelta(days=1), datetime.min.time(), ZoneInfo(zone)).astimezone(timezone.utc)


# ─── What the SRS proposes (section 8.3); Appendix M leaves the decision to the operator ───────────────────────────────

_EVERY_MODULE = {f"module.{m}": True for m in (*SELLING, *OPTIONAL)}
_STARTER_MODULES = {f"module.{m}": True for m in (*SELLING, "REC", "INV")}
# The SRS names no order volumes. These two are our own proposal.
PLAN_FEATURES: dict[str, dict[str, int | bool | None]] = {
    "STARTER": {"max_outlets": 1, "max_terminals": 2, "max_users": 10, ADVISED_ORDERS: 3000, **_STARTER_MODULES},
    "GROWTH": {"max_outlets": 10, "terminals_per_outlet": 5, "users_per_outlet": 25, ADVISED_ORDERS: 15000, **_EVERY_MODULE, OFFLINE: True},
    "ENTERPRISE": {"max_outlets": None, "max_terminals": None, "max_users": None, ADVISED_ORDERS: None, **_EVERY_MODULE, OFFLINE: True, **{c: True for c in LATER}},
}
# The SRS names EXTRA_TERMINAL without a price. The prices are our own proposal.
ADDONS = (("EXTRA_TERMINAL", "Extra terminal", "ម៉ាស៊ីនបន្ថែម", "5.00", "max_terminals", 1), ("EXTRA_STAFF_10", "10 extra staff accounts", "គណនីបុគ្គលិកបន្ថែម ១០", "5.00", "max_users", 10))


async def ensure_price_list(db: AsyncSession) -> None:
    """Fills in what is missing. Rows that exist are never changed here (BR-PLN-01)."""
    known = set((await db.execute(select(PlanFeature.plan_id).distinct())).scalars())
    for plan in (await db.execute(select(Plan))).scalars().all():
        if plan.id not in known and plan.version == 1 and plan.code in PLAN_FEATURES:
            for code, value in PLAN_FEATURES[plan.code].items():
                db.add(PlanFeature(plan_id=plan.id, feature_code=code, limit_value=None if isinstance(value, bool) else value))
    have = set((await db.execute(select(Addon.code))).scalars())
    for code, name, name_km, price, feature, step in ADDONS:
        if code not in have:
            db.add(Addon(code=code, name=name, name_km=name_km, monthly_price=Decimal(price), feature_code=feature, quantity_step=step))
    await db.flush()


async def ensure_subscription(db: AsyncSession, tenant: Tenant) -> None:
    """A company from before the plans existed keeps everything it has: the plan by contract, without limits."""
    if (await db.execute(select(Subscription.id).where(Subscription.tenant_id == tenant.id))).first():
        return
    plan = (await db.execute(select(Plan).where(Plan.code == "ENTERPRISE").order_by(Plan.version).limit(1))).scalar_one()
    start = utc(tenant.live_at or tenant.created_at).date()
    db.add(Subscription(tenant_id=tenant.id, plan_id=plan.id, status="active", period_start=start, period_end=_add_months(start, 1)))
    await db.flush()
