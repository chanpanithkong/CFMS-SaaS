"""SEC-34, the release gate: company B, with every role, tries every endpoint with the real ids of company A.

New endpoints are covered by themselves, because the list comes from the application.
"""
import re

import pytest
from sqlalchemy import select

from app.core.database import Base
from app.core.rbac import ROLE_DEFINITIONS
from app.main import app
from app.models.iam_mnu_prc import Grant, Outlet, Tenant, User
from tests.test_companies import two  # noqa: F401

pytestmark = pytest.mark.asyncio

UUID = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}")
# Sign-in itself has its own tests: these would only end the session that makes the calls
# (test_companies.py). The customer screen has no person: it is known by its own device token (test_customer_screen.py).
SKIP = ("/api/v1/platform/", "/api/v1/auth/", "/api/v1/security/", "/api/v1/workspace-lookup/", "/api/v1/customer-screen")
BODY = {"reason": "sweep", "note": "sweep", "row_version": 1, "name": "Taken", "status": "active", "quantity": 1, "amount": "1.00", "idempotency_key": "sweep-0001"}


def endpoints() -> list[tuple[str, str]]:
    return sorted(
        (method, r.path) for r in app.routes if getattr(r, "methods", None) and r.path.startswith("/api/v1/") and not r.path.startswith(SKIP)
        for method in r.methods - {"HEAD", "OPTIONS"}
    )


async def rows_of(sessions, tenant_id) -> dict[str, list]:
    """Everything one company has, table by table."""
    found = {}
    async with sessions() as db:
        for t in Base.metadata.sorted_tables:
            if "tenant_id" in t.c:
                found[t.name] = sorted(map(repr, (await db.execute(select(t).where(t.c.tenant_id == tenant_id))).all()))
    return found


@pytest.mark.parametrize("chunk", ["read", "write"])
async def test_no_endpoint_gives_or_changes_a_record_of_another_company(two, chunk):  # noqa: F811
    async with two.sessions() as db:
        a = (await db.execute(select(Tenant.id).where(Tenant.code == "ICTBMC"))).scalar_one()
        b = (await db.execute(select(Tenant.id).where(Tenant.code != "ICTBMC"))).scalar_one()
        user = (await db.execute(select(User.id).where(User.tenant_id == b))).scalar_one()
        outlet = (await db.execute(select(Outlet.id).where(Outlet.tenant_id == b))).scalar_one()
        # One person who may do everything in company B, so no answer is hidden behind a missing permission
        db.add_all(Grant(tenant_id=b, user_id=user, outlet_id=outlet, role_code=r["code"]) for r in ROLE_DEFINITIONS if r["code"] not in ("OWN", "MENU"))
        await db.commit()
        ids_of = {}
        for t in Base.metadata.sorted_tables:
            if "tenant_id" in t.c and "id" in t.c:
                ids_of[t.name] = [str(i) for i in (await db.execute(select(t.c.id).where(t.c.tenant_id == a))).scalars()]
    foreign = {i.replace("-", "") for ids in ids_of.values() for i in ids} | {str(a).replace("-", "")}
    assert len(foreign) > 100, "company A needs records for this test"
    before = await rows_of(two.sessions, a)

    def table_for(path: str) -> list[str]:
        """The table behind /menu-items/{id}; for the few paths with another name, one record of every table."""
        name = path.split("/api/v1/")[1].split("/")[0].replace("-", "_")
        return ids_of[name][:2] if ids_of.get(name) else [ids[0] for ids in ids_of.values() if ids]

    tried, wrong = 0, []
    for method, path in endpoints():
        if (method == "GET") != (chunk == "read"):
            continue
        by_id = "{" in path
        if not by_id and method != "GET":
            continue
        for foreign_id in table_for(path) if by_id else [""]:
            url = re.sub(r"\{\w+\}", foreign_id, path)
            r = await two.client.request(method, f"http://lotus.localhost{url}", headers=two.owner["headers"], json=None if method == "GET" else BODY)
            tried += 1
            shown = {u.replace("-", "") for u in UUID.findall(r.text)} & foreign - {foreign_id.replace("-", "")}
            empty = r.status_code == 200 and method == "GET" and not (r.json().get("data") or r.json().get("items")) if "json" in r.headers.get("content-type", "") else False
            if shown or r.status_code >= 500 or r.status_code in (401, 429) or (by_id and r.status_code < 300 and not empty):
                wrong.append((method, path, r.status_code, r.text[:160]))
    assert not wrong, "\n".join(map(str, wrong))
    assert tried > 200
    after = await rows_of(two.sessions, a)
    assert [t for t in before if before[t] != after[t]] == [], "company B changed records of company A"
