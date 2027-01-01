"""M17 and M21, control plane: the console of the operator, only at PLATFORM_HOST. It shows no sales or guest data of a company."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import secrets
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import check_password_strength
from app.core.config import settings
from app.core.database import get_control_db
from app.core.exceptions import AppError
from app.core.rate_limit import limit
from app.core.rbac import LETTER_TO_ACTION
from app.core.rls import report
from app.core.security import (
    create_platform_token,
    decode_platform_token,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    verify_password_of,
    verify_totp_code,
)
from app.core.tenancy import is_platform_host, request_host, utc
from app.models.iam_mnu_prc import Tenant
from app.models.platform import LifecycleEvent, OnboardingTask, Plan, PlatformAuditEvent, PlatformUser, ProvisioningRun, StaffInvitation, Subscription, TenantDomain
from app.schemas.common import ok, page_response
from app.services.company import change_status, status_of
from app.services.platform_audit import first_broken_row, record_platform_event
from app.services.provisioning import STEPS, execute, renew_invitation, start_run, workspace_url

# Section 7 of the SRS: what each platform role may do. These roles never exist inside a company, nor the other way round.
# PAD of the SRS is split by resource (section 16.6): TCK tickets and access, NTC notices, INC incidents, FLG releases, USR platform users; PAD = health and audit.
PLATFORM_ROLES: dict[str, tuple[str, dict[str, str]]] = {
    "PADM": ("Platform administrator", {"TEN": "VCUDM", "PLN": "VCUM", "PAD": "VM", "TCK": "VUM", "NTC": "VCUM", "INC": "VCUM", "FLG": "VCUM", "DGV": "VCM", "USR": "VCUM", "SUB": "V"}),
    "PSUP": ("Support agent", {"TEN": "V", "PLN": "V", "PAD": "V", "TCK": "VCUM", "NTC": "V", "INC": "V"}),
    "PFIN": ("Platform billing officer", {"TEN": "V", "PLN": "V", "SUB": "VCUM", "PAD": "V", "TCK": "V", "NTC": "V", "INC": "V"}),
    "POPS": ("Platform operations engineer", {"TEN": "V", "PAD": "V", "TCK": "V", "NTC": "VCUM", "INC": "VCUM", "FLG": "V", "DGV": "VCM"}),
}
SETUP_MINUTES = 15


async def _only_here(request: Request) -> None:
    # On the address of a company the console does not exist
    if not is_platform_host(request_host(request)) or not settings.PLATFORM_JWT_SECRET_KEY:
        raise AppError(404, "NOT_FOUND", "There is no page at this address.")


router = APIRouter(prefix="/platform", tags=["M21 Platform console"], dependencies=[Depends(_only_here)])
_bearer = HTTPBearer(auto_error=False)


@dataclass
class PlatformContext:
    user: PlatformUser
    db: AsyncSession


def allowed(role_code: str, module: str, letter: str) -> bool:
    return letter in PLATFORM_ROLES.get(role_code, ("", {}))[1].get(module, "")


def require_platform(spec: str | None = None):
    async def dependency(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer), db: AsyncSession = Depends(get_control_db)) -> PlatformContext:
        refused = AppError(401, "INVALID_TOKEN", "Sign in again.")
        try:
            claims = decode_platform_token(credentials.credentials if credentials else "")
            user_id = uuid.UUID(claims["sub"])
        except (ValueError, KeyError):
            raise refused
        user = (await db.execute(select(PlatformUser).where(PlatformUser.id == user_id))).scalar_one_or_none()
        if claims.get("type") != "access" or user is None or not user.is_active or user.mfa_enrolled_at is None or claims.get("ver") != user.session_version:
            raise refused
        if spec:
            module, letter = spec.split(":")
            if not allowed(user.role_code, module, letter):
                raise AppError(403, "PERMISSION_DENIED", f"Your role cannot do this ({module}:{LETTER_TO_ACTION.get(letter, letter)}).")
        return PlatformContext(user, db)

    return dependency


# ─── Sign-in: always with a second factor (FR-179) ─────────────────────────

def _signed_in(user: PlatformUser) -> dict[str, Any]:
    return {
        "access_token": create_platform_token(user.id, "access", settings.PLATFORM_TOKEN_MINUTES, ver=user.session_version),
        "user": _person(user),
    }


def _person(user: PlatformUser) -> dict[str, Any]:
    name, rights = PLATFORM_ROLES.get(user.role_code, (user.role_code, {}))
    return {
        "id": user.id, "email": user.email, "full_name": user.full_name, "role_code": user.role_code, "role_name": name, "rights": rights,
        "is_active": user.is_active, "enrolled": user.mfa_enrolled_at is not None, "last_sign_in_at": user.last_sign_in_at, "row_version": user.row_version,
    }


async def _failed(db: AsyncSession, user: PlatformUser) -> None:
    user.failed_attempts += 1
    if user.failed_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
        user.failed_attempts, user.locked_until = 0, datetime.now(timezone.utc) + timedelta(minutes=settings.LOCKOUT_MINUTES)
    await record_platform_event(db, user, "PLATFORM_SIGN_IN_FAILED")
    await db.commit()


@router.post("/auth/login", dependencies=[Depends(limit("platform-login", 20))])
async def platform_login(payload: dict[str, Any] = Body(...), db: AsyncSession = Depends(get_control_db)):
    email = str(payload.get("email") or "").strip().lower()
    refused = AppError(401, "INVALID_CREDENTIALS", "The e-mail address, password or code is not right. After several failed attempts an account is locked for 15 minutes.")
    user = (await db.execute(select(PlatformUser).where(PlatformUser.email == email).with_for_update())).scalar_one_or_none()
    right = verify_password_of(user, str(payload.get("password") or ""))
    now = datetime.now(timezone.utc)
    if user is None or not user.is_active or (user.locked_until and now < utc(user.locked_until)):
        raise refused
    if not right:
        await _failed(db, user)
        raise refused
    if user.mfa_enrolled_at is None or user.must_change_password:
        if user.mfa_enrolled_at is None:
            user.totp_secret = generate_totp_secret()
        await db.commit()
        return ok(
            {
                "setup_required": True,
                "setup_token": create_platform_token(user.id, "setup", SETUP_MINUTES, ver=user.session_version),
                "needs_password": user.must_change_password,
                "secret": user.totp_secret if user.mfa_enrolled_at is None else None,
                "otpauth_uri": get_totp_uri(user.totp_secret or "", user.email, settings.PROJECT_NAME) if user.mfa_enrolled_at is None else None,
            }
        )
    if not payload.get("code"):
        await db.commit()
        return ok({"mfa_required": True})
    if not verify_totp_code(user.totp_secret or "", str(payload["code"])):
        await _failed(db, user)
        raise refused
    user.failed_attempts, user.locked_until, user.last_sign_in_at = 0, None, now
    await record_platform_event(db, user, "PLATFORM_SIGN_IN")
    await db.commit()
    return ok(_signed_in(user))


@router.post("/auth/setup", dependencies=[Depends(limit("platform-login", 20))])
async def platform_setup(payload: dict[str, Any] = Body(...), db: AsyncSession = Depends(get_control_db)):
    """The first sign-in: an own password and the authenticator app."""
    refused = AppError(401, "INVALID_CHALLENGE", "This step has expired. Sign in again.")
    try:
        claims = decode_platform_token(str(payload.get("setup_token") or ""))
    except ValueError:
        raise refused
    user = (await db.execute(select(PlatformUser).where(PlatformUser.id == uuid.UUID(claims["sub"])).with_for_update())).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if claims.get("type") != "setup" or user is None or not user.is_active or claims.get("ver") != user.session_version or (user.locked_until and now < utc(user.locked_until)):
        raise refused
    if not verify_totp_code(user.totp_secret or "", str(payload.get("code") or "")):
        await _failed(db, user)
        raise AppError(400, "INVALID_MFA_CODE", "The code from the authenticator app is not right.")
    if user.must_change_password:
        password = str(payload.get("new_password") or "")
        check_password_strength(password)
        if verify_password_of(user, password):
            raise AppError(422, "SAME_PASSWORD", "Choose a password that differs from the temporary one.")
        user.password_hash, user.must_change_password = hash_password(password), False
    user.mfa_enrolled_at = user.mfa_enrolled_at or now
    user.failed_attempts, user.last_sign_in_at = 0, now
    user.session_version += 1
    await record_platform_event(db, user, "PLATFORM_ACCOUNT_SET_UP")
    await db.commit()
    return ok(_signed_in(user))


@router.get("/auth/me")
async def platform_me(ctx: PlatformContext = Depends(require_platform())):
    return ok(_person(ctx.user))


@router.post("/auth/logout")
async def platform_logout(ctx: PlatformContext = Depends(require_platform())):
    ctx.user.session_version += 1
    await ctx.db.commit()
    return ok({"logged_out": True})


# ─── Companies (FR-141 to FR-143) ──────────────────────────────────────────

def _paging(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100)) -> tuple[int, int]:
    return page, page_size


async def _tenant(db: AsyncSession, tenant_id: uuid.UUID, lock: bool = False) -> Tenant:
    stmt = select(Tenant).where(Tenant.id == tenant_id)
    row = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Company not found.")
    return row


async def _company_rows(db: AsyncSession, request: Request, tenants: list[Tenant]) -> list[dict[str, Any]]:
    ids = [t.id for t in tenants]
    hosts = {d.tenant_id: d.hostname for d in (await db.execute(select(TenantDomain).where(TenantDomain.tenant_id.in_(ids), TenantDomain.is_primary.is_(True)))).scalars()}
    plans = {t: (code, ends) for t, code, ends in (await db.execute(select(Subscription.tenant_id, Plan.code, Subscription.trial_ends_at).join(Plan, Plan.id == Subscription.plan_id).where(Subscription.tenant_id.in_(ids)))).tuples()}
    return [
        {
            "id": t.id, "code": t.code, "name": t.name, "hostname": hosts.get(t.id), "plan_code": plans.get(t.id, (None, None))[0], "trial_ends_at": plans.get(t.id, (None, None))[1],
            "url": workspace_url(hosts[t.id], request_host(request), request.headers.get("x-forwarded-proto", request.url.scheme), "/login") if t.id in hosts else None,
            "live_at": t.live_at, "created_at": t.created_at, "row_version": t.row_version, **status_of(t),
        }
        for t in tenants
    ]


@router.get("/tenants")
async def list_tenants(
    request: Request, q: str = "", status: str = "", plan: str = "", paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("TEN:V"))
):
    page, size = paging
    stmt = select(Tenant)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        by_host = select(TenantDomain.tenant_id).where(func.lower(TenantDomain.hostname).like(like))
        stmt = stmt.where(or_(func.lower(Tenant.name).like(like), func.lower(Tenant.code).like(like), Tenant.id.in_(by_host)))
    if status:
        stmt = stmt.where(Tenant.status == status)
    if plan:
        stmt = stmt.where(Tenant.id.in_(select(Subscription.tenant_id).join(Plan, Plan.id == Subscription.plan_id).where(Plan.code == plan)))
    total = (await ctx.db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (await ctx.db.execute(stmt.order_by(Tenant.created_at.desc()).offset((page - 1) * size).limit(size))).scalars().all()
    return page_response(await _company_rows(ctx.db, request, list(rows)), total, page, size)


@router.get("/tenants/{tenant_id}")
async def show_tenant(tenant_id: uuid.UUID, request: Request, ctx: PlatformContext = Depends(require_platform("TEN:V"))):
    tenant = await _tenant(ctx.db, tenant_id)
    invitation = (await ctx.db.execute(select(StaffInvitation).where(StaffInvitation.tenant_id == tenant_id, StaffInvitation.role_code == "OWN").order_by(StaffInvitation.created_at.desc()).limit(1))).scalar_one_or_none()
    tasks = (await ctx.db.execute(select(OnboardingTask).where(OnboardingTask.tenant_id == tenant_id))).scalars().all()
    return ok(
        {
            **(await _company_rows(ctx.db, request, [tenant]))[0],
            "profile_complete": not tenant.missing_profile_fields(),
            "tasks_done": sum(t.completed_at is not None for t in tasks),
            "tasks_total": len(tasks),
            "owner": {"email": invitation.email, "accepted_at": invitation.accepted_at, "expires_at": invitation.expires_at} if invitation else None,
        }
    )


@router.get("/tenants/{tenant_id}/history")
async def tenant_history(tenant_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("TEN:V"))):
    await _tenant(ctx.db, tenant_id)
    return ok(await _events(ctx.db, select(LifecycleEvent).where(LifecycleEvent.tenant_id == tenant_id)))


@router.get("/lifecycle-events")
async def list_lifecycle_events(ctx: PlatformContext = Depends(require_platform("TEN:V"))):
    return ok(await _events(ctx.db, select(LifecycleEvent)))


async def _events(db: AsyncSession, stmt) -> list[dict[str, Any]]:
    rows = (await db.execute(stmt.order_by(LifecycleEvent.created_at.desc()).limit(200))).scalars().all()
    people = dict((await db.execute(select(PlatformUser.id, PlatformUser.full_name))).tuples().all())
    return [
        {
            "id": e.id, "tenant_id": e.tenant_id, "from_status": e.from_status, "to_status": e.to_status, "reason_code": e.reason_code, "note": e.note,
            "effective_at": e.effective_at, "created_at": e.created_at, "by": people.get(e.platform_user_id, ""),
        }
        for e in rows
    ]


@router.post("/tenants/{tenant_id}/{action}")
async def change_tenant(
    tenant_id: uuid.UUID, action: str, request: Request, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("TEN:M"))
):
    """API-TEN-005 to 009. Restriction and suspension wait for the next trading cutoff; the way back works at once."""
    if action == "owner-invitation":
        await _tenant(ctx.db, tenant_id)
        invitation, token = await renew_invitation(ctx.db, tenant_id)
        await record_platform_event(ctx.db, ctx.user, "OWNER_INVITATION_RENEWED", tenant_id, {"email": invitation.email})
        await ctx.db.commit()
        return ok({"owner_email": invitation.email, "invitation_url": await _invitation_url(ctx.db, request, tenant_id, token)})
    tenant = await _tenant(ctx.db, tenant_id, lock=True)
    target = {"activate": "active", "reactivate": "active", "restrict": "restricted", "suspend": "suspended", "close": "closing" if tenant.status == "active" else "closed"}.get(action)
    if target is None:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    if payload.get("row_version") != tenant.row_version:
        raise AppError(409, "STALE_VERSION", "Somebody else changed this company. Reload the page.")
    entry = await change_status(ctx.db, tenant, target, str(payload.get("reason") or ""), str(payload.get("note") or ""), ctx.user.id)
    await record_platform_event(ctx.db, ctx.user, f"TENANT_{action.upper()}", tenant_id, {"from": entry.from_status, "to": entry.to_status, "reason": entry.reason_code, "effective_at": entry.effective_at})
    await ctx.db.commit()
    return ok((await _company_rows(ctx.db, request, [tenant]))[0])


# ─── Provisioning (FR-137, FR-138) ─────────────────────────────────────────

async def _invitation_url(db: AsyncSession, request: Request, tenant_id: uuid.UUID, token: str) -> str:
    host = (await db.execute(select(TenantDomain.hostname).where(TenantDomain.tenant_id == tenant_id, TenantDomain.is_primary.is_(True)))).scalar_one()
    # Behind '#', so the token never reaches a server log
    return workspace_url(host, request_host(request), request.headers.get("x-forwarded-proto", request.url.scheme), f"/invitation#{token}")


def _run(run: ProvisioningRun) -> dict[str, Any]:
    at = STEPS.index(run.current_step)
    return {
        "id": run.id, "tenant_id": run.tenant_id, "operation_key": run.operation_key, "status": run.status, "current_step": run.current_step, "attempt_count": run.attempt_count,
        "last_error_code": run.last_error_code, "company_name": run.request.get("company_name"), "hostname": run.request.get("hostname"), "owner_email": run.request.get("owner_email"),
        "created_at": run.created_at, "completed_at": run.completed_at,
        "steps": [{"code": s, "done": run.status == "completed" or i < at, "failed": run.status == "failed" and i == at} for i, s in enumerate(STEPS)],
    }


async def _run_answer(ctx: PlatformContext, request: Request, run: ProvisioningRun, token: str | None) -> dict[str, Any]:
    url = await _invitation_url(ctx.db, request, run.tenant_id, token) if token and run.status == "completed" else None
    return ok({**_run(run), "invitation_url": url})


@router.get("/provisioning-runs")
async def list_runs(paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("TEN:V"))):
    page, size = paging
    total = (await ctx.db.execute(select(func.count()).select_from(ProvisioningRun))).scalar_one()
    rows = (await ctx.db.execute(select(ProvisioningRun).order_by(ProvisioningRun.created_at.desc()).offset((page - 1) * size).limit(size))).scalars()
    return page_response([_run(r) for r in rows], total, page, size)


@router.post("/provisioning-runs", status_code=201)
async def create_run(request: Request, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("TEN:C"))):
    run, token = await start_run(ctx.db, payload, ctx.user)
    return await _run_answer(ctx, request, run, token)


@router.get("/provisioning-runs/{run_id}")
@router.get("/provisioning-runs/{run_id}/steps")
async def show_run(run_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("TEN:V"))):
    run = (await ctx.db.execute(select(ProvisioningRun).where(ProvisioningRun.id == run_id))).scalar_one_or_none()
    if run is None:
        raise AppError(404, "NOT_FOUND", "Provisioning run not found.")
    return ok(_run(run))


@router.post("/provisioning-runs/{run_id}/retry")
async def retry_run(run_id: uuid.UUID, request: Request, ctx: PlatformContext = Depends(require_platform("TEN:M"))):
    run, token = await execute(ctx.db, run_id, ctx.user)
    return await _run_answer(ctx, request, run, token)


# ─── Platform users, audit and isolation (FR-178, FR-186, NFR-56) ──────────

@router.get("/users")
async def list_users(ctx: PlatformContext = Depends(require_platform("USR:V"))):
    rows = (await ctx.db.execute(select(PlatformUser).order_by(PlatformUser.email))).scalars()
    return ok([_person(u) for u in rows])


@router.post("/users", status_code=201)
async def create_user(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("USR:C"))):
    email, name, role = (str(payload.get(k) or "").strip() for k in ("email", "full_name", "role_code"))
    email = email.lower()
    if "@" not in email or len(email) > 254 or not name or len(name) > 160:
        raise AppError(422, "VALIDATION_ERROR", "Enter a name and a valid e-mail address.")
    if role not in PLATFORM_ROLES:
        raise AppError(422, "INVALID_ROLE", "Choose a platform role. Roles of a company do not exist here.")
    if (await ctx.db.execute(select(PlatformUser.id).where(PlatformUser.email == email))).first():
        raise AppError(409, "DUPLICATE_USER", "There is an account with this e-mail address.")
    # Shown once. The person replaces it at the first sign-in.
    temporary = secrets.token_urlsafe(12)
    user = PlatformUser(email=email, full_name=name, role_code=role, password_hash=hash_password(temporary))
    ctx.db.add(user)
    await ctx.db.flush()
    await record_platform_event(ctx.db, ctx.user, "PLATFORM_USER_CREATED", detail={"user": email, "role": role})
    await ctx.db.commit()
    return ok({**_person(user), "temporary_password": temporary})


@router.patch("/users/{user_id}")
async def update_user(user_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("USR:U"))):
    user = (await ctx.db.execute(select(PlatformUser).where(PlatformUser.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None:
        raise AppError(404, "NOT_FOUND", "Account not found.")
    if payload.get("row_version") != user.row_version:
        raise AppError(409, "STALE_VERSION", "Somebody else changed this account. Reload the page.")
    if user.id == ctx.user.id:
        raise AppError(409, "OWN_ACCOUNT", "Another platform administrator changes your account.")
    if payload.get("role_code") is not None:
        if payload["role_code"] not in PLATFORM_ROLES:
            raise AppError(422, "INVALID_ROLE", "Choose a platform role. Roles of a company do not exist here.")
        user.role_code = payload["role_code"]
    if payload.get("is_active") is not None:
        user.is_active = bool(payload["is_active"])
    # Open sessions end, so the change counts at once
    user.session_version += 1
    user.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "PLATFORM_USER_CHANGED", detail={"user": user.email, "role": user.role_code, "active": user.is_active})
    await ctx.db.commit()
    return ok(_person(user))


@router.get("/audit-events")
async def list_audit_events(action: str = "", paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("PAD:V"))):
    page, size = paging
    stmt = select(PlatformAuditEvent)
    if action:
        stmt = stmt.where(PlatformAuditEvent.action_code == action)
    total = (await ctx.db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    rows = (await ctx.db.execute(stmt.order_by(PlatformAuditEvent.seq.desc()).offset((page - 1) * size).limit(size))).scalars()
    return page_response(
        [{"seq": e.seq, "occurred_at": e.occurred_at, "actor": e.actor_ref, "tenant_id": e.tenant_id, "action_code": e.action_code, "detail": e.detail} for e in rows], total, page, size
    )


@router.post("/audit-events/verify-chain")
async def verify_chain(ctx: PlatformContext = Depends(require_platform("PAD:V"))):
    checked, broken = await first_broken_row(ctx.db)
    await record_platform_event(ctx.db, ctx.user, "AUDIT_CHAIN_CHECKED", detail={"rows": checked, "first_broken": broken})
    await ctx.db.commit()
    return ok({"checked": checked, "intact": broken is None, "first_broken_seq": broken})


@router.get("/isolation-checks")
async def isolation_checks(ctx: PlatformContext = Depends(require_platform("DGV:V"))):
    """API-DGV-024: is every company table protected by a forced policy at this moment?"""
    if ctx.db.get_bind().dialect.name != "postgresql":
        raise AppError(409, "NOT_AVAILABLE", "This check needs PostgreSQL.")
    rows = await (await ctx.db.connection()).run_sync(report)
    return ok({"tables": rows, "passed": all(r["ok"] for r in rows)})
