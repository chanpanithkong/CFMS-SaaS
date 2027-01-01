"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Layers, Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { platformFetch, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, PillToggle, Section, Select, TableEmpty, Th } from "@/components/ui";
import { featureName, LIMIT_NAMES } from "@/lib/plans";

const TONES: Record<string, "success" | "info" | "neutral" | "warning" | "danger"> = { published: "success", draft: "info", retired: "neutral", approved: "success", proposed: "warning", revoked: "danger", ended: "neutral" };
const price = (row: any, field = "monthly_price") => `${row.currency} ${Number(row[field]).toFixed(2)}`;

export default function PlansPage() {
  const { tr, trStatus } = useAuth();
  const { me, may } = usePlatform();
  const [plans, setPlans] = useState<any[]>([]);
  const [known, setKnown] = useState<any>({ selling: [], optional: [], options: [], later: [], numbers: [] });
  const [addons, setAddons] = useState<any[]>([]);
  const [exceptions, setExceptions] = useState<any[]>([]);
  const [plan, setPlan] = useState<any | null>(null);
  const [addon, setAddon] = useState<any | null>(null);

  const load = useCallback(async () => {
    const [p, a, e] = await Promise.all([platformFetch("/plans"), platformFetch("/addons"), platformFetch("/entitlement-overrides")]);
    setPlans(p.data);
    setKnown(p.meta);
    setAddons(a.data);
    setExceptions(e.data);
  }, []);
  const { banner, setBanner, busy, run } = useAction(load);
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [load, setBanner]);

  const open = (row: any) => setPlan({ ...row, features: { ...row.features } });
  const editable = plan && (plan.isNew || plan.status === "draft") && may("PLN", "U");
  const savePlan = async (publish: boolean) => {
    const body = {
      code: plan.code, row_version: plan.row_version, monthly_price: plan.monthly_price, annual_price: plan.annual_price, extra_outlet_price: plan.extra_outlet_price,
      included_outlets: plan.included_outlets, features: plan.features,
    };
    const saved = plan.isNew ? await run("/plans", body) : await run(`/plans/${plan.id}`, body, "PATCH");
    if (!saved) return;
    if (publish && !(await run(`/plans/${saved.id}/publish`, { row_version: saved.row_version }, "POST", "The plan is published. New clients get this version."))) return open(saved);
    setPlan(null);
  };
  const nextVersion = async (code: string) => {
    const draft = await run("/plans", { code }, "POST", "The draft is ready. Change it and publish it.");
    if (draft) open(draft);
  };
  const set = (field: string, value: unknown) => setPlan({ ...plan, [field]: value });
  const setFeature = (code: string, value: unknown) => setPlan({ ...plan, features: { ...plan.features, [code]: value } });

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Layers}
        title="Plans & Extras"
        subtitle="A published version never changes. Clients keep the version and the price they signed for."
        action={
          may("PLN", "C") ? (
            <Button onClick={() => setPlan({ isNew: true, code: "", version: 1, currency: "USD", monthly_price: "0", annual_price: "0", extra_outlet_price: "0", included_outlets: 1, features: Object.fromEntries(known.selling.map((m: string) => [`module.${m}`, true])) })}>
              <Plus className="size-4" />
              {tr("New Plan")}
            </Button>
          ) : null
        }
      />
      <Banner value={banner} />

      <Section title="Plans" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Plan</Th>
                <Th>Status</Th>
                <Th align="right">Price a month</Th>
                <Th align="right">Included outlets</Th>
                <Th align="right">Extra outlet</Th>
                <Th align="right">Clients</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {plans.length === 0 ? <TableEmpty colSpan={7} /> : null}
              {plans.map((p) => (
                <tr key={p.id}>
                  <td className="px-4 py-3">
                    <button type="button" onClick={() => open(p)} className="font-medium text-primary hover:underline">{p.code} · {tr("Version")} {p.version}</button>
                  </td>
                  <td className="px-4 py-3"><Badge tone={TONES[p.status]} dot>{trStatus(p.status)}</Badge></td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(p.monthly_price) ? price(p) : tr("By quotation")}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.included_outlets}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(p.extra_outlet_price) ? price(p, "extra_outlet_price") : "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{p.clients}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {p.status === "published" && may("PLN", "C") && !plans.some((x) => x.code === p.code && (x.status === "draft" || x.version > p.version)) ? (
                        <Button size="sm" variant="secondary" disabled={busy} onClick={() => void nextVersion(p.code)}>{tr("New Version")}</Button>
                      ) : null}
                      {p.status === "published" && may("PLN", "M") ? (
                        <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/plans/${p.id}/retire`, { row_version: p.row_version })}>{tr("Retire")}</Button>
                      ) : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section
        title="Extras"
        description="An owner adds these without asking. They count at once."
        flush
        actions={may("PLN", "C") ? <Button size="sm" variant="secondary" onClick={() => setAddon({ code: "", name: "", name_km: "", monthly_price: "", feature_code: "max_terminals", quantity_step: 1 })}>{tr("New Extra")}</Button> : null}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Extra</Th>
                <Th>Raises</Th>
                <Th align="right">Price a month</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {addons.length === 0 ? <TableEmpty colSpan={4} /> : null}
              {addons.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium">{a.name}</p>
                    <p className="khmer-safe text-xs text-muted-foreground">{a.name_km || "—"} · <span className="font-mono">{a.code}</span></p>
                  </td>
                  <td className="khmer-safe px-4 py-3">{tr(featureName(a.feature_code))} +{a.quantity_step}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{price(a)}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {a.retired_at ? <Badge>{trStatus("retired")}</Badge> : null}
                      {!a.retired_at && may("PLN", "U") ? <Button size="sm" variant="secondary" onClick={() => setAddon({ ...a })}>{tr("Edit")}</Button> : null}
                      {!a.retired_at && may("PLN", "M") ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/addons/${a.id}/retire`, { row_version: a.row_version })}>{tr("Retire")}</Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Exceptions" description="One person proposes, another one approves, and it ends by itself. Propose one on the page of the company." flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Company</Th>
                <Th>Limit</Th>
                <Th>Ends on</Th>
                <Th>Reason</Th>
                <Th>Proposed by</Th>
                <Th>Status</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {exceptions.length === 0 ? <TableEmpty colSpan={7} /> : null}
              {exceptions.map((x) => (
                <tr key={x.id}>
                  <td className="khmer-safe px-4 py-3 font-medium">{x.company}</td>
                  <td className="khmer-safe px-4 py-3">{tr(featureName(x.feature_code))}: {x.limit_value}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{x.ends_on}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{x.reason}</td>
                  <td className="px-4 py-3 text-xs">{x.proposed_by}{x.approved_by ? ` → ${x.approved_by}` : ""}</td>
                  <td className="px-4 py-3"><Badge tone={TONES[x.status]} dot>{trStatus(x.status)}</Badge></td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {x.status === "proposed" && may("PLN", "M") && x.proposed_by_id !== me.id ? <Button size="sm" variant="success" disabled={busy} onClick={() => void run(`/entitlement-overrides/${x.id}/approve`, { row_version: x.row_version })}>{tr("Approve")}</Button> : null}
                      {["proposed", "approved"].includes(x.status) && may("PLN", "M") ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/entitlement-overrides/${x.id}/revoke`, { row_version: x.row_version })}>{tr("Revoke")}</Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={plan !== null}
        onClose={() => setPlan(null)}
        maxWidth="max-w-3xl"
        title={plan?.isNew ? "New Plan" : `${plan?.code} · ${tr("Version")} ${plan?.version}`}
        subtitle={editable ? "Empty limit = no limit" : "This version is fixed."}
        footer={
          <>
            <Button variant="ghost" onClick={() => setPlan(null)}>{tr("Close")}</Button>
            {editable ? <Button variant="secondary" disabled={busy} onClick={() => void savePlan(false)}>{tr("Save Draft")}</Button> : null}
            {editable && may("PLN", "M") ? <Button disabled={busy} onClick={() => void savePlan(true)}>{tr("Publish")}</Button> : null}
          </>
        }
      >
        {plan ? (
          <fieldset disabled={!editable} className="space-y-5">
            {banner?.tone === "danger" ? <Banner value={banner} /> : null}
            <div className="grid gap-4 sm:grid-cols-3">
              {plan.isNew ? <div><FieldLabel required>Code</FieldLabel><Input value={plan.code} maxLength={24} onChange={(e) => set("code", e.target.value.toUpperCase())} /></div> : null}
              <div><FieldLabel>Price a month</FieldLabel><Input inputMode="decimal" value={plan.monthly_price} onChange={(e) => set("monthly_price", e.target.value)} /></div>
              <div><FieldLabel>Price a year</FieldLabel><Input inputMode="decimal" value={plan.annual_price} onChange={(e) => set("annual_price", e.target.value)} /></div>
              <div><FieldLabel>Included outlets</FieldLabel><Input inputMode="numeric" value={plan.included_outlets} onChange={(e) => set("included_outlets", e.target.value)} /></div>
              <div><FieldLabel>Extra outlet</FieldLabel><Input inputMode="decimal" value={plan.extra_outlet_price} onChange={(e) => set("extra_outlet_price", e.target.value)} /></div>
            </div>
            <div>
              <h3 className="khmer-safe mb-2 text-sm font-semibold">{tr("Limits")}</h3>
              <div className="grid gap-4 sm:grid-cols-3">
                {known.numbers.map((code: string) => {
                  const on = code in plan.features;
                  return (
                    <div key={code}>
                      <FieldLabel>{featureName(code)}</FieldLabel>
                      <Input inputMode="numeric" value={on ? plan.features[code] ?? "" : ""} placeholder={on ? "No limit" : "Not set"} onChange={(e) => setFeature(code, e.target.value)} />
                    </div>
                  );
                })}
              </div>
              <p className="khmer-safe mt-2 text-xs text-muted-foreground">{tr("A number per outlet is used only when the number for the whole company is not set.")}</p>
            </div>
            <div>
              <h3 className="khmer-safe mb-2 text-sm font-semibold">{tr("Modules")}</h3>
              <p className="khmer-safe mb-3 text-xs text-muted-foreground">{tr("Every plan can sell: menu, orders, kitchen, payments and shifts are always included.")}</p>
              <div className="grid gap-3 sm:grid-cols-2">
                {[...known.optional.map((m: string) => `module.${m}`), ...known.options, ...known.later].map((code: string) => (
                  <PillToggle key={code} checked={Boolean(plan.features[code])} onChange={(v) => editable && setFeature(code, v)} label={featureName(code)} description={known.later.includes(code) ? "Comes in a later phase" : undefined} />
                ))}
              </div>
            </div>
          </fieldset>
        ) : null}
      </Modal>

      <Modal
        open={addon !== null}
        onClose={() => setAddon(null)}
        title={addon?.id ? "Edit Extra" : "New Extra"}
        footer={
          <>
            <Button variant="ghost" onClick={() => setAddon(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy} onClick={async () => (await run(addon.id ? `/addons/${addon.id}` : "/addons", addon, addon.id ? "PATCH" : "POST")) && setAddon(null)}>{tr("Save")}</Button>
          </>
        }
      >
        {addon ? (
          <div className="grid gap-4 sm:grid-cols-2">
            {banner?.tone === "danger" ? <div className="sm:col-span-2"><Banner value={banner} /></div> : null}
            <div><FieldLabel required>Name (English)</FieldLabel><Input value={addon.name} maxLength={120} onChange={(e) => setAddon({ ...addon, name: e.target.value })} /></div>
            <div><FieldLabel>Name (Khmer)</FieldLabel><Input value={addon.name_km} maxLength={120} onChange={(e) => setAddon({ ...addon, name_km: e.target.value })} /></div>
            <div><FieldLabel required>Price a month</FieldLabel><Input inputMode="decimal" value={addon.monthly_price} onChange={(e) => setAddon({ ...addon, monthly_price: e.target.value })} /></div>
            {addon.id ? null : (
              <>
                <div><FieldLabel required>Code</FieldLabel><Input value={addon.code} maxLength={32} onChange={(e) => setAddon({ ...addon, code: e.target.value.toUpperCase() })} /></div>
                <div>
                  <FieldLabel required>Raises</FieldLabel>
                  <Select value={addon.feature_code} onChange={(feature_code) => setAddon({ ...addon, feature_code })} options={["max_outlets", "max_terminals", "max_users"].map((c) => ({ value: c, label: LIMIT_NAMES[c].label }))} />
                </div>
                <div><FieldLabel required>By how many</FieldLabel><Input inputMode="numeric" value={addon.quantity_step} onChange={(e) => setAddon({ ...addon, quantity_step: e.target.value })} /></div>
              </>
            )}
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
