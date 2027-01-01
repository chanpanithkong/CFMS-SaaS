"""M19 for one company: its plan, invoices and payments with the operator (FR-155 to FR-167).

Reading goes through the company's own session. Every change goes through the control plane for exactly this company, because the
company itself has no right to write what it owes.
"""
import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Any
import uuid

from fastapi import APIRouter, Body, Depends, File, Form, Header, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_control_db, get_db
from app.core.deps import CurrentUserContext, require_permission
from app.core.exceptions import AppError
from app.core.rate_limit import limit
from app.core.tenancy import enter_tenant, utc
from app.models.platform import BillingProfile, CreditNote, DunningEvent, Plan, PlatformInvoice, PlatformPayment, Subscription
from app.models.rec_inv_pur_cnt_crm_dlv_rpt import AuditEvent
from app.schemas.common import ok
from app.services import billing
from app.services.billing_pdf import credit_pdf, invoice_pdf
from app.services.common import record_audit_event
from app.services.provider_signature import signature_is_valid
from app.services.storage_service import store_object
from app.services.support import read_file, send_file

router = APIRouter(prefix="/billing", tags=["M19 Subscription and invoices"])
public = APIRouter(prefix="/billing", tags=["M19 Subscription and invoices"])
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _not_for_support(ctx: CurrentUserContext) -> None:
    # A transfer slip shows a bank account
    if ctx.support:
        raise AppError(403, "SUPPORT_READ_ONLY", "Files cannot be opened during support access.")


async def _mine(db: AsyncSession, model: Any, row_id: uuid.UUID, name: str) -> Any:
    row = (await db.execute(select(model).where(model.id == row_id))).scalar_one_or_none()
    if row is None:
        raise AppError(404, "NOT_FOUND", f"{name} not found.")
    return row


async def _invoice(db: AsyncSession, invoice_id: uuid.UUID) -> PlatformInvoice:
    row = await _mine(db, PlatformInvoice, invoice_id, "Invoice")
    if row.issued_on is None:
        # A draft is a note of the operator, not an invoice yet
        raise AppError(404, "NOT_FOUND", "Invoice not found.")
    return row


async def _plans(db: AsyncSession) -> dict[uuid.UUID, Plan]:
    return {p.id: p for p in (await db.execute(select(Plan))).scalars()}


# ─── Subscription ──────────────────────────────────────────────────────────

async def _shown(db: AsyncSession, sub: Subscription) -> dict[str, Any]:
    plans, offers = await _plans(db), {}
    for p in sorted(plans.values(), key=lambda p: (p.monthly_price == 0, p.monthly_price, p.version)):
        if p.published_at and not p.retired_at:
            offers[p.code] = {
                "code": p.code, "version": p.version, "monthly_price": p.monthly_price, "annual_price": p.annual_price, "currency": p.currency, "included_outlets": p.included_outlets,
                "extra_outlet_price": p.extra_outlet_price, "by_quotation": billing.by_quotation(p), "limits": await billing.limits_with(db, sub.tenant_id, p.id, max(p.included_outlets, 1)),
            }
    return {**await billing.show_subscription(db, sub, datetime.now(timezone.utc)), "offers": list(offers.values()), "tax_rate": settings.SUBSCRIPTION_TAX_RATE}


@router.get("/subscriptions")
async def list_subscriptions(ctx: CurrentUserContext = Depends(require_permission("sub.subscriptions:V")), db: AsyncSession = Depends(get_db)):
    """A company has one."""
    return ok([await _shown(db, s) for s in (await db.execute(select(Subscription))).scalars().all()])


@router.get("/subscriptions/{subscription_id}")
async def show_subscription(subscription_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.subscriptions:V")), db: AsyncSession = Depends(get_db)):
    return ok(await _shown(db, await _mine(db, Subscription, subscription_id, "Subscription")))


@router.get("/subscriptions/{subscription_id}/preview")
async def preview_change(
    subscription_id: uuid.UUID, plan_code: str = Query("", max_length=24), billing_cycle: str = Query("", max_length=8), outlets: str = Query("", max_length=4),
    ctx: CurrentUserContext = Depends(require_permission("sub.subscriptions:V")), db: AsyncSession = Depends(get_db),
):
    """FR-159: the exact charge, before anything happens."""
    sub = await _mine(db, Subscription, subscription_id, "Subscription")
    found = await billing.offer(db, sub, {"plan_code": plan_code, "billing_cycle": billing_cycle, "outlets": outlets}, datetime.now(timezone.utc))
    return ok(await billing.show_offer(db, sub, found))


@router.get("/subscriptions/{subscription_id}/history")
async def subscription_history(subscription_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.subscriptions:V")), db: AsyncSession = Depends(get_db)):
    await _mine(db, Subscription, subscription_id, "Subscription")
    rows = (await db.execute(select(AuditEvent).where(AuditEvent.action_code.like("SUBSCRIPTION_%")).order_by(AuditEvent.occurred_at.desc()).limit(100))).scalars()
    return ok([{"id": e.id, "action_code": e.action_code, "by": e.actor_ref, "at": utc(e.occurred_at), "detail": e.before_after} for e in rows])


@router.post("/subscriptions/{subscription_id}/{action}")
async def change_subscription(
    subscription_id: uuid.UUID, action: str, payload: dict[str, Any] = Body(default={}), ctx: CurrentUserContext = Depends(require_permission("sub.subscriptions:M", require_2fa=True)),
    db: AsyncSession = Depends(get_db), control: AsyncSession = Depends(get_control_db),
):
    """activate and change-plan (FR-156, FR-159, FR-160), cancel and resume (FR-166)."""
    if action not in {"activate", "change-plan", "cancel", "resume"}:
        raise AppError(404, "NOT_FOUND", "Unknown action.")
    await _mine(db, Subscription, subscription_id, "Subscription")
    now = datetime.now(timezone.utc)
    sub = await billing.lock_subscription(control, ctx.tenant_id)
    if payload.get("row_version") != sub.row_version:
        raise AppError(409, "STALE_VERSION", "Something about your subscription has changed. Reload the page.")
    detail: dict[str, Any] = {"until": sub.period_end}
    invoice = None
    if action in {"activate", "change-plan"}:
        old = (await billing.show_subscription(control, sub, now))["plan_code"]
        found, invoice = await billing.change_plan(control, sub, payload, now, ctx.user.id)
        detail = {
            "from": old, "to": found.plan.code, "outlets": found.outlets, "cycle": found.cycle, "kind": found.kind, "effective_on": found.effective_on,
            "price_shown": str(found.amounts.total) if invoice else "0", "invoice": invoice.doc_no if invoice else None,
        }
    elif action == "cancel":
        detail["reason"] = str(payload.get("reason") or "")[:300]
        await billing.cancel(control, sub, now, detail["reason"])
    else:
        await billing.resume(control, sub, now)
    code = {"activate": "SUBSCRIPTION_ORDERED", "change-plan": "SUBSCRIPTION_CHANGED", "cancel": "SUBSCRIPTION_CANCELLED", "resume": "SUBSCRIPTION_RESUMED"}[action]
    await record_audit_event(control, ctx.tenant_id, ctx.user.login_name, code, str(sub.id), {k: str(v) if v is not None else None for k, v in detail.items()}, created_by=ctx.user.id)
    await control.commit()
    return ok({**await _shown(control, sub), "invoice": billing.show_invoice(invoice) if invoice else None})


# ─── Billing details ───────────────────────────────────────────────────────

def _profile(p: BillingProfile) -> dict[str, Any]:
    return {"id": p.id, "billing_name": p.billing_name, "billing_email": p.billing_email, "tax_id": p.tax_id or "", "preferred_method": p.preferred_method, "row_version": p.row_version}


@router.get("/profiles")
async def list_profiles(ctx: CurrentUserContext = Depends(require_permission("sub.billing_profiles:V")), control: AsyncSession = Depends(get_control_db)):
    await enter_tenant(control, ctx.tenant_id)
    row = await billing.profile_of(control, ctx.tenant_id)
    await control.commit()
    return ok([_profile(row)], {"payment_instructions": settings.PAYMENT_INSTRUCTIONS})


@router.get("/profiles/{profile_id}")
async def show_profile(profile_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.billing_profiles:V")), db: AsyncSession = Depends(get_db)):
    return ok(_profile(await _mine(db, BillingProfile, profile_id, "Billing details")))


@router.patch("/profiles/{profile_id}")
async def update_profile(
    profile_id: uuid.UUID, payload: dict[str, Any] = Body(...), ctx: CurrentUserContext = Depends(require_permission("sub.billing_profiles:U", require_2fa=True)),
    db: AsyncSession = Depends(get_db), control: AsyncSession = Depends(get_control_db),
):
    """Counts for the next invoice. Invoices that are issued keep the name they were issued to."""
    await _mine(db, BillingProfile, profile_id, "Billing details")
    await enter_tenant(control, ctx.tenant_id)
    row = (await control.execute(select(BillingProfile).where(BillingProfile.id == profile_id).with_for_update())).scalar_one()
    if payload.get("row_version") != row.row_version:
        raise AppError(409, "STALE_VERSION", "Somebody else changed this record. Reload the page.")
    for field, longest, needed in (("billing_name", 200, True), ("billing_email", 254, True), ("tax_id", 64, False)):
        if field in payload:
            value = str(payload[field] or "").strip()
            if len(value) > longest or (needed and not value) or (field == "billing_email" and not _EMAIL.fullmatch(value)):
                raise AppError(422, "VALIDATION_ERROR", "Enter a name and a valid e-mail address.", details={"field": field})
            setattr(row, field, value or None if field == "tax_id" else value)
    if payload.get("preferred_method"):
        if payload["preferred_method"] not in billing.METHODS:
            raise AppError(422, "VALIDATION_ERROR", "Choose how you pay.", details={"field": "preferred_method"})
        row.preferred_method = payload["preferred_method"]
    row.updated_by = ctx.user.id
    row.row_version += 1
    await record_audit_event(control, ctx.tenant_id, ctx.user.login_name, "BILLING_DETAILS_CHANGED", str(row.id), {"name": row.billing_name, "tax_id": row.tax_id}, created_by=ctx.user.id)
    await control.commit()
    return ok(_profile(row))


# ─── Invoices (FR-167) ─────────────────────────────────────────────────────

@router.get("/invoices")
async def list_invoices(ctx: CurrentUserContext = Depends(require_permission("sub.platform_invoices:V")), db: AsyncSession = Depends(get_db)):
    plans = await _plans(db)
    rows = (await db.execute(select(PlatformInvoice).where(PlatformInvoice.issued_on.is_not(None)).order_by(PlatformInvoice.issued_on.desc(), PlatformInvoice.doc_no.desc()).limit(200))).scalars()
    return ok([billing.show_invoice(i, plans.get(i.plan_id)) for i in rows])


@router.get("/invoices/{invoice_id}")
async def show_invoice(invoice_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.platform_invoices:V")), db: AsyncSession = Depends(get_db)):
    shown = await billing.invoice_detail(db, await _invoice(db, invoice_id))
    # A credit note that is not issued is still a discussion of the operator
    return ok({**shown, "credit_notes": [n for n in shown["credit_notes"] if n["status"] == "issued"]})


def pdf(content: bytes, name: str) -> Response:
    return Response(content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{name}.pdf"', "Cache-Control": "private, no-store"})


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice(invoice_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.platform_invoices:V")), db: AsyncSession = Depends(get_db)):
    invoice = await _invoice(db, invoice_id)
    return pdf(invoice_pdf(invoice, (await _plans(db))[invoice.plan_id].code, await billing.lines_of(db, invoice.id)), invoice.doc_no)


# ─── Payments ──────────────────────────────────────────────────────────────

@router.get("/payments")
async def list_payments(ctx: CurrentUserContext = Depends(require_permission("sub.platform_payments:V")), db: AsyncSession = Depends(get_db)):
    return ok([billing.show_payment(p) for p in (await db.execute(select(PlatformPayment).order_by(PlatformPayment.created_at.desc()).limit(200))).scalars()])


@public.post("/payments/ingest", dependencies=[Depends(limit("subscription-payments", 120))])
async def ingest_payment(event: dict[str, Any] = Body(...), x_provider_signature: str | None = Header(default=None), control: AsyncSession = Depends(get_control_db)):
    """API-SUB-030, called by the payment provider. Without a valid signature it says nothing about any invoice."""
    try:
        valid = signature_is_valid(event, x_provider_signature, settings.SUBSCRIPTION_WEBHOOK_SECRET)
    except ArithmeticError:
        valid = False
    if not valid:
        raise AppError(401, "INVALID_SIGNATURE", "The signature is not valid.")
    if str(event.get("status") or "success").lower() != "success":
        return ok({"applied": False})
    row, new = await billing.ingest(control, event, datetime.now(timezone.utc))
    await control.commit()
    return ok({"payment": row.doc_no, "status": row.status, "applied": new and row.status == "confirmed"})


@router.post("/payments", status_code=201)
async def send_payment(
    invoice_id: uuid.UUID = Form(...), method: str = Form(...), amount: Decimal = Form(...), reference: str = Form("", max_length=120), file: UploadFile | None = File(None),
    ctx: CurrentUserContext = Depends(require_permission("sub.platform_payments:C", require_2fa=True)), db: AsyncSession = Depends(get_db), control: AsyncSession = Depends(get_control_db),
):
    """The owner says that the money is on its way. It counts when a billing officer has found it at the bank."""
    await _invoice(db, invoice_id)
    slip = await read_file(file) if file is not None and file.filename else None
    # The storage may be slow, so nothing is locked while the slip goes there
    key = (await asyncio.to_thread(store_object, ctx.tenant_id, "subscription", slip[0], slip[1], slip[2]))[0] if slip else None
    await billing.lock_subscription(control, ctx.tenant_id)
    invoice = await billing.lock_invoice(control, invoice_id)
    row = await billing.add_payment(control, invoice, method, amount, reference.strip(), key, datetime.now(timezone.utc), ctx.user.id)
    await record_audit_event(control, ctx.tenant_id, ctx.user.login_name, "SUBSCRIPTION_PAYMENT_SENT", str(row.id), {"invoice": invoice.doc_no, "amount": str(row.amount), "slip": bool(slip)}, created_by=ctx.user.id)
    await control.commit()
    return ok(billing.show_payment(row))


@router.get("/payments/{payment_id}")
async def show_payment(payment_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.platform_payments:V")), db: AsyncSession = Depends(get_db)):
    return ok(billing.show_payment(await _mine(db, PlatformPayment, payment_id, "Payment")))


CONTENT_TYPES = {"pdf": "application/pdf", "png": "image/png", "webp": "image/webp"}


def slip_of(row: PlatformPayment) -> Response:
    if not row.evidence_ref:
        raise AppError(404, "NOT_FOUND", "This payment has no slip.")
    ending = row.evidence_ref.rsplit(".", 1)[-1]
    return send_file(row.evidence_ref, f"{row.doc_no}.{ending}", CONTENT_TYPES.get(ending, "image/jpeg"))


@router.get("/payments/{payment_id}/slip")
async def open_slip(payment_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.platform_payments:V")), db: AsyncSession = Depends(get_db)):
    _not_for_support(ctx)
    return slip_of(await _mine(db, PlatformPayment, payment_id, "Payment"))


# ─── Credit notes and the overdue schedule: to look at ─────────────────────

@router.get("/credit-notes")
async def list_credit_notes(ctx: CurrentUserContext = Depends(require_permission("sub.credit_notes:V")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(CreditNote).where(CreditNote.status == "issued").order_by(CreditNote.created_at.desc()).limit(200))).scalars()
    return ok([billing.show_credit(n) for n in rows])


@router.get("/credit-notes/{note_id}")
@router.get("/credit-notes/{note_id}/pdf")
async def download_credit_note(note_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.credit_notes:V")), db: AsyncSession = Depends(get_db)):
    note = await _mine(db, CreditNote, note_id, "Credit note")
    if note.status != "issued":
        raise AppError(404, "NOT_FOUND", "Credit note not found.")
    return pdf(credit_pdf(note, await _mine(db, PlatformInvoice, note.invoice_id, "Invoice")), note.doc_no)


@router.get("/dunning-events")
async def list_steps(ctx: CurrentUserContext = Depends(require_permission("sub.dunning:V")), db: AsyncSession = Depends(get_db)):
    late = (await db.execute(select(PlatformInvoice).where(PlatformInvoice.status == "overdue").order_by(PlatformInvoice.due_on))).scalars().all()
    done = await billing.steps_done(db, [i.id for i in late])
    return ok([
        {"invoice_id": i.id, "doc_no": i.doc_no, "left": billing.left_to_pay(i), "currency": i.currency, **billing.next_step(i, done.get(i.id, [])),
         "steps": [{"id": e.id, "step_code": e.step_code, "days_overdue": e.days_overdue, "at": utc(e.created_at)} for e in done.get(i.id, [])]}
        for i in late
    ])


@router.get("/dunning-events/{event_id}")
async def show_step(event_id: uuid.UUID, ctx: CurrentUserContext = Depends(require_permission("sub.dunning:V")), db: AsyncSession = Depends(get_db)):
    e = await _mine(db, DunningEvent, event_id, "Reminder")
    return ok({"id": e.id, "invoice_id": e.invoice_id, "step_code": e.step_code, "days_overdue": e.days_overdue, "at": utc(e.created_at), "delivery_status": e.delivery_status})
