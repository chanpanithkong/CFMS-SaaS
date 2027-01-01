"""
FR-140, FR-195, BR-TEN-05: which company a database session belongs to.

The company comes from the address of the request, before anybody signs in. It is kept on the session, limits every ORM
read (scope.py) and is given to PostgreSQL at the start of each transaction, where forced row-level security checks it
again. Without a company PostgreSQL shows no row at all.
"""
from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import event, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError

TENANT_KEY = "tenant_id"
WORKSPACE_KEY = "workspace"
# Not open for anybody: half created, or gone
UNREACHABLE = {"provisioning", "closed", "erased"}
_SET_TENANT = text("SELECT set_config('app.tenant_id', :tenant_id, true)")


@event.listens_for(Session, "after_begin")
def _tell_postgres(session: Session, _transaction, connection) -> None:
    tenant_id = session.info.get(TENANT_KEY)
    if tenant_id is not None and connection.dialect.name == "postgresql":
        connection.execute(_SET_TENANT, {"tenant_id": str(tenant_id)})


async def enter_tenant(db: AsyncSession, tenant_id: uuid.UUID) -> None:
    """From here on the session reads and writes only this company."""
    db.info[TENANT_KEY] = tenant_id
    if db.in_transaction() and db.get_bind().dialect.name == "postgresql":
        await db.execute(_SET_TENANT, {"tenant_id": str(tenant_id)})


def leave_tenant(db: AsyncSession) -> None:
    """After the last company of a job of the control plane, and only between two transactions."""
    db.info.pop(TENANT_KEY, None)


def current_tenant_id(db: AsyncSession) -> uuid.UUID:
    tenant_id = db.info.get(TENANT_KEY)
    if tenant_id is None:
        raise RuntimeError("This work has no company. Nothing was done (FR-201).")
    return tenant_id


def request_host(request: Any) -> str:
    """The address the browser opened. `next dev` passes it on in another header (TRUST_FORWARDED_HOST, development only)."""
    forwarded = request.headers.get("x-forwarded-host") if settings.TRUST_FORWARDED_HOST else None
    return forwarded or request.headers.get("host", "")


def host_name(raw: str) -> str:
    host = raw.strip().lower()
    if host.startswith("["):
        return host[1:].split("]", 1)[0]
    return host.rsplit(":", 1)[0].rstrip(".") if host.count(":") == 1 else host.rstrip(".")


def is_platform_host(raw: str) -> bool:
    return host_name(raw) == settings.PLATFORM_HOST


async def _find_tenant_id(db: AsyncSession, host: str, code: str) -> uuid.UUID | None:
    if db.get_bind().dialect.name == "postgresql":
        # The application role cannot read the list of addresses. This function answers for one exact address (rls.py).
        return (await db.execute(text("SELECT resolve_workspace(:host, :code)"), {"host": host, "code": code})).scalar_one_or_none()
    from app.models.iam_mnu_prc import Tenant
    from app.models.platform import TenantDomain

    if code:
        stmt = select(Tenant.id).where(func.upper(Tenant.code) == code.upper())
    else:
        stmt = (
            select(Tenant.id)
            .join(TenantDomain, TenantDomain.tenant_id == Tenant.id)
            .where(TenantDomain.hostname == host, TenantDomain.verified_at.is_not(None), TenantDomain.released_at.is_(None))
        )
    return (await db.execute(stmt.where(Tenant.status.not_in(UNREACHABLE)))).scalar_one_or_none()


async def open_workspace(db: AsyncSession, raw_host: str) -> Any:
    """The company of this address. An unknown address gets one neutral answer, whatever the reason (AC-140)."""
    from app.models.iam_mnu_prc import Tenant

    host = host_name(raw_host)
    dedicated = settings.DEPLOYMENT_MODE == "dedicated"
    found = None if host == settings.PLATFORM_HOST else await _find_tenant_id(db, host, settings.DEDICATED_WORKSPACE if dedicated else "")
    if found is not None:
        await enter_tenant(db, found)
        tenant = (await db.execute(select(Tenant).where(Tenant.id == found))).scalar_one_or_none()
        if tenant is not None and tenant.status_now() not in UNREACHABLE:
            db.info[WORKSPACE_KEY] = tenant
            return tenant
    raise AppError(404, "WORKSPACE_NOT_FOUND", "There is no page at this address. Check the address with your manager.")


async def open_request(db: AsyncSession, request: Any) -> None:
    """Opens the company of a request and leaves its id where the request counter finds it."""
    request.state.tenant_id = (await open_workspace(db, request_host(request))).id


def workspace(db: AsyncSession) -> Any:
    return db.info[WORKSPACE_KEY]


# Nobody works here any more. The owner still signs in to pay and to look at the data (BR-SUB-05)
STOPPED = {"suspended", "closing"}
OWNER_WRITES = ("/api/v1/auth/", "/api/v1/billing/", "/api/v1/support/")


def refuse_if_suspended(tenant: Any, roles: Any = (), request: Any = None) -> None:
    if tenant is None or tenant.status_now() not in STOPPED:
        return
    if "OWN" in roles and (request is None or request.method == "GET" or request.url.path.startswith(OWNER_WRITES)):
        return
    raise AppError(403, "WORKSPACE_SUSPENDED", "This workspace is suspended. Its owner can sign in to pay and to look at the data.")


def utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
