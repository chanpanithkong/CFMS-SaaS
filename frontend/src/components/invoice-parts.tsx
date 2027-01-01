"use client";

import React, { useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { ACCEPTED } from "@/components/file-viewer";
import { Badge, Button, FieldLabel, Input, Select, statusToTone } from "@/components/ui";
import { day, METHODS, money, percent } from "@/lib/billing";

/** Lines, tax and total: the same on the preview, on the invoice and at the billing desk. */
export function AmountTable({ amounts, currency }: { amounts: any; currency: string }) {
  const { tr } = useAuth();
  const sums = [
    { label: tr("Subtotal"), value: amounts.subtotal },
    { label: `${tr("Tax")} ${percent(amounts.tax_rate)}`, value: amounts.tax_amount },
  ];
  return (
    <table className="w-full text-sm">
      <tbody>
        {amounts.lines.map((l: any, i: number) => (
          <tr key={i} className="border-b border-border">
            <td className="khmer-safe py-2 pr-3">{l.description}{Number(l.quantity) === 1 ? null : <span className="block text-xs text-muted-foreground">{+Number(l.quantity).toFixed(4)} × {money(currency, l.unit_price)}</span>}</td>
            <td className="whitespace-nowrap py-2 text-right tabular-nums">{money(currency, l.line_total)}</td>
          </tr>
        ))}
        {sums.map((s) => (
          <tr key={s.label} className="text-muted-foreground">
            <td className="khmer-safe pt-2">{s.label}</td>
            <td className="pt-2 text-right tabular-nums">{money(currency, s.value)}</td>
          </tr>
        ))}
        <tr className="font-semibold">
          <td className="khmer-safe pt-2">{tr("Total")}</td>
          <td className="pt-2 text-right tabular-nums">{money(currency, amounts.total)}</td>
        </tr>
      </tbody>
    </table>
  );
}

export function InvoiceView({ invoice, onSlip, onCredit }: { invoice: any; onSlip?: (id: string) => void; onCredit?: (id: string) => void }) {
  const { tr, trStatus } = useAuth();
  const facts = [
    { label: "Period", value: `${day(invoice.period_start)} – ${day(invoice.period_end, -1)}` },
    { label: "Issued", value: day(invoice.issued_on) },
    { label: "Due", value: day(invoice.due_on) },
    { label: "Left to pay", value: money(invoice.currency, invoice.left) },
  ];
  return (
    <div className="space-y-5">
      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        {facts.map((f) => (
          <div key={f.label}>
            <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
            <dd className="font-medium tabular-nums">{f.value}</dd>
          </div>
        ))}
      </dl>
      <AmountTable amounts={invoice} currency={invoice.currency} />
      {invoice.payments.length ? (
        <div>
          <h4 className="khmer-safe mb-2 text-sm font-semibold">{tr("Payments")}</h4>
          <ul className="space-y-2 text-sm">
            {invoice.payments.map((p: any) => (
              <li key={p.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg border border-border px-3 py-2">
                <span className="font-mono text-xs">{p.doc_no}</span>
                <span className="font-medium tabular-nums">{money(p.currency, p.amount)}</span>
                <Badge tone={statusToTone(p.status)} dot>{trStatus(p.status)}</Badge>
                {p.has_slip && onSlip ? <button type="button" className="khmer-safe text-primary hover:underline" onClick={() => onSlip(p.id)}>{tr("Transfer slip")}</button> : null}
                {p.note ? <span className="khmer-safe w-full text-xs text-muted-foreground">{p.note}</span> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {invoice.credit_notes.length ? (
        <div>
          <h4 className="khmer-safe mb-2 text-sm font-semibold">{tr("Credit Notes")}</h4>
          <ul className="space-y-2 text-sm">
            {invoice.credit_notes.map((n: any) => (
              <li key={n.id} className="flex flex-wrap items-center gap-3 rounded-lg border border-border px-3 py-2">
                <span className="font-mono text-xs">{n.doc_no}</span>
                <span className="font-medium tabular-nums">{money(invoice.currency, n.total)}</span>
                <Badge tone={statusToTone(n.status)}>{trStatus(n.status)}</Badge>
                {n.status === "issued" && onCredit ? <button type="button" className="text-primary hover:underline" onClick={() => onCredit(n.id)}>PDF</button> : null}
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      {invoice.void_reason ? <p className="khmer-safe text-sm text-muted-foreground">{tr("Voided")}: {invoice.void_reason}</p> : null}
    </div>
  );
}

/** A transfer with its slip. The owner uses it, and the billing officer for a slip that came by message. */
export function PaymentForm({ invoice, busy, onSend }: { invoice: any; busy: boolean; onSend: (form: FormData) => void }) {
  const { tr } = useAuth();
  const [method, setMethod] = useState("bank_transfer");
  const [amount, setAmount] = useState(Number(invoice.left).toFixed(2));
  const [reference, setReference] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const form = new FormData();
    Object.entries({ invoice_id: invoice.id, method, amount, reference }).forEach(([k, v]) => form.append(k, v));
    if (file) form.append("file", file);
    onSend(form);
  };
  return (
    <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
      <div><FieldLabel required>How it was paid</FieldLabel><Select value={method} onChange={setMethod} options={METHODS} /></div>
      <div><FieldLabel required>{`${tr("Amount")} (${invoice.currency})`}</FieldLabel><Input inputMode="decimal" value={amount} onChange={(e) => setAmount(e.target.value)} required /></div>
      <div><FieldLabel>Number of the transfer</FieldLabel><Input value={reference} maxLength={120} onChange={(e) => setReference(e.target.value)} /></div>
      <div>
        <FieldLabel>Transfer slip</FieldLabel>
        <input type="file" accept={ACCEPTED} aria-label={tr("Transfer slip")} onChange={(e) => setFile(e.target.files?.[0] || null)} className="block w-full text-sm file:mr-3 file:rounded-lg file:border file:border-border file:bg-secondary file:px-3 file:py-2 file:text-sm" />
      </div>
      <p className="khmer-safe text-xs text-muted-foreground sm:col-span-2">{tr("Add the slip or the number of the transfer. PNG, JPG, WebP or PDF, up to 5 MB.")}</p>
      <div className="sm:col-span-2"><Button type="submit" disabled={busy || !Number(amount) || (!file && !reference.trim())}>{tr("Send Payment")}</Button></div>
    </form>
  );
}
