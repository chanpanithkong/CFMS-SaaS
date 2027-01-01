"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { AmountTable } from "@/components/invoice-parts";
import { platformFetch, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, Section, Select, statusToTone } from "@/components/ui";
import { CYCLES, day, money } from "@/lib/billing";

/** The contract of one company: what a billing officer can change after an agreement with the client. */
export function CompanySubscription({ tenantId, onChange }: { tenantId: string; onChange: () => Promise<void> }) {
  const { tr, trStatus } = useAuth();
  const { may } = usePlatform();
  const [sub, setSub] = useState<any | null>(null);
  const [plans, setPlans] = useState<any[]>([]);
  const [form, setForm] = useState<any | null>(null);
  const [price, setPrice] = useState<any | null>(null);
  const url = `/billing/subscriptions/${tenantId}`;
  const load = useCallback(async () => setSub((await platformFetch(url)).data), [url]);
  const { banner, setBanner, busy, run } = useAction(async () => {
    await load();
    await onChange();
  });
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
    platformFetch("/plans?offered=true").then((res) => setPlans(res.data)).catch(() => {});
  }, [load, setBanner]);
  if (!sub) return <Banner value={banner} />;

  const open = (kind: string) => {
    setBanner(null);
    setPrice(null);
    setForm({ kind, reason: "", days: "7", plan_code: sub.plan_code, billing_cycle: sub.billing_cycle, outlets: String(Math.max(sub.outlets, sub.open_outlets)), description: "", quantity: "1", unit_price: "" });
  };
  const look = async () => {
    try {
      setBanner(null);
      setPrice((await platformFetch(`${url}/preview?${new URLSearchParams({ plan_code: form.plan_code, billing_cycle: form.billing_cycle, outlets: form.outlets })}`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const send = async () => {
    const done =
      form.kind === "invoice"
        ? await run("/billing/invoices", { tenant_id: tenantId, lines: [{ description: form.description, quantity: form.quantity, unit_price: form.unit_price }] }, "POST", "The draft is under Invoices & Payments.")
        : await run(`${url}/${form.kind}`, { row_version: sub.row_version, reason: form.reason, ...(form.kind === "new-trial" ? { days: form.days } : { plan_code: form.plan_code, billing_cycle: form.billing_cycle, outlets: form.outlets }) });
    if (done) setForm(null);
  };
  const change = (values: Record<string, string>) => { setPrice(null); setForm({ ...form, ...values }); };
  const trial = ["trialing", "expired"].includes(sub.status);
  const ready = form && (form.kind === "invoice" ? form.description.trim() && Number(form.quantity) && Number(form.unit_price) : form.reason.trim() && (form.kind === "new-trial" || price));
  const titles: Record<string, string> = { "change-plan": "Change the Plan", "new-trial": "Another Trial", invoice: "Invoice by Hand" };

  return (
    <Section
      title="Subscription"
      actions={
        <>
          {may("SUB", "M") && trial ? <Button size="sm" variant="secondary" onClick={() => open("new-trial")}>{tr("Another Trial")}</Button> : null}
          {may("SUB", "M") && (trial || sub.status === "active") ? <Button size="sm" variant="secondary" onClick={() => open("change-plan")}>{tr("Change the Plan")}</Button> : null}
          {may("SUB", "C") ? <Button size="sm" variant="secondary" onClick={() => open("invoice")}>{tr("Invoice by Hand")}</Button> : null}
        </>
      }
    >
      {form ? null : <Banner value={banner} />}
      <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Status")}</dt><dd><Badge tone={statusToTone(sub.status)} dot>{trStatus(sub.status)}</Badge></dd></div>
        <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Outlets")}</dt><dd className="font-medium">{sub.outlets}</dd></div>
        <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("This period")}</dt><dd className="font-medium">{day(sub.period_start)} – {day(sub.period_end, -1)}</dd></div>
        <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Next invoice")}</dt><dd className="font-medium tabular-nums">{sub.next_invoice ? `${money(sub.next_invoice.currency, sub.next_invoice.total)} · ${day(sub.next_invoice.date)}` : "—"}</dd></div>
      </dl>
      <Modal
        open={form !== null}
        onClose={() => setForm(null)}
        title={form ? titles[form.kind] : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setForm(null)}>{tr("Cancel")}</Button>
            {form?.kind === "change-plan" && !price ? <Button variant="secondary" onClick={() => void look()}>{tr("Show Price")}</Button> : null}
            <Button disabled={busy || !ready} onClick={() => void send()}>{tr("Confirm")}</Button>
          </>
        }
      >
        {form ? (
          <div className="space-y-4">
            <Banner value={banner} />
            {form.kind === "change-plan" ? (
              <>
                <div><FieldLabel required>Plan</FieldLabel><Select value={form.plan_code} onChange={(plan_code) => change({ plan_code })} options={plans.map((p) => ({ value: p.code, label: p.code }))} /></div>
                <div><FieldLabel required>Paid</FieldLabel><Select value={form.billing_cycle} onChange={(billing_cycle) => change({ billing_cycle })} options={CYCLES} /></div>
                <div><FieldLabel required>Outlets</FieldLabel><Input inputMode="numeric" value={form.outlets} maxLength={4} onChange={(e) => change({ outlets: e.target.value })} /></div>
                {price ? (
                  <div className="rounded-lg border border-border p-3">
                    <p className="khmer-safe mb-2 text-sm font-medium">{tr("From")} {day(price.effective_on)}</p>
                    <AmountTable amounts={Number(price.charge.total) ? price.charge : price.per_period} currency={price.currency} />
                  </div>
                ) : null}
              </>
            ) : null}
            {form.kind === "new-trial" ? <div><FieldLabel required>More days (1 to 14)</FieldLabel><Input inputMode="numeric" value={form.days} maxLength={2} onChange={(e) => change({ days: e.target.value })} /></div> : null}
            {form.kind === "invoice" ? (
              <>
                <div><FieldLabel required>What is it for?</FieldLabel><Input value={form.description} maxLength={200} onChange={(e) => change({ description: e.target.value })} /></div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div><FieldLabel required>Quantity</FieldLabel><Input inputMode="decimal" value={form.quantity} onChange={(e) => change({ quantity: e.target.value })} /></div>
                  <div><FieldLabel required>Price without tax</FieldLabel><Input inputMode="decimal" value={form.unit_price} onChange={(e) => change({ unit_price: e.target.value })} /></div>
                </div>
              </>
            ) : (
              <div><FieldLabel required>Reason</FieldLabel><Input value={form.reason} maxLength={300} onChange={(e) => setForm({ ...form, reason: e.target.value })} /></div>
            )}
          </div>
        ) : null}
      </Modal>
    </Section>
  );
}
