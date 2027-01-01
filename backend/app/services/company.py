"""M17: the profile, the start-up checklist and the status of one company."""
from datetime import datetime, timedelta, timezone
from typing import Any
import uuid
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.tenancy import enter_tenant, utc
from app.models.bil_pay_fin import Shift
from app.models.flr_ord_kds import Order
from app.models.iam_mnu_prc import MenuItem, Outlet, Tenant, Terminal, Variant
from app.models.platform import LifecycleEvent, OnboardingTask, TenantDomain

TASKS = ("company_profile", "first_menu", "pair_terminal", "test_order", "first_close")

# BR-TEN-03. Everything else is refused.
TRANSITIONS: dict[str, set[str]] = {
    "provisioning": {"trial", "active"},
    "trial": {"active", "suspended"},
    "active": {"past_due", "closing"},
    "past_due": {"active", "restricted"},
    "restricted": {"active", "suspended"},
    # trial: a second one, which only the operator can give (BR-SUB-01)
    "suspended": {"active", "trial", "closed"},
    "closing": {"active", "closed"},
    "closed": {"erased"},
    "erased": set(),
}
# These wait for the next trading cutoff, so open checks can be settled and the shift closed
AFTER_SERVICE = {"restricted", "suspended", "closing"}
REASONS = {"payment", "client_request", "abuse", "trial_end", "support"}


def refuse_receipt_without_profile(tenant: Tenant) -> None:
    missing = tenant.missing_profile_fields()
    if missing:
        raise AppError(
            409, "PROFILE_INCOMPLETE", "Complete the company profile before the first receipt: legal name, tax status, phone, address and receipt text.",
            details={"missing": missing},
        )


# ─── Start-up checklist (FR-144) ───────────────────────────────────────────

async def task_is_done(db: AsyncSession, tenant: Tenant, code: str) -> bool:
    """The system looks at the work itself; a tick alone proves nothing."""
    if code == "company_profile":
        return not tenant.missing_profile_fields()
    proof = {
        "first_menu": select(Variant.id).join(MenuItem, MenuItem.id == Variant.item_id).where(MenuItem.active.is_(True)),
        "pair_terminal": select(Terminal.id).where(Terminal.paired_at.is_not(None), Terminal.revoked_at.is_(None)),
        "test_order": select(Order.id).where(Order.status != "cancelled"),
        "first_close": select(Shift.id).where(Shift.status == "closed"),
    }[code]
    return (await db.execute(proof.limit(1).execution_options(all_outlets=True))).first() is not None


async def go_live(db: AsyncSession, tenant: Tenant) -> None:
    tasks = {t.task_code: t for t in (await db.execute(select(OnboardingTask))).scalars()}
    missing = [code for code in TASKS if code in tasks and tasks[code].is_mandatory and tasks[code].completed_at is None]
    if missing:
        raise AppError(409, "ONBOARDING_INCOMPLETE", "Complete every mandatory task before going live.", details={"missing": missing})
    tenant.live_at = tenant.live_at or datetime.now(timezone.utc)


# ─── Status (FR-142, FR-143) ───────────────────────────────────────────────

def next_cutoff(now: datetime, zone: str, cutoff: str) -> datetime:
    hour, minute = (int(x) for x in cutoff.split(":")[:2])
    local = now.astimezone(ZoneInfo(zone))
    at = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (at if at > local else at + timedelta(days=1)).astimezone(timezone.utc)


async def _end_of_service(db: AsyncSession, tenant: Tenant, now: datetime) -> datetime:
    outlets = (await db.execute(select(Outlet).where(Outlet.tenant_id == tenant.id, Outlet.active.is_(True)))).scalars().all()
    # Several outlets: the last one to finish its day decides
    return max([next_cutoff(now, o.zone, o.trading_cutoff) for o in outlets] or [next_cutoff(now, tenant.default_zone, tenant.trading_cutoff)])


async def _write(db: AsyncSession, tenant: Tenant, status: str, at: datetime) -> None:
    tenant.status, tenant.status_effective_at = status, at
    tenant.pending_status, tenant.pending_effective_at = None, None
    tenant.active = status not in {"closed", "erased"}
    if status == "closed":
        for domain in (await db.execute(select(TenantDomain).where(TenantDomain.tenant_id == tenant.id, TenantDomain.released_at.is_(None)))).scalars():
            domain.released_at = at


async def apply_due_change(db: AsyncSession, tenant: Tenant, now: datetime) -> bool:
    if tenant.pending_status and tenant.pending_effective_at and now >= utc(tenant.pending_effective_at):
        await _write(db, tenant, tenant.pending_status, utc(tenant.pending_effective_at))
        tenant.row_version += 1
        return True
    return False


async def change_status(
    db: AsyncSession, tenant: Tenant, to: str, reason: str, note: str = "", platform_user_id: uuid.UUID | None = None, now: datetime | None = None
) -> LifecycleEvent:
    """One step along the allowed transitions, with one event. A call that asks for the present status cancels a planned change."""
    now = now or datetime.now(timezone.utc)
    if reason not in REASONS:
        raise AppError(422, "REASON_REQUIRED", f"Give a reason: {', '.join(sorted(REASONS))}.")
    await enter_tenant(db, tenant.id)
    await apply_due_change(db, tenant, now)
    cancels = tenant.pending_status is not None and to in {tenant.status, "active"}
    if cancels:
        to = tenant.status
    elif tenant.pending_status is not None or to not in TRANSITIONS[tenant.status]:
        raise AppError(
            409, "INVALID_STATE", f"A company that is {tenant.status} cannot become {to}.",
            details={"status": tenant.status, "planned": tenant.pending_status, "allowed": sorted(TRANSITIONS[tenant.status])},
        )
    before = tenant.pending_status if cancels else tenant.status
    at = await _end_of_service(db, tenant, now) if to in AFTER_SERVICE and not cancels else now
    if at > now:
        tenant.pending_status, tenant.pending_effective_at = to, at
    elif cancels:
        tenant.pending_status, tenant.pending_effective_at = None, None
    else:
        await _write(db, tenant, to, at)
    tenant.row_version += 1
    entry = LifecycleEvent(
        tenant_id=tenant.id, from_status=before, to_status=to, reason_code=reason, note=note[:300], platform_user_id=platform_user_id, created_by=platform_user_id, effective_at=at,
    )
    db.add(entry)
    await db.flush()
    return entry


def status_of(tenant: Tenant) -> dict[str, Any]:
    now_status = tenant.status_now()
    planned = tenant.pending_status if tenant.pending_status and now_status != tenant.pending_status else None
    return {
        "status": now_status,
        "planned_status": planned,
        "planned_at": tenant.pending_effective_at.isoformat() if planned and tenant.pending_effective_at else None,
        "allowed": [] if planned else sorted(TRANSITIONS[now_status] - {"past_due", "erased"}),
    }
