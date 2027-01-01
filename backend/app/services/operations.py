"""M21, operation of the platform: health of the companies, notices, incidents with the public status page, and feature flags."""
from datetime import datetime, timedelta
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import tempfile
from typing import Any
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import metrics
from app.core.config import settings
from app.core.tenancy import utc
from app.models.bil_pay_fin import Shift
from app.models.flr_ord_kds import Order
from app.models.platform import Announcement, FeatureFlag, Incident, RequestCount, SupportTicket, TenantHealth
from app.services.offline import waiting_uploads
from app.services.platform_audit import record_platform_event
from app.services.support import OPEN, write_down_ends

COMPONENTS = ("ordering", "payments", "kitchen", "reporting", "sign_in")
INCIDENT_WAYS: dict[str, set[str]] = {
    "investigating": {"identified", "resolved"}, "identified": {"monitoring"}, "monitoring": {"resolved"}, "resolved": set(),
}
TROUBLE_RATE = Decimal("0.02")
TROUBLE_MINUTES = 10
# The error rate shown is that of the last minutes
RATE_MINUTES = 5
STATUS_DAYS = 90


# ─── Health (FR-183) ───────────────────────────────────────────────────────

async def last_activity(db: AsyncSession, now: datetime) -> dict[str, Any]:
    """Read in the company's own session: terminals with an open shift or an order in the last hour, and the last order."""
    hour_ago = now - timedelta(hours=1)
    everywhere = {"all_outlets": True}
    busy = set((await db.execute(select(Order.terminal_id).where(Order.created_at >= hour_ago).distinct().execution_options(**everywhere))).scalars())
    busy |= set((await db.execute(select(Shift.terminal_id).where(Shift.status == "open").distinct().execution_options(**everywhere))).scalars())
    last = (await db.execute(select(func.max(Order.created_at)).where(Order.status != "cancelled").execution_options(**everywhere))).scalar_one()
    return {"active_terminals": len(busy - {None}), "last_order_at": utc(last) if last else None, "unsynced": await waiting_uploads(db)}


async def save_request_counts(control: AsyncSession, now: datetime) -> None:
    dialect = postgresql if control.get_bind().dialect.name == "postgresql" else sqlite
    for tenant_id, minute, requests, failed in metrics.take():
        stmt = dialect.insert(RequestCount).values(tenant_id=tenant_id, minute=minute, requests=requests, failed=failed)
        await control.execute(
            stmt.on_conflict_do_update(index_elements=["tenant_id", "minute"], set_={"requests": RequestCount.requests + stmt.excluded.requests, "failed": RequestCount.failed + stmt.excluded.failed})
        )
    await control.execute(delete(RequestCount).where(RequestCount.minute < now - timedelta(hours=2)))
    await control.execute(delete(TenantHealth).where(TenantHealth.measured_at < now - timedelta(days=STATUS_DAYS)))


async def save_health(control: AsyncSession, tenant_id: uuid.UUID, activity: dict[str, Any], now: datetime) -> TenantHealth:
    since = now.replace(second=0, microsecond=0) - timedelta(minutes=RATE_MINUTES)
    counts = (await control.execute(select(RequestCount.requests, RequestCount.failed).where(RequestCount.tenant_id == tenant_id, RequestCount.minute >= since))).tuples().all()
    requests, failed = sum(r for r, _ in counts), sum(f for _, f in counts)
    row = (await control.execute(select(TenantHealth).where(TenantHealth.tenant_id == tenant_id).order_by(TenantHealth.measured_at.desc()).limit(1))).scalar_one_or_none()
    hour, before = now.replace(minute=0, second=0, microsecond=0), row.above_since if row else None
    if row is None or utc(row.measured_at) != hour:
        row = TenantHealth(tenant_id=tenant_id, measured_at=hour)
        control.add(row)
    row.updated_at = now
    row.error_rate = (Decimal(failed) / Decimal(requests)).quantize(Decimal("0.0001")) if requests else Decimal("0")
    row.above_since = (before or now) if row.error_rate > TROUBLE_RATE else None
    row.active_terminals, row.last_order_at = activity["active_terminals"], activity["last_order_at"]
    row.unsynced_batches = activity["unsynced"]
    await control.flush()
    return row


def in_trouble(row: TenantHealth, now: datetime) -> bool:
    """AC-183: above 2% for ten minutes."""
    return row.above_since is not None and now - utc(row.above_since) >= timedelta(minutes=TROUBLE_MINUTES)


# ─── Support targets (FR-182) ──────────────────────────────────────────────

async def note_missed_targets(control: AsyncSession, now: datetime) -> int:
    """One entry per ticket. The console shows the number to everybody at the support desk."""
    late = (
        await control.execute(
            select(SupportTicket).where(SupportTicket.first_responded_at.is_(None), SupportTicket.missed_noted_at.is_(None), SupportTicket.first_response_due_at < now, SupportTicket.status.in_(OPEN))
        )
    ).scalars().all()
    for ticket in late:
        ticket.missed_noted_at = now
        await record_platform_event(control, None, "TICKET_TARGET_MISSED", ticket.tenant_id, {"ticket": ticket.doc_no, "severity": ticket.severity})
    return len(late)


async def control_checks(control: AsyncSession, now: datetime) -> None:
    await save_request_counts(control, now)
    await note_missed_targets(control, now)
    for grant in await write_down_ends(control, now):
        await record_platform_event(control, None, "SUPPORT_ACCESS_EXPIRED", grant.tenant_id, {"grant": grant.doc_no})
    write_status(await status_now(control, now))


# ─── Notices (FR-184) ──────────────────────────────────────────────────────

def meant_for(audience: dict[str, Any], tenant_id: uuid.UUID, plan_code: str | None) -> bool:
    return bool(audience.get("all")) or plan_code in (audience.get("plans") or []) or str(tenant_id) in (audience.get("tenants") or [])


async def announcements_for(control: AsyncSession, tenant_id: uuid.UUID, plan_code: str | None, now: datetime) -> list[dict[str, Any]]:
    rows = (
        await control.execute(
            select(Announcement).where(Announcement.published_at.is_not(None), Announcement.retired_at.is_(None), Announcement.starts_at <= now, Announcement.ends_at > now).order_by(Announcement.starts_at.desc())
        )
    ).scalars()
    # The audience itself stays here: it could name other companies
    return [
        {"id": a.id, "title_en": a.title_en, "title_km": a.title_km, "body_en": a.body_en, "body_km": a.body_km, "ends_at": utc(a.ends_at)} for a in rows if meant_for(a.audience, tenant_id, plan_code)
    ]


# ─── Incidents and the status page (FR-184) ────────────────────────────────

def show_incident(i: Incident) -> dict[str, Any]:
    return {
        "id": i.id, "status": i.status, "severity": i.severity, "component": i.component, "message_en": i.public_message_en, "message_km": i.public_message_km, "timeline": i.timeline,
        "started_at": utc(i.started_at), "resolved_at": utc(i.resolved_at) if i.resolved_at else None,
    }


async def status_now(control: AsyncSession, now: datetime) -> dict[str, Any]:
    """Only published incidents. Minor ones do not count as time that a component was down (RPT-26)."""
    since = now - timedelta(days=STATUS_DAYS)
    rows = (await control.execute(select(Incident).where(Incident.published_at.is_not(None)).order_by(Incident.started_at.desc()))).scalars().all()
    rows = [i for i in rows if i.resolved_at is None or utc(i.resolved_at) > since]
    components = []
    for name in COMPONENTS:
        mine = [i for i in rows if i.component == name]
        spans = sorted((max(since, utc(i.started_at)), min(now, utc(i.resolved_at) if i.resolved_at else now)) for i in mine if i.severity != "minor")
        down, until = timedelta(), since
        for start, end in spans:
            # Two incidents at the same time are one time of being down
            start = max(start, until)
            if end > start:
                down, until = down + (end - start), end
        working = 100 - down / (now - since) * 100
        components.append({"code": name, "ok": all(i.resolved_at for i in mine), "availability": f"{working:.2f}"})
    return {
        "generated_at": now, "days": STATUS_DAYS, "components": components, "current": [show_incident(i) for i in rows if i.resolved_at is None],
        "history": [show_incident(i) for i in rows if i.resolved_at is not None],
    }


def write_status(status: dict[str, Any]) -> None:
    """For nginx, which shows it without the application. The file is replaced in one step, so nobody reads half of it."""
    if not settings.STATUS_DIR:
        return
    folder = Path(settings.STATUS_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(dir=folder, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, default=lambda v: v.isoformat() if isinstance(v, datetime) else str(v))
    os.chmod(name, 0o644)
    os.replace(name, folder / "status.json")


# ─── Feature flags (FR-185) ────────────────────────────────────────────────

def in_rollout(flag: FeatureFlag, tenant_id: uuid.UUID) -> bool:
    """The place of a company between 0 and 99 follows from its id and the flag, so it is the same after every restart."""
    if str(tenant_id) in flag.tenant_allowlist:
        return True
    return int(hashlib.sha256(f"{flag.code}:{tenant_id}".encode()).hexdigest()[:8], 16) % 100 < flag.rollout_percent


async def flags_for(control: AsyncSession, tenant_id: uuid.UUID) -> list[str]:
    """Read at every question, never kept: 0% counts at once."""
    return sorted(f.code for f in (await control.execute(select(FeatureFlag))).scalars() if in_rollout(f, tenant_id))
