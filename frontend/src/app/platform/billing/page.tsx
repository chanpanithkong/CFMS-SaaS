"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, ReceiptText } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { useFileViewer } from "@/components/file-viewer";
import { InvoiceView, PaymentForm } from "@/components/invoice-parts";
import { moment, platformFetch, platformFile, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, PaginationBar, Section, Select, statusToTone, TableEmpty, Textarea, Th } from "@/components/ui";
import { CREDIT_REASONS, day, METHODS, money } from "@/lib/billing";

const TABS = [
  { value: "due", label: "Due to Issue", count: "due" },
  { value: "awaiting", label: "Awaiting Payment", count: "awaiting" },
  { value: "pending", label: "To Confirm", count: "to_confirm" },
  { value: "review", label: "Mismatches", count: "mismatches" },
  { value: "paid", label: "Paid", count: "" },
];
const SIZE = 25;

export default function BillingDeskPage() {
  const { tr, trStatus } = useAuth();
  const { may } = usePlatform();
  const [tab, setTab] = useState("due");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [list, setList] = useState<{ items: any[]; total: number }>({ items: [], total: 0 });
  const [counts, setCounts] = useState<any | null>(null);
  const [invoice, setInvoice] = useState<any | null>(null);
  const [form, setForm] = useState<any | null>(null);
  const [decide, setDecide] = useState<any | null>(null);
  const payments = tab === "pending" || tab === "review";

  const load = useCallback(async () => {
    const query = new URLSearchParams({ page: String(page), page_size: String(SIZE), ...(payments ? { status: tab } : { tab, q }) });
    const [rows, numbers] = await Promise.all([platformFetch(`/billing/${payments ? "payments" : "invoices"}?${query}`), platformFetch("/billing/overview")]);
    setList(rows);
    setCounts(numbers.data);
  }, [tab, q, page, payments]);
  const { banner, setBanner, busy, run } = useAction(load);
  const files = useFileViewer(platformFile, (text) => setBanner({ tone: "danger", text }));
  useEffect(() => {
    const timer = setTimeout(() => load().catch((err) => setBanner({ tone: "danger", text: err?.message })), 200);
    return () => clearTimeout(timer);
  }, [load, setBanner]);

  const open = async (id: string) => {
    setBanner(null);
    setForm(null);
    try {
      setInvoice((await platformFetch(`/billing/invoices/${id}`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const act = async (action: string, body: Record<string, unknown> = {}) => {
    const data = await run(`/billing/invoices/${invoice.id}/${action}`, { row_version: invoice.row_version, ...body });
    if (data) { setInvoice(data); setForm(null); }
  };
  const manages = may("SUB", "M");

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ReceiptText}
        title="Invoices & Payments"
        subtitle="Renewals are prepared 7 days before and issued on their first day. A payment counts when you confirm it."
        action={manages ? <Button variant="secondary" disabled={busy} onClick={() => void run("/billing/invoices/generate", {}, "POST", "The run is finished.")}>{tr("Run Billing Now")}</Button> : null}
      />
      {counts?.missing.length ? <Banner value={{ tone: "info", text: `${tr("Set these before the first real invoice (file .env)")}: ${counts.missing.join(", ")}` }} /> : null}
      {invoice || decide ? null : <Banner value={banner} />}
      <div role="tablist" className="flex gap-1 overflow-x-auto border-b border-border">
        {TABS.map((t) => (
          <button key={t.value} type="button" role="tab" aria-selected={tab === t.value} onClick={() => { setTab(t.value); setPage(1); }} className={`khmer-safe whitespace-nowrap border-b-2 px-3 py-2 text-sm ${tab === t.value ? "border-primary font-medium text-primary" : "border-transparent text-muted-foreground hover:text-foreground"}`}>
            {tr(t.label)}{t.count && counts ? <span className="ml-1.5 rounded-full bg-muted px-1.5 text-xs tabular-nums">{counts[t.count]}</span> : null}
          </button>
        ))}
      </div>

      <Section title={TABS.find((t) => t.value === tab)!.label} flush actions={payments ? null : <Input value={q} placeholder="Company or invoice number" aria-label={tr("Search")} onChange={(e) => { setQ(e.target.value); setPage(1); }} />}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            {payments ? (
              <>
                <thead><tr><Th>Company</Th><Th>Invoice</Th><Th align="right">Arrived</Th><Th align="right">Left to pay</Th><Th>How</Th><Th>Sent</Th><Th align="right">Actions</Th></tr></thead>
                <tbody className="divide-y divide-border">
                  {list.items.length === 0 ? <TableEmpty message="Nothing to do here" colSpan={7} /> : null}
                  {list.items.map((p) => (
                    <tr key={p.id}>
                      <td className="khmer-safe px-4 py-3 font-medium">{p.company}<p className="font-mono text-xs font-normal text-muted-foreground">{p.doc_no}</p></td>
                      <td className="px-4 py-3"><button type="button" className="whitespace-nowrap font-mono text-primary hover:underline" onClick={() => void open(p.invoice_id)}>{p.invoice_no}</button></td>
                      <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">{money(p.currency, p.amount)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(p.invoice_currency, p.invoice_left)}</td>
                      <td className="khmer-safe px-4 py-3 text-xs">{tr(p.from_provider ? "Payment provider" : METHODS.find((m) => m.value === p.method)?.label || p.method)}<p className="break-all text-muted-foreground">{p.reference}</p></td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(p.created_at)}</td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-2">
                          {p.has_slip ? <Button size="sm" variant="secondary" onClick={() => void files.open(`/billing/payments/${p.id}/slip`)}>{tr("Transfer slip")}</Button> : null}
                          {manages ? <Button size="sm" onClick={() => { setBanner(null); setDecide({ ...p, value: Number(p.amount).toFixed(2), reason: "" }); }}>{tr("Decide")}</Button> : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </>
            ) : (
              <>
                <thead><tr><Th>Company</Th><Th>Invoice</Th><Th>Period</Th><Th>Due</Th><Th align="right">Total</Th><Th align="right">Left to pay</Th><Th>Status</Th></tr></thead>
                <tbody className="divide-y divide-border">
                  {list.items.length === 0 ? <TableEmpty message="No invoices" colSpan={7} /> : null}
                  {list.items.map((i) => (
                    <tr key={i.id} className="hover:bg-muted/40">
                      <td className="khmer-safe px-4 py-3 font-medium">{i.company}</td>
                      <td className="px-4 py-3"><button type="button" className="khmer-safe whitespace-nowrap font-mono text-primary hover:underline" onClick={() => void open(i.id)}>{i.doc_no || tr("Draft")}</button></td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">{day(i.period_start)} – {day(i.period_end, -1)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">{day(i.due_on)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(i.currency, i.total)}</td>
                      <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(i.currency, i.left)}</td>
                      <td className="px-4 py-3"><Badge tone={statusToTone(i.status)} dot>{trStatus(i.status)}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </>
            )}
          </table>
        </div>
        <PaginationBar page={page} pageSize={SIZE} total={list.total} onPageChange={setPage} />
      </Section>

      <Modal
        open={invoice !== null}
        onClose={() => setInvoice(null)}
        maxWidth="max-w-2xl"
        title={invoice?.doc_no || "Draft"}
        subtitle={invoice ? `${invoice.company} · ${trStatus(invoice.status)}` : ""}
        footer={
          invoice && !form ? (
            <>
              {invoice.issued_on ? <Button variant="ghost" onClick={() => void files.open(`/billing/invoices/${invoice.id}/pdf`)}><Download className="size-4" />PDF</Button> : null}
              {manages && ["draft", "issued"].includes(invoice.status) && !Number(invoice.amount_paid) ? <Button variant="ghost" onClick={() => setForm({ kind: "void", reason: "" })}>{tr("Void")}</Button> : null}
              {may("SUB", "C") && invoice.issued_on && invoice.status !== "voided" ? <Button variant="secondary" onClick={() => setForm({ kind: "credit", reason_code: "service_credit", net_amount: "", note: "" })}>{tr("Credit Note")}</Button> : null}
              {may("SUB", "C") && Number(invoice.left) > 0 ? <Button variant="secondary" onClick={() => setForm({ kind: "pay" })}>{tr("Enter Payment")}</Button> : null}
              {manages && invoice.status === "draft" ? <Button disabled={busy} onClick={() => void act("issue")}>{tr("Issue Now")}</Button> : null}
            </>
          ) : null
        }
      >
        {invoice ? (
          <div className="space-y-5">
            <Banner value={banner} />
            {!form ? (
              <InvoiceView invoice={invoice} onSlip={(id) => void files.open(`/billing/payments/${id}/slip`)} onCredit={(id) => void files.open(`/billing/credit-notes/${id}/pdf`)} />
            ) : form.kind === "pay" ? (
              <PaymentForm invoice={invoice} busy={busy} onSend={async (body) => (await run("/billing/payments", body, "POST", "The payment is entered. Confirm it under To Confirm.")) && setInvoice(null)} />
            ) : form.kind === "void" ? (
              <div className="space-y-4">
                <div><FieldLabel required>Reason</FieldLabel><Input value={form.reason} maxLength={300} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
                <Button variant="danger" disabled={busy || !form.reason.trim()} onClick={() => void act("void", { reason: form.reason })}>{tr("Void Invoice")}</Button>
              </div>
            ) : (
              <div className="space-y-4">
                <div><FieldLabel required>Reason</FieldLabel><Select value={form.reason_code} onChange={(reason_code) => setForm({ ...form, reason_code })} options={CREDIT_REASONS} /></div>
                <div><FieldLabel required>{`${tr("Amount without tax")} (${invoice.currency})`}</FieldLabel><Input inputMode="decimal" value={form.net_amount} onChange={(e) => setForm({ ...form, net_amount: e.target.value })} /></div>
                <div><FieldLabel required>Explanation, printed on the credit note</FieldLabel><Textarea rows={3} maxLength={300} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></div>
                <p className="khmer-safe text-xs text-muted-foreground">{tr("The tax is added at the rate of the invoice. Another billing officer must approve it.")}</p>
                <Button disabled={busy || !Number(form.net_amount) || !form.note.trim()} onClick={async () => (await run("/billing/credit-notes", { invoice_id: invoice.id, ...form }, "POST", "The credit note is prepared. Another person approves it.")) && setInvoice(null)}>{tr("Prepare Credit Note")}</Button>
              </div>
            )}
          </div>
        ) : null}
      </Modal>

      <Modal
        open={decide !== null}
        onClose={() => setDecide(null)}
        title={decide?.company || ""}
        subtitle={decide ? `${decide.invoice_no} · ${tr("Left to pay")} ${money(decide.invoice_currency, decide.invoice_left)}` : ""}
        footer={
          <>
            <Button variant="danger" disabled={busy || !decide?.reason.trim()} onClick={async () => (await run(`/billing/payments/${decide.id}/reject`, { row_version: decide.row_version, reason: decide.reason })) && setDecide(null)}>{tr("Reject")}</Button>
            <Button disabled={busy || !Number(decide?.value)} onClick={async () => (await run(`/billing/payments/${decide.id}/confirm`, { row_version: decide.row_version, amount: decide.value }, "POST", "The payment is confirmed.")) && setDecide(null)}>{tr("Confirm Payment")}</Button>
          </>
        }
      >
        {decide ? (
          <div className="space-y-4">
            <Banner value={banner} />
            {decide.note ? <p className="khmer-safe text-sm text-warning">{decide.note}</p> : null}
            <p className="khmer-safe text-sm">{tr("Look at the bank account first. Confirm only what has arrived.")}</p>
            <div><FieldLabel required>{`${tr("Arrived at the bank")} (${decide.invoice_currency})`}</FieldLabel><Input inputMode="decimal" value={decide.value} onChange={(e) => setDecide({ ...decide, value: e.target.value })} /></div>
            <div><FieldLabel>Reason, only to reject. The company reads it.</FieldLabel><Input value={decide.reason} maxLength={300} onChange={(e) => setDecide({ ...decide, reason: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>
      {files.viewer}
    </div>
  );
}
