"""M18 for one company: what its plan includes, how much is used, and extras. Also what the pages ask for once a minute."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_control_db, get_db
from app.core.deps import CurrentUserContext, get_current_user, require_permission
from app.core.exceptions import AppError
from app.core.tenancy import utc
from app.models.platform import Addon, PlatformInvoice, Subscription, SubscriptionAddon, SupportGrant
from app.schemas.common import ok
from app.services.billing import billing_day, left_to_pay, next_step, steps_done
from app.services.common import record_audit_event
from app.services.entitlements import entitlements, subscribed, usage_summary
from app.services.operations import announcements_for, flags_for

router = APIRouter(tags=["M18 Plan and usage"])


@router.get("/workspace/entitlements/current")
async def current_entitlements(ctx: CurrentUserContext = Depends(require_permission("pln.entitlements:V")), db: AsyncSession = Depends(get_db)):
    have = await entitlements(db, ctx.tenant_id)
    return ok({"plan": have.plan.code if have.plan else None, "version": have.plan.version if have.plan else None, "limits": have.limits, "advised_orders": have.advised_orders, "modules": sorted(have.modules)})


@router.get("/workspace/usage/summary")
async def show_usage(ctx: CurrentUserContext = Depends(require_permission("pln.usage:V")), db: AsyncSession = Depends(get_db)):
    return ok(await usage_summary(db, ctx.tenant_id))


@router.get("/workspace/bulletin")
async def bulletin(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db), control: AsyncSession = Depends(get_control_db)):
    """API-PAD-031 for everybody who is signed in: notices, switched-on features, and requests of the support that wait for an answer."""
    now = datetime.now(timezone.utc)
    sub, plan = await subscribed(db, ctx.tenant_id)
    waiting = 0
    if {"OWN", "ADM"} & set(ctx.role_codes):
        waiting = (await db.execute(select(func.count()).select_from(SupportGrant).where(SupportGrant.status == "requested", SupportGrant.expires_at > now))).scalar_one()
    return ok({
        "announcements": await announcements_for(control, ctx.tenant_id, plan.code if plan else None, now), "flags": await flags_for(control, ctx.tenant_id),
        "support_requests": waiting, "support": ctx.support, "billing": await _money_news(db, sub, now) if sub and ctx.can("SUB", "view") and not ctx.support else None,
        "workspace_status": ctx.workspace_status,
    })


async def _money_news(db: AsyncSession, sub: Subscription, now: datetime) -> dict[str, Any] | None:
    """What the owner has to know on every page: the end of the trial, or an invoice that is late."""
    late = (await db.execute(select(PlatformInvoice).where(PlatformInvoice.status == "overdue").order_by(PlatformInvoice.due_on).limit(1))).scalar_one_or_none()
    if late is not None:
        step = next_step(late, (await steps_done(db, [late.id])).get(late.id, []))
        return {"kind": "overdue", "doc_no": late.doc_no, "left": left_to_pay(late), "currency": late.currency, "days": max(0, (billing_day(now) - late.due_on).days), "next_step": step["next_step"], "next_on": step["next_on"]}
    if sub.status == "trialing" and sub.trial_ends_at:
        left = (billing_day(utc(sub.trial_ends_at)) - billing_day(now)).days
        return {"kind": "trial", "days": max(0, left)} if left <= 7 else None
    return {"kind": sub.status, "until": sub.period_end} if sub.status in {"expired", "cancelling", "cancelled"} else None


# ─── Extras (FR-154) ───────────────────────────────────────────────────────

def _line(row: SubscriptionAddon, addon: Addon) -> dict[str, Any]:
    return {
        "id": row.id, "addon_id": addon.id, "code": addon.code, "name": addon.name, "name_km": addon.name_km, "feature_code": addon.feature_code, "quantity": row.quantity,
        "adds": row.quantity * addon.quantity_step, "monthly_price": addon.monthly_price, "currency": addon.currency, "monthly_total": (addon.monthly_price * row.quantity).quantize(Decimal("0.01")),
        "since": row.created_at, "row_version": row.row_version,
    }


@router.get("/billing/subscription-addons")
async def list_extras(ctx: CurrentUserContext = Depends(require_permission("sub.subscription_addons:V")), db: AsyncSession = Depends(get_db)):
    """What the company has, and what it can still add. Each entry is one line of the next invoice."""
    mine = (await db.execute(select(SubscriptionAddon, Addon).join(Addon, Addon.id == SubscriptionAddon.addon_id).where(SubscriptionAddon.ended_at.is_(None)).order_by(Addon.code))).tuples().all()
    offered = (await db.execute(select(Addon).where(Addon.retired_at.is_(None)).order_by(Addon.code))).scalars()
    return ok([_line(r, a) for r, a in mine], {
        "offered": [
            {"id": a.id, "code": a.code, "name": a.name, "name_km": a.name_km, "feature_code": a.feature_code, "quantity_step": a.quantity_step, "monthly_price": a.monthly_price, "currency": a.currency}
            for a in offered
        ]
    })


@router.post("/billing/subscription-addons", status_code=201)
async def add_extra(payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("sub.subscription_addons:C", require_2fa=True)), db: AsyncSession = Depends(get_db)):
    """Counts at once. The owner sent the price that was on the screen; another price is refused instead of charged."""
    addon = (await db.execute(select(Addon).where(Addon.id == uuid.UUID(str(payload.get("addon_id"))), Addon.retired_at.is_(None)))).scalar_one_or_none()
    quantity = payload.get("quantity", 1)
    if addon is None:
        raise AppError(404, "NOT_FOUND", "This extra is not offered any more.")
    if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= 100:
        raise AppError(422, "VALIDATION_ERROR", "Enter a quantity between 1 and 100.", details={"field": "quantity"})
    if Decimal(str(payload.get("monthly_price"))) != addon.monthly_price:
        raise AppError(409, "PRICE_CHANGED", "The price has changed. Reload the page and look at it again.")
    have = await entitlements(db, ctx.tenant_id)
    if have.subscription is None:
        raise AppError(409, "INVALID_STATE", "This company has no subscription.")
    if have.limits.get(addon.feature_code) is None:
        raise AppError(409, "NOT_NEEDED", "Your plan has no limit here, so this extra would change nothing.")
    row = (await db.execute(select(SubscriptionAddon).where(SubscriptionAddon.addon_id == addon.id, SubscriptionAddon.ended_at.is_(None)).with_for_update())).scalar_one_or_none()
    if row is not None:
        # One line on the invoice for each kind of extra
        row.quantity += quantity
        row.updated_by = ctx.user.id
        row.row_version += 1
    else:
        row = SubscriptionAddon(tenant_id=ctx.tenant_id, created_by=ctx.user.id, subscription_id=have.subscription.id, addon_id=addon.id, quantity=quantity)
        db.add(row)
    await db.flush()
    await record_audit_event(db, ctx.tenant_id, ctx.user.login_name, "EXTRA_ADDED", str(row.id), {"extra": addon.code, "added": quantity, "quantity": row.quantity, "monthly_price": str(addon.monthly_price)}, created_by=ctx.user.id)
    await db.commit()
    return ok(_line(row, addon))


@router.post("/billing/subscription-addons/{line_id}/cancel")
async def remove_extra(line_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.subscription_addons:M", require_2fa=True)), db: AsyncSession = Depends(get_db)):
    """The limit goes down at once. Records above it stay and can be read (BR-PLN-02)."""
    found = (
        await db.execute(select(SubscriptionAddon, Addon).join(Addon, Addon.id == SubscriptionAddon.addon_id).where(SubscriptionAddon.id == line_id, SubscriptionAddon.ended_at.is_(None)).with_for_update(of=SubscriptionAddon))
    ).first()
    if found is None:
        raise AppError(404, "NOT_FOUND", "Extra not found.")
    row, addon = found
    row.ended_at, row.updated_by = datetime.now(timezone.utc), ctx.user.id
    row.row_version += 1
    await record_audit_event(db, ctx.tenant_id, ctx.user.login_name, "EXTRA_REMOVED", str(row.id), {"extra": addon.code, "quantity": row.quantity}, created_by=ctx.user.id)
    await db.commit()
    return ok({"id": row.id, "ended_at": row.ended_at})
