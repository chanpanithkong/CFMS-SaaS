"""Shared test setup: one seeded database is built per run and copied for each test, so tests stay independent and fast.

SQLite by default. With TEST_POSTGRES_URL=postgresql://<superuser>@localhost:<port>/postgres (a server for tests only!) every
test runs on PostgreSQL as in production: migrations, forced row-level security, and requests with the two limited roles.
"""
import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["PLATFORM_JWT_SECRET_KEY"] = "test-only-platform-key-of-more-than-32-characters"
os.environ["ALLOW_DEMO_LOGINS"] = "true"
os.environ["PAYMENT_WEBHOOK_SECRET"] = "test-only-webhook-secret"
os.environ["PAYMENT_TEST_MODE"] = "true"
os.environ["SUBSCRIPTION_WEBHOOK_SECRET"] = "test-only-subscription-secret"
# Files of tests never go to the folder or the object store of a real system on this computer
os.environ["LOCAL_STORAGE_DIR"] = tempfile.mkdtemp(prefix="cfms-test-files-")
os.environ["MINIO_ENDPOINT"] = "127.0.0.1:1"

import asyncio  # noqa: E402
from pathlib import Path  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from fastapi import Request  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402

from app.core import rate_limit  # noqa: E402
from app.core.database import Base, get_control_db, get_db  # noqa: E402
from app.core.tenancy import open_request  # noqa: E402
from app.main import app  # noqa: E402
from app.services.provisioning import ensure_plans  # noqa: E402
from app.services.seed import seed_initial_data  # noqa: E402
from tests.helpers import Api  # noqa: E402


POSTGRES = os.environ.get("TEST_POSTGRES_URL", "")
# Another TEST_DB_NAME lets two runs share one server
TEST_DB = os.environ.get("TEST_DB_NAME", "cfms_test")
SEED_DB = f"{TEST_DB}_seed"


def pg_url(database: str, role: str | None = None, driver: str = "asyncpg") -> str:
    url = make_url(POSTGRES).set(drivername=f"postgresql+{driver}", database=database)
    return (url.set(username=role, password="only-for-tests") if role else url).render_as_string(hide_password=False)


def _recreate(name: str, template: str) -> None:
    engine = create_engine(pg_url("postgres", driver="psycopg2"), isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{name}" TEMPLATE "{template}"'))
    engine.dispose()


def _build_postgres() -> None:
    """The same commands as in the container."""
    _recreate(SEED_DB, "template0")
    env = os.environ | {
        "SYNC_DATABASE_URL": pg_url(SEED_DB, driver="psycopg2"), "DATABASE_URL": pg_url(SEED_DB, "fbpos_app"), "CONTROL_DATABASE_URL": pg_url(SEED_DB, "fbpos_control"),
    }
    seed = (
        "import asyncio\nfrom app.core.database import ControlSessionLocal as S\nfrom app.services.provisioning import ensure_plans\n"
        "from app.services.seed import seed_initial_data\n"
        "async def go():\n    async with S() as db:\n        await ensure_plans(db)\n        await db.commit()\n    async with S() as db:\n        await seed_initial_data(db)\n"
        "asyncio.run(go())"
    )
    for command in (["-m", "alembic", "upgrade", "head"], ["-m", "app.db_roles"], ["-m", "app.db_roles"], ["-c", seed]):
        done = subprocess.run([sys.executable, *command], env=env, cwd=Path(__file__).parents[1], capture_output=True, text=True)
        assert done.returncode == 0, done.stdout + done.stderr


@pytest.fixture(scope="session")
def seeded_file(tmp_path_factory):
    if POSTGRES:
        _build_postgres()
        return None
    path = tmp_path_factory.mktemp("seed") / "seeded.sqlite"

    async def build() -> None:
        engine = create_async_engine(f"sqlite+aiosqlite:///{path}")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)() as session:
            await ensure_plans(session)
            await seed_initial_data(session)
        await engine.dispose()

    asyncio.run(build())
    return path


@pytest_asyncio.fixture
async def client_and_db(seeded_file, tmp_path):
    if POSTGRES:
        _recreate(TEST_DB, SEED_DB)
        urls = [pg_url(TEST_DB), pg_url(TEST_DB, "fbpos_app"), pg_url(TEST_DB, "fbpos_control")]
        engines = [create_async_engine(u, poolclass=NullPool) for u in urls]
    else:
        db_file = tmp_path / "test.sqlite"
        shutil.copyfile(seeded_file, db_file)
        engines = [create_async_engine(f"sqlite+aiosqlite:///{db_file}")] * 3
    # Tests look at the database as its owner; requests go through the roles of the application
    sessions, app_sessions, control_sessions = (async_sessionmaker(bind=e, class_=AsyncSession, expire_on_commit=False) for e in engines)

    async def _get_db(request: Request):
        async with app_sessions() as session:
            await open_request(session, request)
            yield session

    async def _get_control_db():
        async with control_sessions() as session:
            yield session

    rate_limit.reset()
    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_control_db] = _get_control_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://ictbmc.localhost") as ac:
        yield ac, sessions
    app.dependency_overrides.clear()
    for engine in set(engines):
        await engine.dispose()


@pytest_asyncio.fixture
async def api(client_and_db):
    ac, sessions = client_and_db
    return Api(ac, sessions)
