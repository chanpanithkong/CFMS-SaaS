"""The invoices and credit notes of the operator as PDF (appendix K). Names and rates are those of the day of issue."""
from datetime import date, timedelta
from decimal import Decimal

from app.models.platform import CreditNote, PlatformInvoice, PlatformInvoiceLine
from app.services.billing import left_to_pay
from app.services.pdf_service import render_invoice_pdf

_STATUS = {
    "issued": "Issued / បានចេញ", "partially_paid": "Partly paid / បានបង់មួយផ្នែក", "overdue": "Overdue / ហួសកំណត់", "paid": "Paid / បានបង់", "voided": "Voided / បានលុបចោល",
}
_REASONS = {"service_credit": "Service credit", "billing_error": "Correction of an error", "goodwill": "Goodwill"}


def _day(value: date | None) -> str:
    return f"{value.day} {value:%b %Y}" if value else "—"


def _percent(rate: Decimal) -> str:
    return f"{rate * 100:.2f}".rstrip("0").rstrip(".") + "%"


def invoice_pdf(invoice: PlatformInvoice, plan_code: str, lines: list[PlatformInvoiceLine]) -> bytes:
    c, p = invoice.currency, invoice.printed
    khr = Decimal(p.get("khr_rate") or 0)
    totals = [("Subtotal / សរុបរង", f"{c} {invoice.subtotal}"), (f"Tax / ពន្ធ {_percent(invoice.tax_rate)}", f"{c} {invoice.tax_amount}"), ("Total / សរុប", f"{c} {invoice.total}")]
    if invoice.amount_paid:
        totals += [("Paid and credited / បានបង់ និងឥណទាន", f"{c} {invoice.amount_paid}"), ("Left to pay / នៅសល់", f"{c} {left_to_pay(invoice)}")]
    notes = []
    if khr:
        notes.append(f"For information only: KHR {invoice.total * khr:,.0f} at {khr:,.0f} riel for one US dollar on {_day(date.fromisoformat(p['khr_rate_date']))}. The amount due is in {c}.")
    if p.get("operator", {}).get("payment") and left_to_pay(invoice):
        notes.append(f"How to pay / របៀបបង់ប្រាក់:\n{p['operator']['payment']}\nReference / លេខយោង: {invoice.doc_no}")
    return render_invoice_pdf(
        "Invoice / វិក្កយបត្រ", invoice.doc_no,
        [
            ("Issued / កាលបរិច្ឆេទចេញ", _day(invoice.issued_on)), ("Due / ត្រូវបង់ត្រឹម", _day(invoice.due_on)),
            ("Period / រយៈពេល", f"{_day(invoice.period_start)} – {_day(invoice.period_end - timedelta(days=1))}"),
            ("Plan / គម្រោង", f"{plan_code} · {invoice.billing_cycle} · {invoice.outlet_quantity} outlet{'s' if invoice.outlet_quantity > 1 else ''}"), ("Status / ស្ថានភាព", _STATUS.get(invoice.status, invoice.status)),
        ],
        p.get("operator", {}), p.get("client", {}), [(x.description, f"{x.quantity:f}".rstrip("0").rstrip("."), f"{x.unit_price}", f"{x.line_total}") for x in lines], totals, notes,
    )


def credit_pdf(note: CreditNote, invoice: PlatformInvoice) -> bytes:
    c, total = invoice.currency, note.net_amount + note.tax_amount
    return render_invoice_pdf(
        "Credit note / លិខិតឥណទាន", note.doc_no,
        [("Issued / កាលបរិច្ឆេទចេញ", _day(note.issued_on)), ("For invoice / សម្រាប់វិក្កយបត្រ", f"{invoice.doc_no}, {_day(invoice.issued_on)}")],
        invoice.printed.get("operator", {}), invoice.printed.get("client", {}), [(f"{_REASONS[note.reason_code]}: {note.note}", "1", f"-{note.net_amount}", f"-{note.net_amount}")],
        [("Subtotal / សរុបរង", f"{c} -{note.net_amount}"), (f"Tax / ពន្ធ {_percent(invoice.tax_rate)}", f"{c} -{note.tax_amount}"), ("Total credit / ឥណទានសរុប", f"{c} -{total}")],
        ["What is not used for this invoice lowers the next one."],
    )
