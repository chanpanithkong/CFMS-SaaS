"""FR-180, FR-181, SEC-39: the request of a support agent in the workspace of a company. Only the approved grant opens it."""
from datetime import datetime, timezone
import uuid
from typing import Any

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError
from app.core.rbac import MODULES, PERMISSION_ACTIONS
from app.core.scope import bind_scope
from app.core.tenancy import utc
from app.models.iam_mnu_prc import Outlet, Tenant, User
from app.models.platform import SupportAccessEvent, SupportGrant, SupportTicket
from app.services.entitlements import OPTIONAL, modules_in_plan


async def open_grant(db: AsyncSession, claims: dict[str, Any], lock: bool = False) -> SupportGrant:
    stmt = select(SupportGrant).where(SupportGrant.id == uuid.UUID(str(claims.get("gid"))))
    grant = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if grant is None or grant.status != "active" or datetime.now(timezone.utc) >= utc(grant.expires_at) or claims.get("sub") != str(grant.platform_user_id):
        raise AppError(401, "SUPPORT_ENDED", "This support access has ended. Ask the company for a new approval.")
    return grant


async def _note(db: AsyncSession, grant: SupportGrant, request: Request, refused: bool) -> None:
    dialect = postgresql if db.get_bind().dialect.name == "postgresql" else sqlite
    now = datetime.now(timezone.utc)
    page = request.headers.get("x-page", "").split("?")[0].split("#")[0]
    await db.execute(
        dialect.insert(SupportAccessEvent)
        .values(
            id=uuid.uuid4(), tenant_id=grant.tenant_id, created_at=now, created_by=grant.platform_user_id, grant_id=grant.id, page=page[:160] if page.startswith("/") else "",
            request=f"{request.method} {request.url.path.removeprefix('/api/v1')}"[:200], refused=refused, minute=now.replace(second=0, microsecond=0),
        )
        .on_conflict_do_nothing()
    )
    # Kept whatever happens to the request itself
    await db.commit()


async def support_context(db: AsyncSession, request: Request, claims: dict[str, Any], tenant: Tenant) -> Any:
    from app.core.deps import CurrentUserContext

    grant = await open_grant(db, claims)
    reading = request.method in {"GET", "HEAD"}
    await _note(db, grant, request, refused=not reading)
    if not reading:
        raise AppError(403, "SUPPORT_READ_ONLY", "Support access can only look. Nothing was changed.")
    # From here on the answer is shortened (core/support_mask.py)
    request.state.support = True
    outlets = list((await db.execute(select(Outlet.id).where(Outlet.active.is_(True)).order_by(Outlet.code))).scalars())
    wanted = request.headers.get("x-outlet-id") or request.query_params.get("outlet_id")
    active = next((o for o in outlets if str(o) == wanted), None)
    if wanted and active is None:
        raise AppError(403, "OUTLET_FORBIDDEN", "This outlet does not exist or is closed.")
    bind_scope(db, tenant.id, outlets)
    plan_modules = await modules_in_plan(db, tenant.id)
    ticket = (await db.execute(select(SupportTicket.doc_no).where(SupportTicket.id == grant.ticket_id))).scalar_one()
    # Never saved: the agent is not a member of staff and never becomes one
    agent = User(
        id=grant.platform_user_id, tenant_id=tenant.id, login_name=f"support:{grant.agent_name}"[:120], full_name=grant.agent_name, full_name_km="", email="", password_hash="",
        enabled=True, mfa_enabled=True, must_change_password=False, row_version=1,
    )
    return CurrentUserContext(
        user=agent, tenant_id=tenant.id, active_outlet_id=active or (outlets[0] if outlets else None), authorized_outlet_ids=outlets, role_codes=["SUPPORT"],
        permissions={m["code"]: {a: a == "view" and (m["code"] not in OPTIONAL or m["code"] in plan_modules) for a in PERMISSION_ACTIONS} for m in MODULES},
        mfa_verified=True, terminal_id=None, session_id=None, scope_outlet_ids=outlets, workspace_status=tenant.status_now(), plan_modules=plan_modules,
        support={"agent": grant.agent_name, "ticket": ticket, "reason": grant.reason, "expires_at": utc(grant.expires_at).isoformat()},
    )
