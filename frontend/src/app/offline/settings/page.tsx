"use client";

import React, { useCallback, useEffect, useState } from "react";
import { WifiOff } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { moment } from "@/lib/moment";

/** What the company takes upon itself (BR-OFF-01). */
const RISKS = [
  { text: "Only cash can be taken. KHQR and cards stay closed until the internet is back." },
  { text: "Stock and sold out items are not checked, so an item may be sold that is no longer there." },
  { text: "The sales exist only on that tablet until they are uploaded. If it is lost or broken before that, they are lost too." },
  { text: "Receipts get numbers from a series of their own. Ask your tax adviser whether that is allowed for you." },
];

export default function OfflineSettingsPage() {
  const { user, can, tr } = useAuth();
  const [rows, setRows] = useState<any[] | null>(null);
  const [inPlan, setInPlan] = useState(true);
  const [edit, setEdit] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [fault, setFault] = useState<BannerState>(null);
  const [banner, setBanner] = useState<BannerState>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch("/offline/policies");
      setRows(res.data);
      setInPlan(res.meta.in_plan);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, []);
  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  const open = (row: any) => {
    setFault(null);
    setEdit({ ...row, max_offline_hours: String(row.max_offline_hours), receipt_block_size: String(row.receipt_block_size), wanted: row.is_enabled, accepted: false });
  };
  const mustAccept = Boolean(edit?.wanted && !edit.risk_accepted_at);

  const save = async () => {
    setBusy(true);
    setFault(null);
    try {
      const body = {
        ...(edit.id ? { row_version: edit.row_version } : { outlet_id: edit.outlet_id }),
        is_enabled: edit.wanted, max_offline_hours: edit.max_offline_hours, max_offline_cash: edit.max_offline_cash, receipt_block_size: edit.receipt_block_size, risk_accepted: edit.accepted,
      };
      await apiFetch(edit.id ? `/offline/policies/${edit.id}` : "/offline/policies", { method: edit.id ? "PATCH" : "POST", body: JSON.stringify(body) });
      setBanner({ tone: "success", text: "The limits are saved. Tablets use them from their next connection." });
      setEdit(null);
      await load();
    } catch (err: any) {
      setFault({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={WifiOff} title="Offline Settings" subtitle="Let the tablets go on selling for cash when the internet is down, within limits you choose for each outlet" />
      <Banner value={banner} />
      {!inPlan ? <Banner value={{ tone: "info", text: "Selling without internet is not in your plan. Ask for a larger plan under Plan & Usage." }} /> : null}
      <div className="grid gap-4 lg:grid-cols-2">
        {(rows || []).map((p) => (
          <Section
            key={p.outlet_id}
            title={`${p.outlet_code} · ${p.outlet_name}`}
            actions={
              <>
                <Badge tone={p.is_enabled ? "success" : "neutral"}>{p.is_enabled ? "Switched on" : "Switched off"}</Badge>
                {can("OFF", p.id ? "update" : "create") ? <Button size="sm" variant="secondary" onClick={() => open(p)}>{tr("Change")}</Button> : null}
              </>
            }
          >
            <dl className="grid grid-cols-3 gap-4 text-sm">
              <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Hours without internet")}</dt><dd className="mt-1 text-lg font-semibold tabular-nums">{p.max_offline_hours}</dd></div>
              <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Cash for each register")}</dt><dd className="mt-1 text-lg font-semibold tabular-nums">{p.currency} {p.max_offline_cash}</dd></div>
              <div><dt className="khmer-safe text-xs text-muted-foreground">{tr("Reserved receipts")}</dt><dd className="mt-1 text-lg font-semibold tabular-nums">{p.receipt_block_size}</dd></div>
            </dl>
            {p.risk_accepted_at ? <p className="khmer-safe mt-3 text-xs text-muted-foreground">{tr("Risk note accepted")}: {[p.risk_accepted_by, moment(p.risk_accepted_at)].filter(Boolean).join(", ")}</p> : null}
          </Section>
        ))}
      </div>

      <Modal
        open={edit !== null}
        onClose={() => setEdit(null)}
        title="Offline Limits"
        subtitle={edit ? `${edit.outlet_code} · ${edit.outlet_name}` : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setEdit(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy || (mustAccept && !edit?.accepted)} onClick={() => void save()}>{tr("Save")}</Button>
          </>
        }
      >
        {edit ? (
          <div className="space-y-4">
            <Banner value={fault} />
            <label className="khmer-safe flex min-h-11 items-center gap-3 text-sm font-medium">
              <input type="checkbox" className="size-5 accent-primary" checked={edit.wanted} disabled={!inPlan && !edit.wanted} onChange={(e) => setEdit({ ...edit, wanted: e.target.checked })} />
              {tr("Sell without internet at this outlet")}
            </label>
            <div className="grid gap-4 sm:grid-cols-3">
              <div><FieldLabel required>Hours (1–24)</FieldLabel><Input inputMode="numeric" value={edit.max_offline_hours} onChange={(e) => setEdit({ ...edit, max_offline_hours: e.target.value })} /></div>
              <div><FieldLabel required>{`${tr("Cash limit")} (${edit.currency})`}</FieldLabel><Input inputMode="decimal" value={edit.max_offline_cash} onChange={(e) => setEdit({ ...edit, max_offline_cash: e.target.value })} /></div>
              <div><FieldLabel required>Receipts (50–1,000)</FieldLabel><Input inputMode="numeric" value={edit.receipt_block_size} onChange={(e) => setEdit({ ...edit, receipt_block_size: e.target.value })} /></div>
            </div>
            <p className="khmer-safe text-xs text-muted-foreground">{tr("The first limit that is reached stops new sales until the tablet is connected again.")}</p>
            {mustAccept ? (
              <div className="rounded-xl border border-warning/30 bg-warning-soft p-4">
                <h3 className="khmer-safe text-sm font-semibold">{tr("Read this first")}</h3>
                <ul className="khmer-safe mt-2 list-disc space-y-1.5 pl-5 text-sm">{RISKS.map((r) => <li key={r.text}>{tr(r.text)}</li>)}</ul>
                <label className="khmer-safe mt-3 flex min-h-11 items-center gap-3 text-sm font-medium">
                  <input type="checkbox" className="size-5 accent-primary" checked={edit.accepted} onChange={(e) => setEdit({ ...edit, accepted: e.target.checked })} />
                  {tr("I accept these risks for the company")}
                </label>
              </div>
            ) : null}
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
