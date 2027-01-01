"""M22: AC-187 to AC-194, TS-122 to TS-127, NFR-51 and SEC-43, with a tablet that behaves like frontoffice/src/lib/offline."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
import random
import uuid

import pytest
from sqlalchemy import select, update

from app.models.bil_pay_fin import CashEntry, Check, Receipt, Tender
from app.models.flr_ord_kds import Order, TableSession, Ticket
from app.models.iam_mnu_prc import PriceBook
from app.models.offline import OfflineEvent, OfflineLease, SyncConflict
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import Lot, Movement
from app.services.offline import read_grant, sign_grant, waiting_uploads
from app.services.pricing import BillLine, ChargeRule, OfferRule, price_bill

pytestmark = pytest.mark.asyncio


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class Tablet:
    def __init__(self, api, device="tablet-0000000000001", who="cashier"):
        self.api, self.device, self.who = api, device, who
        self.held: dict = {}
        self.snapshot: dict = {}
        self.sales: list[str] = []
        self.next = 0

    def _keep(self, held: dict) -> None:
        self.held, self.grant = held, held["limits"]
        self.snapshot = held["snapshot"] or self.snapshot
        self.next = max(self.next, self.grant["from"])

    async def prepare(self, **kw):
        shift = next(s for s in await self.api.get("/shifts?status=open", self.who) if s["currency"] == "USD")
        self.terminal = shift["terminal_id"]
        self._keep(await self.api.post("/offline/leases", self.who, {"terminal_id": self.terminal, "device_id": self.device, **kw}))
        return self

    async def renew(self, **kw):
        done = await self.api.post(f"/offline/leases/{self.held['lease_id']}/renew", self.who, {"device_id": self.device, "pending_events": len(self.sales), **kw})
        if "upload_first" not in done:
            self._keep(done)
        return done

    def size(self, name: str, code: str | None = None) -> dict:
        item = next(i for i in self.snapshot["items"] if i["label_en"] == name)
        return item, next(v for v in item["variants"] if code is None or v["size_code"] == code)

    def sell(self, name="Grilled Chicken Ciabatta Sandwich", code=None, qty=1, at=None, channel="takeaway", received=None, total=None, currency="USD", dear=False, **extra) -> Decimal:
        item, size = self.size(name, code)
        at = at or datetime.now(timezone.utc)
        pick = max if dear else min
        chosen = [pick(g["options"], key=lambda o: Decimal(o["price_delta"])) for g in item["groups"] if g["min"]]
        bill = price_bill(
            [BillLine((Decimal(size["price"][channel]) + sum(Decimal(o["price_delta"]) for o in chosen)) * qty, Decimal(qty), item["category"])],
            [OfferRule(o["code"], Decimal(o["amount"]), o["stacking_code"], o["eligibility"], datetime.fromisoformat(o["starts_at"]), datetime.fromisoformat(o["ends_at"])) for o in self.snapshot["offers"]],
            [ChargeRule(c["charge_type"], Decimal(c["rate"]), c["basis"], c["tax_mode"]) for c in self.snapshot["charges"]], channel, at,
        )
        due = Decimal(total) if total else bill.total
        sale = {
            "sequence": self.next, "grant": self.held["grant"], "occurred_at": at.isoformat(), "channel": channel, "total": str(due),
            "lines": [{"variant_id": size["id"], "option_ids": [o["id"] for o in chosen], "quantity": qty}],
            "cash": {"currency": currency, "received": str(received or due)}, **extra,
        }
        self.next += 1
        self.sales.append(json.dumps(sale, ensure_ascii=False))
        return due

    def batch(self, texts: list[str]) -> dict:
        sales = [json.loads(t) for t in texts]
        return {
            "lease_id": self.held["lease_id"], "first_sequence": sales[0]["sequence"], "last_sequence": sales[-1]["sequence"], "event_count": len(sales),
            "cash_total": str(sum(Decimal(s["total"]) for s in sales)), "payload_hash": "sha256:" + digest("\n".join(texts)), "events": texts,
        }

    async def upload(self, lost_answer=False) -> dict:
        done = await self.api.post("/offline/batches/submit", self.who, self.batch(self.sales[:25]), status=202)
        if not lost_answer:
            self.sales = [t for t in self.sales if json.loads(t)["sequence"] > done["accepted_through_sequence"]]
        return done


async def switch_on(api, **limits):
    outlet = await api.outlet_id("PP01")
    return await api.post("/offline/policies", "admin", {"outlet_id": outlet, "is_enabled": True, "risk_accepted": True, **limits})


@pytest.fixture
def no_tax(monkeypatch):
    """Round prices, as in the examples of the SRS."""
    async def none(*_):
        return []
    monkeypatch.setattr("app.services.offline.published_charges", none)
    monkeypatch.setattr("app.services.offline.active_offers", none)


async def rows(api, model, *where):
    async with api.sessions() as db:
        return list((await db.execute(select(model).where(*where))).scalars())


async def conflicts(api, who="supervisor"):
    return await api.get("/offline/conflicts?status=unresolved", who)


# ─── Limits ────────────────────────────────────────────────────────────────

async def test_ac_187_standard_limits_are_off_until_the_risk_is_accepted(api):
    shown = next(p for p in await api.get("/offline/policies") if p["outlet_code"] == "PP01")
    assert (shown["is_enabled"], shown["max_offline_hours"], shown["max_offline_cash"], shown["receipt_block_size"]) == (False, 8, "500.00", 200)
    await api.refuse("POST", "/offline/policies", 409, "RISK_NOT_ACCEPTED", body={"outlet_id": shown["outlet_id"], "is_enabled": True})
    terminal = (await api.get("/shifts?status=open", "cashier"))[0]["terminal_id"]
    await api.refuse("POST", "/offline/leases", 409, "OFFLINE_NOT_ENABLED", "cashier", {"terminal_id": terminal, "device_id": "x" * 20})
    saved = await switch_on(api)
    assert saved["is_enabled"] and saved["risk_accepted_at"]
    for wrong in ({"max_offline_hours": 25}, {"max_offline_hours": 0}, {"max_offline_cash": "-1"}, {"receipt_block_size": 49}, {"max_offline_cash": "NaN"}):
        await api.refuse("PATCH", f"/offline/policies/{saved['id']}", 422, "INVALID_LIMIT", body={**wrong, "row_version": saved["row_version"]})
    await api.refuse("PATCH", f"/offline/policies/{saved['id']}", 409, "STALE_VERSION", body={"is_enabled": False, "row_version": 99})
    await api.refuse("PATCH", f"/offline/policies/{saved['id']}", 403, "PERMISSION_DENIED", "cashier", {"is_enabled": False})


async def test_the_plan_decides_about_offline_selling(api, monkeypatch):
    async def no(*_):
        return False
    monkeypatch.setattr("app.api.v1.offline.in_plan", no)
    await api.refuse("POST", "/offline/policies", 403, "FEATURE_NOT_IN_PLAN", body={"outlet_id": await api.outlet_id("PP01"), "is_enabled": True, "risk_accepted": True})


async def test_ac_188_register_holds_numbers_and_a_fresh_snapshot(api):
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    grant = read_grant(tablet.held["grant"])
    assert (grant["from"], grant["to"]) == (1001, 1200)
    assert datetime.now(timezone.utc) - datetime.fromisoformat(grant["issued"]) < timedelta(minutes=15)
    assert datetime.fromisoformat(grant["expires"]) - datetime.fromisoformat(grant["issued"]) == timedelta(hours=8)
    assert tablet.snapshot["items"] and tablet.snapshot["company"]["name"]
    # The same menu is not sent twice
    assert (await tablet.renew(have_version=tablet.held["snapshot_version"]))["snapshot"] is None
    # Another tablet cannot sell on the same register, and a number is never given out twice
    with pytest.raises(AssertionError, match="LEASE_HELD_BY_OTHER_TABLET"):
        await Tablet(api, "tablet-0000000000002").prepare()
    await api.post(f"/offline/leases/{tablet.held['lease_id']}/revoke", "cashier", {"reason": "other tablet"})
    with pytest.raises(AssertionError, match="LEASE_ENDED"):
        await tablet.renew()
    assert (await Tablet(api, "tablet-0000000000002").prepare()).grant["from"] == 1201


# ─── Selling and uploading ─────────────────────────────────────────────────

async def test_ac_189_191_twelve_receipts_uploaded_twice(api, no_tax):
    """TS-122, TS-123."""
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    drawer = sum(e.signed_amount for e in await rows(api, CashEntry))
    cut = datetime.now(timezone.utc)
    for _ in range(12):
        tablet.sell("Iced Latte", total="7.00", received="10.00", offline_since=cut.isoformat())
    texts = list(tablet.sales)
    first = await tablet.upload()
    assert first["batch_status"] == "applied" and first["accepted_through_sequence"] == 1012 and not tablet.sales
    again = await api.post("/offline/batches/submit", "cashier", tablet.batch(texts), status=202)
    assert again["new_events"] == 0 and again["accepted_through_sequence"] == 1012

    receipts = await rows(api, Receipt, Receipt.receipt_no.contains("-OF-"))
    assert len({r.receipt_no for r in receipts}) == 12 and all(r.snapshot["offline"] for r in receipts)
    assert sorted(r.receipt_no for r in receipts)[0].endswith("-OF-001001")
    assert len(await rows(api, OfflineEvent)) == 12
    # The printed amount was not the one of the snapshot: the sale stands with the price of the snapshot, a supervisor is told
    price = Decimal(tablet.size("Iced Latte")[1]["price"]["takeaway"])
    assert sum(e.signed_amount for e in await rows(api, CashEntry)) - drawer == price * 12
    assert {c["conflict_type"] for c in await conflicts(api)} <= {"price_changed", "negative_stock"}


async def test_ac_191_cash_total_of_the_example(api, no_tax):
    await switch_on(api)
    _, latte = (await Tablet(api).prepare()).size("Iced Latte")
    book = next(b for b in await api.get("/price-books?page_size=100") if b["channel"] == "takeaway" and b["published"])
    async with api.sessions() as db:
        row = (await db.execute(select(PriceBook).where(PriceBook.id == uuid.UUID(book["id"])))).scalar_one()
        row.prices = {**row.prices, latte["id"]: "7.00"}
        await db.commit()
    tablet = Tablet(api)
    await tablet.prepare()
    before = sum(e.signed_amount for e in await rows(api, CashEntry))
    for _ in range(12):
        tablet.sell("Iced Latte")
    texts = list(tablet.sales)
    for _ in range(2):
        await api.post("/offline/batches/submit", "cashier", tablet.batch(texts), status=202)
    assert sum(e.signed_amount for e in await rows(api, CashEntry)) - before == Decimal("84.00")
    assert len(await rows(api, Receipt, Receipt.receipt_no.contains("-OF-"))) == 12

    # AC-192, TS-124: the price rose while the tablet was offline
    tablet.sell("Iced Latte")
    async with api.sessions() as db:
        row = (await db.execute(select(PriceBook).where(PriceBook.id == row.id))).scalar_one()
        row.prices = {**row.prices, latte["id"]: "7.20"}
        await db.commit()
    await tablet.upload()
    last = max(await rows(api, Receipt, Receipt.receipt_no.contains("-OF-")), key=lambda r: r.receipt_no)
    assert last.snapshot["total"] == "7.00"
    assert not [c for c in await conflicts(api) if c["conflict_type"] == "price_changed"]
    assert (await tablet.renew())["snapshot"]
    assert tablet.size("Iced Latte")[1]["price"]["takeaway"] == "7.2000"


async def test_an_offline_sale_is_complete(api):
    """With tax and offers as seeded: order, bill, payment, receipt, kitchen ticket and stock belong together and carry the time of the sale."""
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    beans = await api.stock("ING-BEANS")
    sold_at = datetime.now(timezone.utc)
    total = tablet.sell("Iced Latte", qty=2, received="50.00", at=sold_at, dear=True)
    await tablet.upload()
    receipt = (await rows(api, Receipt, Receipt.receipt_no.contains("-OF-")))[0]
    check = (await rows(api, Check, Check.id == receipt.check_id))[0]
    order = (await rows(api, Order, Order.id == check.order_id))[0]
    tender = (await rows(api, Tender, Tender.check_id == check.id))[0]
    assert check.total == total and check.status in {"settled", "closed"} and order.status == "closed" and order.pickup_no == "F001"
    assert tender.change_amount == Decimal("50") - total and tender.method == "cash"
    assert {t.status for t in await rows(api, Ticket, Ticket.order_id == order.id)} == {"handed_over"}
    assert await api.stock("ING-BEANS") < beans
    # Nothing of it shows up as work again
    board = await api.get("/front-office/board", "cashier")
    assert str(order.id) not in [o["id"] for o in board["orders"]]
    pdf = await api.raw("GET", f"/receipts/{receipt.id}/pdf", "cashier")
    assert pdf.status_code == 200


async def test_what_the_tablet_sends_is_checked(api):
    """VR-09, SEC-43: signature, lease, range, order and completeness."""
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    tablet.sell()
    tablet.sell()
    good = list(tablet.sales)

    async def refused(code, status=422, texts=None, **change):
        await api.refuse("POST", "/offline/batches/submit", status, code, "cashier", {**tablet.batch(texts or good), **change})

    def changed(**change):
        return [json.dumps(json.loads(good[0]) | change)]

    await refused("PAYLOAD_HASH_MISMATCH", payload_hash="sha256:00")
    await refused("INVALID_BATCH", cash_total="1.00")
    await refused("INVALID_BATCH", event_count=1)
    await refused("SEQUENCE_GAP", 409, [good[1]])
    await refused("NUMBER_NOT_RESERVED", texts=changed(sequence=1201))
    body, signature = tablet.held["grant"].split(".")
    await refused("INVALID_SIGNATURE", texts=changed(grant=f"{body}.{'0' * len(signature)}"))
    richer = sign_grant(tablet.grant | {"max_cash": "9999999"}).split(".")[0]
    await refused("INVALID_SIGNATURE", texts=changed(grant=f"{richer}.{signature}"))
    await refused("INVALID_SIGNATURE", texts=changed(grant=sign_grant(tablet.grant | {"lease": "other"})))
    await refused("INVALID_EVENT", texts=changed(lines=[]))
    await refused("INVALID_EVENT", texts=changed(lines=[{"variant_id": "1", "quantity": 1}]))
    assert not await rows(api, OfflineEvent)
    await tablet.upload()
    await refused("SEQUENCE_REUSED", 409, changed(locale="km"))
    assert len(await rows(api, OfflineEvent)) == 2


async def test_ac_193_missing_stock_becomes_a_difference(api, no_tax):
    """TS-125."""
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    beans = await api.ingredient("ING-BEANS")
    before = await api.stock("ING-BEANS")
    tablet.sell("Iced Latte")
    await tablet.upload()
    need = Decimal(str(before)) - Decimal(str(await api.stock("ING-BEANS")))
    assert need > 0
    async with api.sessions() as db:
        lots = (await db.execute(select(Lot).where(Lot.ingredient_id == uuid.UUID(beans["id"])))).scalars().all()
        for n, lot in enumerate(lots):
            lot.current_qty = need * 2 if n == 0 else 0
        keep = lots[0]
        keep.state_code, keep.expiry = "eligible", None
        await db.commit()
    have = Decimal(str(await api.stock("ING-BEANS")))
    tablet.sell("Iced Latte", qty=3)
    await tablet.upload()
    found = [c for c in await conflicts(api) if c["conflict_type"] == "negative_stock"]
    assert len(found) == 1
    gap = next(m for m in found[0]["details"]["missing"] if m["sku"] == "ING-BEANS")
    assert Decimal(gap["quantity"]) == need * 3 - have
    assert await api.stock("ING-BEANS") == 0
    assert all(lot.current_qty >= 0 for lot in await rows(api, Lot)) and await rows(api, Movement)
    assert found[0]["suggested"] == "stock_recount" and found[0]["receipt_no"]

    # BR-OFF-03: decided by somebody else before the shift is closed
    shift = next(s for s in await api.get("/shifts?status=open", "cashier") if s["currency"] == "USD")
    await api.refuse("POST", f"/shifts/{shift['id']}/close", 409, "OPEN_CONFLICTS", "cashier", {"counted": 50})
    path = f"/offline/conflicts/{found[0]['id']}"
    await api.refuse("POST", f"{path}/resolve", 403, "SUPERVISOR_REQUIRED", "cashier", {"resolution_code": "accept_sale", "note": "ok"})
    await api.refuse("POST", f"{path}/resolve", 422, "REASON_REQUIRED", "supervisor", {"resolution_code": "accept_sale"})
    await api.refuse("POST", f"{path}/resolve", 422, "REFERENCE_NOT_FOUND", "supervisor", {"resolution_code": "stock_recount", "reference": "NO-1"})
    reviewed = await api.post(f"{path}/review", "supervisor")
    assert reviewed["status"] == "in_review"
    await api.post(f"{path}/escalate", "supervisor", {"reason": "Ask the owner"})
    done = await api.post(f"{path}/resolve", "supervisor", {"resolution_code": "accept_sale", "note": "Beans were borrowed"})
    assert done["status"] == "resolved" and done["resolution_code"] == "accept_sale"
    await api.refuse("POST", f"{path}/resolve", 409, "INVALID_STATE", "supervisor", {"resolution_code": "accept_sale", "note": "x"})


async def test_limits_closed_tables_and_wrong_amounts_are_reported(api):
    await switch_on(api, max_offline_cash="10.00", max_offline_hours=1)
    tablet = await Tablet(api).prepare()
    session = await api.seat("T02", 2)
    async with api.sessions() as db:
        await db.execute(update(TableSession).where(TableSession.id == uuid.UUID(session["id"])).values(status="closed"))
        await db.commit()
    tablet.sell(qty=1, channel="dine_in", session_id=session["id"], table_label="T02")
    tablet.sell(qty=5)
    tablet.sell(total="0.50")
    await tablet.upload()
    kinds = [c["conflict_type"] for c in await conflicts(api)]
    assert kinds.count("closed_table") == 1 and kinds.count("price_changed") == 1 and kinds.count("cash_over_limit") >= 1
    wrong = next(c for c in await conflicts(api) if c["conflict_type"] == "price_changed")
    assert wrong["details"]["printed"] == "0.50" and len(await rows(api, Receipt, Receipt.receipt_no.contains("-OF-"))) == 3


async def test_riel_goes_into_the_riel_drawer(api, no_tax):
    await switch_on(api)
    usd = next(s for s in await api.get("/shifts?status=open", "cashier") if s["currency"] == "USD")
    mine = [s for s in await api.get("/shifts?status=open", "cashier") if s["currency"] == "KHR" and s["terminal_id"] == usd["terminal_id"]]
    khr = mine[0] if mine else await api.post("/shifts/start", "cashier", {"terminal_id": usd["terminal_id"], "currency": "KHR", "float_amount": 0})
    tablet = await Tablet(api).prepare()
    rate = Decimal(tablet.snapshot["khr_rate"])
    total = tablet.sell(currency="KHR", received="100000")
    await tablet.upload()
    entry = (await rows(api, CashEntry, CashEntry.shift_id == uuid.UUID(khr["id"])))[-1]
    assert entry.signed_amount == total * rate


# ─── Shift close ───────────────────────────────────────────────────────────

async def test_ac_194_shift_waits_for_the_tablet(api, no_tax):
    """TS-127."""
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    tablet.sell()
    tablet.sell()
    assert (await tablet.renew())["upload_first"]
    shift = next(s for s in await api.get("/shifts?status=open", "cashier") if s["currency"] == "USD")
    body = await api.refuse("POST", f"/shifts/{shift['id']}/close", 409, "UNSYNCED_EVENTS", "cashier", {"counted": 50})
    details = body["error"]["details"] if "error" in body else body["detail"]["details"]
    assert details["unsynced"] == 2 and details["terminal_code"] in str(body)
    assert (await api.get("/offline/batches/status", "cashier"))["on_tablets"] == 2
    async with (await api.company())() as db:
        assert await waiting_uploads(db) == 1

    # A tablet nobody hears of may hold receipts as well
    await tablet.upload()
    async with api.sessions() as db:
        await db.execute(update(OfflineLease).values(last_seen_at=datetime.now(timezone.utc) - timedelta(hours=1)))
        await db.commit()
    await api.refuse("POST", f"/shifts/{shift['id']}/close", 409, "UNSYNCED_EVENTS", "cashier", {"counted": 50})
    await api.refuse("POST", f"/offline/leases/{tablet.held['lease_id']}/revoke", 403, "SUPERVISOR_REQUIRED", "cashier", {"reason": "lost"})
    await tablet.renew()
    expected = Decimal(str(shift["float_amount"])) + sum(e.signed_amount for e in await rows(api, CashEntry) if str(e.shift_id) == shift["id"])
    await api.post(f"/shifts/{shift['id']}/close", "cashier", {"counted": float(expected)})
    lease = (await rows(api, OfflineLease))[0]
    assert lease.revoked_at is not None


async def test_sales_that_arrive_after_the_shift_are_posted_too(api, no_tax):
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    tablet.sell()
    async with api.sessions() as db:
        await db.execute(update(OfflineLease).values(last_seen_at=datetime.now(timezone.utc) - timedelta(hours=1)))
        await db.commit()
    await api.post(f"/offline/leases/{tablet.held['lease_id']}/revoke", "supervisor", {"reason": "Tablet lost"})
    shift = next(s for s in await api.get("/shifts?status=open", "cashier") if s["currency"] == "USD")
    expected = Decimal(str(shift["float_amount"])) + sum(e.signed_amount for e in await rows(api, CashEntry) if str(e.shift_id) == shift["id"])
    await api.post(f"/shifts/{shift['id']}/close", "cashier", {"counted": float(expected)})

    found = await tablet.upload()
    assert found["batch_status"] == "partially_applied" and not tablet.sales
    batch = await api.get(f"/offline/batches/{found['batch_id']}", "supervisor")
    assert "drawer" in batch["events"][0]["last_error"]
    new = await api.post("/shifts/start", "cashier", {"terminal_id": shift["terminal_id"], "currency": "USD", "float_amount": 20})
    await api.refuse("POST", f"/shifts/{new['id']}/close", 409, "UNSYNCED_EVENTS", "cashier", {"counted": 20})
    done = await api.post(f"/offline/batches/{found['batch_id']}/process", "supervisor")
    assert done["status"] == "applied" and done["events"][0]["receipt_no"]
    assert [c["conflict_type"] for c in await conflicts(api)].count("closed_shift") == 1
    await api.refuse("POST", f"/offline/batches/{found['batch_id']}/reject", 409, "INVALID_STATE", "supervisor", {"reason": "x"})


# ─── NFR-51 ────────────────────────────────────────────────────────────────

async def test_nfr_51_twenty_cuts_every_sale_exactly_once(api, no_tax):
    """20 cuts of 1 minute to 8 hours; answers get lost, uploads are repeated, one sale is made while the other is on its way."""
    await switch_on(api, max_offline_hours=24, max_offline_cash="100000")
    tablet, dice, sold = await Tablet(api).prepare(), random.Random(51), {}
    for _ in range(20):
        # The clock of the test cannot wait for hours, so the sales lie before now and the grant is as old as the cut
        length = timedelta(minutes=dice.randint(1, 480))
        start = datetime.now(timezone.utc) - length
        tablet.held["grant"] = sign_grant(tablet.grant | {"issued": start.isoformat()})
        for _ in range(dice.randint(1, 3)):
            number = tablet.next
            sold[number] = tablet.sell(at=start + length * dice.random(), offline_since=start.isoformat())
        while tablet.sales:
            await tablet.upload(lost_answer=dice.random() < 0.4)
        await tablet.renew()
    receipts = await rows(api, Receipt, Receipt.receipt_no.contains("-OF-"))
    assert {int(r.receipt_no[-6:]): Decimal(r.snapshot["total"]) for r in receipts} == sold and len(receipts) == len(sold)
    entries = [e for e in await rows(api, Tender) if e.operation_key.startswith("offline:")]
    assert sum(t.applied for t in entries) == sum(sold.values()) and len(entries) == len(sold)
    assert not await rows(api, SyncConflict, SyncConflict.conflict_type.in_(["price_changed", "cash_over_limit", "time_over_limit"]))

    lease = (await api.get("/offline/leases", "supervisor"))[0]
    assert lease["receipts_used"] == len(sold) and lease["receipts_left"] == 200


async def test_rpt_27(api, no_tax):
    await switch_on(api)
    tablet = await Tablet(api).prepare()
    cut = datetime.now(timezone.utc) - timedelta(minutes=90)
    tablet.held["grant"] = sign_grant(tablet.grant | {"issued": cut.isoformat()})
    total = tablet.sell(at=cut + timedelta(minutes=10), offline_since=cut.isoformat()) + tablet.sell(at=cut + timedelta(minutes=60), offline_since=cut.isoformat())
    await tablet.upload()
    await api.post(f"/offline/leases/{tablet.held['lease_id']}/revoke", "cashier", {"reason": "done"})
    row = (await api.post("/report-runs/run", "supervisor", {"report_code": "RPT-27"}))["snapshot"]["rows"][0]
    assert (row["receipts"], row["cash"], row["offline_minutes"], row["unused_numbers"]) == (2, float(total), 60, 198)
