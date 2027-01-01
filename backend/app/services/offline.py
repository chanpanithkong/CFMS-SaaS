"""
M22: selling for cash while the internet is down.

While online, one tablet per register holds a lease: a price snapshot, a block of receipt numbers and the limits. Each
renewal is signed ("grant"). Every offline sale carries the grant it was made under, so the server knows without trusting
the tablet which prices, limits, person and drawer apply. Uploaded sales are stored first and then posted one by one.
A completed sale is always posted; whatever does not fit becomes a difference for a supervisor (BR-OFF-03).
"""
import base64
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import hmac
import json
import logging
from typing import Any
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.tenancy import utc, workspace
from app.models.bil_pay_fin import CashEntry, Check, CheckLine, Shift, Tender
from app.models.flr_ord_kds import LineOption, Order, OrderLine, Station, TableSession, Ticket, TicketItem
from app.models.iam_mnu_prc import MenuItem, ModifierGroup, Option, Outlet, PriceBook, Terminal, User, Variant
from app.models.offline import OfflineBatch, OfflineEvent, OfflineLease, OfflinePolicy, OfflineSnapshot, SyncConflict
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import DeviceJob, PickupQueue
from app.services.common import compute_trading_date, next_document_number, q_money, q_qty, record_audit_event
from app.services.company import refuse_receipt_without_profile
from app.services.entitlements import OFFLINE, in_plan
from app.services.pos_engine import (
    active_offers, close_order_if_complete, finalize_settled_check, price_from_books, published_charges, resolve_active_recipe,
    start_ticket_item_and_issue_recipe, submit_order_to_stations,
)
from app.services.pricing import BillLine, ChargeRule, OfferRule, price_bill
from app.services.sold_out import sold_out_ids

logger = logging.getLogger("cfms.offline")

CHANNELS = ("takeaway", "dine_in")
FIRST_NUMBER = 1001
MAX_EVENTS = 25
# A tablet in contact reports every two minutes. Silent for longer, it may hold sales nobody here knows of
SILENT = timedelta(minutes=5)
# Another tablet takes over a register only from one that is silent for this long and had nothing to upload
ABANDONED = timedelta(minutes=15)
OPEN_BATCH = ("received", "validating", "partially_applied")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


# ─── Signature (SEC-43) ────────────────────────────────────────────────────

def _signature(body: str) -> str:
    # A key of its own, so a signed grant can never pass for a sign-in
    key = hmac.new(settings.JWT_SECRET_KEY.encode(), b"offline-grant", hashlib.sha256).digest()
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def sign_grant(claims: dict[str, Any]) -> str:
    body = base64.urlsafe_b64encode(_canonical(claims).encode()).decode()
    return f"{body}.{_signature(body)}"


def read_grant(token: Any) -> dict[str, Any]:
    body, _, signature = str(token or "").rpartition(".")
    if not body or not hmac.compare_digest(_signature(body), signature):
        raise AppError(422, "INVALID_SIGNATURE", "These sales are not signed by this system.")
    return json.loads(base64.urlsafe_b64decode(body))


# ─── Policy (FR-187) ───────────────────────────────────────────────────────

async def policy_of(db: AsyncSession, outlet_id: uuid.UUID) -> OfflinePolicy | None:
    return (await db.execute(select(OfflinePolicy).where(OfflinePolicy.outlet_id == outlet_id))).scalar_one_or_none()


def change_policy(policy: OfflinePolicy, payload: dict[str, Any], actor_id: uuid.UUID) -> None:
    try:
        hours = int(payload.get("max_offline_hours", policy.max_offline_hours))
        cash = Decimal(str(payload.get("max_offline_cash", policy.max_offline_cash)))
        block = int(payload.get("receipt_block_size", policy.receipt_block_size))
    except (TypeError, ValueError, InvalidOperation):
        raise AppError(422, "INVALID_LIMIT", "Enter the limits as numbers.")
    if not 1 <= hours <= 24:
        raise AppError(422, "INVALID_LIMIT", "Offline time must be between 1 and 24 hours.")
    if not cash.is_finite() or not 0 <= cash < 10_000_000:
        raise AppError(422, "INVALID_LIMIT", "The cash limit cannot be negative.")
    if not 50 <= block <= 1000:
        raise AppError(422, "INVALID_LIMIT", "Reserve between 50 and 1,000 receipt numbers.")
    wanted = bool(payload.get("is_enabled", policy.is_enabled))
    if wanted and policy.risk_accepted_at is None:
        if payload.get("risk_accepted") is not True:
            raise AppError(409, "RISK_NOT_ACCEPTED", "Read and accept the risk note before you switch on offline selling.")
        policy.risk_accepted_at, policy.risk_accepted_by = _now(), actor_id
    policy.is_enabled, policy.max_offline_hours, policy.max_offline_cash, policy.receipt_block_size = wanted, hours, q_money(cash), block
    policy.updated_by = actor_id


# ─── Price snapshot (FR-188, FR-192) ───────────────────────────────────────

async def build_snapshot(db: AsyncSession, outlet: Outlet, khr_rate: Decimal | None) -> OfflineSnapshot:
    """Everything a tablet needs to sell and print. The same content always has the same version."""
    now = _now()
    company = workspace(db)
    items = (await db.execute(select(MenuItem).where(MenuItem.active.is_(True)).order_by(MenuItem.category_sort, MenuItem.label_en, MenuItem.id))).scalars().all()
    variants = (await db.execute(select(Variant).where(Variant.available.is_(True)).order_by(Variant.price, Variant.size_code))).scalars().all()
    groups = (await db.execute(select(ModifierGroup).where(ModifierGroup.published.is_(True)).order_by(ModifierGroup.sort_order, ModifierGroup.id))).scalars().all()
    options = (await db.execute(select(Option).where(Option.active.is_(True)).order_by(Option.created_at, Option.id))).scalars().all()
    stations = {s.id: s for s in (await db.execute(select(Station))).scalars()}
    books = (await db.execute(select(PriceBook).where(PriceBook.outlet_id == outlet.id, PriceBook.currency == outlet.base_currency, PriceBook.published.is_(True)).order_by(PriceBook.priority.desc()))).scalars().all()
    ran_out = await sold_out_ids(db, outlet)

    menu = []
    for item in items:
        where = item.availability or {}
        if where.get("outlet_codes") and outlet.code not in where["outlet_codes"]:
            continue
        sizes = [
            {
                "id": str(v.id), "size_code": v.size_code, "label_en": v.label_en, "label_km": v.label_km, "sold_out": v.id in ran_out,
                "price": {c: str(price_from_books([b for b in books if b.channel == c], v, now)) for c in CHANNELS},
            }
            for v in variants if v.item_id == item.id
        ]
        if not sizes:
            continue
        station = stations.get(item.station_id)
        menu.append({
            "id": str(item.id), "label_en": item.label_en, "label_km": item.label_km, "category": item.category,
            "channels": where.get("channels") or [], "hours": [where["start_time"], where["end_time"]] if where.get("start_time") and where.get("end_time") else None,
            "station": {"id": str(item.station_id), "code": station.code, "name": station.name, "name_km": station.name_km} if station else None,
            "variants": sizes,
            "groups": [
                {
                    "id": str(g.id), "name": g.group_name, "name_km": g.group_name_km, "min": g.min_choices, "max": g.max_choices,
                    "options": [
                        {"id": str(o.id), "code": o.option_code, "label_en": o.label_en, "label_km": o.label_km, "price_delta": str(q_money(o.price_delta, "0.0001"))}
                        for o in options if o.group_id == g.id
                    ],
                }
                for g in groups if g.item_id == item.id
            ],
        })
    offers = [o for o in await active_offers(db, outlet.tenant_id) if o.ends_at is None or utc(o.ends_at) > now]
    content = {
        "outlet": {"code": outlet.code, "name": outlet.name, "name_km": outlet.name_km, "currency": outlet.base_currency, "zone": outlet.zone, "cutoff": outlet.trading_cutoff},
        "company": {
            "name": company.legal_name, "address": company.address, "phone": company.phone, "tax_id": company.tax_id if company.tax_status == "registered" else "",
            "footer_en": company.receipt_footer_en, "footer_km": company.receipt_footer_km,
        },
        "khr_rate": str(khr_rate) if khr_rate else None,
        "items": menu,
        "offers": [
            {
                "code": o.code, "amount": str(o.amount), "stacking_code": o.stacking_code, "eligibility": o.eligibility,
                "starts_at": utc(o.starts_at).isoformat() if o.starts_at else None, "ends_at": utc(o.ends_at).isoformat() if o.ends_at else None,
            }
            for o in offers
        ],
        "charges": [{"charge_type": c.charge_type, "rate": str(c.rate), "basis": c.basis, "tax_mode": c.tax_mode} for c in await published_charges(db, outlet.tenant_id, outlet.id)],
    }
    version = digest(_canonical(content))
    known = (await db.execute(select(OfflineSnapshot).where(OfflineSnapshot.outlet_id == outlet.id, OfflineSnapshot.version == version))).scalar_one_or_none()
    if known is None:
        known = OfflineSnapshot(tenant_id=outlet.tenant_id, outlet_id=outlet.id, version=version, content=content)
        db.add(known)
        await db.flush()
    return known


# ─── Lease (FR-188, BR-OFF-02) ─────────────────────────────────────────────

def end_lease(lease: OfflineLease, reason: str, actor_id: uuid.UUID | None) -> None:
    lease.revoked_at, lease.end_reason, lease.updated_by = _now(), reason[:255], actor_id
    lease.row_version += 1


async def _drawers(db: AsyncSession, terminal_id: uuid.UUID) -> dict[str, Shift]:
    rows = (await db.execute(select(Shift).where(Shift.terminal_id == terminal_id, Shift.status == "open"))).scalars()
    return {s.currency: s for s in rows}


async def _allowed(db: AsyncSession, terminal: Terminal, outlet: Outlet) -> tuple[OfflinePolicy, dict[str, Shift]]:
    """What must be true for a new grant; also decides whether an old lease may go on."""
    policy = await policy_of(db, outlet.id)
    if policy is None or not policy.is_enabled:
        raise AppError(409, "OFFLINE_NOT_ENABLED", "Offline selling is not switched on for this outlet.")
    if not await in_plan(db, outlet.tenant_id, OFFLINE):
        raise AppError(403, "FEATURE_NOT_IN_PLAN", "Selling without internet is not in the plan of your company.")
    if not terminal.enabled or terminal.revoked_at is not None:
        raise AppError(403, "TERMINAL_REVOKED", "This register is switched off.")
    drawers = await _drawers(db, terminal.id)
    if outlet.base_currency not in drawers:
        raise AppError(409, "SHIFT_NOT_OPEN", f"Open the {outlet.base_currency} drawer of this register first.")
    return policy, drawers


async def _grant(db: AsyncSession, lease: OfflineLease, terminal: Terminal, outlet: Outlet, policy: OfflinePolicy, drawers: dict[str, Shift], user: User, khr_rate: Decimal | None) -> dict[str, Any]:
    """Renews the lease: fresh prices, the full time, and a full block of numbers again."""
    now = _now()
    snapshot = await build_snapshot(db, outlet, khr_rate)
    lease.snapshot_version, lease.max_cash = snapshot.version, policy.max_offline_cash
    lease.renewed_at, lease.last_seen_at, lease.expires_at = now, now, now + timedelta(hours=policy.max_offline_hours)
    lease.receipt_to = max(lease.receipt_to, lease.last_number + policy.receipt_block_size)
    lease.pending_events, lease.updated_by = 0, user.id
    lease.row_version += 1
    await db.flush()
    code = terminal.terminal_code
    claims = {
        "lease": str(lease.id), "ref": uuid.uuid4().hex, "user": str(user.id), "issued": now.isoformat(), "expires": lease.expires_at.isoformat(),
        "from": lease.last_number + 1, "to": lease.receipt_to, "prefix": f"{code if code.startswith(f'{outlet.code}-') else f'{outlet.code}-{code}'}-OF-",
        "snapshot": snapshot.version, "max_cash": str(q_money(lease.max_cash)), "drawers": {c: str(s.id) for c, s in sorted(drawers.items())},
    }
    return {
        "lease_id": str(lease.id), "terminal_id": str(terminal.id), "terminal_code": code, "server_time": now.isoformat(), "cashier": user.full_name or user.login_name,
        "limits": claims, "grant": sign_grant(claims), "snapshot": snapshot,
    }


async def take_lease(db: AsyncSession, terminal: Terminal, outlet: Outlet, user: User, device_id: str, pending: int, khr_rate: Decimal | None) -> dict[str, Any]:
    """The caller holds the terminal row locked, so two tablets cannot both get the register."""
    policy, drawers = await _allowed(db, terminal, outlet)
    refuse_receipt_without_profile(workspace(db))
    now, ref = _now(), digest(device_id)
    lease = (await db.execute(select(OfflineLease).where(OfflineLease.terminal_id == terminal.id, OfflineLease.revoked_at.is_(None)).with_for_update())).scalar_one_or_none()
    shift = drawers[outlet.base_currency]
    if lease is not None and lease.device_ref != ref:
        if lease.pending_events or now - utc(lease.last_seen_at) < ABANDONED:
            raise AppError(409, "LEASE_HELD_BY_OTHER_TABLET", "Another tablet is ready to sell offline on this register. Only one can do so at a time.", details={"terminal_code": terminal.terminal_code})
        end_lease(lease, "Another tablet took over the register", user.id)
        lease = None
    elif lease is not None and lease.shift_id != shift.id:
        end_lease(lease, "A new shift began", user.id)
        lease = None
    elif lease is not None and pending:
        raise AppError(409, "UPLOAD_FIRST", "Upload the offline sales of this tablet first.")
    if lease is None:
        await db.flush()
        # Numbers count per register and never start again, so a number that was reserved is never given out twice
        last = (await db.execute(select(func.max(OfflineLease.receipt_to)).where(OfflineLease.terminal_id == terminal.id).execution_options(all_outlets=True))).scalar_one()
        start = max((last or 0) + 1, FIRST_NUMBER)
        lease = OfflineLease(
            tenant_id=outlet.tenant_id, created_by=user.id, outlet_id=outlet.id, terminal_id=terminal.id, shift_id=shift.id, device_ref=ref, receipt_from=start, receipt_to=start - 1,
            last_number=start - 1, snapshot_version="", max_cash=policy.max_offline_cash, expires_at=now, pending_events=0,
        )
        db.add(lease)
        await db.flush()
        await record_audit_event(db, outlet.tenant_id, user.login_name, "OFFLINE_LEASE_GIVEN", str(lease.id), {"terminal": terminal.terminal_code, "shift": shift.doc_no, "receipt_from": start}, outlet_id=outlet.id, created_by=user.id)
    return await _grant(db, lease, terminal, outlet, policy, drawers, user, khr_rate)


async def renew_lease(db: AsyncSession, lease: OfflineLease, terminal: Terminal, outlet: Outlet, user: User, device_id: str, pending: int, khr_rate: Decimal | None) -> dict[str, Any] | None:
    """None: noted, but the tablet must upload first. A lease that may not go on is ended, and the tablet is told."""
    if lease.device_ref != digest(device_id):
        raise AppError(409, "LEASE_HELD_BY_OTHER_TABLET", "This lease belongs to another tablet.")
    if lease.revoked_at is not None:
        raise AppError(409, "LEASE_ENDED", "Offline selling has ended on this tablet.", details={"reason": lease.end_reason or ""})
    lease.last_seen_at, lease.pending_events = _now(), pending
    if pending:
        return None
    try:
        policy, drawers = await _allowed(db, terminal, outlet)
        if drawers[outlet.base_currency].id != lease.shift_id:
            raise AppError(409, "SHIFT_NOT_OPEN", "The shift of this lease is closed.")
    except AppError as refusal:
        end_lease(lease, refusal.message, user.id)
        await db.commit()
        raise AppError(409, "LEASE_ENDED", "Offline selling has ended on this tablet.", details={"reason": refusal.message})
    return await _grant(db, lease, terminal, outlet, policy, drawers, user, khr_rate)


# ─── Upload (FR-191, VR-09) ────────────────────────────────────────────────

def _money(value: Any, what: str) -> Decimal:
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        amount = Decimal("NaN")
    if not amount.is_finite() or not 0 <= amount < Decimal("1e12"):
        raise AppError(422, "INVALID_EVENT", f"{what} is not an amount.")
    return amount


def _read_event(text: Any, lease: OfflineLease) -> tuple[dict[str, Any], dict[str, Any]]:
    """The sale and its signed grant. Only the shape is checked here: a sale that took place is not refused for its content."""
    try:
        sale = json.loads(text)
        sequence, lines = int(sale["sequence"]), sale["lines"]
        datetime.fromisoformat(str(sale["occurred_at"]).replace("Z", "+00:00"))
        for line in lines:
            uuid.UUID(str(line["variant_id"]))
            [uuid.UUID(str(o)) for o in line.get("option_ids") or []]
            if not 1 <= int(line["quantity"]) <= 999:
                raise ValueError
        if not lines or len(lines) > 200:
            raise ValueError
    except (TypeError, ValueError, KeyError, AttributeError):
        raise AppError(422, "INVALID_EVENT", "An uploaded sale cannot be read.")
    grant = read_grant(sale.get("grant"))
    if grant["lease"] != str(lease.id):
        raise AppError(422, "INVALID_SIGNATURE", "These sales belong to another lease.")
    if not grant["from"] <= sequence <= grant["to"]:
        raise AppError(422, "NUMBER_NOT_RESERVED", f"Receipt number {sequence} was not reserved for this tablet.")
    _money(sale.get("total"), "The total")
    _money((sale.get("cash") or {}).get("received"), "The cash received")
    return sale, grant


async def store_batch(db: AsyncSession, lease: OfflineLease, outlet: Outlet, payload: dict[str, Any], user: User) -> OfflineBatch | None:
    """Stores what is new. None: every sale of this upload had arrived before."""
    texts = payload.get("events")
    if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_EVENTS or not all(isinstance(t, str) for t in texts):
        raise AppError(422, "INVALID_BATCH", f"Send between 1 and {MAX_EVENTS} sales at a time.")
    if str(payload.get("payload_hash") or "").removeprefix("sha256:") != digest("\n".join(texts)):
        raise AppError(422, "PAYLOAD_HASH_MISMATCH", "The upload arrived incomplete. Send it again.")
    sales = [(t, *_read_event(t, lease)) for t in texts]
    numbers = [int(sale["sequence"]) for _, sale, _ in sales]
    total = sum((q_money(sale["total"]) for _, sale, _ in sales), Decimal("0"))
    if numbers != list(range(numbers[0], numbers[0] + len(numbers))) or payload.get("first_sequence") != numbers[0] or payload.get("last_sequence") != numbers[-1] or payload.get("event_count") != len(numbers) or _money(payload.get("cash_total"), "The cash total") != total:
        raise AppError(422, "INVALID_BATCH", "The summary of this upload does not match its sales.")
    if numbers[0] > lease.last_number + 1:
        raise AppError(409, "SEQUENCE_GAP", "Earlier sales of this tablet are missing.", details={"expected": lease.last_number + 1})

    known = dict((await db.execute(select(OfflineEvent.device_sequence, OfflineEvent.payload_hash).where(OfflineEvent.terminal_id == lease.terminal_id, OfflineEvent.device_sequence.in_(numbers)))).tuples().all())
    if any(known.get(n, digest(t)) != digest(t) for n, (t, _, _) in zip(numbers, sales)):
        raise AppError(409, "SEQUENCE_REUSED", "A receipt number arrived before with another sale. Call a supervisor and keep this tablet.")
    new = [(n, *row) for n, row in zip(numbers, sales) if n not in known]
    lease.last_seen_at = _now()
    lease.pending_events = max(0, lease.pending_events - len(new))
    if not new:
        return None
    batch = OfflineBatch(
        tenant_id=outlet.tenant_id, created_by=user.id, outlet_id=outlet.id, lease_id=lease.id, terminal_id=lease.terminal_id, status="received",
        doc_no=await next_document_number(db, outlet.tenant_id, outlet.code, "OFB"), first_sequence=new[0][0], last_sequence=new[-1][0], event_count=len(new),
        cash_total=sum((q_money(sale["total"]) for _, _, sale, _ in new), Decimal("0")), payload_hash=digest("\n".join(t for _, t, _, _ in new)),
    )
    db.add(batch)
    await db.flush()
    now = _now()
    for number, text, sale, grant in new:
        # A wrong clock must not move a sale outside the time the tablet held its grant
        said = utc(datetime.fromisoformat(str(sale["occurred_at"]).replace("Z", "+00:00")))
        db.add(OfflineEvent(
            tenant_id=outlet.tenant_id, created_by=user.id, outlet_id=outlet.id, lease_id=lease.id, batch_id=batch.id, terminal_id=lease.terminal_id, device_sequence=number,
            grant_ref=grant["ref"], occurred_at=min(now, max(said, datetime.fromisoformat(grant["issued"]))), payload=sale, payload_hash=digest(text), total=q_money(sale["total"]),
        ))
    lease.last_number = new[-1][0]
    await db.flush()
    return batch


# ─── Posting (FR-191 to FR-193) ────────────────────────────────────────────

async def _cash_shift(db: AsyncSession, grant: dict[str, Any], currency: str, terminal_id: uuid.UUID) -> tuple[Shift, Shift | None]:
    """The drawer the money went into. If that shift is closed already, the next one of the register, as a difference."""
    wanted = grant["drawers"].get(currency)
    original = (await db.execute(select(Shift).where(Shift.id == uuid.UUID(wanted)))).scalar_one_or_none() if wanted else None
    if original is not None and original.status == "open":
        return original, None
    now_open = (await _drawers(db, terminal_id)).get(currency)
    if now_open is None:
        raise AppError(409, "SHIFT_NOT_OPEN", f"The shift of this sale is closed. Open a {currency} drawer on this register, then process it again.")
    return now_open, original


async def _prepare_order(db: AsyncSession, event: OfflineEvent, outlet: Outlet, user: User, content: dict[str, Any], session: TableSession | None) -> tuple[Order, Check, Any]:
    """Order, lines and bill with the prices of the snapshot."""
    sale, at = event.payload, utc(event.occurred_at)
    day = compute_trading_date(at, outlet.zone, outlet.trading_cutoff)
    year = str(day.year)
    channel = "dine_in" if sale.get("channel") == "dine_in" else "takeaway"
    base = {"tenant_id": outlet.tenant_id, "created_by": user.id, "created_at": at}
    order = Order(
        **base, outlet_id=outlet.id, doc_no=await next_document_number(db, outlet.tenant_id, outlet.code, "ORD", period_key=year), status="open", terminal_id=event.terminal_id,
        session_id=session.id if session else None, channel=channel, pickup_no=f"F{event.device_sequence % 1000:03d}" if channel == "takeaway" else None, business_date=day,
        order_version=1, service_policy="prepay", send_revision=0, delivery_meta={},
    )
    db.add(order)
    await db.flush()
    menu = {v["id"]: (item, v) for item in content["items"] for v in item["variants"]}
    lines, priced = [], []
    for index, row in enumerate(sale["lines"]):
        if row["variant_id"] not in menu:
            raise AppError(422, "NOT_IN_SNAPSHOT", "The sale contains an item that this tablet was never given.")
        item, size = menu[row["variant_id"]]
        choices = {o["id"]: o for g in item["groups"] for o in g["options"]}
        chosen = [choices[i] for i in row.get("option_ids") or [] if i in choices]
        if len(chosen) != len(row.get("option_ids") or []):
            raise AppError(422, "NOT_IN_SNAPSHOT", "The sale contains an option that this tablet was never given.")
        quantity, price = q_qty(int(row["quantity"])), Decimal(size["price"][channel])
        recipe = await resolve_active_recipe(db, outlet.tenant_id, uuid.UUID(size["id"]), at)
        stock_changes = {str(o.id): o.ingredient_delta or {} for o in (await db.execute(select(Option).where(Option.id.in_([uuid.UUID(o["id"]) for o in chosen])))).scalars()} if chosen else {}
        line = OrderLine(
            # One microsecond apart, so the receipt lists them as they were ordered
            **{**base, "created_at": at + timedelta(microseconds=index)}, order_id=order.id, variant_id=uuid.UUID(size["id"]), quantity=quantity, billable_qty=quantity, unit_price=price,
            recipe_id=recipe.id if recipe else None, note=str(row.get("note") or "").strip()[:500] or None, dietary_flagged=bool(row.get("dietary_flagged")), revision=1, sent_revision=0,
            option_snapshot={"options": [
                {"option_id": o["id"], "option_code": o["code"], "label_en": o["label_en"], "label_km": o["label_km"], "price_delta": float(o["price_delta"]), "quantity": 1, "ingredient_delta": stock_changes.get(o["id"], {})}
                for o in chosen
            ]},
            route_snapshot={"station_id": item["station"]["id"], "station_code": item["station"]["code"], "station_name": item["station"]["name"]} if item["station"] else {},
            line_state="draft",
        )
        db.add(line)
        await db.flush()
        for o in chosen:
            db.add(LineOption(**base, line_id=line.id, option_id=uuid.UUID(o["id"]), quantity=Decimal("1"), price_delta=Decimal(o["price_delta"]), preparation_text=o["label_en"]))
        lines.append(line)
        priced.append(BillLine(q_money((price + sum((Decimal(o["price_delta"]) for o in chosen), Decimal("0"))) * quantity), quantity, item["category"]))

    offers = [
        OfferRule(o["code"], Decimal(o["amount"]), o["stacking_code"], o["eligibility"], *(datetime.fromisoformat(o[k]) if o[k] else None for k in ("starts_at", "ends_at")))
        for o in content["offers"]
    ]
    bill = price_bill(priced, offers, [ChargeRule(c["charge_type"], Decimal(c["rate"]), c["basis"], c["tax_mode"]) for c in content["charges"]], channel, at)
    check = Check(
        **base, outlet_id=outlet.id, doc_no=await next_document_number(db, outlet.tenant_id, outlet.code, "CHK", period_key=year), status="open", order_id=order.id, currency=outlet.base_currency,
        subtotal=bill.subtotal, discount=bill.discount, service=bill.service, tax=bill.tax, total=bill.total, balance_due=bill.total,
        pricing_snapshot={
            "calculated_at": at.isoformat(), "applied_offers": bill.offers, "discounted_net": str(bill.discounted_net), "inclusive_tax": str(bill.inclusive_tax),
            "exclusive_tax": str(bill.exclusive_tax), "service_charge": str(bill.service), "apply_offers": True, "offline_snapshot": "yes",
        },
    )
    db.add(check)
    await db.flush()
    for line, row, discount in zip(lines, priced, bill.line_discounts):
        db.add(CheckLine(**{**base, "created_at": line.created_at}, check_id=check.id, line_id=line.id, quantity=line.quantity, gross=row.gross, net=q_money(row.gross - discount), allocated_discount=discount))
    await db.flush()
    return order, check, bill


async def _take_cash(db: AsyncSession, event: OfflineEvent, outlet: Outlet, user: User, check: Check, shift: Shift, khr_rate: str | None) -> None:
    cash, at = event.payload["cash"], utc(event.occurred_at)
    rate = Decimal("1") if shift.currency == check.currency else Decimal(khr_rate or "0")
    if rate <= 0:
        raise AppError(422, "FX_RATE_MISSING", "The snapshot of this tablet has no exchange rate.")
    total = Decimal(str(check.total))
    in_drawer = q_money(total * rate)
    received = max(q_money(cash["received"]), in_drawer)
    tender = Tender(
        tenant_id=outlet.tenant_id, created_by=user.id, created_at=at, outlet_id=outlet.id, doc_no=await next_document_number(db, outlet.tenant_id, outlet.code, "TND", period_key=str(at.year)),
        status="applied", check_id=check.id, shift_id=shift.id, method="cash", currency=shift.currency, received=received, applied=total, tender_currency_applied=in_drawer,
        change_amount=received - in_drawer, operation_key=f"offline:{event.terminal_id}:{event.device_sequence}", fx_rate_snapshot=rate,
    )
    db.add(tender)
    await db.flush()
    db.add(CashEntry(
        tenant_id=outlet.tenant_id, created_by=user.id, created_at=at, outlet_id=outlet.id, shift_id=shift.id, tender_id=tender.id, signed_amount=in_drawer, reason_code="sale",
        event_ref=f"TND:{tender.doc_no}:{tender.id.hex[:8]}",
    ))
    check.paid_total, check.balance_due, check.status = total, Decimal("0"), "settled"
    await db.flush()


async def _food_was_served(db: AsyncSession, order: Order, at: datetime, user: User) -> list[dict[str, Any]]:
    """The kitchen worked from paper: nothing is prepared again, but the ingredients leave the stock. Returns what was missing."""
    sent = await submit_order_to_stations(db, order, user.id, user.login_name, send_key=f"offline:{order.id}")
    missing: dict[str, dict[str, Any]] = {}
    for ticket in (await db.execute(select(Ticket).where(Ticket.id.in_([uuid.UUID(i) for i in sent["ticket_ids"]])))).scalars().all():
        ticket.sent_at, ticket.acknowledged_at = at, at
        for item in (await db.execute(select(TicketItem).where(TicketItem.ticket_id == ticket.id))).scalars().all():
            result = await start_ticket_item_and_issue_recipe(db, item, user.id, user.login_name, made_at=at)
            item.state_code, item.ready_at = "ready", at
            for s in result["shortages"]:
                row = missing.setdefault(s["sku"], {**s, "quantity": "0"})
                row["quantity"] = f"{(Decimal(row['quantity']) + Decimal(s['quantity'])).normalize():f}"
        ticket.status, ticket.ready_at = "handed_over", at
        for job in (await db.execute(select(DeviceJob).where(DeviceJob.source_ref == str(ticket.id)))).scalars():
            job.outcome, job.acknowledged_at = "acknowledged", at
    await db.flush()
    for entry in (await db.execute(select(PickupQueue).where(PickupQueue.order_id == order.id))).scalars():
        entry.state, entry.ready_at, entry.collected_at = "collected", at, at
    order.status = "fulfilled"
    await close_order_if_complete(db, order)
    return list(missing.values())


async def _post_sale(db: AsyncSession, event: OfflineEvent, batch: OfflineBatch, outlet: Outlet) -> None:
    sale, grant, at = event.payload, read_grant(event.payload["grant"]), utc(event.occurred_at)
    user = (await db.execute(select(User).where(User.id == uuid.UUID(grant["user"])))).scalar_one()
    content = (await db.execute(select(OfflineSnapshot.content).where(OfflineSnapshot.outlet_id == outlet.id, OfflineSnapshot.version == grant["snapshot"]))).scalar_one()
    currency = str((sale.get("cash") or {}).get("currency") or outlet.base_currency)
    shift, closed = await _cash_shift(db, grant, currency, event.terminal_id)
    session = None
    if sale.get("session_id"):
        session = (await db.execute(select(TableSession).where(TableSession.id == uuid.UUID(str(sale["session_id"]))))).scalar_one_or_none()
    table_closed = bool(sale.get("session_id")) and (session is None or session.status not in {"open", "settled"})

    order, check, bill = await _prepare_order(db, event, outlet, user, content, session)
    await _take_cash(db, event, outlet, user, check, shift, content["khr_rate"])
    receipt = await finalize_settled_check(db, check, user.id, user.login_name, locale="km" if sale.get("locale") == "km" else "en", offline_no=f"{grant['prefix']}{event.device_sequence:06d}", issued_at=at)
    missing = await _food_was_served(db, order, at, user)
    event.receipt_id, event.applied_at, event.last_error = receipt.id, _now(), None

    differences: list[tuple[str, dict[str, Any]]] = []
    if missing:
        differences.append(("negative_stock", {"missing": missing}))
    if table_closed:
        differences.append(("closed_table", {"table": str(sale.get("table_label") or "")[:40]}))
    if bill.total != q_money(event.total):
        differences.append(("price_changed", {"printed": str(q_money(event.total)), "posted": str(bill.total)}))
    earlier = (await db.execute(select(func.coalesce(func.sum(OfflineEvent.total), 0)).where(OfflineEvent.lease_id == event.lease_id, OfflineEvent.grant_ref == event.grant_ref, OfflineEvent.device_sequence < event.device_sequence))).scalar_one()
    taken, limit = q_money(earlier) + q_money(event.total), Decimal(grant["max_cash"])
    if taken > limit:
        differences.append(("cash_over_limit", {"taken": str(taken), "limit": str(limit)}))
    if at > datetime.fromisoformat(grant["expires"]):
        differences.append(("time_over_limit", {"allowed_until": grant["expires"]}))
    if closed is not None:
        differences.append(("closed_shift", {"shift": closed.doc_no, "posted_to": shift.doc_no}))
    for kind, details in differences:
        db.add(SyncConflict(
            tenant_id=outlet.tenant_id, outlet_id=outlet.id, doc_no=await next_document_number(db, outlet.tenant_id, outlet.code, "OFC"), status="open", batch_id=batch.id,
            event_id=event.id, shift_id=shift.id, conflict_type=kind, details=details,
        ))
    await record_audit_event(
        db, outlet.tenant_id, user.login_name, "OFFLINE_SALE_POSTED", str(check.id),
        {"receipt_no": receipt.receipt_no, "device_sequence": event.device_sequence, "device_time": str(sale["occurred_at"]), "server_time": _now(), "total": bill.total, "differences": [k for k, _ in differences]},
        outlet_id=outlet.id, created_by=event.created_by,
    )
    await db.flush()


async def process_batch(db: AsyncSession, batch_id: uuid.UUID) -> OfflineBatch:
    """Each sale on its own: one that cannot be posted now stays and is tried again, the others are not held up. The caller commits."""
    locked = select(OfflineBatch).where(OfflineBatch.id == batch_id).with_for_update().execution_options(populate_existing=True)
    batch = (await db.execute(locked)).scalar_one()
    if batch.status not in OPEN_BATCH:
        return batch
    outlet = (await db.execute(select(Outlet).where(Outlet.id == batch.outlet_id))).scalar_one()
    waiting = (await db.execute(select(OfflineEvent.id).where(OfflineEvent.batch_id == batch.id, OfflineEvent.receipt_id.is_(None)).order_by(OfflineEvent.device_sequence))).scalars().all()
    failed = 0
    for event_id in waiting:
        one = select(OfflineEvent).where(OfflineEvent.id == event_id).execution_options(populate_existing=True)
        try:
            async with db.begin_nested():
                await _post_sale(db, (await db.execute(one)).scalar_one(), batch, outlet)
        except Exception as fault:
            failed += 1
            if not isinstance(fault, AppError):
                logger.exception("Offline sale %s could not be posted", event_id)
            (await db.execute(one)).scalar_one().last_error = fault.message[:255] if isinstance(fault, AppError) else "Unexpected fault. Process it again or call support."
            # A rollback to the savepoint forgets what was loaded before it
            await db.refresh(batch)
            await db.refresh(outlet)
    batch.status = "partially_applied" if failed else "applied"
    batch.row_version += 1
    await db.flush()
    return batch


# ─── Shift close (FR-194) ──────────────────────────────────────────────────

async def refuse_close_with_unsynced(db: AsyncSession, shift: Shift) -> None:
    """Every sale of the drawer must be here and every difference decided, before anybody counts it."""
    terminal = (await db.execute(select(Terminal).where(Terminal.id == shift.terminal_id))).scalar_one()
    lease = (await db.execute(select(OfflineLease).where(OfflineLease.terminal_id == shift.terminal_id, OfflineLease.revoked_at.is_(None)))).scalar_one_or_none()
    stored = (
        await db.execute(
            select(func.count()).select_from(OfflineEvent).join(OfflineBatch, OfflineBatch.id == OfflineEvent.batch_id)
            .where(OfflineEvent.terminal_id == shift.terminal_id, OfflineEvent.receipt_id.is_(None), OfflineBatch.status.in_(OPEN_BATCH))
        )
    ).scalar_one()
    waiting = stored + (lease.pending_events if lease else 0)
    details = {"terminal_code": terminal.terminal_code, "unsynced": waiting}
    if waiting:
        raise AppError(409, "UNSYNCED_EVENTS", f"Register {terminal.terminal_code} still has {waiting} offline receipt(s) to upload. Connect its tablet to the internet first.", details=details)
    if lease is not None and _now() - utc(lease.last_seen_at) > SILENT:
        raise AppError(
            409, "UNSYNCED_EVENTS", f"The tablet of register {terminal.terminal_code} is not connected and may hold offline receipts. Connect it, or let a supervisor end its offline lease.",
            details={**details, "last_seen_at": utc(lease.last_seen_at).isoformat()},
        )
    conflicts = (await db.execute(select(func.count()).select_from(SyncConflict).where(SyncConflict.shift_id == shift.id, SyncConflict.status != "resolved"))).scalar_one()
    if conflicts:
        raise AppError(409, "OPEN_CONFLICTS", f"A supervisor must first decide {conflicts} difference(s) of offline sales in this shift.", details={"terminal_code": terminal.terminal_code, "conflicts": conflicts})
    if lease is not None:
        end_lease(lease, "The shift was counted", None)


async def waiting_uploads(db: AsyncSession) -> int:
    """FR-183: for the health page of the operator. Uploads not posted yet and tablets that reported sales."""
    everywhere = {"all_outlets": True}
    batches = (await db.execute(select(func.count()).select_from(OfflineBatch).where(OfflineBatch.status.in_(OPEN_BATCH)).execution_options(**everywhere))).scalar_one()
    tablets = (await db.execute(select(func.count()).select_from(OfflineLease).where(OfflineLease.revoked_at.is_(None), OfflineLease.pending_events > 0).execution_options(**everywhere))).scalar_one()
    return int(batches + tablets)


async def finish_interrupted(db: AsyncSession, now: datetime) -> None:
    """Housekeeping: an upload that was stored, but whose posting was interrupted by a restart."""
    ids = (await db.execute(select(OfflineBatch.id).where(OfflineBatch.status == "received", OfflineBatch.created_at < now - timedelta(minutes=1)).order_by(OfflineBatch.created_at).limit(20))).scalars().all()
    for batch_id in ids:
        await process_batch(db, batch_id)
        await db.commit()
