"""M19: trials, renewals, plan changes, payments, the overdue schedule and credit notes (AC-154 to AC-167, TS-107 to TS-117)."""
import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid
from zoneinfo import ZoneInfo

import pyotp
from reportlab.pdfbase import pdfmetrics
from sqlalchemy import func, select

from app.models.flr_ord_kds import Order
from app.models.iam_mnu_prc import MenuItem, Notification, Tenant, User
from app.models.platform import CreditNote, DunningEvent, LifecycleEvent, PlatformInvoice, PlatformPayment, PlatformUser, Subscription
from app.platform_admin import save_platform_admin
from app.services import billing, pdf_service
from app.services.provider_signature import sign_event
from tests.conftest import POSTGRES
from tests.staff import Team
from tests.test_companies import OWN_PASSWORD, PLATFORM, owner_of, new_company, site, two  # noqa: F401
from tests.test_plans import ask, desk, tenant_of

HOME = ZoneInfo("Asia/Phnom_Penh")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


def at(day: date, hour: int = 9) -> datetime:
    # UTC, because SQLite forgets the zone
    return datetime(day.year, day.month, day.day, hour, tzinfo=HOME).astimezone(timezone.utc)


def today() -> date:
    return billing.billing_day(datetime.now(timezone.utc))


async def officer(two, name: str = "sophea") -> dict:  # noqa: F811
    """A billing officer of the operator, signed in with a second factor."""
    email = f"{name}@operator.example"
    async with two.sessions() as db:
        await save_platform_admin(db, email, name.title(), OWN_PASSWORD)
        (await db.execute(select(PlatformUser).where(PlatformUser.email == email))).scalar_one().role_code = "PFIN"
        await db.commit()
    first = (await two.client.post(f"{PLATFORM}/auth/login", json={"email": email, "password": OWN_PASSWORD})).json()["data"]
    done = await two.client.post(f"{PLATFORM}/auth/setup", json={"setup_token": first["setup_token"], "code": pyotp.TOTP(first["secret"]).now()})
    return {"Authorization": f"Bearer {done.json()['data']['access_token']}"}


async def run(two, day: date, hour: int = 9):  # noqa: F811
    async with two.sessions() as db:
        made = await billing.run_company(db, tenant_of(two), at(day, hour))
        await db.commit()
        return made


async def set_up(two, plan: str = "STARTER", start: date | None = None, end: date | None = None, **more) -> None:  # noqa: F811
    """A paying client in the middle of a period."""
    async with two.sessions() as db:
        sub = await billing.lock_subscription(db, tenant_of(two))
        sub.plan_id = (await db.execute(select(billing.Plan.id).where(billing.Plan.code == plan))).scalar_one()
        sub.status, sub.period_start, sub.period_end = "active", start or today() - timedelta(days=15), end or today() + timedelta(days=15)
        sub.billing_day = sub.period_start.day
        for key, value in more.items():
            setattr(sub, key, value)
        (await db.execute(select(Tenant).where(Tenant.id == tenant_of(two)))).scalar_one().status = "active"
        await db.commit()


async def mine(two) -> dict:  # noqa: F811
    return (await ask(two, "GET", "/billing/subscriptions"))[0]


async def row(two, model, *where):  # noqa: F811
    async with two.sessions() as db:
        return (await db.execute(select(model).where(model.tenant_id == tenant_of(two), *where))).scalars().all()


async def pay(two, invoice_id: str, amount: str, headers: dict | None = None, slip: bool = True, status: int = 201, **more):  # noqa: F811
    r = await two.client.post(
        f"{two.owner['base']}/billing/payments", headers=headers or two.owner["headers"], data={"invoice_id": invoice_id, "method": "bank_transfer", "amount": amount, **more},
        files={"file": ("slip.png", PNG)} if slip else None,
    )
    assert r.status_code == status, r.text
    return r.json()["data"] if status == 201 else r.json()


# ─── Trial and first order ─────────────────────────────────────────────────

async def test_trial_dates_and_notices(two):  # noqa: F811
    """AC-155, TS-107."""
    async with two.sessions() as db:
        sub = await billing.lock_subscription(db, tenant_of(two))
        assert (sub.trial_ends_at - sub.created_at).days in (13, 14) and sub.status == "trialing"
        sub.trial_ends_at = at(date(2027, 3, 1), 10) + timedelta(days=14)
        assert billing.billing_day(sub.trial_ends_at) == date(2027, 3, 15)
        await db.commit()
    for day in range(1, 15):
        await run(two, date(2027, 3, day))
        await run(two, date(2027, 3, day), 15)
    told = [n.title for n in await row(two, Notification, Notification.category == "billing")]
    assert sorted(told) == ["Your trial ends in 1 day", "Your trial ends in 3 days", "Your trial ends in 7 days"]
    await run(two, date(2027, 3, 15), 11)
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_of(two)))).scalar_one()
        assert tenant.status_now(at(date(2027, 3, 15), 20)) == "trial", "the shift of this day can be closed"
        assert tenant.status_now(at(date(2027, 3, 16), 4)) == "suspended"
    assert (await row(two, Subscription))[0].status == "expired"
    await run(two, date(2027, 4, 13))
    await run(two, date(2027, 4, 15))
    assert (await row(two, LifecycleEvent, LifecycleEvent.to_status == "closed"))[0].reason_code == "trial_end"


async def test_second_trial_needs_the_operator(two):  # noqa: F811
    """AC-155, BR-SUB-01."""
    async with two.sessions() as db:
        sub = await billing.lock_subscription(db, tenant_of(two))
        sub.trial_ends_at = datetime.now(timezone.utc) - timedelta(hours=1)
        await db.commit()
    async with two.sessions() as db:
        await billing.run_company(db, tenant_of(two), datetime.now(timezone.utc))
        await db.commit()
    staff = await officer(two)
    url = f"/billing/subscriptions/{tenant_of(two)}"
    now = await desk(two, "GET", url, headers=staff)
    assert now["status"] == "expired"
    await desk(two, "POST", f"{url}/new-trial", 403, "PERMISSION_DENIED", days=7, reason="x", row_version=now["row_version"])
    await desk(two, "POST", f"{url}/new-trial", 422, "REASON_REQUIRED", headers=staff, days=7, row_version=now["row_version"])
    again = await desk(two, "POST", f"{url}/new-trial", headers=staff, days=7, reason="The machine arrived late", row_version=now["row_version"])
    assert again["status"] == "trialing" and again["trial_days_left"] == 7
    assert (await ask(two, "GET", "/workspace/current"))["status"] == "trial"


async def test_order_pay_and_go_on(two):  # noqa: F811
    """AC-156, AC-157, AC-161, TS-108, TS-112: Growth with five outlets is 90.00 + 9.00 = 99.00; 60.00 leaves 39.00."""
    async def counts() -> list[int]:
        async with two.sessions() as db:
            return [(await db.execute(select(func.count()).select_from(m).where(m.tenant_id == tenant_of(two)))).scalar_one() for m in (MenuItem, Order, User)]

    before, sub = await counts(), await mine(two)
    assert sub["status"] == "trialing" and sub["trial_days_left"] == 14
    choice = {"plan_code": "GROWTH", "billing_cycle": "monthly", "outlets": 5}
    shown = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=GROWTH&billing_cycle=monthly&outlets=5")
    assert (shown["kind"], shown["charge"]["subtotal"], shown["charge"]["tax_amount"], shown["charge"]["total"]) == ("subscribe", 90, 9, 99)
    assert [(x["quantity"], x["unit_price"], x["line_total"]) for x in shown["charge"]["lines"]] == [(1, 60, 60), (2, 15, 30)]
    yearly = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=GROWTH&billing_cycle=annual&outlets=3")
    assert yearly["charge"]["total"] == 660, "EX-10"
    await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=ENTERPRISE", 409, "BY_QUOTATION")
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/activate", 409, "PRICE_CHANGED", **choice, total=98, row_version=sub["row_version"])
    first = (await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/activate", **choice, total=99, row_version=sub["row_version"]))["invoice"]
    # Ordered once more: the first invoice is void, so nobody pays twice
    sub = await mine(two)
    assert sub["status"] == "trialing", "nothing counts before the payment"
    invoice = (await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/activate", **choice, total=99, row_version=sub["row_version"]))["invoice"]
    listed = {i["id"]: i for i in await ask(two, "GET", "/billing/invoices")}
    assert listed[first["id"]]["status"] == "voided" and listed[invoice["id"]]["status"] == "issued"
    assert [listed[i]["doc_no"][-6:] for i in (first["id"], invoice["id"])] == ["000001", "000002"]

    staff = await officer(two)
    assert (await pay(two, invoice["id"], "60.00", slip=False, status=422))["code"] == "EVIDENCE_REQUIRED"
    assert (await pay(two, invoice["id"], "99.01", status=422))["code"] == "VALIDATION_ERROR"
    sent = await pay(two, invoice["id"], "60.00")
    assert (await ask(two, "GET", f"/billing/invoices/{invoice['id']}"))["left"] == 99, "a slip alone counts for nothing"
    waiting = await desk(two, "GET", "/billing/payments?status=pending", headers=staff)
    assert [p["id"] for p in waiting] == [sent["id"]] and waiting[0]["company"] == "Lotus Coffee"
    slip = await two.client.get(f"{PLATFORM}/billing/payments/{sent['id']}/slip", headers=staff)
    assert slip.content == PNG
    await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", 403, "PERMISSION_DENIED", row_version=1)
    await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", headers=staff, row_version=1)
    await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", 409, headers=staff, row_version=2)
    part = await ask(two, "GET", f"/billing/invoices/{invoice['id']}")
    assert (part["status"], part["amount_paid"], part["left"]) == ("partially_paid", 60, 39)
    rest = await pay(two, invoice["id"], "39.00", slip=False, reference="ABA 123456")
    await desk(two, "POST", f"/billing/payments/{rest['id']}/confirm", headers=staff, row_version=1)
    sub = await mine(two)
    assert (sub["status"], sub["plan_code"], sub["outlets"]) == ("active", "GROWTH", 5)
    assert sub["next_invoice"]["total"] == 99 and sub["period_start"] == invoice["period_start"]
    assert (await ask(two, "GET", "/workspace/current"))["status"] == "active"
    assert await counts() == before
    paper = await two.client.get(f"{two.owner['base']}/billing/invoices/{invoice['id']}/pdf", headers=two.owner["headers"])
    assert paper.content.startswith(b"%PDF") and paper.headers["content-type"] == "application/pdf"


# ─── Renewal ───────────────────────────────────────────────────────────────

async def test_one_renewal_for_each_period(two):  # noqa: F811
    """AC-154, AC-158, TS-109: five runs, five at the same time, one invoice; the extra is one line on it."""
    await set_up(two, "STARTER", date(2027, 2, 1), date(2027, 3, 1))
    extra = (await two.client.get(f"{two.owner['base']}/billing/subscription-addons", headers=two.owner["headers"])).json()["meta"]["offered"]
    terminal = next(a for a in extra if a["feature_code"] == "max_terminals")
    await ask(two, "POST", "/billing/subscription-addons", 201, addon_id=terminal["id"], quantity=1, monthly_price=terminal["monthly_price"])
    await run(two, date(2027, 2, 21))
    assert await row(two, PlatformInvoice) == []
    await run(two, date(2027, 2, 22))
    draft = (await row(two, PlatformInvoice))[0]
    assert draft.status == "draft" and draft.subtotal == Decimal("30.00") and await ask(two, "GET", "/billing/invoices") == []
    if POSTGRES:
        await asyncio.gather(*(run(two, date(2027, 3, 1), 0) for _ in range(5)))
    for _ in range(5):
        await run(two, date(2027, 3, 1))
    invoices = await row(two, PlatformInvoice)
    assert len(invoices) == 1
    invoice = invoices[0]
    assert (invoice.status, invoice.period_start, invoice.period_end, invoice.due_on, invoice.total) == ("issued", date(2027, 3, 1), date(2027, 4, 1), date(2027, 3, 8), Decimal("33.00"))
    async with two.sessions() as db:
        assert [x.line_total for x in await billing.lines_of(db, invoice.id)] == [Decimal("25.00"), Decimal("5.00")]
    assert (await row(two, Subscription))[0].period_end == date(2027, 4, 1)


def test_pdf_font_has_latin_and_khmer():
    """In a font without Latin every price on a receipt is an empty box; without shaping the Khmer letters stand apart."""
    font = pdfmetrics.getFont(pdf_service._ensure_font())
    assert all(ord(sign) in font.face.charToGlyph for sign in "Aaz09.$កសរ្ា") and font.shapable


def test_the_last_day_of_the_month_is_kept():
    days = [date(2027, 1, 31)]
    for _ in range(3):
        days.append(billing.next_period(days[-1], "monthly", 31))
    assert days == [date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30)]
    assert billing.next_period(date(2028, 2, 29), "annual", 29) == date(2029, 2, 28)


# ─── Plan changes ──────────────────────────────────────────────────────────

async def test_upgrade_in_the_middle_of_the_month(two):  # noqa: F811
    """AC-159, TS-110: 30.00 less 12.50 is 17.50, with tax 19.25. The invoice is what the preview said."""
    await set_up(two)
    sub = await mine(two)
    shown = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=GROWTH")
    assert [x["line_total"] for x in shown["charge"]["lines"]] == [30, -12.5]
    assert (shown["kind"], shown["charge"]["subtotal"], shown["charge"]["tax_amount"], shown["charge"]["total"], shown["per_period"]["total"]) == ("upgrade", 17.5, 1.75, 19.25, 66)
    await ask(two, "POST", "/outlets", 409, "PLAN_LIMIT_REACHED", code="B2", name="Second")
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", 409, "STALE_VERSION", plan_code="GROWTH", total=19.25, row_version=99)
    done = await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", plan_code="GROWTH", total=19.25, row_version=sub["row_version"])
    assert done["invoice"]["total"] == 19.25 and done["plan_code"] == "GROWTH" and done["period_end"] == sub["period_end"]
    await ask(two, "POST", "/outlets", 201, code="B2", name="Second")
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", 409, "PRICE_CHANGED", plan_code="GROWTH", total=19.25, row_version=done["row_version"])
    history = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/history")
    assert history[0]["detail"]["price_shown"] == "19.25" and history[0]["by"] == "owner"


async def test_smaller_plan_waits_for_the_period(two):  # noqa: F811
    """AC-160, TS-111."""
    await set_up(two, "GROWTH", outlet_quantity=3)
    ids = [(await ask(two, "POST", "/outlets", 201, code=f"B{n}", name=f"Outlet {n}"))["id"] for n in (2, 3)]
    sub = await mine(two)
    refused = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=STARTER", 409, "PLAN_LIMIT_REACHED")
    assert "limit of this plan is 1 outlet" in refused["error"]["message"]
    async with two.sessions() as db:
        for outlet in (await db.execute(select(billing.Outlet).where(billing.Outlet.id.in_([uuid.UUID(i) for i in ids])))).scalars():
            outlet.active = False
        await db.commit()
    choice = {"plan_code": "STARTER", "outlets": 1}
    shown = await ask(two, "GET", f"/billing/subscriptions/{sub['id']}/preview?plan_code=STARTER&outlets=1")
    assert shown["kind"] == "scheduled" and shown["charge"]["total"] == 0 and shown["effective_on"] == sub["period_end"]
    planned = await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", **choice, total=0, row_version=sub["row_version"])
    assert planned["plan_code"] == "GROWTH" and planned["pending"]["plan_code"] == "STARTER" and planned["next_invoice"]["total"] == 27.5
    kept = await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", plan_code="GROWTH", outlets=3, total=0, row_version=planned["row_version"])
    assert kept["pending"] is None
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", **choice, total=0, row_version=kept["row_version"])
    await run(two, date.fromisoformat(sub["period_end"]))
    after = await mine(two)
    assert after["plan_code"] == "STARTER" and after["pending"] is None
    assert [i.total for i in await row(two, PlatformInvoice)] == [Decimal("27.50")]


async def test_cancel_and_resume(two):  # noqa: F811
    """AC-166: cancelled on 10 March, full service until 1 April."""
    await set_up(two)
    sub = await mine(two)
    cancelled = await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/cancel", reason="We close", row_version=sub["row_version"])
    assert cancelled["status"] == "cancelling" and cancelled["next_invoice"] is None
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/change-plan", 409, "INVALID_STATE", plan_code="GROWTH", total=0, row_version=cancelled["row_version"])
    back = await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/resume", row_version=cancelled["row_version"])
    assert back["status"] == "active"
    await ask(two, "POST", f"/billing/subscriptions/{sub['id']}/cancel", row_version=back["row_version"])
    await set_up(two, "STARTER", date(2027, 3, 1), date(2027, 4, 1), status="cancelling")
    await run(two, date(2027, 3, 31), 23)
    assert (await row(two, Subscription))[0].status == "cancelling" and await row(two, PlatformInvoice) == []
    await run(two, date(2027, 4, 1), 1)
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_of(two)))).scalar_one()
        assert tenant.status_now(at(date(2027, 4, 1), 3)) == "active" and tenant.status_now(at(date(2027, 4, 1), 5)) == "closing"
    await run(two, date(2027, 5, 1))
    assert (await row(two, LifecycleEvent, LifecycleEvent.to_status == "closed"))


# ─── The provider (AC-162, TS-113) ─────────────────────────────────────────

async def test_provider_events(two):  # noqa: F811
    await set_up(two, "GROWTH", outlet_quantity=5, end=today())
    await run(two, today())
    invoice = (await row(two, PlatformInvoice))[0]
    assert invoice.total == Decimal("99.00")

    async def send(secret: str = "test-only-subscription-secret", **changes):
        event = {"merchant_code": "", "provider_ref": invoice.doc_no, "event_key": "evt-1", "amount": "99.00", "currency": "USD", "status": "success", "method": "khqr"} | changes
        return await two.client.post("http://platform.localhost/api/v1/billing/payments/ingest", json=event, headers={"X-Provider-Signature": sign_event(event, secret)})

    async with two.sessions() as db:
        code = (await db.execute(select(Tenant.code).where(Tenant.id == tenant_of(two)))).scalar_one()
    assert (await send("test-only-webhook-secret", merchant_code=code)).json()["code"] == "INVALID_SIGNATURE", "the secret of the tills is another one"
    assert (await send(merchant_code="ICTBMC")).status_code == 404
    short = await send(merchant_code=code, amount="90.00", event_key="evt-0")
    assert short.json()["data"]["status"] == "review"
    assert (await send(merchant_code=code, currency="KHR", event_key="evt-k")).json()["data"]["status"] == "review"
    if POSTGRES:
        answers = await asyncio.gather(*(send(merchant_code=code) for _ in range(5)))
    else:
        answers = [await send(merchant_code=code) for _ in range(5)]
    assert [r.status_code for r in answers] == [200] * 5 and sum(r.json()["data"]["applied"] for r in answers) == 1
    paid = (await row(two, PlatformInvoice))[0]
    assert (paid.status, paid.amount_paid) == ("paid", Decimal("99.00"))
    assert len(await row(two, PlatformPayment, PlatformPayment.status == "confirmed")) == 1
    staff = await officer(two)
    wrong = next(p for p in await desk(two, "GET", "/billing/payments?status=review", headers=staff) if p["amount"] == 90)
    await desk(two, "POST", f"/billing/payments/{wrong['id']}/confirm", 409, "AMOUNT_MISMATCH", headers=staff, row_version=wrong["row_version"])
    await desk(two, "POST", f"/billing/payments/{wrong['id']}/reject", headers=staff, row_version=wrong["row_version"], reason="Paid back")


# ─── Overdue (AC-163, AC-164, TS-114, TS-116) ──────────────────────────────

async def overdue(two) -> PlatformInvoice:  # noqa: F811
    await set_up(two, "GROWTH", date(2027, 2, 1), date(2027, 3, 1), outlet_quantity=5)
    await run(two, date(2027, 3, 1))
    invoice = (await row(two, PlatformInvoice))[0]
    assert invoice.due_on == date(2027, 3, 8) and invoice.total == Decimal("99.00")
    return invoice


async def test_overdue_schedule(two):  # noqa: F811
    invoice = await overdue(two)
    day = date(2027, 3, 8)
    while day <= date(2027, 6, 7):
        await run(two, day, 1)
        await run(two, day, 12)
        day += timedelta(days=1)
    steps = {e.step_code: billing.billing_day(billing.utc(e.created_at)) for e in await row(two, DunningEvent, DunningEvent.invoice_id == invoice.id)}
    assert steps == {
        "remind_1": date(2027, 3, 9), "remind_3": date(2027, 3, 11), "remind_7": date(2027, 3, 15), "restrict": date(2027, 3, 23), "suspend": date(2027, 4, 7), "close": date(2027, 6, 6),
    }
    changes = {e.to_status: billing.utc(e.effective_at).astimezone(HOME) for e in await row(two, LifecycleEvent)}
    assert changes["restricted"] == at(date(2027, 3, 23), 4) and changes["suspended"] == at(date(2027, 4, 7), 4), "each at the end of a trading day"
    assert changes["closed"].date() == date(2027, 6, 6)
    renewals = [i.period_start for i in await row(two, PlatformInvoice)]
    assert sorted(renewals) == [date(2027, 3, 1), date(2027, 4, 1)], "no invoice for a month in which the workspace was stopped"


async def test_pause_and_a_standstill(two):  # noqa: F811
    """The billing officer pauses with a reason; days of the pause do not count. After a standstill only one reminder goes out."""
    invoice = await overdue(two)
    await run(two, date(2027, 3, 16))
    events = await row(two, DunningEvent)
    assert sorted((e.step_code, e.delivery_status) for e in events) == [("remind_1", "skipped"), ("remind_3", "skipped"), ("remind_7", "delivered")]
    staff = await officer(two)
    async with two.sessions() as db:
        found = await billing.lock_invoice(db, invoice.id)
        person = (await db.execute(select(PlatformUser).where(PlatformUser.role_code == "PFIN"))).scalar_one()
        await billing.pause(db, found, date(2027, 3, 29), "They pay after the holiday", date(2027, 3, 20), person)
        assert billing.step_dates(found)["restrict"] == date(2027, 4, 2)
        await db.commit()
    for day in (date(2027, 3, 23), date(2027, 3, 29), date(2027, 4, 1)):
        await run(two, day)
    assert len(await row(two, DunningEvent)) == 3
    await run(two, date(2027, 4, 2))
    assert (await row(two, DunningEvent, DunningEvent.step_code == "restrict"))[0].days_overdue == 25
    shown = await desk(two, "GET", "/billing/dunning-events", headers=staff)
    assert shown[0]["last_step"] == "restrict" and shown[0]["next_step"] == "suspend" and shown[0]["next_on"] == "2027-04-17"


async def test_suspended_owner_pays_and_works_on(two):  # noqa: F811
    """AC-164, TS-116, BR-SUB-05."""
    team = Team(two.client, two.owner["base"], two.owner["headers"])
    await team.hire("CASH", "cashier")
    start = today() - timedelta(days=38)
    await set_up(two, "GROWTH", start - timedelta(days=30), start, outlet_quantity=5)
    for day in range(39):
        await run(two, start + timedelta(days=day), 5)
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_of(two)))).scalar_one()
        assert "suspended" in (tenant.status, tenant.pending_status)
        if tenant.pending_status:
            tenant.pending_effective_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        await db.commit()
    await team.refuse("GET", "/orders", "cashier", 403, "WORKSPACE_SUSPENDED")
    r = await two.client.post(f"{two.owner['base']}/auth/login", json={"login_name": "cashier", "password": "mekong-boat-2027"})
    assert r.json()["code"] == "WORKSPACE_SUSPENDED"
    await ask(two, "PATCH", "/settings/profile", 403, "WORKSPACE_SUSPENDED", phone="012")
    r = await two.client.post(f"{two.owner['base']}/auth/login", json={"login_name": "owner", "password": OWN_PASSWORD})
    assert r.json()["data"]["mfa_required"], "the owner still signs in"
    news = (await ask(two, "GET", "/workspace/bulletin"))["billing"]
    assert news["kind"] == "overdue" and news["next_step"] == "close"
    due = [i for i in await ask(two, "GET", "/billing/invoices") if i["left"]]
    staff = await officer(two)
    for invoice in due:
        sent = await pay(two, invoice["id"], str(invoice["left"]))
        await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", headers=staff, row_version=1)
    assert (await ask(two, "GET", "/workspace/current"))["status"] == "active"
    await team.get("/orders", "cashier")
    sub = await mine(two)
    assert sub["status"] == "active"


async def test_a_stop_for_abuse_is_not_lifted_by_money(two):  # noqa: F811
    await set_up(two, "GROWTH", outlet_quantity=5, end=today())
    await run(two, today())
    async with two.sessions() as db:
        tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_of(two)))).scalar_one()
        tenant.status = "restricted"
        db.add(LifecycleEvent(tenant_id=tenant.id, from_status="active", to_status="restricted", reason_code="abuse"))
        await db.commit()
    invoice, staff = (await row(two, PlatformInvoice))[0], await officer(two)
    sent = await pay(two, str(invoice.id), "99.00")
    await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", headers=staff, row_version=1)
    assert (await ask(two, "GET", "/workspace/current"))["status"] == "restricted"


# ─── Credit notes and separation (AC-165, AC-167, TS-117) ──────────────────

async def test_credit_note(two):  # noqa: F811
    await set_up(two, "GROWTH", outlet_quantity=5, end=today())
    await run(two, today())
    invoice, first, second = (await row(two, PlatformInvoice))[0], await officer(two), await officer(two, "rith")
    body = {"invoice_id": str(invoice.id), "reason_code": "service_credit", "note": "Two hours without orders"}
    await desk(two, "POST", "/billing/credit-notes", 422, "CREDIT_TOO_HIGH", headers=first, **body, net_amount=90.01)
    note = await desk(two, "POST", "/billing/credit-notes", 201, headers=first, **body, net_amount=4.5)
    assert (note["net_amount"], note["tax_amount"], note["total"]) == (4.5, 0.45, 4.95)
    await desk(two, "POST", "/billing/credit-notes", 422, "CREDIT_TOO_HIGH", headers=first, **body, net_amount=86)
    await desk(two, "POST", f"/billing/credit-notes/{note['id']}/approve", 403, "SELF_APPROVAL", headers=first, row_version=1)
    assert await ask(two, "GET", "/billing/credit-notes") == []
    done = await desk(two, "POST", f"/billing/credit-notes/{note['id']}/approve", headers=second, row_version=1)
    await desk(two, "POST", f"/billing/credit-notes/{note['id']}/issue", headers=first, row_version=done["row_version"])
    after = await ask(two, "GET", f"/billing/invoices/{invoice.id}")
    assert (after["subtotal"], after["tax_amount"], after["total"], len(after["lines"]), after["left"]) == (90, 9, 99, 2, 94.05)
    paper = await two.client.get(f"{two.owner['base']}/billing/credit-notes/{note['id']}/pdf", headers=two.owner["headers"])
    assert paper.content.startswith(b"%PDF")
    # Paid already? Then the credit waits for the next invoice
    sent = await pay(two, str(invoice.id), "94.05")
    await desk(two, "POST", f"/billing/payments/{sent['id']}/confirm", headers=first, row_version=1)
    more = await desk(two, "POST", "/billing/credit-notes", 201, headers=first, **body, net_amount=10)
    more = await desk(two, "POST", f"/billing/credit-notes/{more['id']}/approve", headers=second, row_version=1)
    await desk(two, "POST", f"/billing/credit-notes/{more['id']}/issue", headers=first, row_version=more["row_version"])
    await run(two, date.fromisoformat((await mine(two))["period_end"]))
    newest = max(await row(two, PlatformInvoice), key=lambda i: i.period_start)
    assert newest.amount_paid == Decimal("11.00") and (await row(two, CreditNote, CreditNote.doc_no == more["doc_no"]))[0].applied == Decimal("11.00")


async def test_manual_invoice_and_void(two):  # noqa: F811
    staff = await officer(two)
    made = await desk(two, "POST", "/billing/invoices", 201, headers=staff, tenant_id=two.run["tenant_id"], lines=[{"description": "Training day", "quantity": 1.5, "unit_price": 80}])
    assert made["status"] == "draft" and made["doc_no"] is None and made["total"] == 132
    changed = await desk(two, "PATCH", f"/billing/invoices/{made['id']}", headers=staff, row_version=made["row_version"], lines=[{"description": "Training day", "quantity": 1, "unit_price": 80}])
    issued = await desk(two, "POST", f"/billing/invoices/{made['id']}/issue", headers=staff, row_version=changed["row_version"])
    assert issued["status"] == "issued" and issued["total"] == 88 and issued["doc_no"].startswith("INV-")
    await desk(two, "PATCH", f"/billing/invoices/{made['id']}", 409, "INVALID_STATE", headers=staff, row_version=issued["row_version"], lines=[{"description": "x", "unit_price": 1}])
    sent = await pay(two, made["id"], "88.00")
    await desk(two, "POST", f"/billing/invoices/{made['id']}/void", 409, "PAYMENT_WAITING", headers=staff, row_version=issued["row_version"], reason="Wrong")
    await desk(two, "POST", f"/billing/payments/{sent['id']}/reject", headers=staff, row_version=1, reason="Not found at the bank")
    assert (await desk(two, "POST", f"/billing/invoices/{made['id']}/void", headers=staff, row_version=issued["row_version"], reason="Wrong company"))["status"] == "voided"
    # AC-167: the owner of another company gets 404
    other = await owner_of(two.client, await new_company(two.client, two.ops, operation_key="order-form-002", company_name="Jasmine", workspace_address="jasmine", owner_email="owner@jasmine.example"))
    for path in (f"/billing/invoices/{made['id']}", f"/billing/invoices/{made['id']}/pdf", f"/billing/payments/{sent['id']}/slip"):
        assert (await two.client.get(f"{site('jasmine')}{path}", headers=other["headers"])).status_code == 404, path
    # Nor can that owner pay into it
    r = await two.client.post(f"{site('jasmine')}/billing/payments", headers=other["headers"], data={"invoice_id": made["id"], "method": "khqr", "amount": "1", "reference": "x"})
    assert r.status_code == 404
    r = await two.client.get(f"{site('lotus')}/billing/invoices", headers=two.owner["headers"])
    assert len(r.json()["data"]) == 1


async def test_billing_details(two):  # noqa: F811
    details = (await ask(two, "GET", "/billing/profiles"))[0]
    assert details["billing_name"] == "Lotus Coffee"
    await ask(two, "PATCH", f"/billing/profiles/{details['id']}", 422, "VALIDATION_ERROR", billing_email="nobody", row_version=1)
    done = await ask(two, "PATCH", f"/billing/profiles/{details['id']}", billing_name="Lotus Co., Ltd.", billing_email="pay@lotus.example", tax_id="K001-1", row_version=1)
    assert done["billing_name"] == "Lotus Co., Ltd." and done["row_version"] == 2
