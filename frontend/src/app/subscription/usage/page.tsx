"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Check, Gauge, Lock } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { UsageMeters } from "@/components/usage-meters";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, TableEmpty, Th } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { featureName, MODULE_NAMES } from "@/lib/plans";

export default function UsagePage() {
  const { user, can, tr, trStatus, locale } = useAuth();
  const [usage, setUsage] = useState<any | null>(null);
  const [extras, setExtras] = useState<any[]>([]);
  const [offered, setOffered] = useState<any[]>([]);
  const [buy, setBuy] = useState<any | null>(null);
  const [remove, setRemove] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const seesPlan = can("PLN");
  const seesExtras = can("SUB");

  const load = useCallback(async () => {
    try {
      if (seesPlan) setUsage((await apiFetch("/workspace/usage/summary")).data);
      if (seesExtras) {
        const res = await apiFetch("/billing/subscription-addons");
        setExtras(res.data);
        setOffered(res.meta.offered);
      }
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, [seesPlan, seesExtras]);
  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  const send = async (path: string, body: unknown, done: string) => {
    setBusy(true);
    setBanner(null);
    try {
      await apiFetch(path, { method: "POST", body: JSON.stringify(body) });
      setBanner({ tone: "success", text: done });
      await load();
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
      setBuy(null);
      setRemove(null);
    }
  };
  const nameOf = (a: any) => (locale === "km" && a.name_km ? a.name_km : a.name);
  const money = (currency: string, amount: number) => `${currency} ${amount.toFixed(2)}`;
  const limited = (code: string) => usage?.meters.find((m: any) => m.code === code)?.limit !== null;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Gauge}
        title="Plan & Usage"
        subtitle="What your plan includes and how much of it you use. Selling never stops because of a limit."
        badge={usage?.plan ? <Badge tone="primary">{usage.plan.code}</Badge> : null}
        action={
          can("PAD", "create") ? (
            <Link href="/help/tickets?new=plan" className="khmer-safe inline-flex min-h-9 items-center rounded-lg border border-primary bg-primary px-4 text-sm font-medium text-primary-foreground shadow-sm hover:bg-primary/90">{tr("Ask for a Larger Plan")}</Link>
          ) : null
        }
      />
      <Banner value={banner} />
      {usage ? (
        <>
          <Section title="Usage" description={`${tr("This period")}: ${usage.period_start} – ${usage.period_end}`}>
            <UsageMeters meters={usage.meters} />
          </Section>
          <Section title="Modules">
            <ul className="grid gap-x-6 gap-y-2.5 sm:grid-cols-2 lg:grid-cols-3">
              {usage.modules.map((m: any) => (
                <li key={m.code} className={`khmer-safe flex items-center gap-2 text-sm ${m.included ? "" : "text-muted-foreground"}`}>
                  {m.included ? <Check className="size-4 text-success" /> : <Lock className="size-4" />}
                  {tr(MODULE_NAMES[m.code].label)}
                  {m.included ? null : <span className="text-xs">({tr("not in your plan")})</span>}
                </li>
              ))}
            </ul>
          </Section>
        </>
      ) : null}

      {seesExtras ? (
        <Section title="Extras" description="Each line is one line on your next invoice. An extra counts at once." flush>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr>
                  <Th>Extra</Th>
                  <Th align="right">Quantity</Th>
                  <Th align="right">Price a month</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {extras.length === 0 ? <TableEmpty message="You have no extras" colSpan={4} /> : null}
                {extras.map((x) => (
                  <tr key={x.id}>
                    <td className="khmer-safe px-4 py-3 font-medium">{nameOf(x)}<p className="text-xs font-normal text-muted-foreground">{tr(featureName(x.feature_code))} +{x.adds}</p></td>
                    <td className="px-4 py-3 text-right tabular-nums">{x.quantity}</td>
                    <td className="px-4 py-3 text-right tabular-nums">{money(x.currency, Number(x.monthly_total))}</td>
                    <td className="px-4 py-3 text-right">{can("SUB", "manage") ? <Button size="sm" variant="ghost" onClick={() => setRemove(x)}>{tr("Remove")}</Button> : null}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {can("SUB", "create") && offered.some((a) => limited(a.feature_code)) ? (
            <ul className="grid gap-3 border-t border-border p-4 sm:grid-cols-2">
              {offered.filter((a) => limited(a.feature_code)).map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-3 rounded-xl border border-border p-4">
                  <div>
                    <p className="khmer-safe text-sm font-medium">{nameOf(a)}</p>
                    <p className="khmer-safe text-xs text-muted-foreground">{money(a.currency, Number(a.monthly_price))} {tr("a month")}</p>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => setBuy({ ...a, quantity: "1" })}>{tr("Add")}</Button>
                </li>
              ))}
            </ul>
          ) : null}
        </Section>
      ) : null}
      {usage && !seesExtras ? <p className="khmer-safe text-sm text-muted-foreground">{trStatus(usage.status)}</p> : null}

      <Modal
        open={buy !== null}
        onClose={() => setBuy(null)}
        title="Add Extra"
        subtitle={buy ? nameOf(buy) : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setBuy(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy || !/^[1-9]\d?$/.test(buy?.quantity || "")} onClick={() => void send("/billing/subscription-addons", { addon_id: buy.id, quantity: Number(buy.quantity), monthly_price: buy.monthly_price }, "The extra is added and counts now.")}>{tr("Add and Pay Monthly")}</Button>
          </>
        }
      >
        {buy ? (
          <div className="space-y-4">
            <div><FieldLabel required>Quantity</FieldLabel><Input inputMode="numeric" value={buy.quantity} maxLength={2} onChange={(e) => setBuy({ ...buy, quantity: e.target.value })} /></div>
            <p className="khmer-safe text-sm">{tr("On your next invoice")}: <strong className="tabular-nums">{money(buy.currency, Number(buy.monthly_price) * (Number(buy.quantity) || 0))}</strong> {tr("a month")}</p>
          </div>
        ) : null}
      </Modal>
      <Modal
        open={remove !== null}
        onClose={() => setRemove(null)}
        title="Remove Extra"
        subtitle="The limit goes down at once. Nothing is deleted, but what is above the limit can then only be viewed or retired."
        footer={
          <>
            <Button variant="ghost" onClick={() => setRemove(null)}>{tr("Cancel")}</Button>
            <Button variant="danger" disabled={busy} onClick={() => void send(`/billing/subscription-addons/${remove.id}/cancel`, {}, "The extra is removed.")}>{tr("Remove")}</Button>
          </>
        }
      >
        <p className="khmer-safe text-sm font-medium">{remove ? nameOf(remove) : ""}</p>
      </Modal>
    </div>
  );
}
