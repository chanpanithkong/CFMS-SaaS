"""NFR-56, AC-195: the database itself keeps companies apart. Needs TEST_POSTGRES_URL, see conftest.py."""
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.rls import GLOBAL_TABLES, PRICE_LIST, problems, report, tenant_tables
from tests.conftest import POSTGRES, TEST_DB, pg_url
from tests.test_companies import two  # noqa: F401

pytestmark = pytest.mark.skipif(not POSTGRES, reason="needs TEST_POSTGRES_URL")
SET = text("SELECT set_config('app.tenant_id', :t, true)")


@pytest.fixture
def role():
    engines = []

    def connect(name: str | None):
        engines.append(create_engine(pg_url(TEST_DB, name, "psycopg2")))
        return engines[-1].connect()

    yield connect
    for e in engines:
        e.dispose()


async def test_every_company_table_is_protected(two, role):  # noqa: F811
    with role("fbpos_app") as conn, role(None) as owner:
        assert problems(conn) == []
        assert problems(owner), "the server refuses to work as the owner of the tables"
        rows = report(conn)
        assert len(rows) > 80 and all(r["ok"] for r in rows), [r for r in rows if not r["ok"]]
        filled = 0
        for table in tenant_tables(owner):
            total = owner.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one()
            filled += total > 0
            assert conn.execute(text(f'SELECT count(*) FROM "{table}"')).scalar_one() == 0, f"{table} is visible without a company"
        assert filled > 40
        conn.execute(SET, {"t": two.run["tenant_id"]})
        for table in tenant_tables(owner):
            other = conn.execute(text(f'SELECT count(*) FROM "{table}" WHERE tenant_id <> :t'), {"t": two.run["tenant_id"]}).scalar_one()
            assert other == 0, table


async def test_nothing_is_written_for_another_company(two, role):  # noqa: F811
    with role(None) as owner:
        demo, demo_outlet, mine = owner.execute(text("SELECT t.id, o.id, (SELECT id FROM users WHERE tenant_id = :m) FROM tenants t JOIN outlets o ON o.tenant_id = t.id WHERE t.code = 'ICTBMC' LIMIT 1"), {"m": two.run["tenant_id"]}).one()
    grant = text("INSERT INTO grants (id, tenant_id, created_at, updated_at, row_version, user_id, outlet_id, role_code, valid_from, active) VALUES (gen_random_uuid(), :t, now(), now(), 1, :u, :o, 'CASH', now(), true)")
    with role("fbpos_app") as conn:
        for tenant, message in ((demo, "row-level security"), (two.run["tenant_id"], "foreign key")):
            conn.execute(SET, {"t": two.run["tenant_id"]})
            # The second one names the own company, but the outlet of the other (SEC-33)
            with pytest.raises(DBAPIError, match=message):
                conn.execute(grant, {"t": tenant, "u": mine, "o": demo_outlet})
            conn.rollback()
        conn.execute(SET, {"t": two.run["tenant_id"]})
        assert conn.execute(text("UPDATE outlets SET name = 'x' WHERE id = :o"), {"o": demo_outlet}).rowcount == 0
        assert conn.execute(text("DELETE FROM grants WHERE tenant_id = :t"), {"t": demo}).rowcount == 0


async def test_company_role_cannot_reach_operator_data_or_its_own_status(two, role):  # noqa: F811
    with role("fbpos_app") as conn:
        for sql in (
            *(f"SELECT 1 FROM {t}" for t in sorted(GLOBAL_TABLES - set(PRICE_LIST))), *(f"{verb} {t}" for t in PRICE_LIST for verb in ("DELETE FROM", "TRUNCATE")),
            "UPDATE plans SET monthly_price = 0", "UPDATE plan_features SET limit_value = NULL", "UPDATE addons SET monthly_price = 0", "UPDATE entitlement_overrides SET status = 'approved'",
            "INSERT INTO entitlement_overrides (id) VALUES (gen_random_uuid())", "INSERT INTO support_grants (id) VALUES (gen_random_uuid())", "UPDATE tenants SET status = 'active'", "UPDATE tenants SET code = 'X'", "INSERT INTO tenant_domains (id) VALUES (gen_random_uuid())",
            "UPDATE subscriptions SET status = 'active'", "UPDATE platform_invoices SET status = 'paid'", "INSERT INTO platform_payments (id) VALUES (gen_random_uuid())", "UPDATE platform_payments SET status = 'confirmed'",
            "INSERT INTO credit_notes (id) VALUES (gen_random_uuid())", "DELETE FROM dunning_events", "UPDATE platform_invoice_lines SET line_total = 0", "UPDATE billing_profiles SET billing_name = 'x'", "UPDATE audit_events SET actor_ref = 'x'", "DELETE FROM audit_events", "CREATE TABLE x (id int)", "SET ROLE fbpos_control",
            "ALTER TABLE users DISABLE ROW LEVEL SECURITY",
        ):
            conn.execute(SET, {"t": two.run["tenant_id"]})
            with pytest.raises(DBAPIError, match="permission denied|must be owner"):
                conn.execute(text(sql))
            conn.rollback()
        ask = text("SELECT resolve_workspace(:h, '')")
        assert conn.execute(ask, {"h": "lotus.localhost"}).scalar_one() == uuid.UUID(two.run["tenant_id"])
        assert conn.execute(ask, {"h": "%.localhost"}).scalar_one() is None


async def test_control_role_sees_no_sales_data_and_cannot_change_the_audit(two, role):  # noqa: F811
    with role("fbpos_control") as conn:
        assert conn.execute(text("SELECT count(*) FROM tenants")).scalar_one() == 2
        for table in ("orders", "checks", "customers", "users"):
            assert conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one() == 0, table
        for sql in ("UPDATE platform_audit_events SET actor_ref = 'x'", "DELETE FROM platform_audit_events"):
            with pytest.raises(DBAPIError, match="permission denied"):
                conn.execute(text(sql))
            conn.rollback()


async def test_a_connection_from_the_pool_carries_no_company(two):  # noqa: F811
    engine = create_async_engine(pg_url(TEST_DB, "fbpos_app"), pool_size=1, max_overflow=0)
    async with engine.begin() as conn:
        await conn.execute(SET, {"t": two.run["tenant_id"]})
        assert (await conn.execute(text("SELECT count(*) FROM outlets"))).scalar_one() == 1
    async with engine.begin() as conn:
        assert (await conn.execute(text("SELECT count(*) FROM outlets"))).scalar_one() == 0
    await engine.dispose()


async def test_isolation_report_in_the_console(two):  # noqa: F811
    r = await two.client.get("http://platform.localhost/api/v1/platform/isolation-checks", headers=two.ops)
    assert r.status_code == 200 and r.json()["data"]["passed"] is True
