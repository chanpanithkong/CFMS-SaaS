"""M19, control plane: the desk of the billing officer. It shows what companies owe the operator and nothing of their own sales."""
import asyncio
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, File, Form, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.company_billing import pdf, slip_of
from app.api.v1.platform import PlatformContext, _only_here, _paging, require_platform
from app.api.v1.platform_plans import _money, _stale
from app.core.config import settings
from app.core.exceptions import AppError
from app.core.tenancy import enter_tenant, utc
from app.models.iam_mnu_prc import Tenant
from app.models.platform import CreditNote, Plan, PlatformInvoice, PlatformPayment, PlatformUser, Subscription
from app.schemas.common import ok, page_response
from app.services import billing
from app.services.billing_pdf import credit_pdf, invoice_pdf
from app.services.common import record_audit_event
from app.services.platform_audit import record_platform_event
from app.services.storage_service import store_object
from app.services.support import read_file

router = APIRouter(prefix="/platform/billing", tags=["M19 Billing desk"], dependencies=[Depends(_only_here)])
TABS = {"due": ["draft"], "awaiting": list(billing.OPEN), "paid": ["paid"], "voided": ["voided"]}


async def _names(db: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    return dict((await db.execute(select(Tenant.id, Tenant.name).where(Tenant.id.in_(ids)))).tuples().all())


async def _people(db: AsyncSession) -> dict[uuid.UUID, str]:
    return dict((await db.execute(select(PlatformUser.id, PlatformUser.full_name))).tuples().all())


async def _find(db: AsyncSession, model: Any, row_id: uuid.UUID, name: str) -> Any:
    row = (await db.execute(select(model).where(model.id == row_id))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", f"{name} not found.")
    return row


async def _locked(ctx: PlatformContext, invoice_id: uuid.UUID) -> tuple[Subscription, PlatformInvoice]:
    """First the subscription, then the invoice: everybody takes the locks in this order."""
    found = await _find(ctx.db, PlatformInvoice, invoice_id, "Invoice")
    sub = await billing.lock_subscription(ctx.db, found.tenant_id)
    return sub, await billing.lock_invoice(ctx.db, invoice_id)


async def _detail(db: AsyncSession, invoice: PlatformInvoice) -> dict[str, Any]:
    done = await billing.steps_done(db, [invoice.id])
    steps = [{"step_code": e.step_code, "days_overdue": e.days_overdue, "delivery_status": e.delivery_status, "at": utc(e.created_at)} for e in done.get(invoice.id, [])]
    return {**await billing.invoice_detail(db, invoice), "company": (await _names(db, {invoice.tenant_id})).get(invoice.tenant_id, ""), "steps": steps}


# ─── Invoices ──────────────────────────────────────────────────────────────

@router.get("/overview")
async def overview(ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    """The numbers on the tabs, and what is missing before the first real invoice."""
    by_status = dict((await ctx.db.execute(select(PlatformInvoice.status, func.count()).group_by(PlatformInvoice.status))).tuples().all())
    payments = dict((await ctx.db.execute(select(PlatformPayment.status, func.count()).group_by(PlatformPayment.status))).tuples().all())
    return ok({
        "due": by_status.get("draft", 0), "awaiting": sum(by_status.get(s, 0) for s in billing.OPEN), "overdue": by_status.get("overdue", 0), "to_confirm": payments.get("pending", 0), "mismatches": payments.get("review", 0),
        "tax_rate": settings.SUBSCRIPTION_TAX_RATE, "due_days": settings.INVOICE_DUE_DAYS, "today": billing.billing_day(datetime.now(timezone.utc)),
        "missing": [name for name, value in (("OPERATOR_NAME", settings.OPERATOR_NAME), ("OPERATOR_TAX_ID", settings.OPERATOR_TAX_ID), ("PAYMENT_INSTRUCTIONS", settings.PAYMENT_INSTRUCTIONS)) if not value],
    })


@router.get("/invoices")
async def list_invoices(
    tab: str = "awaiting", q: str = "", tenant_id: uuid.UUID | None = None, paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("SUB:V")),
):
    page, size = paging
    stmt = select(PlatformInvoice, Tenant.name, Plan).join(Tenant, Tenant.id == PlatformInvoice.tenant_id).join(Plan, Plan.id == PlatformInvoice.plan_id)
    if tab in TABS:
        stmt = stmt.where(PlatformInvoice.status.in_(TABS[tab]))
    if tenant_id:
        stmt = stmt.where(PlatformInvoice.tenant_id == tenant_id)
    if q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Tenant.name).like(like), func.lower(PlatformInvoice.doc_no).like(like)))
    total = (await ctx.db.execute(select(func.count()).select_from(stmt.with_only_columns(PlatformInvoice.id).subquery()))).scalar_one()
    order = (PlatformInvoice.period_start, PlatformInvoice.created_at) if tab == "due" else (PlatformInvoice.due_on, PlatformInvoice.doc_no) if tab == "awaiting" else (PlatformInvoice.created_at.desc(), PlatformInvoice.id)
    rows = (await ctx.db.execute(stmt.order_by(*order).offset((page - 1) * size).limit(size))).tuples()
    return page_response([{**billing.show_invoice(i, plan), "company": name} for i, name, plan in rows], total, page, size)


def _lines(raw: Any) -> list[billing.Line]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= 30:
        raise AppError(422, "VALIDATION_ERROR", "Enter 1 to 30 lines.", details={"field": "lines"})
    lines = []
    for entry in raw:
        text = str(entry.get("description") or "").strip()
        price = _money(entry.get("unit_price"), "unit_price")
        try:
            quantity = Decimal(str(entry.get("quantity") or 1)).quantize(Decimal("0.0001"))
        except ArithmeticError:
            quantity = Decimal(0)
        if not text or len(text) > 200 or not quantity.is_finite() or not 0 < quantity <= 100_000:
            raise AppError(422, "VALIDATION_ERROR", "Every line needs a text, a quantity and a price.", details={"field": "lines"})
        lines.append(billing.Line(text, quantity, price, billing.q_money(price * quantity)))
    return lines


@router.post("/invoices", status_code=201)
async def create_invoice(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("SUB:C"))):
    """An invoice by hand: a contract by quotation, training, equipment. It starts as a draft."""
    lines = _lines(payload.get("lines"))
    sub = await billing.lock_subscription(ctx.db, uuid.UUID(str(payload.get("tenant_id"))))
    today = billing.billing_day(datetime.now(timezone.utc))
    start = date.fromisoformat(str(payload.get("period_start") or today))
    end = date.fromisoformat(str(payload["period_end"])) if payload.get("period_end") else start + timedelta(days=1)
    if end <= start:
        raise AppError(422, "VALIDATION_ERROR", "The period ends before it begins.", details={"field": "period_end"})
    plan = (await ctx.db.execute(select(Plan).where(Plan.id == sub.plan_id))).scalar_one()
    invoice = await billing.new_invoice(ctx.db, sub, "manual", start, end, plan, sub.billing_cycle, sub.outlet_quantity, billing.add_up(lines), today, ctx.user.id)
    await record_platform_event(ctx.db, ctx.user, "INVOICE_PREPARED", sub.tenant_id, {"total": invoice.total})
    await ctx.db.commit()
    return ok(await _detail(ctx.db, invoice))


@router.post("/invoices/generate")
async def generate_invoices(ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    """API-SUB-023: the job that also runs by itself. However often it runs, there is one renewal invoice for each period."""
    who = ctx.user
    done = await billing.run_all(ctx.db, datetime.now(timezone.utc))
    await record_platform_event(ctx.db, who, "BILLING_RUN", detail=done)
    await ctx.db.commit()
    return ok(done)


@router.get("/invoices/{invoice_id}")
async def show_invoice(invoice_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    return ok(await _detail(ctx.db, await _find(ctx.db, PlatformInvoice, invoice_id, "Invoice")))


@router.patch("/invoices/{invoice_id}")
async def update_invoice(invoice_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("SUB:U"))):
    _, invoice = await _locked(ctx, invoice_id)
    _stale(invoice, payload)
    if invoice.invoice_type != "manual":
        raise AppError(409, "INVALID_STATE", "The renewal follows the subscription. Change the subscription or make a credit note.")
    await billing.write_lines(ctx.db, invoice, billing.add_up(_lines(payload.get("lines"))))
    invoice.row_version += 1
    await record_platform_event(ctx.db, ctx.user, "INVOICE_EDITED", invoice.tenant_id, {"total": invoice.total})
    await ctx.db.commit()
    return ok(await _detail(ctx.db, invoice))


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice(invoice_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    invoice = await _find(ctx.db, PlatformInvoice, invoice_id, "Invoice")
    if invoice.issued_on is None:
        raise AppError(409, "INVALID_STATE", "Issue the invoice first.")
    plan = await _find(ctx.db, Plan, invoice.plan_id, "Plan")
    return pdf(invoice_pdf(invoice, plan.code, await billing.lines_of(ctx.db, invoice.id)), invoice.doc_no)


@router.post("/invoices/{invoice_id}/{action}")
async def work_on_invoice(invoice_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    sub, invoice = await _locked(ctx, invoice_id)
    _stale(invoice, payload)
    today, reason = billing.billing_day(datetime.now(timezone.utc)), str(payload.get("reason") or "").strip()
    if action == "issue":
        if invoice.invoice_type == "renewal" and invoice.status == "draft":
            # The last change of the subscription may be newer than the draft
            await billing.prepare_renewal(ctx.db, sub, today)
        await billing.issue(ctx.db, invoice, today, ctx.user)
    elif action == "void":
        if not reason:
            raise AppError(422, "REASON_REQUIRED", "Give a reason.")
        await billing.void(ctx.db, invoice, reason, ctx.user)
    elif action == "pause":
        await billing.pause(ctx.db, invoice, date.fromisoformat(str(payload.get("until"))), reason, today, ctx.user)
    else:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    await ctx.db.commit()
    return ok(await _detail(ctx.db, invoice))


# ─── Payments (FR-161, FR-162) ─────────────────────────────────────────────

async def _payments(db: AsyncSession, rows: list[PlatformPayment]) -> list[dict[str, Any]]:
    names = await _names(db, {p.tenant_id for p in rows})
    invoices = {i.id: i for i in (await db.execute(select(PlatformInvoice).where(PlatformInvoice.id.in_({p.invoice_id for p in rows})))).scalars()}
    people = await _people(db)
    return [
        {**billing.show_payment(p), "company": names.get(p.tenant_id, ""), "invoice_no": invoices[p.invoice_id].doc_no, "invoice_total": invoices[p.invoice_id].total,
         "invoice_left": billing.left_to_pay(invoices[p.invoice_id]), "invoice_currency": invoices[p.invoice_id].currency, "confirmed_by": people.get(p.confirmed_by)}
        for p in rows
    ]


@router.get("/payments")
async def list_payments(status: str = "pending", paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    page, size = paging
    stmt = select(PlatformPayment)
    if status:
        stmt = stmt.where(PlatformPayment.status == status)
    total = (await ctx.db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one()
    order = PlatformPayment.created_at if status in {"pending", "review"} else PlatformPayment.created_at.desc()
    rows = (await ctx.db.execute(stmt.order_by(order).offset((page - 1) * size).limit(size))).scalars().all()
    return page_response(await _payments(ctx.db, list(rows)), total, page, size)


@router.post("/payments", status_code=201)
async def enter_payment(
    invoice_id: uuid.UUID = Form(...), method: str = Form(...), amount: Decimal = Form(...), reference: str = Form("", max_length=120), file: UploadFile | None = File(None),
    ctx: PlatformContext = Depends(require_platform("SUB:C")),
):
    """A transfer that the billing officer found at the bank, or a slip that arrived by message."""
    slip = await read_file(file) if file is not None and file.filename else None
    owner = (await _find(ctx.db, PlatformInvoice, invoice_id, "Invoice")).tenant_id
    key = (await asyncio.to_thread(store_object, owner, "subscription", slip[0], slip[1], slip[2]))[0] if slip else None
    _, invoice = await _locked(ctx, invoice_id)
    row = await billing.add_payment(ctx.db, invoice, method, amount, reference.strip(), key, datetime.now(timezone.utc), ctx.user.id)
    await record_platform_event(ctx.db, ctx.user, "PAYMENT_ENTERED", invoice.tenant_id, {"payment": row.doc_no, "invoice": invoice.doc_no, "amount": row.amount})
    await ctx.db.commit()
    return ok((await _payments(ctx.db, [row]))[0])


@router.get("/payments/{payment_id}")
async def show_payment(payment_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    return ok((await _payments(ctx.db, [await _find(ctx.db, PlatformPayment, payment_id, "Payment")]))[0])


@router.get("/payments/{payment_id}/slip")
async def open_slip(payment_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    return slip_of(await _find(ctx.db, PlatformPayment, payment_id, "Payment"))


@router.post("/payments/{payment_id}/{action}")
async def decide_payment(payment_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    if action not in {"confirm", "reject"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    _, invoice = await _locked(ctx, (await _find(ctx.db, PlatformPayment, payment_id, "Payment")).invoice_id)
    row = (await ctx.db.execute(select(PlatformPayment).where(PlatformPayment.id == payment_id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    _stale(row, payload)
    now = datetime.now(timezone.utc)
    if action == "confirm":
        await billing.confirm(ctx.db, row, invoice, now, ctx.user, _money(payload["amount"], "amount") if payload.get("amount") not in (None, "") else None)
    else:
        await billing.reject(ctx.db, row, invoice, now, ctx.user, str(payload.get("reason") or "").strip())
    await ctx.db.commit()
    return ok((await _payments(ctx.db, [row]))[0])


# ─── Credit notes (FR-165) ─────────────────────────────────────────────────

async def _credits(db: AsyncSession, rows: list[CreditNote]) -> list[dict[str, Any]]:
    names, people = await _names(db, {n.tenant_id for n in rows}), await _people(db)
    invoices = {i.id: i for i in (await db.execute(select(PlatformInvoice).where(PlatformInvoice.id.in_({n.invoice_id for n in rows})))).scalars()}
    return [
        {**billing.show_credit(n), "company": names.get(n.tenant_id, ""), "invoice_no": invoices[n.invoice_id].doc_no, "currency": invoices[n.invoice_id].currency, "requester": people.get(n.created_by, ""), "approver": people.get(n.approved_by)}
        for n in rows
    ]


@router.get("/credit-notes")
async def list_credit_notes(paging: tuple[int, int] = Depends(_paging), ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    page, size = paging
    total = (await ctx.db.execute(select(func.count()).select_from(CreditNote))).scalar_one()
    rows = (await ctx.db.execute(select(CreditNote).order_by(CreditNote.created_at.desc()).offset((page - 1) * size).limit(size))).scalars().all()
    return page_response(await _credits(ctx.db, list(rows)), total, page, size)


@router.post("/credit-notes", status_code=201)
async def create_credit_note(payload: dict[str, Any] = Body(...), ctx: PlatformContext = Depends(require_platform("SUB:C"))):
    _, invoice = await _locked(ctx, uuid.UUID(str(payload.get("invoice_id"))))
    today = billing.billing_day(datetime.now(timezone.utc))
    row = await billing.draft_credit(ctx.db, invoice, str(payload.get("reason_code") or ""), payload.get("net_amount") or 0, str(payload.get("note") or "").strip(), today, ctx.user)
    await ctx.db.commit()
    return ok((await _credits(ctx.db, [row]))[0])


@router.get("/credit-notes/{note_id}")
async def show_credit_note(note_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    return ok((await _credits(ctx.db, [await _find(ctx.db, CreditNote, note_id, "Credit note")]))[0])


@router.get("/credit-notes/{note_id}/pdf")
async def download_credit_note(note_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    note = await _find(ctx.db, CreditNote, note_id, "Credit note")
    if note.status != "issued":
        raise AppError(409, "INVALID_STATE", "Issue the credit note first.")
    return pdf(credit_pdf(note, await _find(ctx.db, PlatformInvoice, note.invoice_id, "Invoice")), note.doc_no)


@router.post("/credit-notes/{note_id}/{action}")
async def work_on_credit_note(note_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    if action not in {"approve", "issue"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    _, invoice = await _locked(ctx, (await _find(ctx.db, CreditNote, note_id, "Credit note")).invoice_id)
    note = (await ctx.db.execute(select(CreditNote).where(CreditNote.id == note_id).with_for_update().execution_options(populate_existing=True))).scalar_one()
    _stale(note, payload)
    await billing.decide_credit(ctx.db, note, invoice, action, billing.billing_day(datetime.now(timezone.utc)), ctx.user)
    await ctx.db.commit()
    return ok((await _credits(ctx.db, [note]))[0])


# ─── Overdue accounts (FR-163, RPT-20) ─────────────────────────────────────

def _band(days: int) -> str:
    return "90+" if days >= 90 else "30-89" if days >= 30 else "15-29" if days >= 15 else "1-14"


@router.get("/dunning-events")
async def list_overdue(ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    rows = (await ctx.db.execute(select(PlatformInvoice).where(PlatformInvoice.status == "overdue").order_by(PlatformInvoice.due_on))).scalars().all()
    names, done = await _names(ctx.db, {i.tenant_id for i in rows}), await billing.steps_done(ctx.db, [i.id for i in rows])
    shown = []
    for i in rows:
        entry = billing.show_invoice(i)
        shown.append({**entry, "company": names.get(i.tenant_id, ""), "contact": i.printed.get("client", {}).get("email", ""), "band": _band(entry["days_overdue"]), **billing.next_step(i, done.get(i.id, []))})
    return ok(shown)


@router.post("/dunning-events/run")
async def run_schedule(ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    return await generate_invoices(ctx)


# ─── The subscription of one company ───────────────────────────────────────

@router.get("/subscriptions/{tenant_id}")
async def show_subscription(tenant_id: uuid.UUID, ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    await enter_tenant(ctx.db, tenant_id)
    sub = (await ctx.db.execute(select(Subscription).where(Subscription.tenant_id == tenant_id))).scalar_one_or_none()
    if sub is None:
        raise AppError(404, "NOT_FOUND", "This company has no subscription.")
    return ok(await billing.show_subscription(ctx.db, sub, datetime.now(timezone.utc)))


@router.get("/subscriptions/{tenant_id}/preview")
async def preview_change(tenant_id: uuid.UUID, plan_code: str = "", billing_cycle: str = "", outlets: str = "", ctx: PlatformContext = Depends(require_platform("SUB:V"))):
    await enter_tenant(ctx.db, tenant_id)
    sub = (await ctx.db.execute(select(Subscription).where(Subscription.tenant_id == tenant_id))).scalar_one()
    found = await billing.offer(ctx.db, sub, {"plan_code": plan_code, "billing_cycle": billing_cycle, "outlets": outlets}, datetime.now(timezone.utc), by_operator=True)
    return ok(await billing.show_offer(ctx.db, sub, found))


@router.post("/subscriptions/{tenant_id}/{action}")
async def change_subscription(tenant_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: PlatformContext = Depends(require_platform("SUB:M"))):
    """What the company agreed with the operator on paper: a contract by quotation, or another trial (BR-SUB-01)."""
    sub = await billing.lock_subscription(ctx.db, tenant_id)
    _stale(sub, payload)
    now, reason = datetime.now(timezone.utc), str(payload.get("reason") or "").strip()[:300]
    if not reason:
        raise AppError(422, "REASON_REQUIRED", "Give a reason.")
    if action == "change-plan":
        found, invoice = await billing.change_plan(ctx.db, sub, payload, now, ctx.user.id, by_operator=True)
        detail = {"to": found.plan.code, "outlets": found.outlets, "cycle": found.cycle, "kind": found.kind, "invoice": invoice.doc_no if invoice else None, "reason": reason}
        await record_platform_event(ctx.db, ctx.user, "SUBSCRIPTION_CHANGED", tenant_id, detail)
        await record_audit_event(ctx.db, tenant_id, "platform", "SUBSCRIPTION_CHANGED", str(sub.id), detail)
    elif action == "new-trial":
        try:
            days = int(str(payload.get("days") or 0))
        except ValueError:
            days = 0
        await billing.new_trial(ctx.db, sub, now, days, ctx.user, reason)
        await record_audit_event(ctx.db, tenant_id, "platform", "SUBSCRIPTION_TRIAL_EXTENDED", str(sub.id), {"days": days, "reason": reason})
    else:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    await ctx.db.commit()
    return ok(await billing.show_subscription(ctx.db, sub, now))
