"""SEC-34, the release gate: company B, with every role, tries every endpoint with the real ids of company A.

New endpoints are covered by themselves, because the list comes from the application.
"""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import re
import uuid

import pytest
from sqlalchemy import select

from app.core.database import Base
from app.core.rbac import ROLE_DEFINITIONS
from app.main import app
from app.models.iam_mnu_prc import Grant, Outlet, Tenant, User
from app.models.bil_pay_fin import Shift
from app.models.offline import OfflineBatch, OfflineEvent, OfflineLease, OfflinePolicy, OfflineSnapshot, SyncConflict
from app.models.platform import (
    Addon, BillingProfile, CreditNote, DunningEvent, Plan, PlatformInvoice, PlatformInvoiceLine, PlatformPayment, Subscription, SubscriptionAddon, SupportFile, SupportGrant, SupportMessage, SupportTicket,
)
from tests.test_companies import two  # noqa: F401

pytestmark = pytest.mark.asyncio

UUID = re.compile(r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}")
# Sign-in itself has its own tests: these would only end the session that makes the calls
# (test_companies.py). The customer screen has no person: it is known by its own device token (test_customer_screen.py).
SKIP = ("/api/v1/platform/", "/api/v1/auth/", "/api/v1/security/", "/api/v1/workspace-lookup/", "/api/v1/customer-screen")
ACTIONS = ("approve", "reject", "revoke", "reply", "reopen", "activate", "change-plan", "cancel", "resume")
BODY = {"body": "sweep", "reason": "sweep", "note": "sweep", "row_version": 1, "name": "Taken", "status": "active", "quantity": 1, "amount": "1.00", "idempotency_key": "sweep-0001"}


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
        # Nor behind the plan
        (await db.execute(select(Subscription).where(Subscription.tenant_id == b))).scalar_one().plan_id = (await db.execute(select(Plan.id).where(Plan.code == "ENTERPRISE"))).scalar_one()
        now, person = datetime.now(timezone.utc), (await db.execute(select(User.id).where(User.tenant_id == a).limit(1))).scalar_one()
        ticket = SupportTicket(tenant_id=a, doc_no="TKT-1", status="open", requester_id=person, requester_name="A", severity="low", subject="Secret", first_response_due_at=now + timedelta(days=1))
        db.add(ticket)
        await db.flush()
        sub = (await db.execute(select(Subscription).where(Subscription.tenant_id == a))).scalar_one()
        paid, day = sub.id, date(2027, 3, 1)
        invoice = PlatformInvoice(
            tenant_id=a, doc_no="INV-2027-900001", status="overdue", subscription_id=paid, period_start=day, period_end=date(2027, 4, 1), invoice_type="renewal", plan_id=sub.plan_id, billing_cycle="monthly",
            outlet_quantity=1, currency="USD", subtotal=Decimal(60), tax_rate=Decimal("0.1"), tax_amount=Decimal(6), total=Decimal(66), amount_paid=Decimal(0), issued_on=day, due_on=day, printed={},
        )
        message = SupportMessage(tenant_id=a, ticket_id=ticket.id, from_support=False, author_name="A", body="Secret")
        db.add_all([invoice, message])
        await db.flush()
        db.add_all([
            BillingProfile(tenant_id=a, billing_name="Secret", billing_email="a@example.com", preferred_method="khqr"),
            PlatformInvoiceLine(tenant_id=a, parent_id=invoice.id, line_no=1, description="Secret", quantity=Decimal(1), unit_price=Decimal(60), line_total=Decimal(60)),
            PlatformPayment(tenant_id=a, doc_no="PAY-2027-900001", status="pending", invoice_id=invoice.id, method="khqr", amount=Decimal(6), currency="USD", reference="Secret", evidence_ref="none/secret.png"),
            CreditNote(tenant_id=a, doc_no="CRN-2027-900001", status="issued", invoice_id=invoice.id, reason_code="goodwill", note="Secret", net_amount=Decimal(1), tax_amount=Decimal(0), applied=Decimal(0), issued_on=day),
            DunningEvent(tenant_id=a, invoice_id=invoice.id, step_code="remind_1", days_overdue=1, delivery_status="delivered"),
            SupportFile(tenant_id=a, ticket_id=ticket.id, message_id=message.id, filename="secret.png", content_type="image/png", size_bytes=1, object_key="none/secret.png"),
            SupportGrant(tenant_id=a, doc_no="SUP-1", status="requested", ticket_id=ticket.id, platform_user_id=uuid.uuid4(), agent_name="Agent", reason="Secret", minutes=60, expires_at=now + timedelta(hours=1)),
            SubscriptionAddon(tenant_id=a, subscription_id=paid, addon_id=(await db.execute(select(Addon.id).limit(1))).scalar_one(), quantity=1),
        ])
        drawer = (await db.execute(select(Shift).where(Shift.tenant_id == a).limit(1))).scalar_one()
        place = {"tenant_id": a, "outlet_id": drawer.outlet_id}
        lease = OfflineLease(**place, terminal_id=drawer.terminal_id, shift_id=drawer.id, device_ref="x", receipt_from=1001, receipt_to=1200, last_number=1001, snapshot_version="x", max_cash=Decimal(500), expires_at=now + timedelta(hours=8))
        db.add_all([lease, OfflinePolicy(**place, is_enabled=True), OfflineSnapshot(**place, version="x", content={})])
        await db.flush()
        batch = OfflineBatch(**place, doc_no="OFB-1", status="received", lease_id=lease.id, terminal_id=drawer.terminal_id, first_sequence=1001, last_sequence=1001, event_count=1, cash_total=Decimal(1), payload_hash="x")
        db.add(batch)
        await db.flush()
        event = OfflineEvent(**place, lease_id=lease.id, batch_id=batch.id, terminal_id=drawer.terminal_id, device_sequence=1001, grant_ref="x", occurred_at=now, payload={"total": "1.00"}, payload_hash="x", total=Decimal(1))
        db.add(event)
        await db.flush()
        db.add(SyncConflict(**place, doc_no="OFC-1", status="open", batch_id=batch.id, event_id=event.id, shift_id=drawer.id, conflict_type="negative_stock", details={"missing": []}))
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
        actions = ACTIONS if "{action}" in path else [""]
        for foreign_id, action in [(i, a) for i in (table_for(path) if by_id else [""]) for a in actions]:
            url = re.sub(r"\{\w+\}", foreign_id, path.replace("{action}", action))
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
