from collections.abc import AsyncGenerator
import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Workspaces, provisioning and platform users. Company requests never use it.
control_engine = create_async_engine(settings.CONTROL_DATABASE_URL, pool_pre_ping=True, pool_size=3) if settings.CONTROL_DATABASE_URL else engine
ControlSessionLocal = async_sessionmaker(bind=control_engine, class_=AsyncSession, expire_on_commit=False)


def sessions_for(tenant_id: uuid.UUID) -> async_sessionmaker[AsyncSession]:
    """Sessions for a background job. A job always works for one company (FR-201)."""
    from app.core.tenancy import TENANT_KEY

    return async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, info={TENANT_KEY: tenant_id})


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """A session that sees only the company whose address was opened (BR-AUT-01)."""
    from app.core.tenancy import open_workspace, request_host

    async with AsyncSessionLocal() as session:
        await open_workspace(session, request_host(request))
        yield session


async def get_control_db() -> AsyncGenerator[AsyncSession, None]:
    async with ControlSessionLocal() as session:
        yield session
