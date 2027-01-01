"""M18, control plane: plan versions, add-ons and the exceptions that two people make together."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any
import re
import uuid

from fastapi import APIRouter, Body, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.platform import PlatformContext, _only_here, _tenant, require_platform
from app.core.database import get_control_db
from app.core.exceptions import AppError
from app.core.tenancy import enter_tenant, utc
from app.models.iam_mnu_prc import Tenant
from app.models.platform import Addon, EntitlementOverride, Plan, PlanFeature, PlatformUser, Subscription
from app.schemas.common import ok
from app.services.entitlements import FEATURE_CODES, LATER, LIMITS, NUMBERS, OFFLINE, OPTIONAL, PER_OUTLET, SELLING, end_of_day, usage_summary
from app.services.platform_audit import record_platform_event

public = APIRouter(prefix="/platform", tags=["M18 Plans"])
router = APIRouter(prefix="/platform", tags=["M18 Plans"], dependencies=[Depends(_only_here)])

_CODE = re.compile(r"[A-Z][A-Z0-9_]{1,31}")
_PRICES = ("monthly_price", "annual_price", "extra_outlet_price")


def _money(value: Any, field: str) -> Decimal:
    amount = Decimal(str(value if value not in (None, "") else 0))
    if not amount.is_finite() or amount < 0 or amount > 1_000_000 or amount != amount.quantize(Decimal("0.01")):
        raise AppError(422, "VALIDATION_ERROR", "Enter an amount with at most two decimals.", details={"field": field})
    return amount


def _whole(value: Any, field: str, least: int = 0) -> int:
    text = str(value).strip()
    if not text.isdigit() or not least <= int(text) <= 1_000_000:
        raise AppError(422, "VALIDATION_ERROR", f"Enter a whole number of {least} or more.", details={"field": field})
    return int(text)


def _stale(row: Any, payload: dict[str, Any]) -> None:
    if payload.get("row_version") != row.row_version:
        raise AppError(409, "STALE_VERSION", "Somebody else changed this record. Reload the page.")


async def _show_plans(db: AsyncSession, plans: list[Plan]) -> list[dict[str, Any]]:
    features: dict[uuid.UUID, dict[str, Any]] = {}
    for f in (await db.execute(select(PlanFeature).where(PlanFeature.plan_id.in_([p.id for p in plans])))).scalars():
        features.setdefault(f.plan_id, {})[f.feature_code] = f.limit_value if f.feature_code in NUMBERS else f.is_enabled
    clients = dict((await db.execute(select(Subscription.plan_id, func.count()).group_by(Subscription.plan_id))).tuples().all())
    return [
        {
            "id": p.id, "code": p.code, "version": p.version, "monthly_price": p.monthly_price, "annual_price": p.annual_price, "currency": p.currency, "included_outlets": p.included_outlets,
            "extra_outlet_price": p.extra_outlet_price, "published_at": p.published_at, "retired_at": p.retired_at, "row_version": p.row_version, "features": features.get(p.id, {}),
            "clients": clients.get(p.id, 0), "status": "retired" if p.retired_at else "published" if p.published_at else "draft",
        }
        for p in plans
    ]


def _offered(plans: list[Plan]) -> list[Plan]:
    """New clients get the newest published version of a plan."""
    newest: dict[str, Plan] = {}
    for p in plans:
        if p.published_at and not p.retired_at and (p.code not in newest or p.version > newest[p.code].version):
            newest[p.code] = p
    return list(newest.values())


async def _all_plans(db: AsyncSession) -> list[Plan]:
    return list((await db.execute(select(Plan).order_by(Plan.monthly_price, Plan.code, Plan.version.desc()))).scalars())


@public.get("/plans/catalogue")
async def plan_catalogue(db: AsyncSession = Depends(get_control_db)):
    """API-PLN-007, public: the plans a new client can choose."""
    hidden = {"clients", "row_version", "id", "status", "retired_at"}
    return ok([{k: v for k, v in p.items() if k not in hidden} for p in await _show_plans(db, _offered(await _all_plans(db)))])


@router.get("/plans")
async def list_plans(offered: bool = False, ctx: PlatformContext = Depends(require_platform("PLN:V"))):
    plans = await _all_plans(ctx.db)
    known = {"selling": SELLING, "optional": OPTIONAL, "options": (OFFLINE,), "later": LATER, "numbers": NUMBERS}
    return ok(await _show_plans(ctx.db, _offered(plans) if offered else plans), known)


async def _write_draft(db: AsyncSession, plan: Plan, payload: dict[str, Any]) -> None:
    for field in _PRICES:
        if field in payload:
            setattr(plan, field, _money(payload[field], field))
    if "included_outlets" in payload:
        plan.included_outlets = _whole(payload["included_outlets"], "included_outlets", 1)
    if isinstance(payload.get("features"), dict):
        unknown = set(payload["features"]) - set(FEATURE_CODES)
        if unknown:
            raise AppError(422, "VALIDATION_ERROR", f"Unknown feature: {', '.join(sorted(unknown))}.", details={"field": "features"})
        rows = {f.feature_code: f for f in (await db.execute(select(PlanFeature).where(PlanFeature.plan_id == plan.id))).scalars()}
        for code, value in payload["features"].items():
            if code in NUMBERS:
                # Empty = no limit
                limit, on = (None if value in (None, "") else _whole(value, code)), True
            else:
                limit, on = None, bool(value)
            if code in rows:
                rows[code].limit_value, rows[code].is_enabled = limit, on
            else:
                db.add(PlanFeature(plan_id=plan.id, feature_code=code, limit_value=limit, is_enabled=on))
    await db.flush()


@router.post("/plans", status_code=201)
async def create_plan_version(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("PLN:C"))):
    """API-PLN-002: the next version of a plan as a draft, starting from the present one."""
    code = str(payload.get("code") or "").strip().upper()
    if not _CODE.fullmatch(code) or len(code) > 24:
        raise AppError(422, "VALIDATION_ERROR", "The plan code needs 2 to 24 letters A-Z, digits or underscores.", details={"field": "code"})
    versions = [p for p in await _all_plans(ctx.db) if p.code == code]
    if any(p.published_at is None for p in versions):
        raise AppError(409, "DUPLICATE_DRAFT", "There is a draft of this plan already. Change or publish that one.")
    last = max(versions, key=lambda p: p.version, default=None)
    plan = Plan(
        code=code, version=last.version + 1 if last else 1, monthly_price=last.monthly_price if last else 0, annual_price=last.annual_price if last else 0,
        included_outlets=last.included_outlets if last else 1, extra_outlet_price=last.extra_outlet_price if last else 0,
    )
    ctx.db.add(plan)
    await ctx.db.flush()
    if last:
        for f in (await ctx.db.execute(select(PlanFeature).where(PlanFeature.plan_id == last.id))).scalars().all():
            ctx.db.add(PlanFeature(plan_id=plan.id, feature_code=f.feature_code, limit_value=f.limit_value, is_enabled=f.is_enabled))
    else:
        for module in SELLING:
            ctx.db.add(PlanFeature(plan_id=plan.id, feature_code=f"module.{module}"))
    await ctx.db.flush()
    await _write_draft(ctx.db, plan, payload)
    await record_platform_event(ctx.db, ctx.user, "PLAN_DRAFTED", detail={"plan": plan.code, "version": plan.version})
    await ctx.db.commit()
    return ok((await _show_plans(ctx.db, [plan]))[0])


async def _plan(db: AsyncSession, plan_id: uuid.UUID, lock: bool = False) -> Plan:
    stmt = select(Plan).where(Plan.id == plan_id)
    row = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Plan not found.")
    return row


@router.get("/plans/{plan_id}")
async def show_plan(plan_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("PLN:V"))):
    return ok((await _show_plans(ctx.db, [await _plan(ctx.db, plan_id)]))[0])


@router.patch("/plans/{plan_id}")
async def update_plan(plan_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("PLN:U"))):
    plan = await _plan(ctx.db, plan_id, lock=True)
    if plan.published_at is not None:
        raise AppError(409, "INVALID_STATE", "A published version never changes, because clients pay for it. Make a new version.")
    _stale(plan, payload)
    await _write_draft(ctx.db, plan, payload)
    plan.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "PLAN_DRAFT_CHANGED", detail={"plan": plan.code, "version": plan.version, "fields": sorted(set(payload) - {"row_version"})})
    await ctx.db.commit()
    return ok((await _show_plans(ctx.db, [plan]))[0])


@router.post("/plans/{plan_id}/{action}")
async def publish_or_retire_plan(plan_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("PLN:M"))):
    plan = await _plan(ctx.db, plan_id, lock=True)
    if action not in {"publish", "retire"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    _stale(plan, payload)
    now = datetime.now(timezone.utc)
    if action == "publish":
        if plan.published_at is not None:
            raise AppError(409, "INVALID_STATE", "This version is published already.")
        await _refuse_unusable(ctx.db, plan)
        plan.published_at = now
    else:
        if plan.published_at is None or plan.retired_at is not None:
            raise AppError(409, "INVALID_STATE", "Only a published version can be retired.")
        plan.retired_at = now
    plan.row_version += 1
    await record_platform_event(ctx.db, ctx.user, f"PLAN_{action.upper()}{'ED' if action == 'publish' else 'D'}", detail={"plan": plan.code, "version": plan.version, "monthly_price": plan.monthly_price})
    await ctx.db.commit()
    return ok((await _show_plans(ctx.db, [plan]))[0])


async def _refuse_unusable(db: AsyncSession, plan: Plan) -> None:
    rows = {f.feature_code: f for f in (await db.execute(select(PlanFeature).where(PlanFeature.plan_id == plan.id))).scalars() if f.is_enabled}
    missing = [m for m in SELLING if f"module.{m}" not in rows]
    if missing:
        raise AppError(422, "PLAN_INCOMPLETE", "A client must be able to sell with every plan. Switch these modules on: " + ", ".join(missing) + ".", details={"missing": missing})
    per_outlet = {code: each for each, code in PER_OUTLET.items()}
    for code in LIMITS:
        row = rows.get(code) or rows.get(per_outlet.get(code, ""))
        if row is None or row.limit_value == 0:
            raise AppError(422, "PLAN_INCOMPLETE", f"Enter a limit for {LIMITS[code]}, or leave it empty for no limit.", details={"field": code})
    outlets = rows["max_outlets"].limit_value
    if outlets is not None and plan.included_outlets > outlets:
        raise AppError(422, "PLAN_INCOMPLETE", "The plan includes more outlets than it allows.", details={"field": "included_outlets"})


# ─── Add-ons (FR-154) ──────────────────────────────────────────────────────

def _show_addon(a: Addon) -> dict[str, Any]:
    return {
        "id": a.id, "code": a.code, "name": a.name, "name_km": a.name_km, "monthly_price": a.monthly_price, "currency": a.currency, "feature_code": a.feature_code,
        "quantity_step": a.quantity_step, "retired_at": a.retired_at, "row_version": a.row_version,
    }


@router.get("/addons")
async def list_addons(ctx: PlatformContext = Depends(require_platform("PLN:V"))):
    return ok([_show_addon(a) for a in (await ctx.db.execute(select(Addon).order_by(Addon.code))).scalars()], {"features": list(LIMITS)})


@router.post("/addons", status_code=201)
async def create_addon(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("PLN:C"))):
    code, name = str(payload.get("code") or "").strip().upper(), str(payload.get("name") or "").strip()
    if not _CODE.fullmatch(code) or not name or len(name) > 120:
        raise AppError(422, "VALIDATION_ERROR", "Enter a name, and a code of letters A-Z, digits or underscores.")
    if payload.get("feature_code") not in LIMITS:
        raise AppError(422, "VALIDATION_ERROR", "Choose what the add-on raises.", details={"field": "feature_code"})
    if (await ctx.db.execute(select(Addon.id).where(Addon.code == code))).first():
        raise AppError(409, "DUPLICATE_ADDON", "There is an add-on with this code.")
    row = Addon(
        code=code, name=name, name_km=str(payload.get("name_km") or "").strip()[:120], monthly_price=_money(payload.get("monthly_price"), "monthly_price"),
        feature_code=payload["feature_code"], quantity_step=_whole(payload.get("quantity_step") or 1, "quantity_step", 1),
    )
    ctx.db.add(row)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "ADDON_CREATED", detail={"addon": code, "price": row.monthly_price})
    await ctx.db.commit()
    return ok(_show_addon(row))


async def _addon(db: AsyncSession, addon_id: uuid.UUID) -> Addon:
    row = (await db.execute(select(Addon).where(Addon.id == addon_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Add-on not found.")
    return row


@router.patch("/addons/{addon_id}")
async def update_addon(addon_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("PLN:U"))):
    """What an add-on raises and by how much is fixed: clients have bought it."""
    row = await _addon(ctx.db, addon_id)
    _stale(row, payload)
    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name or len(name) > 120:
            raise AppError(422, "VALIDATION_ERROR", "Enter a name.", details={"field": "name"})
        row.name = name
    if "name_km" in payload:
        row.name_km = str(payload["name_km"]).strip()[:120]
    if "monthly_price" in payload:
        row.monthly_price = _money(payload["monthly_price"], "monthly_price")
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "ADDON_CHANGED", detail={"addon": row.code, "price": row.monthly_price})
    await ctx.db.commit()
    return ok(_show_addon(row))


@router.post("/addons/{addon_id}/retire")
async def retire_addon(addon_id: uuid.UUID, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("PLN:M"))):
    row = await _addon(ctx.db, addon_id)
    _stale(row, payload)
    if row.retired_at is not None:
        raise AppError(409, "INVALID_STATE", "This add-on is retired already.")
    row.retired_at = datetime.now(timezone.utc)
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "ADDON_RETIRED", detail={"addon": row.code})
    await ctx.db.commit()
    return ok(_show_addon(row))


# ─── Exceptions (FR-153, BR-PLN-04, SEC-40) ────────────────────────────────

async def _show_overrides(db: AsyncSession, rows: list[EntitlementOverride]) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    people = dict((await db.execute(select(PlatformUser.id, PlatformUser.full_name))).tuples().all())
    names = dict((await db.execute(select(Tenant.id, Tenant.name).where(Tenant.id.in_([r.tenant_id for r in rows])))).tuples().all())
    return [
        {
            "id": r.id, "tenant_id": r.tenant_id, "company": names.get(r.tenant_id, ""), "feature_code": r.feature_code, "limit_value": r.limit_value, "ends_on": r.ends_on, "reason": r.reason,
            "status": "ended" if r.status != "revoked" and now >= utc(r.expires_at) else r.status, "proposed_by_id": r.created_by, "proposed_by": people.get(r.created_by, ""),
            "approved_by": people.get(r.approved_by, "") if r.approved_by else None, "approved_at": r.approved_at, "created_at": utc(r.created_at), "row_version": r.row_version,
        }
        for r in rows
    ]


@router.get("/entitlement-overrides")
async def list_overrides(ctx: PlatformContext = Depends(require_platform("PLN:V"))):
    rows = (await ctx.db.execute(select(EntitlementOverride).order_by(EntitlementOverride.created_at.desc()).limit(200))).scalars().all()
    return ok(await _show_overrides(ctx.db, list(rows)), {"features": list(LIMITS)})


@router.post("/entitlement-overrides", status_code=201)
async def propose_override(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("PLN:C"))):
    tenant = await _tenant(ctx.db, uuid.UUID(str(payload.get("tenant_id"))))
    if payload.get("feature_code") not in LIMITS:
        raise AppError(422, "VALIDATION_ERROR", "Choose the limit.", details={"field": "feature_code"})
    reason = str(payload.get("reason") or "").strip()
    if not reason or len(reason) > 300:
        raise AppError(422, "REASON_REQUIRED", "Give a reason with at most 300 characters.", details={"field": "reason"})
    if not payload.get("ends_on"):
        raise AppError(422, "END_DATE_REQUIRED", "An exception always has an end date.", details={"field": "ends_on"})
    ends_on = date.fromisoformat(str(payload["ends_on"]))
    expires = end_of_day(ends_on, tenant.default_zone)
    if expires <= datetime.now(timezone.utc):
        raise AppError(422, "END_DATE_REQUIRED", "The end date is in the past.", details={"field": "ends_on"})
    await enter_tenant(ctx.db, tenant.id)
    row = EntitlementOverride(
        tenant_id=tenant.id, created_by=ctx.user.id, feature_code=payload["feature_code"], limit_value=_whole(payload.get("limit_value"), "limit_value", 1), ends_on=ends_on, expires_at=expires, reason=reason,
    )
    ctx.db.add(row)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "EXCEPTION_PROPOSED", tenant.id, {"limit": row.feature_code, "value": row.limit_value, "ends_on": ends_on, "reason": reason})
    await ctx.db.commit()
    return ok((await _show_overrides(ctx.db, [row]))[0])


@router.post("/entitlement-overrides/{override_id}/{action}")
async def decide_override(override_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("PLN:M"))):
    if action not in {"approve", "revoke"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    row = (await ctx.db.execute(select(EntitlementOverride).where(EntitlementOverride.id == override_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Exception not found.")
    _stale(row, payload)
    now = datetime.now(timezone.utc)
    if now >= utc(row.expires_at) or row.status == "revoked" or (action == "approve" and row.status != "proposed"):
        raise AppError(409, "INVALID_STATE", "This exception is over or was decided already.")
    if action == "approve":
        if row.created_by == ctx.user.id:
            raise AppError(403, "SECOND_PERSON_REQUIRED", "Another platform administrator must approve this exception.")
        row.status, row.approved_by, row.approved_at = "approved", ctx.user.id, now
    else:
        row.status = "revoked"
    row.row_version += 1
    await enter_tenant(ctx.db, row.tenant_id)
    await record_platform_event(ctx.db, ctx.user, "EXCEPTION_APPROVED" if action == "approve" else "EXCEPTION_REVOKED", row.tenant_id, {"limit": row.feature_code, "value": row.limit_value, "ends_on": row.ends_on})
    await ctx.db.commit()
    return ok((await _show_overrides(ctx.db, [row]))[0])


@router.get("/tenants/{tenant_id}/usage")
async def tenant_usage(tenant_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("PLN:V"))):
    """Numbers of outlets, terminals, accounts and orders. No sales amount and no guest (BR-PAD-02)."""
    await _tenant(ctx.db, tenant_id)
    await enter_tenant(ctx.db, tenant_id)
    return ok(await usage_summary(ctx.db, tenant_id))
