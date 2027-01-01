"""M18: plans, limits, module switches, exceptions and extras (AC-145, AC-147 to AC-154, TS-101 to TS-106)."""
import asyncio
from datetime import date, datetime, timedelta, timezone
import uuid

from sqlalchemy import func, select

from app.core.tenancy import TENANT_KEY
from app.models.flr_ord_kds import Order
from app.models.iam_mnu_prc import Notification, Outlet, Tenant, Terminal, User
from app.models.platform import EntitlementOverride, Plan, Subscription, UsageCounter
from app.services.entitlements import ADVISED_ORDERS, end_of_day, entitlements, period_of, recount
from tests.conftest import POSTGRES
from tests.staff import Team
from tests.test_companies import OWN_PASSWORD, PLATFORM, console, new_company, two  # noqa: F401

ALL_SELLING = {"PRC", "MNU", "ORD", "BIL", "PAY", "FIN", "RPT", "IAM", "FLR", "KDS"}


async def ask(two, method: str, path: str, status: int = 200, refused: str | None = None, /, headers: dict | None = None, **body):  # noqa: F811
    r = await two.client.request(method, f"{two.owner['base']}{path}", headers=headers or two.owner["headers"], json=body or None)
    assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
    if refused:
        assert r.json()["code"] == refused, r.text
    return r.json() if status >= 400 else r.json()["data"]


async def desk(two, method: str, path: str, status: int = 200, refused: str | None = None, /, headers: dict | None = None, **body):  # noqa: F811
    r = await two.client.request(method, f"{PLATFORM}{path}", headers=headers or two.ops, json=body or None)
    assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
    if refused:
        assert r.json()["code"] == refused, r.text
    return r.json() if status >= 400 else r.json()["data"]


def tenant_of(two) -> uuid.UUID:  # noqa: F811
    return uuid.UUID(two.run["tenant_id"])


async def limits(two, now: datetime | None = None) -> dict:  # noqa: F811
    async with two.sessions() as db:
        return (await entitlements(db, tenant_of(two), now)).limits


async def test_starter_has_the_limits_of_the_srs(two):  # noqa: F811
    """AC-148."""
    have = await ask(two, "GET", "/workspace/entitlements/current")
    assert have["limits"] == {"max_outlets": 1, "max_terminals": 2, "max_users": 10}
    assert set(have["modules"]) == ALL_SELLING | {"REC", "INV"}, "a module without a row is not included"


async def test_last_terminal(two):  # noqa: F811
    """AC-149 one after the other: the place is taken, freed and taken again."""
    first = (await ask(two, "GET", "/terminals"))[0]
    second = await ask(two, "POST", "/terminals", 201, terminal_code="T2")
    refused = await ask(two, "POST", "/terminals", 409, "PLAN_LIMIT_REACHED", terminal_code="T3")
    assert refused["error"]["details"]["limit"] == 2 and refused["error"]["details"]["used"] == 2
    await ask(two, "POST", f"/terminals/{second['id']}/revoke")
    third = await ask(two, "POST", "/terminals", 201, terminal_code="T3")
    await ask(two, "POST", f"/terminals/{second['id']}/pair", 409, "PLAN_LIMIT_REACHED")
    assert first["id"] != third["id"]


async def test_last_terminal_requested_twice_at_once(two):  # noqa: F811
    """AC-149, TS-101. On SQLite the two requests share one writer; on PostgreSQL the row of the counter decides."""
    async def add(code: str):
        return await two.client.post(f"{two.owner['base']}/terminals", headers=two.owner["headers"], json={"terminal_code": code})

    answers = await asyncio.gather(add("A1"), add("A2"), add("A3"))
    if POSTGRES:
        assert sorted(r.status_code for r in answers) == [201, 409, 409], [r.text for r in answers]
        assert {r.json()["code"] for r in answers if r.status_code == 409} == {"PLAN_LIMIT_REACHED"}
    async with two.sessions() as db:
        assert (await db.execute(select(func.count()).select_from(Terminal).where(Terminal.tenant_id == tenant_of(two)))).scalar_one() <= 2


async def test_outlets_and_staff_have_limits_too(two):  # noqa: F811
    await ask(two, "POST", "/outlets", 409, "PLAN_LIMIT_REACHED", code="TK", name="Lotus TK")
    for n in range(9):
        await ask(two, "POST", "/users", 201, login_name=f"staff{n}", password=OWN_PASSWORD)
    await ask(two, "POST", "/users", 409, "PLAN_LIMIT_REACHED", login_name="onemore", password=OWN_PASSWORD)


async def test_growth_counts_per_outlet(two):  # noqa: F811
    async with two.sessions() as db:
        plan = (await db.execute(select(Plan).where(Plan.code == "GROWTH"))).scalar_one()
        row = (await db.execute(select(Subscription).where(Subscription.tenant_id == tenant_of(two)))).scalar_one()
        row.plan_id = plan.id
        await db.commit()
    assert await limits(two) == {"max_outlets": 10, "max_terminals": 5, "max_users": 25}
    await ask(two, "POST", "/outlets", 201, code="TK", name="Lotus TK")
    assert await limits(two) == {"max_outlets": 10, "max_terminals": 10, "max_users": 50}


async def test_module_outside_the_plan(two):  # noqa: F811
    """AC-150, TS-103."""
    team = Team(two.client, two.owner["base"], two.owner["headers"])
    for role in ("STOCK", "LEAD"):
        mine = (await team.get("/auth/me", await team.hire(role)))["permissions"]
        assert not any(any(v.values()) for k, v in mine.items() if k in {"CRM", "PUR", "CNT", "DLV"}), "the screens are hidden"
        assert mine["INV" if role == "STOCK" else "FIN"]["view"], "the rest of the role stays"
    await team.refuse("GET", "/customers", "lead", 403, "FEATURE_NOT_IN_PLAN")
    await ask(two, "GET", "/customers", 403, "FEATURE_NOT_IN_PLAN")
    await ask(two, "POST", "/customers/register", 403, "FEATURE_NOT_IN_PLAN", full_name="Guest", phone="012345678")


async def test_order_volume_is_only_advice(two):  # noqa: F811
    """AC-151, TS-104: 130% of the advised volume, one notice, and nothing is refused."""
    tid = tenant_of(two)
    async with two.sessions() as db:
        db.info[TENANT_KEY] = tid
        outlet = (await db.execute(select(Outlet).where(Outlet.tenant_id == tid))).scalar_one()
        terminal = (await db.execute(select(Terminal).where(Terminal.tenant_id == tid))).scalar_one()
        today = (await entitlements(db, tid)).period_start
        db.add_all([
            Order(tenant_id=tid, outlet_id=outlet.id, terminal_id=terminal.id, doc_no=f"ORD-{n:06}", order_number=f"{n}", channel="takeaway", status="closed", business_date=today)
            if hasattr(Order, "order_number") else
            Order(tenant_id=tid, outlet_id=outlet.id, terminal_id=terminal.id, doc_no=f"ORD-{n:06}", channel="takeaway", status="closed", business_date=today)
            for n in range(3900)
        ])
        await db.flush()
        for _ in range(3):
            await recount(db)
        await db.commit()
    usage = await ask(two, "GET", "/workspace/usage/summary")
    meter = next(m for m in usage["meters"] if m["code"] == ADVISED_ORDERS)
    assert (meter["used"], meter["limit"], meter["percent"], meter["advice_only"]) == (3900, 3000, 130, True)
    async with two.sessions() as db:
        notices = (await db.execute(select(Notification).where(Notification.tenant_id == tid, Notification.category == "plan"))).scalars().all()
        assert len([n for n in notices if "orders" in n.title.lower()]) == 1
    team = Team(two.client, two.owner["base"], two.owner["headers"])
    assert (await team.post("/orders/open", await team.hire("CASH"), channel="takeaway"))["id"], "the next order is accepted"


async def test_warning_at_80_percent_comes_once(two):  # noqa: F811
    """AC-152: four of five, one warning, not repeated in the period; 100% is a second one."""
    ops2 = await console(two.client, two.sessions, "ops2@operator.example")
    soon = (date.today() + timedelta(days=30)).isoformat()
    row = await desk(two, "POST", "/entitlement-overrides", 201, tenant_id=two.run["tenant_id"], feature_code="max_users", limit_value=5, ends_on=soon, reason="Small team")
    await desk(two, "POST", f"/entitlement-overrides/{row['id']}/approve", headers=ops2, row_version=row["row_version"])
    for n in range(3):
        await ask(two, "POST", "/users", 201, login_name=f"s{n}", password=OWN_PASSWORD)

    async def notices() -> int:
        async with two.sessions() as db:
            db.info[TENANT_KEY] = tenant_of(two)
            for _ in range(2):
                await recount(db)
            await db.commit()
            return (await db.execute(select(func.count()).select_from(Notification).where(Notification.tenant_id == tenant_of(two), Notification.title.contains("staff accounts")))).scalar_one()

    assert await notices() == 1
    meter = next(m for m in (await ask(two, "GET", "/workspace/usage/summary"))["meters"] if m["code"] == "max_users")
    assert (meter["used"], meter["limit"], meter["percent"]) == (4, 5, 80)
    last = await ask(two, "POST", "/users", 201, login_name="s4", password=OWN_PASSWORD)
    assert await notices() == 2
    await ask(two, "POST", f"/users/{last['id']}/disable")
    assert await notices() == 2
    async with two.sessions() as db:
        counter = (await db.execute(select(UsageCounter).where(UsageCounter.tenant_id == tenant_of(two), UsageCounter.feature_code == "max_users"))).scalar_one()
        assert (counter.used_value, counter.peak_value) == (4, 5)


async def test_exception_needs_two_people_and_an_end(two):  # noqa: F811
    """AC-153, TS-105."""
    ends = date.today() + timedelta(days=10)
    order = {"tenant_id": two.run["tenant_id"], "feature_code": "max_terminals", "limit_value": 6, "reason": "Festival"}
    await desk(two, "POST", "/entitlement-overrides", 422, "END_DATE_REQUIRED", **order)
    await desk(two, "POST", "/entitlement-overrides", 422, "END_DATE_REQUIRED", **order, ends_on="2020-01-01")
    row = await desk(two, "POST", "/entitlement-overrides", 201, **order, ends_on=ends.isoformat())
    assert (await limits(two))["max_terminals"] == 2, "proposed is not approved"
    await desk(two, "POST", f"/entitlement-overrides/{row['id']}/approve", 403, "SECOND_PERSON_REQUIRED", row_version=1)
    ops2 = await console(two.client, two.sessions, "ops2@operator.example")
    await desk(two, "POST", f"/entitlement-overrides/{row['id']}/approve", headers=ops2, row_version=1)
    assert (await limits(two))["max_terminals"] == 6
    midnight = end_of_day(ends, "Asia/Phnom_Penh")
    assert midnight == datetime(ends.year, ends.month, ends.day, 17, tzinfo=timezone.utc)
    assert (await limits(two, midnight - timedelta(seconds=1)))["max_terminals"] == 6
    assert (await limits(two, midnight))["max_terminals"] == 2, "nobody has to do anything"


async def test_records_above_a_lower_limit_are_read_only(two):  # noqa: F811
    """BR-PLN-02 and TS-105: nothing is deleted, the newest one can only be viewed or retired."""
    addon = next(a for a in (await two.client.get(f"{two.owner['base']}/billing/subscription-addons", headers=two.owner["headers"])).json()["meta"]["offered"] if a["code"] == "EXTRA_TERMINAL")
    line = await ask(two, "POST", "/billing/subscription-addons", 201, addon_id=addon["id"], quantity=1, monthly_price=addon["monthly_price"])
    ids = [(await ask(two, "POST", "/terminals", 201, terminal_code=c))["id"] for c in ("T2", "T3")]
    await ask(two, "POST", f"/billing/subscription-addons/{line['id']}/cancel")
    await ask(two, "GET", f"/terminals/{ids[1]}")
    await ask(two, "PATCH", f"/terminals/{ids[0]}", name="Still fine")
    await ask(two, "PATCH", f"/terminals/{ids[1]}", 409, "PLAN_LIMIT_REACHED", name="New name")
    await ask(two, "POST", f"/terminals/{ids[1]}/revoke")


async def test_extra_terminal_counts_at_once(two):  # noqa: F811
    """AC-154, TS-102."""
    r = (await two.client.get(f"{two.owner['base']}/billing/subscription-addons", headers=two.owner["headers"])).json()
    assert r["data"] == []
    addon = next(a for a in r["meta"]["offered"] if a["code"] == "EXTRA_TERMINAL")
    await ask(two, "POST", "/billing/subscription-addons", 409, "PRICE_CHANGED", addon_id=addon["id"], quantity=1, monthly_price="1.00")
    await ask(two, "POST", "/billing/subscription-addons", 201, addon_id=addon["id"], quantity=1, monthly_price=addon["monthly_price"])
    assert (await limits(two))["max_terminals"] == 3
    await ask(two, "POST", "/billing/subscription-addons", 201, addon_id=addon["id"], quantity=1, monthly_price=addon["monthly_price"])
    lines = await ask(two, "GET", "/billing/subscription-addons")
    assert len(lines) == 1 and lines[0]["quantity"] == 2 and float(lines[0]["monthly_total"]) == 2 * float(addon["monthly_price"])
    assert (await limits(two))["max_terminals"] == 4


async def test_new_price_is_a_new_version(two):  # noqa: F811
    """AC-147, TS-106."""
    plans = await desk(two, "GET", "/plans")
    old = next(p for p in plans if p["code"] == "STARTER")
    await desk(two, "PATCH", f"/plans/{old['id']}", 409, "INVALID_STATE", row_version=old["row_version"], monthly_price="35.00")
    draft = await desk(two, "POST", "/plans", 201, code="STARTER", monthly_price="35.00")
    assert (draft["version"], draft["status"]) == (2, "draft") and draft["features"] == old["features"]
    await desk(two, "POST", "/plans", 409, "DUPLICATE_DRAFT", code="STARTER")
    catalogue = (await two.client.get(f"{PLATFORM}/plans/catalogue")).json()["data"]
    assert next(p for p in catalogue if p["code"] == "STARTER")["version"] == 1, "a draft is not offered"
    broken = await desk(two, "PATCH", f"/plans/{draft['id']}", row_version=1, features={"module.PAY": False})
    await desk(two, "POST", f"/plans/{draft['id']}/publish", 422, "PLAN_INCOMPLETE", row_version=broken["row_version"])
    whole = await desk(two, "PATCH", f"/plans/{draft['id']}", row_version=broken["row_version"], features={"module.PAY": True})
    await desk(two, "POST", f"/plans/{draft['id']}/publish", row_version=whole["row_version"])
    usage = await ask(two, "GET", "/workspace/usage/summary")
    assert usage["plan"]["version"] == 1 and float(usage["plan"]["monthly_price"]) == float(old["monthly_price"]), "the client keeps its price"
    later = await new_company(two.client, two.ops, operation_key="v2", workspace_address="jasmine", company_name="Jasmine")
    async with two.sessions() as db:
        version = (await db.execute(select(Plan.version).join(Subscription, Subscription.plan_id == Plan.id).where(Subscription.tenant_id == uuid.UUID(later["tenant_id"])))).scalar_one()
        assert version == 2


async def test_companies_can_be_filtered_by_plan(two):  # noqa: F811
    """AC-145 without the time measurement."""
    async def codes(plan: str) -> list[str]:
        return [t["name"] for t in (await two.client.get(f"{PLATFORM}/tenants?plan={plan}", headers=two.ops)).json()["data"]]

    assert await codes("STARTER") == ["Lotus Coffee"]
    assert "Lotus Coffee" not in await codes("ENTERPRISE") and len(await codes("ENTERPRISE")) == 1
    usage = await desk(two, "GET", f"/tenants/{two.run['tenant_id']}/usage")
    assert {m["code"] for m in usage["meters"]} == {"max_outlets", "max_terminals", "max_users", ADVISED_ORDERS}


async def test_older_companies_keep_everything(client_and_db):
    _, sessions = client_and_db
    async with sessions() as db:
        tid = (await db.execute(select(Tenant.id).where(Tenant.code == "ICTBMC"))).scalar_one()
        have = await entitlements(db, tid)
        assert set(have.limits.values()) == {None} and {"CRM", "DLV", "PUR", "CNT"} <= have.modules
        assert (await db.execute(select(func.count()).select_from(EntitlementOverride))).scalar_one() == 0
        assert (await db.execute(select(User).where(User.tenant_id == tid).limit(1))).scalar_one()


def test_months_are_counted_from_the_first_day():
    assert period_of(date(2027, 1, 31), date(2027, 2, 28)) == (date(2027, 2, 28), date(2027, 3, 31))
    assert period_of(date(2027, 1, 15), date(2027, 3, 14)) == (date(2027, 2, 15), date(2027, 3, 15))
