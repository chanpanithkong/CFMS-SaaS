"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CreditCard } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { AmountTable } from "@/components/invoice-parts";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, Select, statusToTone, TableEmpty, Th } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { CYCLES, day, METHODS, money } from "@/lib/billing";
import { moment } from "@/lib/moment";
import { LIMIT_NAMES } from "@/lib/plans";

const EVENTS: Record<string, { label: string }> = {
  SUBSCRIPTION_ORDERED: { label: "Plan ordered" }, SUBSCRIPTION_CHANGED: { label: "Plan changed" }, SUBSCRIPTION_CANCELLED: { label: "Cancelled" }, SUBSCRIPTION_RESUMED: { label: "Resumed" },
  SUBSCRIPTION_TRIAL_EXTENDED: { label: "Trial extended" }, SUBSCRIPTION_PAYMENT_SENT: { label: "Payment sent" },
};

export default function SubscriptionPage() {
  const { user, can, tr, trStatus } = useAuth();
  const [sub, setSub] = useState<any | null>(null);
  const [profile, setProfile] = useState<any | null>(null);
  const [edit, setEdit] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [cycle, setCycle] = useState("monthly");
  const [outlets, setOutlets] = useState("1");
  const [choice, setChoice] = useState<any | null>(null);
  const [leave, setLeave] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const manages = can("SUB", "manage");

  const load = useCallback(async () => {
    const one = (await apiFetch("/billing/subscriptions")).data[0];
    const [details, events] = await Promise.all([apiFetch("/billing/profiles"), one ? apiFetch(`/billing/subscriptions/${one.id}/history`) : { data: [] }]);
    setSub(one);
    setProfile(details.data[0]);
    setHistory(events.data);
    if (one) {
      setCycle(one.pending?.billing_cycle || one.billing_cycle);
      setOutlets(String(one.pending?.outlets || Math.max(one.outlets, one.open_outlets)));
    }
  }, []);
  useEffect(() => {
    if (user) load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [user, load]);

  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    setBanner(null);
    try {
      await work();
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };
  const look = (code: string) => attempt(async () => setChoice((await apiFetch(`/billing/subscriptions/${sub.id}/preview?${new URLSearchParams({ plan_code: code, billing_cycle: cycle, outlets })}`)).data));
  const act = (action: string, body: Record<string, unknown>, done: string) =>
    attempt(async () => {
      setChoice(null);
      setLeave(null);
      await apiFetch(`/billing/subscriptions/${sub.id}/${action}`, { method: "POST", body: JSON.stringify({ ...body, row_version: sub.row_version }) });
      await load();
      setBanner({ tone: "success", text: done });
    });
  const saveProfile = () =>
    attempt(async () => {
      await apiFetch(`/billing/profiles/${edit.id}`, { method: "PATCH", body: JSON.stringify(edit) });
      setEdit(null);
      await load();
      setBanner({ tone: "success", text: "The billing details are saved. They count for the next invoice." });
    });

  if (!sub) return <Banner value={banner} />;
  const first = ["trialing", "expired"].includes(sub.status);
  const facts = [
    { label: "Plan", value: sub.plan_code },
    { label: "You pay", value: first ? "—" : tr(CYCLES.find((c) => c.value === sub.billing_cycle)!.label) },
    { label: "Outlets paid for", value: first ? "—" : sub.outlets },
    first
      ? { label: "Trial ends", value: moment(sub.trial_ends_at) }
      : { label: "This period", value: `${day(sub.period_start)} – ${day(sub.period_end, -1)}` },
    { label: "Next invoice", value: sub.next_invoice ? `${money(sub.next_invoice.currency, sub.next_invoice.total)} · ${day(sub.next_invoice.date)}` : "—" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        icon={CreditCard}
        title="Subscription"
        subtitle="Your plan, what it costs and when you pay next"
        badge={<Badge tone={statusToTone(sub.status)} dot>{trStatus(sub.status)}</Badge>}
        action={
          <>
            <Link href="/subscription/invoices" className="khmer-safe inline-flex min-h-9 items-center rounded-lg border border-border bg-card px-4 text-sm font-medium shadow-sm hover:bg-accent">{tr("Invoices")}</Link>
            {manages && sub.status === "cancelling" ? <Button disabled={busy} onClick={() => void act("resume", {}, "The subscription goes on.")}>{tr("Resume")}</Button> : null}
          </>
        }
      />
      {choice || edit || leave !== null ? null : <Banner value={banner} />}

      <Section title="Now">
        <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-5">
          {facts.map((f) => (
            <div key={f.label}>
              <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
              <dd className="khmer-safe font-medium tabular-nums">{f.value}</dd>
            </div>
          ))}
        </dl>
        {sub.pending ? (
          <p className="khmer-safe mt-4 rounded-lg border border-info/25 bg-info-soft px-3 py-2 text-sm text-info">
            {tr("Planned from")} {day(sub.pending.from)}: {sub.pending.plan_code} · {tr(CYCLES.find((c) => c.value === sub.pending.billing_cycle)!.label)} · {sub.pending.outlets} {tr("outlets")}
          </p>
        ) : null}
      </Section>

      {["trialing", "expired", "active"].includes(sub.status) ? (
        <Section title={first ? "Choose a Plan" : "Change the Plan"} description="You see the exact price before you confirm. A larger plan counts at once, a smaller one from the next period.">
          <div className="mb-5 grid max-w-xl gap-4 sm:grid-cols-2">
            <div><FieldLabel>You pay</FieldLabel><Select value={cycle} onChange={setCycle} options={CYCLES} /></div>
            <div><FieldLabel>How many outlets?</FieldLabel><Input inputMode="numeric" maxLength={4} value={outlets} onChange={(e) => setOutlets(e.target.value)} /></div>
          </div>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {sub.offers.map((p: any) => (
              <li key={p.code} className={`flex flex-col rounded-xl border p-4 ${p.code === sub.plan_code && !first ? "border-primary bg-accent/30" : "border-border"}`}>
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-semibold">{p.code}</h3>
                  {p.code === sub.plan_code && !first ? <Badge tone="primary">{tr("Your plan")}</Badge> : null}
                </div>
                <p className="khmer-safe mt-1 text-sm">
                  {p.by_quotation ? tr("Price by agreement") : <><strong className="text-lg tabular-nums">{money(p.currency, cycle === "monthly" ? p.monthly_price : p.annual_price)}</strong> {tr(cycle === "monthly" ? "a month" : "a year")}</>}
                </p>
                <ul className="khmer-safe mb-4 mt-3 flex-1 space-y-1 text-xs text-muted-foreground">
                  {p.by_quotation ? null : <li>{tr("Outlets included")}: {p.included_outlets}</li>}
                  {!p.by_quotation && Number(p.extra_outlet_price) ? <li>{money(p.currency, p.extra_outlet_price)} {tr("a month for each other outlet")}</li> : null}
                  {["max_outlets", "max_terminals", "max_users"].map((code) => <li key={code}>{tr(LIMIT_NAMES[code].label)}: {p.limits[code] ?? tr("no limit")}</li>)}
                </ul>
                {p.by_quotation ? (
                  <Link href="/help/tickets?new=plan" className="khmer-safe text-sm font-medium text-primary hover:underline">{tr("Ask for an Offer")}</Link>
                ) : manages ? (
                  <Button size="sm" variant="secondary" disabled={busy || !/^[1-9]\d{0,3}$/.test(outlets)} onClick={() => void look(p.code)}>{tr("Show Price")}</Button>
                ) : null}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      <Section title="Billing Details" description="They are printed on the next invoice." actions={can("SUB", "update") ? <Button size="sm" variant="secondary" onClick={() => setEdit({ ...profile })}>{tr("Edit")}</Button> : null}>
        {profile ? (
          <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Name on the invoice", value: profile.billing_name },
              { label: "Email Address", value: profile.billing_email },
              { label: "Tax number", value: profile.tax_id || "—" },
              { label: "You pay by", value: tr(METHODS.find((m) => m.value === profile.preferred_method)?.label || "—") },
            ].map((f) => (
              <div key={f.label}>
                <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
                <dd className="khmer-safe break-words font-medium">{f.value}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </Section>

      <Section title="History" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>When</Th><Th>Change</Th><Th>By</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {history.length === 0 ? <TableEmpty message="No changes yet" colSpan={3} /> : null}
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(h.at)}</td>
                  <td className="khmer-safe px-4 py-3">
                    {tr(EVENTS[h.action_code]?.label || h.action_code)}
                    {h.detail?.to ? <span className="text-xs text-muted-foreground"> · {h.detail.to} · {h.detail.outlets} {tr("outlets")}{h.detail.invoice ? ` · ${h.detail.invoice}` : ""}</span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs">{h.by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      {manages && sub.status === "active" ? <Button variant="ghost" onClick={() => setLeave("")}>{tr("Cancel Subscription")}</Button> : null}

      <Modal
        open={choice !== null}
        onClose={() => setChoice(null)}
        title={choice ? `${choice.plan_code} · ${choice.outlets} ${tr("outlets")}` : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setChoice(null)}>{tr("Back")}</Button>
            {choice?.kind === "keep" && !sub.pending ? null : (
              <Button disabled={busy} onClick={() => void act(first ? "activate" : "change-plan", { plan_code: choice.plan_code, billing_cycle: choice.billing_cycle, outlets: choice.outlets, total: choice.charge.total }, first ? "Your order is placed. Pay the invoice to start the plan." : "The change is saved.")}>
                {tr(choice?.kind === "keep" ? "Keep This Plan" : Number(choice?.charge.total) ? "Order and Get Invoice" : "Confirm")}
              </Button>
            )}
          </>
        }
      >
        {choice ? (
          <div className="space-y-4">
            <p className="khmer-safe text-sm">
              {tr(
                {
                  subscribe: "The plan starts when the invoice is paid. Your trial days are not lost.", upgrade: "The larger plan counts at once. You pay the difference for the days that are left.",
                  scheduled: "The change counts from the next period. Until then nothing changes, and there is no refund.", keep: "This is your present plan.",
                }[choice.kind as string] || ""
              )}{" "}
              {choice.kind === "keep" ? null : <strong>{tr("From")} {day(choice.effective_on)}</strong>}
            </p>
            {Number(choice.charge.total) ? (
              <div><h4 className="khmer-safe mb-1 text-sm font-semibold">{tr("To pay now")}</h4><AmountTable amounts={choice.charge} currency={choice.currency} /></div>
            ) : null}
            {choice.kind === "subscribe" ? null : (
              <p className="khmer-safe text-sm">{tr("Every later period")}: <strong className="tabular-nums">{money(choice.currency, choice.per_period.total)}</strong> {tr("with tax")}</p>
            )}
          </div>
        ) : null}
      </Modal>
      <Modal
        open={leave !== null}
        onClose={() => setLeave(null)}
        title="Cancel Subscription"
        subtitle={`${tr("Everything works until the end of the paid period")}: ${day(sub.period_end, -1)}. ${tr("After that your data stays for 30 days.")}`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setLeave(null)}>{tr("Back")}</Button>
            <Button variant="danger" disabled={busy} onClick={() => void act("cancel", { reason: leave }, "The subscription ends with the period. You can resume it until then.")}>{tr("Cancel Subscription")}</Button>
          </>
        }
      >
        <FieldLabel>Why do you leave?</FieldLabel>
        <Input value={leave || ""} maxLength={300} onChange={(e) => setLeave(e.target.value)} />
      </Modal>
      <Modal
        open={edit !== null}
        onClose={() => setEdit(null)}
        title="Billing Details"
        footer={
          <>
            <Button variant="ghost" onClick={() => setEdit(null)}>{tr("Back")}</Button>
            <Button disabled={busy} onClick={() => void saveProfile()}>{tr("Save")}</Button>
          </>
        }
      >
        {edit ? (
          <div className="space-y-4">
            <Banner value={banner} />
            <div><FieldLabel required>Name on the invoice</FieldLabel><Input value={edit.billing_name} maxLength={200} onChange={(e) => setEdit({ ...edit, billing_name: e.target.value })} /></div>
            <div><FieldLabel required>Email Address</FieldLabel><Input type="email" value={edit.billing_email} maxLength={254} onChange={(e) => setEdit({ ...edit, billing_email: e.target.value })} /></div>
            <div><FieldLabel>Tax number</FieldLabel><Input value={edit.tax_id} maxLength={64} onChange={(e) => setEdit({ ...edit, tax_id: e.target.value })} /></div>
            <div><FieldLabel>You pay by</FieldLabel><Select value={edit.preferred_method} onChange={(preferred_method) => setEdit({ ...edit, preferred_method })} options={METHODS} /></div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
