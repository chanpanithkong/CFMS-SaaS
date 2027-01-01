"""M21, control plane: health of the companies, notices, incidents and feature releases."""
from datetime import date, datetime, timezone
from typing import Any
import re
import uuid

from fastapi import APIRouter, Body, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.platform import PlatformContext, _only_here, require_platform
from app.api.v1.platform_plans import _stale, _whole
from app.core.database import get_control_db
from app.core.exceptions import AppError
from app.core.tenancy import UNREACHABLE, utc
from app.models.iam_mnu_prc import Tenant
from app.models.platform import Announcement, FeatureFlag, Incident, Plan, Subscription, SupportTicket, TenantHealth
from app.schemas.common import ok
from app.services.operations import COMPONENTS, INCIDENT_WAYS, in_rollout, in_trouble, show_incident, status_now, write_status
from app.services.platform_audit import record_platform_event
from app.services.support import OPEN

public = APIRouter(prefix="/platform", tags=["M21 Status page"])
router = APIRouter(prefix="/platform", tags=["M21 Operation"], dependencies=[Depends(_only_here)])


# ─── Health (FR-183) ───────────────────────────────────────────────────────

@router.get("/tenant-health")
async def tenant_health(ctx: PlatformContext = Depends(require_platform("PAD:V"))):
    """Companies in trouble first. Counts and times only: no amount, no guest."""
    now = datetime.now(timezone.utc)
    newest = select(TenantHealth.tenant_id, func.max(TenantHealth.measured_at).label("at")).group_by(TenantHealth.tenant_id).subquery()
    rows = (
        await ctx.db.execute(
            select(Tenant, TenantHealth, Plan.code)
            .outerjoin(newest, newest.c.tenant_id == Tenant.id)
            .outerjoin(TenantHealth, (TenantHealth.tenant_id == Tenant.id) & (TenantHealth.measured_at == newest.c.at))
            .outerjoin(Subscription, Subscription.tenant_id == Tenant.id)
            .outerjoin(Plan, Plan.id == Subscription.plan_id)
            .where(Tenant.status.not_in(UNREACHABLE))
        )
    ).tuples().all()
    lines = [
        {
            "tenant_id": t.id, "company": t.name, "code": t.code, "plan_code": plan, "status": t.status_now(), "in_trouble": bool(h and in_trouble(h, now)),
            "error_rate": f"{h.error_rate * 100:.2f}" if h else None, "active_terminals": h.active_terminals if h else None, "unsynced_batches": h.unsynced_batches if h else None,
            "last_order_at": h.last_order_at if h else None, "measured_at": utc(h.updated_at) if h else None,
        }
        for t, h, plan in rows
    ]
    lines.sort(key=lambda x: (not x["in_trouble"], -float(x["error_rate"] or 0), x["company"].lower()))
    open_tickets = select(func.count()).select_from(SupportTicket).where(SupportTicket.status.in_(OPEN))
    return ok(lines, {
        "companies": len(lines), "in_trouble": sum(x["in_trouble"] for x in lines), "active_terminals": sum(x["active_terminals"] or 0 for x in lines),
        "open_tickets": (await ctx.db.execute(open_tickets)).scalar_one(),
        "missed_tickets": (await ctx.db.execute(open_tickets.where(SupportTicket.first_responded_at.is_(None), SupportTicket.first_response_due_at < now))).scalar_one(),
        "open_incidents": (await ctx.db.execute(select(func.count()).select_from(Incident).where(Incident.resolved_at.is_(None)))).scalar_one(),
    })


# ─── Notices (FR-184) ──────────────────────────────────────────────────────

def _text(payload: dict[str, Any], field: str, limit: int, needed: bool = True) -> str:
    value = str(payload.get(field) or "").strip()
    if (needed and not value) or len(value) > limit:
        raise AppError(422, "VALIDATION_ERROR", f"Enter the text in English and Khmer, with at most {limit} characters.", details={"field": field})
    return value


def _moment(payload: dict[str, Any], field: str, default: datetime | None = None) -> datetime:
    raw = payload.get(field)
    if not raw:
        if default is None:
            raise AppError(422, "VALIDATION_ERROR", "Enter a date and time.", details={"field": field})
        return default
    value = datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise AppError(422, "VALIDATION_ERROR", "The time needs a time zone.", details={"field": field})
    return value.astimezone(timezone.utc)


async def _audience(db: AsyncSession, value: Any) -> dict[str, Any]:
    value = value if isinstance(value, dict) else {"all": True}
    if value.get("plans"):
        known = set((await db.execute(select(Plan.code))).scalars())
        if not set(value["plans"]) <= known:
            raise AppError(422, "VALIDATION_ERROR", "Choose who sees the notice.", details={"field": "audience"})
        return {"plans": sorted(set(value["plans"]))}
    if value.get("tenants"):
        return {"tenants": await _known_tenants(db, value["tenants"])}
    if value.get("all"):
        return {"all": True}
    raise AppError(422, "VALIDATION_ERROR", "Choose who sees the notice.", details={"field": "audience"})


async def _known_tenants(db: AsyncSession, ids: Any) -> list[str]:
    wanted = {uuid.UUID(str(i)) for i in ids}
    found = set((await db.execute(select(Tenant.id).where(Tenant.id.in_(wanted)))).scalars())
    if wanted != found:
        raise AppError(422, "VALIDATION_ERROR", "Choose companies from the list.")
    return sorted(map(str, wanted))


def _show_notice(a: Announcement) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    status = "retired" if a.retired_at else "draft" if not a.published_at else "over" if now >= utc(a.ends_at) else "planned" if now < utc(a.starts_at) else "shown"
    return {
        "id": a.id, "title_en": a.title_en, "title_km": a.title_km, "body_en": a.body_en, "body_km": a.body_km, "audience": a.audience, "starts_at": utc(a.starts_at), "ends_at": utc(a.ends_at),
        "status": status, "row_version": a.row_version,
    }


async def _write_notice(db: AsyncSession, row: Announcement, payload: dict[str, Any]) -> None:
    row.title_en, row.title_km = _text(payload, "title_en", 160), _text(payload, "title_km", 160)
    row.body_en, row.body_km = _text(payload, "body_en", 2000, False), _text(payload, "body_km", 2000, False)
    if bool(row.body_en) != bool(row.body_km):
        raise AppError(422, "VALIDATION_ERROR", "Enter the text in both languages.", details={"field": "body_km"})
    row.audience = await _audience(db, payload.get("audience"))
    row.starts_at, row.ends_at = _moment(payload, "starts_at", datetime.now(timezone.utc)), _moment(payload, "ends_at")
    if row.ends_at <= row.starts_at:
        raise AppError(422, "VALIDATION_ERROR", "The end is before the start.", details={"field": "ends_at"})


async def _one(db: AsyncSession, model: Any, row_id: uuid.UUID) -> Any:
    row = (await db.execute(select(model).where(model.id == row_id).with_for_update())).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Record not found.")
    return row


@router.get("/announcements")
async def list_notices(ctx: PlatformContext = Depends(require_platform("NTC:V"))):
    return ok([_show_notice(a) for a in (await ctx.db.execute(select(Announcement).order_by(Announcement.created_at.desc()).limit(200))).scalars()])


@router.post("/announcements", status_code=201)
async def create_notice(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("NTC:C"))):
    row = Announcement(created_by=ctx.user.id)
    await _write_notice(ctx.db, row, payload)
    ctx.db.add(row)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "NOTICE_CREATED", detail={"title": row.title_en})
    await ctx.db.commit()
    return ok(_show_notice(row))


@router.patch("/announcements/{notice_id}")
async def update_notice(notice_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("NTC:U"))):
    row = await _one(ctx.db, Announcement, notice_id)
    _stale(row, payload)
    if row.published_at is not None:
        raise AppError(409, "INVALID_STATE", "A published notice stays as it was read. Retire it and write a new one.")
    await _write_notice(ctx.db, row, payload)
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "NOTICE_CHANGED", detail={"title": row.title_en})
    await ctx.db.commit()
    return ok(_show_notice(row))


@router.post("/announcements/{notice_id}/{action}")
async def publish_or_retire_notice(notice_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("NTC:M"))):
    row = await _one(ctx.db, Announcement, notice_id)
    _stale(row, payload)
    now = datetime.now(timezone.utc)
    if action == "publish" and row.published_at is None and utc(row.ends_at) > now:
        row.published_at = now
    elif action == "retire" and row.published_at is not None and row.retired_at is None:
        row.retired_at = now
    elif action in {"publish", "retire"}:
        raise AppError(409, "INVALID_STATE", "This is not possible for this notice any more.")
    else:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "NOTICE_PUBLISHED" if action == "publish" else "NOTICE_RETIRED", detail={"title": row.title_en})
    await ctx.db.commit()
    return ok(_show_notice(row))


# ─── Incidents (FR-184) ────────────────────────────────────────────────────

@public.get("/incidents/status")
async def public_status(db: AsyncSession = Depends(get_control_db)):
    """API-PAD-044, public. The page at /status reads a file instead, so it also works while this server does not."""
    return ok(await status_now(db, datetime.now(timezone.utc)))


def _show(i: Incident) -> dict[str, Any]:
    return {**show_incident(i), "published_at": i.published_at, "next": sorted(INCIDENT_WAYS[i.status]), "row_version": i.row_version}


@router.get("/incidents")
async def list_incidents(ctx: PlatformContext = Depends(require_platform("INC:V"))):
    return ok([_show(i) for i in (await ctx.db.execute(select(Incident).order_by(Incident.started_at.desc()).limit(200))).scalars()], {"components": COMPONENTS})


@router.post("/incidents", status_code=201)
async def create_incident(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("INC:C"))):
    if payload.get("severity") not in {"critical", "major", "minor"} or payload.get("component") not in COMPONENTS:
        raise AppError(422, "VALIDATION_ERROR", "Choose a severity and a component.")
    now = datetime.now(timezone.utc)
    started = _moment(payload, "started_at", now)
    if started > now:
        raise AppError(422, "VALIDATION_ERROR", "An incident cannot start in the future.", details={"field": "started_at"})
    row = Incident(
        created_by=ctx.user.id, severity=payload["severity"], component=payload["component"], public_message_en=_text(payload, "message_en", 2000), public_message_km=_text(payload, "message_km", 2000), started_at=started,
    )
    ctx.db.add(row)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "INCIDENT_CREATED", detail={"component": row.component, "severity": row.severity})
    await ctx.db.commit()
    return ok(_show(row))


@router.post("/incidents/{incident_id}/{action}")
async def work_on_incident(incident_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("INC:M"))):
    """publish shows it to everybody; update and resolve add what is known now, in both languages."""
    row = await _one(ctx.db, Incident, incident_id)
    _stale(row, payload)
    now = datetime.now(timezone.utc)
    if action == "publish":
        if row.published_at is not None:
            raise AppError(409, "INVALID_STATE", "This incident is published already.")
        row.published_at = now
    elif action in {"update", "resolve"}:
        to = "resolved" if action == "resolve" else str(payload.get("status") or row.status)
        # The same state again is a new message about it
        if row.status == "resolved" or (to != row.status and to not in INCIDENT_WAYS[row.status]):
            raise AppError(409, "INVALID_STATE", f"An incident that is {row.status} cannot become {to}.", details={"allowed": sorted(INCIDENT_WAYS[row.status])})
        en, km = _text(payload, "message_en", 2000), _text(payload, "message_km", 2000)
        row.timeline = [*row.timeline, {"at": now.isoformat(), "status": row.status, "en": row.public_message_en, "km": row.public_message_km}]
        row.status, row.public_message_en, row.public_message_km = to, en, km
        row.resolved_at = now if to == "resolved" else None
    else:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, f"INCIDENT_{action.upper()}", detail={"component": row.component, "status": row.status})
    await ctx.db.commit()
    write_status(await status_now(ctx.db, now))
    return ok(_show(row))


# ─── Feature releases (FR-185) ─────────────────────────────────────────────

async def _show_flags(db: AsyncSession, flags: list[FeatureFlag]) -> list[dict[str, Any]]:
    companies = dict((await db.execute(select(Tenant.id, Tenant.name).where(Tenant.status.not_in(UNREACHABLE)))).tuples().all())
    today = datetime.now(timezone.utc).date()
    return [
        {
            "id": f.id, "code": f.code, "note": f.note, "rollout_percent": f.rollout_percent, "tenant_allowlist": f.tenant_allowlist, "pilots": [companies.get(uuid.UUID(t), "") for t in f.tenant_allowlist],
            "enabled_for": sum(in_rollout(f, t) for t in companies), "companies": len(companies), "removal_due_on": f.removal_due_on, "overdue": f.removal_due_on < today, "row_version": f.row_version,
        }
        for f in flags
    ]


@router.get("/feature-flags")
async def list_flags(ctx: PlatformContext = Depends(require_platform("FLG:V"))):
    return ok(await _show_flags(ctx.db, list((await ctx.db.execute(select(FeatureFlag).order_by(FeatureFlag.code))).scalars())))


@router.post("/feature-flags", status_code=201)
async def create_flag(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("FLG:C"))):
    code = str(payload.get("code") or "").strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,47}", code):
        raise AppError(422, "VALIDATION_ERROR", "The name needs 3 to 48 letters a-z, digits or underscores.", details={"field": "code"})
    if not payload.get("removal_due_on"):
        raise AppError(422, "VALIDATION_ERROR", "Enter the date by which the flag is removed.", details={"field": "removal_due_on"})
    if (await ctx.db.execute(select(FeatureFlag.id).where(FeatureFlag.code == code))).first():
        raise AppError(409, "DUPLICATE_FLAG", "There is a flag with this name.")
    row = FeatureFlag(code=code, note=str(payload.get("note") or "").strip()[:300], removal_due_on=date.fromisoformat(str(payload["removal_due_on"])), rollout_percent=0, tenant_allowlist=[])
    ctx.db.add(row)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "FLAG_CREATED", detail={"flag": code})
    await ctx.db.commit()
    return ok((await _show_flags(ctx.db, [row]))[0])


@router.post("/feature-flags/{flag_id}/rollout")
async def roll_out(flag_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("FLG:M"))):
    row = await _one(ctx.db, FeatureFlag, flag_id)
    _stale(row, payload)
    percent = _whole(payload.get("rollout_percent", row.rollout_percent), "rollout_percent")
    if percent > 100:
        raise AppError(422, "VALIDATION_ERROR", "Enter a percentage between 0 and 100.", details={"field": "rollout_percent"})
    row.rollout_percent = percent
    if "tenant_allowlist" in payload:
        row.tenant_allowlist = await _known_tenants(ctx.db, payload["tenant_allowlist"])
    row.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "FLAG_ROLLOUT", detail={"flag": row.code, "percent": percent, "pilots": len(row.tenant_allowlist)})
    await ctx.db.commit()
    return ok((await _show_flags(ctx.db, [row]))[0])


@router.delete("/feature-flags/{flag_id}")
async def delete_flag(flag_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("FLG:M"))):
    row = await _one(ctx.db, FeatureFlag, flag_id)
    if row.rollout_percent or row.tenant_allowlist:
        raise AppError(409, "IN_USE", "Switch the feature off for everybody first.")
    await ctx.db.delete(row)
    await record_platform_event(ctx.db, ctx.user, "FLAG_DELETED", detail={"flag": row.code})
    await ctx.db.commit()
    return ok({"deleted": True})
