"""FR-137, FR-138, BR-TEN-01: creates a workspace in seven steps. Every step is saved together with the note that it is done."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import logging
import re
import secrets
from typing import Any
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.rbac import DEFAULT_RBAC_MATRIX, MODULES, PERMISSION_ACTIONS, ROLE_DEFINITIONS
from app.core.tenancy import enter_tenant, utc
from app.models.flr_ord_kds import Station
from app.models.iam_mnu_prc import Outlet, RolePermission, Tenant, Terminal
from app.models.platform import LifecycleEvent, OnboardingTask, Plan, PlatformUser, ProvisioningRun, StaffInvitation, Subscription, TenantDomain
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import Location
from app.services.common import record_audit_event
from app.services.company import TASKS
from app.services.entitlements import ensure_price_list, ensure_subscription
from app.services.platform_audit import record_platform_event

logger = logging.getLogger("cfms.provisioning")

STEPS = ("tenant", "roles", "outlet", "terminal", "owner", "subscription", "finish")
INVITATION_LIFE = timedelta(days=7)
ADDRESS_REST = timedelta(days=365)
# A run that stopped without an answer, for example in a restart, may be taken over after this time
STUCK_AFTER = timedelta(minutes=2)
RESERVED = {
    "admin", "api", "www", "app", "auth", "billing", "blog", "cdn", "console", "dashboard", "demo", "docs", "ftp", "help", "login", "mail", "ns1", "ns2", "platform",
    "portal", "pos", "public", "root", "signup", "smtp", "static", "status", "support", "system", "test", "webmail",
}
_ADDRESS = re.compile(r"[a-z0-9](?:[a-z0-9-]{1,38})[a-z0-9]")
_CODE = re.compile(r"[A-Z0-9][A-Z0-9-]{1,31}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")

# Section 5 of the SRS proposes these prices; the operator has not confirmed them. Enterprise is by quotation.
PLANS = (("STARTER", "25.00", "250.00", 1, "0"), ("GROWTH", "60.00", "600.00", 3, "15.00"), ("ENTERPRISE", "0", "0", 1, "0"))


async def ensure_plans(db: AsyncSession) -> None:
    known = set((await db.execute(select(Plan.code))).scalars())
    for code, month, year, outlets, extra in PLANS:
        if code not in known:
            db.add(Plan(code=code, monthly_price=Decimal(month), annual_price=Decimal(year), included_outlets=outlets, extra_outlet_price=Decimal(extra), published_at=datetime.now(timezone.utc)))
    await db.flush()
    await ensure_price_list(db)
    for tenant in (await db.execute(select(Tenant).where(Tenant.status != "provisioning"))).scalars().all():
        await ensure_subscription(db, tenant)


async def check_address(db: AsyncSession, address: str) -> str:
    """VR-01 / BR-TEN-04. Returns the complete host name."""
    address = address.strip().lower()
    if not _ADDRESS.fullmatch(address):
        raise AppError(422, "WORKSPACE_ADDRESS_INVALID", "The address needs 3 to 40 letters a-z, digits or hyphens, without a hyphen at the start or end.")
    host = f"{address}.{settings.BASE_DOMAIN}"
    if address in RESERVED or host == settings.PLATFORM_HOST:
        raise AppError(422, "WORKSPACE_ADDRESS_RESERVED", "This address is reserved. Choose another one.")
    taken = (await db.execute(select(TenantDomain).where(TenantDomain.hostname == host))).scalar_one_or_none()
    if taken is not None and (taken.released_at is None or datetime.now(timezone.utc) - utc(taken.released_at) < ADDRESS_REST):
        raise AppError(409, "WORKSPACE_ADDRESS_TAKEN", "This address is not free. Choose another one.")
    return host


def _text(payload: dict[str, Any], field: str, limit: int, default: str = "") -> str:
    value = str(payload.get(field) or default).strip()
    if not value or len(value) > limit:
        raise AppError(422, "VALIDATION_ERROR", f"{field} is required, with at most {limit} characters.", details={"field": field})
    return value


async def _checked(db: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    """Everything is refused before the run starts, so a bad order form never leaves half a company behind (WF-17 E2)."""
    host = await check_address(db, str(payload.get("workspace_address") or ""))
    code = _text(payload, "company_code", 32, host.split(".", 1)[0].replace("-", "")[:32]).upper()
    if not _CODE.fullmatch(code):
        raise AppError(422, "VALIDATION_ERROR", "The company code needs 2 to 32 letters A-Z, digits or hyphens.", details={"field": "company_code"})
    if (await db.execute(select(Tenant.id).where(Tenant.code == code))).first():
        raise AppError(409, "DUPLICATE_COMPANY_CODE", f"The company code {code} is used already.")
    email = _text(payload, "owner_email", 160).lower()
    if not _EMAIL.fullmatch(email):
        raise AppError(422, "VALIDATION_ERROR", "Enter a valid e-mail address of the owner.", details={"field": "owner_email"})
    plan = _text(payload, "plan_code", 24, "STARTER").upper()
    if not (await db.execute(select(Plan.id).where(Plan.code == plan, Plan.published_at.is_not(None), Plan.retired_at.is_(None)))).first():
        raise AppError(422, "PLAN_NOT_AVAILABLE", "This plan is not offered.")
    if str(payload.get("template_code") or "blank") != "blank":
        raise AppError(422, "TEMPLATE_NOT_AVAILABLE", "Only the empty starter menu is available.")
    return {
        "company_name": _text(payload, "company_name", 200), "company_code": code, "hostname": host, "owner_email": email, "plan_code": plan,
        "outlet_code": _text(payload, "outlet_code", 16, "MAIN").upper(), "outlet_name": _text(payload, "outlet_name", 200),
    }


async def start_run(db: AsyncSession, payload: dict[str, Any], actor: PlatformUser) -> tuple[ProvisioningRun, str | None]:
    key = _text(payload, "operation_key", 64)
    run = (await db.execute(select(ProvisioningRun).where(ProvisioningRun.operation_key == key))).scalar_one_or_none()
    if run is not None:
        host = f"{str(payload.get('workspace_address') or '').strip().lower()}.{settings.BASE_DOMAIN}"
        if run.request["hostname"] != host or run.request["company_name"] != str(payload.get("company_name") or "").strip():
            raise AppError(409, "IDEMPOTENCY_CONFLICT", "This operation key was used for another company.")
        # The same order sent twice is one company
        return (run, None) if run.status != "failed" else await execute(db, run.id, actor)
    run = ProvisioningRun(operation_key=key, request=await _checked(db, payload), created_by=actor.id)
    db.add(run)
    await db.flush()
    await record_platform_event(db, actor, "PROVISIONING_STARTED", detail={"run": run.id, **run.request})
    await db.commit()
    return await execute(db, run.id, actor)


async def execute(db: AsyncSession, run_id: uuid.UUID, actor: PlatformUser) -> tuple[ProvisioningRun, str | None]:
    """Goes on from the saved step. Returns the invitation token when this call made it; it is shown once and never stored."""
    actor_id = actor.id
    run = (await db.execute(select(ProvisioningRun).where(ProvisioningRun.id == run_id).with_for_update())).scalar_one_or_none()
    if run is None:
        raise AppError(404, "NOT_FOUND", "Provisioning run not found.")
    stuck = run.status == "running" and datetime.now(timezone.utc) - utc(run.updated_at) > STUCK_AFTER
    if run.status not in {"queued", "failed"} and not stuck:
        raise AppError(409, "INVALID_STATE", f"This run is {run.status}.")
    run.status, run.last_error_code = "running", None
    run.attempt_count += 1
    run.row_version += 1
    await db.commit()
    token: str | None = None
    try:
        while run.status == "running":
            if run.tenant_id is not None:
                await enter_tenant(db, run.tenant_id)
            token = await _run_step(db, run, actor_id) or token
            following = STEPS.index(run.current_step) + 1
            if following == len(STEPS):
                run.status, run.completed_at = "completed", datetime.now(timezone.utc)
                await record_platform_event(db, actor, "PROVISIONING_COMPLETED", run.tenant_id, {"run": run.id, "attempts": run.attempt_count})
            else:
                run.current_step = STEPS[following]
            run.row_version += 1
            await db.commit()
    except Exception as exc:  # noqa: BLE001 - whatever stopped the step is noted, and the run can go on later
        await db.rollback()
        logger.exception("Provisioning run %s stopped", run_id)
        await db.refresh(run)
        await db.refresh(actor)
        run.status = "failed"
        run.last_error_code = (exc.code if isinstance(exc, AppError) else type(exc).__name__)[:40]
        run.row_version += 1
        await record_platform_event(db, actor, "PROVISIONING_FAILED", run.tenant_id, {"run": run.id, "step": run.current_step, "error": run.last_error_code})
        await db.commit()
    return run, token


def new_token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def _run_step(db: AsyncSession, run: ProvisioningRun, actor_id: uuid.UUID) -> str | None:
    ask, now, tid = run.request, datetime.now(timezone.utc), run.tenant_id
    if run.current_step == "tenant":
        # Checked again: the address may have been taken while the run waited
        host = await check_address(db, ask["hostname"].split(".", 1)[0])
        released = (await db.execute(select(TenantDomain).where(TenantDomain.hostname == host))).scalar_one_or_none()
        if released is not None:
            await db.delete(released)
            await db.flush()
        # The profile stays empty: the company enters its own details (BR-TEN-02)
        tenant = Tenant(code=ask["company_code"], name=ask["company_name"], status="provisioning", deployment_mode=settings.DEPLOYMENT_MODE)
        db.add(tenant)
        await db.flush()
        run.tenant_id = tenant.id
        await enter_tenant(db, tenant.id)
        db.add(TenantDomain(tenant_id=tenant.id, hostname=host, domain_type="subdomain", verified_at=now, is_primary=True))
        db.add(LifecycleEvent(tenant_id=tenant.id, to_status="provisioning", reason_code="client_request", platform_user_id=actor_id, effective_at=now))
    elif run.current_step == "roles":
        for role in ROLE_DEFINITIONS:
            for module in MODULES:
                flags = DEFAULT_RBAC_MATRIX[role["code"]][module["code"]]
                db.add(RolePermission(tenant_id=tid, role_code=role["code"], module_code=module["code"], **{f"can_{a}": flags[a] for a in PERMISSION_ACTIONS}))
    elif run.current_step == "outlet":
        outlet = Outlet(tenant_id=tid, code=ask["outlet_code"], name=ask["outlet_name"], name_km="")
        db.add(outlet)
        await db.flush()
        # Without a station no menu item can be saved, and without a store no stock
        db.add(Station(tenant_id=tid, outlet_id=outlet.id, code="KITCHEN", name="Kitchen", name_km="ផ្ទះបាយ"))
        db.add(Station(tenant_id=tid, outlet_id=outlet.id, code="BAR", name="Bar", name_km="បារ"))
        db.add(Location(tenant_id=tid, outlet_id=outlet.id, location_code=f"{outlet.code}-STORE", name="Main store", location_type="store"))
    elif run.current_step == "terminal":
        outlet = (await db.execute(select(Outlet).where(Outlet.tenant_id == tid, Outlet.code == ask["outlet_code"]))).scalar_one()
        # It is paired later, on the real device
        db.add(Terminal(tenant_id=tid, outlet_id=outlet.id, terminal_code=f"{outlet.code}-REG-01", name="Register 1"))
    elif run.current_step == "owner":
        outlet = (await db.execute(select(Outlet).where(Outlet.tenant_id == tid, Outlet.code == ask["outlet_code"]))).scalar_one()
        raw, hashed = new_token()
        db.add(StaffInvitation(tenant_id=tid, created_by=actor_id, email=ask["owner_email"], role_code="OWN", outlet_id=outlet.id, token_hash=hashed, expires_at=now + INVITATION_LIFE))
        await db.flush()
        return raw
    elif run.current_step == "subscription":
        plan = (await db.execute(select(Plan).where(Plan.code == ask["plan_code"], Plan.published_at.is_not(None), Plan.retired_at.is_(None)).order_by(Plan.version.desc()).limit(1))).scalar_one()
        ends = now + timedelta(days=settings.TRIAL_DAYS)
        db.add(Subscription(tenant_id=tid, plan_id=plan.id, status="trialing", trial_ends_at=ends, period_start=now.date(), period_end=ends.date()))
    else:
        for code in TASKS:
            db.add(OnboardingTask(tenant_id=tid, task_code=code))
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tid))).scalar_one()
        tenant.status, tenant.status_effective_at = "trial", now
        db.add(LifecycleEvent(tenant_id=tid, from_status="provisioning", to_status="trial", reason_code="client_request", platform_user_id=actor_id, effective_at=now))
        await record_audit_event(db, tid, "platform", "WORKSPACE_CREATED", str(tid), {"plan": ask["plan_code"], "outlet": ask["outlet_code"]})
    await db.flush()
    return None


async def renew_invitation(db: AsyncSession, tenant_id: uuid.UUID) -> tuple[StaffInvitation, str]:
    """A new link for the same open invitation; the earlier link stops working."""
    await enter_tenant(db, tenant_id)
    row = (await db.execute(select(StaffInvitation).where(StaffInvitation.tenant_id == tenant_id, StaffInvitation.role_code == "OWN").order_by(StaffInvitation.created_at.desc()).limit(1))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "This company has no owner invitation yet.")
    if row.accepted_at is not None:
        raise AppError(409, "INVITATION_ACCEPTED", "The owner has accepted the invitation already.")
    raw, row.token_hash = new_token()
    row.expires_at = datetime.now(timezone.utc) + INVITATION_LIFE
    row.row_version += 1
    await db.flush()
    return row, raw


def workspace_url(hostname: str, request_host: str, scheme: str, path: str = "") -> str:
    """Same port as the page that asks, so the link also works on a test computer."""
    port = request_host.rsplit(":", 1)[1] if request_host.count(":") == 1 else ""
    return f"{scheme}://{hostname}{':' + port if port and port not in ('80', '443') else ''}{path}"
