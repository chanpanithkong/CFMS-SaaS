from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
import uuid
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit_trail import bind_actor
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.rbac import (
    DEFAULT_RBAC_MATRIX,
    LETTER_TO_ACTION,
    MODULES,
    PERMISSION_ACTIONS,
    role_can_see_cost,
    role_can_see_delivery_pii,
)
from app.core.scope import bind_scope
from app.core.security import decode_token
from app.core.tenancy import refuse_if_suspended, workspace
from app.models.iam_mnu_prc import AuthSession, Grant, RolePermission, Terminal, User
from app.services.common import record_audit_event
from app.services.entitlements import OPTIONAL, modules_in_plan
from app.services.support_session import support_context

bearer_scheme = HTTPBearer(auto_error=False)

# BR-AUT-03: these roles need a second factor for every kind of work
SECOND_FACTOR_ROLES = {"OWN", "ADM", "FIN"}
# Without it they reach only their own account, where they set it up (AC-172)
ENROLMENT_PATHS = "/api/v1/auth/"
# A restricted workspace goes on selling, but its set-up is read-only
SETUP_MODULES = {"TEN", "IAM", "MNU", "PRC", "REC"}


@dataclass
class CurrentUserContext:
    user: User
    tenant_id: uuid.UUID
    active_outlet_id: uuid.UUID | None
    authorized_outlet_ids: list[uuid.UUID]
    role_codes: list[str]
    permissions: dict[str, dict[str, bool]]
    mfa_verified: bool
    terminal_id: uuid.UUID | None
    session_id: uuid.UUID | None
    # Outlets where the caller holds every role that is active now; reads and reports never go beyond these.
    scope_outlet_ids: list[uuid.UUID] = field(default_factory=list)
    # Business setting: administrative work needs a second factor from everyone, also from staff who did not set one up.
    admin_2fa_required: bool = False
    workspace_status: str = "active"
    plan_modules: set[str] = field(default_factory=set)
    # Set when this is a support agent of the operator, not a member of staff
    support: dict[str, Any] | None = None

    @property
    def can_view_cost(self) -> bool:
        return role_can_see_cost(self.role_codes)

    @property
    def can_view_delivery_pii(self) -> bool:
        return role_can_see_delivery_pii(self.role_codes)

    @property
    def can_view_bills(self) -> bool:
        """Kitchen staff see preparation details only: no totals, tenders or guest data (NFR-34 / SEC-04)."""
        return self.can("BIL", "view")

    def can(self, module_code: str, action: str) -> bool:
        mod = module_code.upper()
        act = LETTER_TO_ACTION.get(action, action)
        mod_perms = self.permissions.get(mod, {})
        if act == "execute":
            return bool(mod_perms.get("execute") or mod_perms.get("manage") or mod_perms.get("approve"))
        return bool(mod_perms.get(act, False))


async def compute_effective_permissions(
    db: AsyncSession,
    tenant_id: uuid.UUID,
    role_codes: list[str],
    plan_modules: set[str] | None = None,
) -> dict[str, dict[str, bool]]:
    """What the roles allow. A module outside the plan of the company allows nothing, so its screens stay hidden (FR-150)."""
    in_plan = plan_modules if plan_modules is not None else await modules_in_plan(db, tenant_id)
    stmt = select(RolePermission).where(
        RolePermission.tenant_id == tenant_id,
        RolePermission.role_code.in_(role_codes) if role_codes else False,
    )
    rows = (await db.execute(stmt)).scalars().all() if role_codes else []
    override_map: dict[tuple[str, str], RolePermission] = {
        (r.role_code, r.module_code): r for r in rows
    }

    merged: dict[str, dict[str, bool]] = {
        m["code"]: {a: False for a in PERMISSION_ACTIONS} for m in MODULES
    }
    for rc in role_codes:
        default_role = DEFAULT_RBAC_MATRIX.get(rc, {})
        for m in MODULES:
            mc = m["code"]
            ov = override_map.get((rc, mc))
            if ov is not None:
                for act in PERMISSION_ACTIONS:
                    if getattr(ov, f"can_{act}", False):
                        merged[mc][act] = True
            else:
                base_flags = default_role.get(mc, {})
                for act in PERMISSION_ACTIONS:
                    if base_flags.get(act, False):
                        merged[mc][act] = True
    for mc in OPTIONAL:
        if mc not in in_plan:
            merged[mc] = {a: False for a in PERMISSION_ACTIONS}
    return merged


def grant_is_effective(grant: Grant, now: datetime) -> bool:
    """A role assignment counts from valid_from up to, but not at, valid_until (FR-008)."""
    start = grant.valid_from if grant.valid_from.tzinfo else grant.valid_from.replace(tzinfo=timezone.utc)
    end = grant.valid_until
    if end is not None and end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return start <= now and (end is None or now < end)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_outlet_id: str | None = Header(default=None, alias="X-Outlet-Id"),
    x_terminal_id: str | None = Header(default=None, alias="X-Terminal-Id"),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    token_str: str | None = None
    if credentials and credentials.credentials:
        token_str = credentials.credentials

    if not token_str:
        raise AppError(401, "AUTH_REQUIRED", "Authentication token is required.")

    try:
        payload = decode_token(token_str)
    except ValueError:
        raise AppError(401, "INVALID_TOKEN", "Invalid or expired access token.")

    if payload.get("type") not in {"access", "support"}:
        raise AppError(401, "INVALID_TOKEN_TYPE", "Access token required.")

    tenant = workspace(db)
    if payload.get("tid") != str(tenant.id):
        # BR-AUT-02: a sign-in of another company. That company is not named here.
        await record_audit_event(db, tenant.id, "unknown", "TOKEN_OF_OTHER_WORKSPACE", str(payload.get("sub"))[:64], {"ip": request.client.host if request.client else ""})
        await db.commit()
        raise AppError(401, "INVALID_TOKEN", "Invalid or expired access token.")
    if payload["type"] == "support":
        return await support_context(db, request, payload, tenant)

    try:
        user_uuid = uuid.UUID(str(payload["sub"]))
    except Exception:
        raise AppError(401, "INVALID_SUBJECT", "Malformed token subject.")

    user = (await db.execute(select(User).where(User.id == user_uuid))).scalar_one_or_none()
    if not user or not user.enabled:
        raise AppError(
            401,
            "ACCOUNT_SUSPENDED",
            "Staff account is disabled or suspended (FR-005 / SEC-11).",
        )

    session_uuid: uuid.UUID | None = None
    if payload.get("sid"):
        try:
            session_uuid = uuid.UUID(str(payload["sid"]))
            sess = (
                await db.execute(select(AuthSession).where(AuthSession.id == session_uuid))
            ).scalar_one_or_none()
            if not sess or sess.revoked_at is not None:
                raise AppError(401, "SESSION_REVOKED", "Active staff session has been revoked.")
        except AppError:
            raise
        except Exception:
            session_uuid = None

    # Validate paired terminal if supplied (FR-003, FR-004, SEC-11)
    terminal_uuid: uuid.UUID | None = None
    raw_tid = x_terminal_id or payload.get("terminal_id")
    if raw_tid:
        try:
            terminal_uuid = uuid.UUID(str(raw_tid))
        except ValueError:
            raise AppError(422, "INVALID_TERMINAL_ID", "Invalid terminal UUID header.")
        term = (
            await db.execute(
                select(Terminal).where(
                    Terminal.id == terminal_uuid,
                    Terminal.tenant_id == user.tenant_id,
                )
            )
        ).scalar_one_or_none()
        if not term or not term.enabled or term.revoked_at is not None:
            raise AppError(
                403,
                "TERMINAL_REVOKED",
                "Retired or revoked terminal access is denied (FR-004 / BR-IAM-02).",
            )

    # Evaluate active non-expired grants using half-open [valid_from, valid_until) (FR-007, FR-008)
    now = datetime.now(timezone.utc)
    grants = (
        await db.execute(
            select(Grant).where(
                Grant.tenant_id == user.tenant_id,
                Grant.user_id == user.id,
                Grant.active.is_(True),
            )
        )
    ).scalars().all()

    valid_grants = [g for g in grants if grant_is_effective(g, now)]
    refuse_if_suspended(tenant, {g.role_code for g in valid_grants}, request)

    authorized_outlets = sorted({g.outlet_id for g in valid_grants}, key=str)

    requested_outlet_id: uuid.UUID | None = None
    raw_oid = x_outlet_id or request.query_params.get("outlet_id") or payload.get("outlet_id")
    if raw_oid:
        try:
            requested_outlet_id = uuid.UUID(str(raw_oid))
        except ValueError:
            raise AppError(422, "INVALID_OUTLET_ID", "Invalid outlet UUID.")

    if requested_outlet_id is not None:
        if requested_outlet_id not in authorized_outlets:
            raise AppError(
                403,
                "OUTLET_FORBIDDEN",
                "Staff member has no active grant for the requested outlet (FR-007 / SEC-02).",
            )
        active_outlet_id = requested_outlet_id
    elif user.default_outlet_id and user.default_outlet_id in authorized_outlets:
        active_outlet_id = user.default_outlet_id
    elif authorized_outlets:
        active_outlet_id = authorized_outlets[0]
    else:
        active_outlet_id = None

    # Terminal pairing must match active outlet if terminal is provided (FR-003 / TS-002 / TS-073)
    if terminal_uuid is not None and active_outlet_id is not None:
        term = (
            await db.execute(select(Terminal).where(Terminal.id == terminal_uuid))
        ).scalar_one_or_none()
        if term and term.outlet_id != active_outlet_id:
            raise AppError(
                403,
                "TERMINAL_OUTLET_MISMATCH",
                "Paired terminal belongs to another outlet and cannot access this outlet (FR-003 / BR-IAM-02).",
            )

    active_roles = sorted(
        {
            g.role_code
            for g in valid_grants
            if active_outlet_id is None or g.outlet_id == active_outlet_id
        }
    )

    plan_modules = await modules_in_plan(db, user.tenant_id)
    permissions = await compute_effective_permissions(db, user.tenant_id, active_roles, plan_modules)
    mfa_verified = bool(payload.get("mfa_verified", False))

    every_role = {g.role_code for g in valid_grants}
    if tenant.require_admin_2fa and every_role & SECOND_FACTOR_ROLES and not mfa_verified and not request.url.path.startswith(ENROLMENT_PATHS):
        raise AppError(403, "MFA_ENROLMENT_REQUIRED", "Your role needs two-factor sign-in. Set it up on your account page, then sign in again.")

    roles_by_outlet: dict[uuid.UUID, set[str]] = {}
    for g in valid_grants:
        roles_by_outlet.setdefault(g.outlet_id, set()).add(g.role_code)
    scope_outlets = [oid for oid in authorized_outlets if set(active_roles) <= roles_by_outlet[oid]]
    bind_scope(db, user.tenant_id, scope_outlets)
    bind_actor(db, user.login_name, user.id, active_outlet_id)

    return CurrentUserContext(
        user=user,
        tenant_id=user.tenant_id,
        active_outlet_id=active_outlet_id,
        authorized_outlet_ids=list(authorized_outlets),
        role_codes=active_roles,
        permissions=permissions,
        mfa_verified=mfa_verified,
        terminal_id=terminal_uuid,
        session_id=session_uuid,
        scope_outlet_ids=scope_outlets,
        workspace_status=tenant.status_now(),
        admin_2fa_required=tenant.require_admin_2fa,
        plan_modules=plan_modules,
    )


def require_permission(module_or_spec: str, action: str | None = None, require_2fa: bool = False):
    """
    Accepts either:
      - require_permission("IAM", "view")
      - require_permission("iam.outlets:V")
    Enforces FR-006 / SEC-09 second factor when user has mfa_enabled or require_2fa=True on admin mutations.
    """
    if ":" in module_or_spec and action is None:
        left, letter = module_or_spec.split(":", 1)
        mod_code = left.split(".", 1)[0].upper()
        resolved_action = LETTER_TO_ACTION.get(letter.upper(), letter.lower())
    else:
        mod_code = module_or_spec.upper()
        resolved_action = LETTER_TO_ACTION.get((action or "view").upper(), (action or "view").lower())

    async def dependency(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if not ctx.role_codes:
            raise AppError(403, "NO_ACTIVE_GRANT", "No active non-expired role grant for this outlet (FR-008).")
        if mod_code in OPTIONAL and mod_code not in ctx.plan_modules:
            raise AppError(403, "FEATURE_NOT_IN_PLAN", "This part of the system is not in the plan of your company. The owner can look at the plan under Usage and limits.")
        if not ctx.can(mod_code, resolved_action):
            raise AppError(
                403,
                "PERMISSION_DENIED",
                f"Role(s) {','.join(ctx.role_codes)} lack {mod_code}:{resolved_action} permission.",
            )
        if resolved_action not in {"view", "export"} and mod_code in SETUP_MODULES and ctx.workspace_status == "restricted":
            raise AppError(403, "WORKSPACE_RESTRICTED", "This workspace is restricted. You can go on selling, but settings cannot be changed.")
        # FR-006 / SEC-09: Administrative configuration & grant/permission mutations require 2FA if enforced
        is_admin_mutation = (
            require_2fa
            or (mod_code in {"IAM", "TEN"} and resolved_action in {"create", "update", "delete", "execute", "manage"})
        )
        if is_admin_mutation and (ctx.user.mfa_enabled or ctx.admin_2fa_required) and not ctx.mfa_verified:
            raise AppError(
                403,
                "MFA_REQUIRED",
                "Second-factor verification is required for administrative work (FR-006 / SEC-09).",
            )
        return ctx

    return dependency
