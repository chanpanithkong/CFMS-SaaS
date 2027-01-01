"""AC-145: the search of the console over 1,000 companies answers within one second (95 of 100 searches)."""
from datetime import date, datetime, timedelta, timezone
from time import perf_counter
import uuid

from sqlalchemy import insert, select

from app.models.iam_mnu_prc import Tenant
from app.models.platform import Plan, Subscription, TenantDomain
from tests.test_companies import PLATFORM, console

WORDS = ("Lotus", "Jasmine", "Mekong", "Angkor", "Bassac", "Kampot", "Koh Kong", "Tonle", "Bayon", "Sambor")


async def test_search_over_a_thousand_companies(client_and_db):
    client, sessions = client_and_db
    ops = await console(client, sessions)
    now = datetime.now(timezone.utc)
    async with sessions() as db:
        plan = (await db.execute(select(Plan.id).where(Plan.code == "STARTER"))).scalar_one()
        rows = [(uuid.uuid4(), f"{WORDS[i % 10]} Coffee {i:04d}", f"C{i:04d}") for i in range(1000)]
        await db.execute(insert(Tenant), [{"id": i, "code": code, "name": name, "status": "active" if n % 3 else "trial", "status_effective_at": now, "phone": "012 999 888", "created_at": now, "updated_at": now} for n, (i, name, code) in enumerate(rows)])
        await db.execute(insert(TenantDomain), [{"tenant_id": i, "hostname": f"{code.lower()}.localhost", "domain_type": "subdomain", "verified_at": now, "is_primary": True} for i, _, code in rows])
        await db.execute(insert(Subscription), [{"tenant_id": i, "plan_id": plan, "status": "active", "period_start": date.today(), "period_end": date.today() + timedelta(days=30)} for i, _, _ in rows])
        await db.commit()
    times = []
    for n in range(100):
        params = [{"q": WORDS[n % 10]}, {"q": f"C{n * 7:04d}"}, {"q": f"c{n:04d}.local"}, {"status": "trial", "page": 1 + n % 5}, {"plan": "STARTER", "q": "coffee"}][n % 5]
        start = perf_counter()
        r = await client.get(f"{PLATFORM}/tenants", params=params, headers=ops)
        times.append(perf_counter() - start)
        assert r.status_code == 200 and r.json()["items"], (params, r.text[:200])
    assert "012 999 888" not in r.text, "the list shows no telephone number"
    times.sort()
    print(f"\n1,000 companies: median {times[49] * 1000:.0f} ms, p95 {times[94] * 1000:.0f} ms, slowest {times[-1] * 1000:.0f} ms")
    assert times[94] < 1
