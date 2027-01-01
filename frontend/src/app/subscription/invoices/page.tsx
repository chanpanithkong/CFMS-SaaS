"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, ReceiptText } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { useFileViewer } from "@/components/file-viewer";
import { InvoiceView, PaymentForm } from "@/components/invoice-parts";
import { Badge, Button, Modal, PageHeader, Section, statusToTone, TableEmpty, Th } from "@/components/ui";
import { apiFetch, fetchFile } from "@/lib/api";
import { day, money } from "@/lib/billing";

export default function InvoicesPage() {
  const { user, can, tr, trStatus } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [howToPay, setHowToPay] = useState("");
  const [invoice, setInvoice] = useState<any | null>(null);
  const [paying, setPaying] = useState(false);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const files = useFileViewer(fetchFile, (text) => setBanner({ tone: "danger", text }));

  const load = useCallback(async () => {
    const [invoices, details] = await Promise.all([apiFetch("/billing/invoices"), apiFetch("/billing/profiles")]);
    setRows(invoices.data);
    setHowToPay(details.meta.payment_instructions);
  }, []);
  useEffect(() => {
    if (user) load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [user, load]);

  const open = async (id: string, pay = false) => {
    try {
      setBanner(null);
      setInvoice((await apiFetch(`/billing/invoices/${id}`)).data);
      setPaying(pay);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const send = async (form: FormData) => {
    setBusy(true);
    setBanner(null);
    try {
      await apiFetch("/billing/payments", { method: "POST", body: form });
      setInvoice(null);
      await load();
      setBanner({ tone: "success", text: "Thank you. We compare it with our bank account and confirm it; you get a message here." });
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };
  const mayPay = (i: any) => can("SUB", "create") && Number(i.left) > 0;

  return (
    <div className="space-y-6">
      <PageHeader icon={ReceiptText} title="Invoices" subtitle="What your company pays for this system" />
      {invoice ? null : <Banner value={banner} />}
      <Section title="Invoices" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr><Th>Invoice</Th><Th>Period</Th><Th align="right">Total</Th><Th align="right">Left to pay</Th><Th align="right">Actions</Th></tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No invoices yet" colSpan={5} /> : null}
              {rows.map((i) => (
                <tr key={i.id} className="hover:bg-muted/40">
                  <td className="px-4 py-3"><button type="button" onClick={() => void open(i.id)} className="mb-1 block whitespace-nowrap font-mono text-sm font-medium text-primary hover:underline">{i.doc_no}</button><Badge tone={statusToTone(i.status)} dot>{trStatus(i.status)}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{day(i.period_start)} – {day(i.period_end, -1)}<p className="khmer-safe mt-1 text-muted-foreground">{tr("Due")} {day(i.due_on)}</p></td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(i.currency, i.total)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">{money(i.currency, i.left)}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {mayPay(i) ? <Button size="sm" onClick={() => void open(i.id, true)}>{tr("Pay")}</Button> : null}
                      <Button size="sm" variant="ghost" aria-label={`${tr("Download")} ${i.doc_no}`} onClick={() => void files.open(`/billing/invoices/${i.id}/pdf`)}><Download className="size-4" /></Button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={invoice !== null}
        onClose={() => setInvoice(null)}
        maxWidth="max-w-2xl"
        title={invoice?.doc_no || ""}
        subtitle={invoice ? trStatus(invoice.status) : ""}
        footer={
          paying ? null : (
            <>
              <Button variant="secondary" onClick={() => void files.open(`/billing/invoices/${invoice.id}/pdf`)}><Download className="size-4" />PDF</Button>
              {invoice && mayPay(invoice) ? <Button onClick={() => setPaying(true)}>{tr("Pay")}</Button> : null}
            </>
          )
        }
      >
        {invoice ? (
          <div className="space-y-5">
            <Banner value={banner} />
            {paying ? (
              <>
                <div className="rounded-lg border border-border bg-muted/40 p-4 text-sm">
                  <p className="khmer-safe font-semibold">{tr("How to pay")}</p>
                  <p className="khmer-safe mt-1 whitespace-pre-wrap">{howToPay || tr("Ask us for the bank account with a ticket.")}</p>
                  <p className="khmer-safe mt-2">{tr("Write this number on the transfer")}: <strong className="font-mono">{invoice.doc_no}</strong></p>
                </div>
                <PaymentForm invoice={invoice} busy={busy} onSend={(form) => void send(form)} />
              </>
            ) : (
              <InvoiceView invoice={invoice} onSlip={(id) => void files.open(`/billing/payments/${id}/slip`)} onCredit={(id) => void files.open(`/billing/credit-notes/${id}/pdf`)} />
            )}
          </div>
        ) : null}
      </Modal>
      {files.viewer}
    </div>
  );
}
