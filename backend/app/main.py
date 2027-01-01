import asyncio
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
import logging
import uuid

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import AsyncSessionLocal, Base, ControlSessionLocal, engine, sessions_for
from app.core.exceptions import register_exception_handlers
from app.core.rls import problems
from app.core.support_mask import CompanyResponses
from app.core.tenancy import UNREACHABLE
import app.models  # noqa: F401
from app.models.iam_mnu_prc import Tenant
from app.services.billing import run_all
from app.services.company import apply_due_change
from app.services.housekeeping import run_checks
from app.services.messaging import run_messaging
from app.services.operations import control_checks, last_activity, save_health
from app.services.platform_audit import record_platform_event
from app.services.provisioning import ensure_plans
from app.services.seed import seed_initial_data

logger = logging.getLogger("cfms")


async def _open_companies() -> list[uuid.UUID]:
    """The companies with work to do. Planned changes that are due are written down on the way (FR-143)."""
    async with ControlSessionLocal() as control:
        now = datetime.now(timezone.utc)
        tenants = (await control.execute(select(Tenant).where(Tenant.status.not_in(UNREACHABLE)))).scalars().all()
        for tenant in tenants:
            if await apply_due_change(control, tenant, now):
                await record_platform_event(control, None, "TENANT_STATUS_IN_EFFECT", tenant.id, {"status": tenant.status})
        await control.commit()
        return [t.id for t in tenants if t.status not in UNREACHABLE | {"suspended"}]


async def _for_every_company(stop_event: asyncio.Event, seconds: float, what: str, job: Callable[[uuid.UUID], Awaitable[None]], first: Callable[[], Awaitable[None]] | None = None) -> None:
    while not stop_event.is_set():
        if first is not None:
            try:
                await first()
            except Exception:
                logger.exception("%s failed for the platform; it runs again shortly.", what)
        try:
            for tenant_id in await _open_companies():
                # A fault at one company never stops the work for the others
                try:
                    await job(tenant_id)
                except Exception:
                    logger.exception("%s failed for company %s; it runs again shortly.", what, tenant_id)
        except Exception:
            logger.exception("%s failed; it runs again shortly.", what)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass


async def _housekeeping_worker(stop_event: asyncio.Event) -> None:
    """Looks for unacknowledged tickets and unconfirmed payments, and once a day for stock differences (NFR-38..NFR-40)."""
    stock_checked: dict[uuid.UUID, date] = {}

    async def check(tenant_id: uuid.UUID) -> None:
        today = datetime.now(timezone.utc).date()
        async with sessions_for(tenant_id)() as session:
            await run_checks(session, with_stock=stock_checked.get(tenant_id) != today)
        stock_checked[tenant_id] = today

    await _for_every_company(stop_event, 15.0, "Housekeeping", check)


async def _messaging_worker(stop_event: asyncio.Event) -> None:
    """Sends new alerts to Telegram, webhook, SMS and email, apart from housekeeping so a slow provider delays nothing else."""

    async def send(tenant_id: uuid.UUID) -> None:
        await run_messaging(sessions_for(tenant_id))

    await _for_every_company(stop_event, 10.0, "Sending messages", send)


async def _operations_worker(stop_event: asyncio.Event) -> None:
    """Every minute: support targets, ended accesses, the status page, and the health of each company (FR-182 to FR-184)."""

    async def measure(tenant_id: uuid.UUID) -> None:
        now = datetime.now(timezone.utc)
        async with sessions_for(tenant_id)() as session:
            activity = await last_activity(session, now)
        async with ControlSessionLocal() as control:
            await save_health(control, tenant_id, activity, now)
            await control.commit()

    async def for_the_platform() -> None:
        async with ControlSessionLocal() as control:
            await control_checks(control, datetime.now(timezone.utc))
            await control.commit()

    await _for_every_company(stop_event, 60.0, "Measuring", measure, first=for_the_platform)


async def _billing_worker(stop_event: asyncio.Event) -> None:
    """Every ten minutes: trials, renewals and overdue invoices. Each step has its day, so running it often changes nothing (FR-155 to FR-163)."""
    while not stop_event.is_set():
        try:
            async with ControlSessionLocal() as control:
                await run_all(control, datetime.now(timezone.utc))
        except Exception:
            logger.exception("Billing failed; it runs again shortly.")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=600.0)
        except asyncio.TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    if engine.dialect.name == "sqlite":
        # Development without a server. PostgreSQL gets its tables from alembic and app.db_roles.
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    else:
        async with engine.connect() as conn:
            found = await conn.run_sync(problems)
        if found:
            raise RuntimeError("Company separation is not safe, so the server does not start (SEC-31). " + " ".join(found) + " Run: python -m app.db_roles")

    async with ControlSessionLocal() as session:
        await ensure_plans(session)
        await session.commit()
    if settings.DEMO_DATA:
        async with ControlSessionLocal() as session:
            await seed_initial_data(session)

    stop_event = asyncio.Event()
    workers = [asyncio.create_task(_housekeeping_worker(stop_event)), asyncio.create_task(_messaging_worker(stop_event)), asyncio.create_task(_operations_worker(stop_event)), asyncio.create_task(_billing_worker(stop_event))]
    try:
        yield
    finally:
        stop_event.set()
        for worker in workers:
            worker.cancel()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="ICTBMC-FBPOS-SAAS-SRS — Café POS / Food & Beverage POS Enterprise API",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(CompanyResponses)
register_exception_handlers(app)
app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health/live")
async def health_live():
    return {"status": "live", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/health/ready")
async def health_ready():
    async with AsyncSessionLocal() as session:
        await session.execute(text("SELECT 1"))
    return {
        "status": "ready",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "srs_id": "ICTBMC-FBPOS-SAAS-SRS",
    }
