"""M17 and M20 for one company: which workspace is this, the owner's invitation, the company page and the start-up checklist."""
from datetime import datetime, timezone
from typing import Any
import re
import uuid

from fastapi import APIRouter, Body, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import _issue_session_bundle, _log_sign_in, check_password_strength
from app.core.database import get_db
from app.core.deps import CurrentUserContext, get_current_user, require_permission
from app.core.exceptions import AppError
from app.core.rate_limit import limit
from app.core.security import hash_password
from app.core.tenancy import STOPPED, refuse_if_suspended, utc, workspace
from app.models.iam_mnu_prc import Grant, User
from app.models.platform import OnboardingTask, StaffInvitation, Subscription, TenantDomain
from app.schemas.common import ok
from app.services.common import record_audit_event
from app.services.company import TASKS, go_live, status_of, task_is_done
from app.services.entitlements import take_place
from app.services.provisioning import hash_token

router = APIRouter(tags=["M17 Workspace"])

_LOGIN_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{2,119}")


@router.post("/workspace-lookup/lookup", dependencies=[Depends(limit("lookup", 120))])
async def lookup_workspace(db: AsyncSession = Depends(get_db)):
    """API-AUT-001: the name on the sign-in page. The address of the request decides; an unknown one gets the neutral 404."""
    tenant = workspace(db)
    return ok({"name": tenant.name, "name_km": tenant.name_km, "suspended": tenant.status_now() in STOPPED, "sign_in_methods": ["password"]})


# ─── Invitation (BR-AUT-04, FR-176) ────────────────────────────────────────

async def _open_invitation(db: AsyncSession, raw: Any, lock: bool = False) -> StaffInvitation:
    stmt = select(StaffInvitation).where(StaffInvitation.token_hash == hash_token(str(raw or "")))
    row = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    # Unknown, used, expired or of another company: one answer
    if row is None or row.accepted_at is not None or datetime.now(timezone.utc) >= utc(row.expires_at):
        raise AppError(404, "INVITATION_NOT_VALID", "This invitation is not valid any more. Ask for a new one.")
    refuse_if_suspended(workspace(db))
    return row


@router.post("/security/invitations/check", dependencies=[Depends(limit("invitation", 30))])
async def check_invitation(payload: dict[str, Any] = Body(...), db: AsyncSession = Depends(get_db)):
    row = await _open_invitation(db, payload.get("token"))
    return ok({"company": workspace(db).name, "email": row.email, "role_code": row.role_code, "expires_at": utc(row.expires_at)})


@router.post("/security/invitations/accept", dependencies=[Depends(limit("invitation", 30))])
async def accept_invitation(request: Request, payload: dict[str, Any] = Body(...), db: AsyncSession = Depends(get_db)):
    """API-AUT-016: the person chooses name and password. The account can do nothing but set up its second factor at first (AC-172)."""
    row = await _open_invitation(db, payload.get("token"), lock=True)
    full_name = str(payload.get("full_name") or "").strip()
    login_name = str(payload.get("login_name") or row.email).strip()
    password = str(payload.get("password") or "")
    if not full_name or len(full_name) > 160:
        raise AppError(422, "VALIDATION_ERROR", "Enter your full name.", details={"field": "full_name"})
    if not _LOGIN_NAME.fullmatch(login_name):
        raise AppError(422, "VALIDATION_ERROR", "The login name needs 3 or more letters, digits or . _ @ + -", details={"field": "login_name"})
    check_password_strength(password)
    taken = select(User.id).where(User.tenant_id == row.tenant_id, func.lower(User.login_name) == login_name.lower())
    if (await db.execute(taken)).first():
        raise AppError(409, "DUPLICATE_LOGIN", "This login name is used already. Choose another one.")
    now = datetime.now(timezone.utc)
    user = User(tenant_id=row.tenant_id, login_name=login_name, full_name=full_name, email=row.email, password_hash=hash_password(password), default_outlet_id=row.outlet_id)
    await take_place(db, "max_users")
    db.add(user)
    await db.flush()
    # WF-17: the owner also enters the first menu, which the owner role alone cannot do
    for role in [row.role_code, *(["MENU"] if row.role_code == "OWN" else [])]:
        db.add(Grant(tenant_id=row.tenant_id, user_id=user.id, outlet_id=row.outlet_id, role_code=role, created_by=user.id))
    row.accepted_at, row.accepted_user_id = now, user.id
    row.row_version += 1
    await db.flush()
    bundle = await _issue_session_bundle(db, user, False, row.outlet_id, None, request)
    await _log_sign_in(db, request, user.tenant_id, user, login_name, "success", "Invitation accepted")
    await record_audit_event(db, row.tenant_id, login_name, "INVITATION_ACCEPTED", str(row.id), {"role": row.role_code, "user": str(user.id)})
    await db.commit()
    return ok(bundle)


# ─── Company page and start-up checklist (FR-139, FR-144) ──────────────────

@router.get("/workspace/current")
async def current_workspace(ctx: CurrentUserContext = Depends(require_permission("ten.workspace:V")), db: AsyncSession = Depends(get_db)):
    """API-TEN-030"""
    tenant = workspace(db)
    domains = (await db.execute(select(TenantDomain).where(TenantDomain.released_at.is_(None)).order_by(TenantDomain.is_primary.desc()))).scalars()
    subscription = (await db.execute(select(Subscription))).scalars().first()
    return ok(
        {
            "code": tenant.code,
            "name": tenant.name,
            "live_at": tenant.live_at,
            "missing_profile_fields": tenant.missing_profile_fields(),
            "domains": [{"hostname": d.hostname, "is_primary": d.is_primary, "verified": d.verified_at is not None} for d in domains],
            "trial_ends_at": subscription.trial_ends_at if subscription and subscription.status == "trialing" else None,
            **{k: v for k, v in status_of(tenant).items() if k != "allowed"},
        }
    )


@router.get("/workspace/onboarding-tasks")
async def list_onboarding_tasks(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """API-TEN-031. `ready` = the work is there, so the task can be completed."""
    tenant = workspace(db)
    rows = {t.task_code: t for t in (await db.execute(select(OnboardingTask))).scalars()}
    return ok(
        [
            {
                "id": rows[code].id, "task_code": code, "is_mandatory": rows[code].is_mandatory, "completed_at": rows[code].completed_at,
                "ready": rows[code].completed_at is not None or await task_is_done(db, tenant, code),
            }
            for code in TASKS if code in rows
        ],
        {"live_at": tenant.live_at},
    )


@router.post("/workspace/onboarding-tasks/{task_id}/complete")
async def complete_onboarding_task(
    task_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("ten.onboarding:M")), db: AsyncSession = Depends(get_db)
):
    """API-TEN-033"""
    row = (await db.execute(select(OnboardingTask).where(OnboardingTask.id == task_id))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", "Task not found.")
    if row.completed_at is None:
        if not await task_is_done(db, workspace(db), row.task_code):
            raise AppError(409, "TASK_NOT_DONE", "This task is not finished yet. Do the work first, then complete the task.", details={"task": row.task_code})
        row.completed_at, row.completed_by = datetime.now(timezone.utc), ctx.user.id
        row.row_version += 1
        await db.commit()
    return ok({"id": row.id, "task_code": row.task_code, "completed_at": row.completed_at})


@router.post("/workspace/go-live")
async def go_live_now(ctx: CurrentUserContext = Depends(require_permission("ten.onboarding:M")), db: AsyncSession = Depends(get_db)):
    tenant = workspace(db)
    await go_live(db, tenant)
    await db.commit()
    return ok({"live_at": tenant.live_at})
