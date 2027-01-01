"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { GitCompareArrows } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { Badge, BadgeTone, Button, FieldLabel, Input, Modal, PageHeader, PaginationBar, Section, Select, TableEmpty, Textarea, Th } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { moment } from "@/lib/moment";

const KINDS: Record<string, { label: string; help: string }> = {
  negative_stock: { label: "Sold More Than in Stock", help: "The sale is posted. Count these ingredients again, or accept the sale with a reason." },
  closed_table: { label: "Table Was Closed", help: "The sale is posted as a bill of its own, because the table was closed in the meantime." },
  price_changed: { label: "Other Total Than Printed", help: "The guest paid the printed total. The difference has to be adjusted." },
  cash_over_limit: { label: "Cash Limit Passed", help: "The register took more cash without internet than it was allowed to." },
  time_over_limit: { label: "Time Limit Passed", help: "The sale was made after the allowed time." },
  closed_shift: { label: "Shift Was Closed", help: "The shift of this sale was closed already, so the cash was posted to the next one." },
};
const STATUSES: Record<string, { label: string; tone: BadgeTone }> = {
  open: { label: "To decide", tone: "warning" },
  in_review: { label: "Being checked", tone: "info" },
  escalated: { label: "With the administrator", tone: "danger" },
  resolved: { label: "Decided", tone: "success" },
};
const ACTIONS: Record<string, { label: string }> = {
  accept_sale: { label: "Accept the sale" },
  stock_recount: { label: "Stock was counted again" },
  linked_adjustment: { label: "An adjustment was made" },
};
const FILTERS = [
  { value: "unresolved", label: "Still to decide" },
  { value: "resolved", label: "Decided" },
  { value: "", label: "All" },
];

const age = (iso: string) => {
  const hours = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 3_600_000));
  return hours < 48 ? { n: hours, unit: "hours" } : { n: Math.floor(hours / 24), unit: "days" };
};

/** UI-OFF-03: what did not fit when the sales of a cut were posted. Every difference needs a person's decision. */
export default function ConflictsPage() {
  const { user, can, tr } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [status, setStatus] = useState("unresolved");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [pick, setPick] = useState<any | null>(null);
  const [form, setForm] = useState({ code: "", reference: "", note: "" });
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const [fault, setFault] = useState<BannerState>(null);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch(`/offline/conflicts?page=${page}&page_size=20${status ? `&status=${status}` : ""}`);
      setRows(res.data);
      setTotal(res.meta.total);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, [page, status]);
  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  const open = (row: any) => {
    setFault(null);
    setForm({ code: row.suggested, reference: "", note: "" });
    setPick(row);
  };
  const send = async (action: string, body: object, done: string) => {
    setBusy(true);
    setFault(null);
    try {
      await apiFetch(`/offline/conflicts/${pick.id}/${action}`, { method: "POST", body: JSON.stringify({ row_version: pick.row_version, ...body }) });
      setBanner({ tone: "success", text: done });
      setPick(null);
      await load();
    } catch (err: any) {
      setFault({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };

  const detail = (c: any) => {
    const d = c.details;
    if (c.conflict_type === "negative_stock") return (d.missing || []).map((m: any) => `${m.name || m.sku}: ${m.quantity}${m.unit ? ` ${m.unit}` : ""}`).join(", ");
    if (c.conflict_type === "price_changed") return `${tr("Printed")} ${d.printed}, ${tr("posted")} ${d.posted}`;
    if (c.conflict_type === "cash_over_limit") return `${d.taken} / ${d.limit}`;
    if (c.conflict_type === "time_over_limit") return `${tr("Allowed until")} ${moment(d.allowed_until)}`;
    if (c.conflict_type === "closed_shift") return `${d.shift} → ${d.posted_to}`;
    return d.table;
  };
  const named = form.code !== "accept_sale";
  const decide = can("OFF", "update") || can("FIN", "approve");

  return (
    <div className="space-y-6">
      <PageHeader icon={GitCompareArrows} title="Offline Differences" subtitle="Sales made without internet that did not fit when they arrived. The shift can be closed once each one is decided." />
      <Banner value={banner} />
      <Section flush>
        <div className="flex justify-end p-3">
          <div className="w-52"><Select value={status} onChange={(v) => { setPage(1); setStatus(v); }} options={FILTERS} /></div>
        </div>
        <div className="overflow-x-auto border-t border-border">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>Receipt</Th><Th>Difference</Th><Th>Sold at</Th><Th>Waiting for</Th><Th>Suggested</Th><Th>Status</Th><Th align="right">Actions</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No differences" colSpan={7} /> : null}
              {rows.map((c) => (
                <tr key={c.id}>
                  <td className="whitespace-nowrap px-4 py-3 font-medium">{c.receipt_no}<p className="text-xs font-normal tabular-nums text-muted-foreground">{Number(c.total).toFixed(2)} · {c.shift_no}</p></td>
                  <td className="khmer-safe px-4 py-3">{tr(KINDS[c.conflict_type].label)}<p className="text-xs text-muted-foreground">{detail(c)}</p></td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(c.sold_at)}</td>
                  <td className="khmer-safe whitespace-nowrap px-4 py-3 tabular-nums">{c.status === "resolved" ? "—" : `${age(c.created_at).n} ${tr(age(c.created_at).unit)}`}</td>
                  <td className="khmer-safe px-4 py-3">{tr(ACTIONS[c.resolution_code || c.suggested].label)}</td>
                  <td className="px-4 py-3"><Badge tone={STATUSES[c.status].tone}>{STATUSES[c.status].label}</Badge></td>
                  <td className="px-4 py-3 text-right"><Button size="sm" variant="ghost" onClick={() => open(c)}>{tr(c.status !== "resolved" && decide ? "Decide" : "View")}</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationBar page={page} pageSize={20} total={total} onPageChange={setPage} />
      </Section>

      <Modal
        open={pick !== null}
        onClose={() => setPick(null)}
        title={pick ? KINDS[pick.conflict_type].label : ""}
        subtitle={pick ? `${pick.doc_no} · ${pick.receipt_no}` : ""}
        footer={
          pick && pick.status !== "resolved" && decide ? (
            <>
              {pick.status === "open" ? <Button variant="ghost" disabled={busy} onClick={() => void send("review", {}, "Marked as being checked.")}>{tr("I Am Checking This")}</Button> : null}
              {pick.status !== "escalated" ? <Button variant="secondary" disabled={busy || !form.note.trim()} onClick={() => void send("escalate", { reason: form.note }, "The administrator is asked to decide.")}>{tr("Pass to Administrator")}</Button> : null}
              <Button disabled={busy || (named ? !form.reference.trim() : !form.note.trim())} onClick={() => void send("resolve", { resolution_code: form.code, reference: named ? form.reference : "", note: form.note }, "The difference is decided.")}>{tr("Decide")}</Button>
            </>
          ) : undefined
        }
      >
        {pick ? (
          <div className="space-y-4">
            <Banner value={fault} />
            <p className="khmer-safe text-sm">{tr(KINDS[pick.conflict_type].help)}</p>
            <p className="khmer-safe rounded-lg bg-muted/50 px-3 py-2 text-sm font-medium">{detail(pick)}</p>
            {pick.status === "resolved" ? (
              <dl className="khmer-safe space-y-1 text-sm">
                <div>{tr(ACTIONS[pick.resolution_code].label)} {pick.resolution_ref}</div>
                <div>{pick.resolution_note}</div>
                <div className="text-muted-foreground">{[pick.resolved_by, moment(pick.resolved_at)].filter(Boolean).join(", ")}</div>
              </dl>
            ) : decide ? (
              <>
                {pick.status === "escalated" ? <p className="khmer-safe text-sm text-warning">{pick.resolution_note}</p> : null}
                <div>
                  <FieldLabel required>How is it settled?</FieldLabel>
                  <Select value={form.code} onChange={(code) => setForm({ ...form, code })} options={Object.entries(ACTIONS).filter(([k]) => k !== "stock_recount" || pick.conflict_type === "negative_stock").map(([value, a]) => ({ value, label: a.label }))} />
                </div>
                {named ? (
                  <div>
                    <FieldLabel required>{form.code === "stock_recount" ? "Number of the Stock Count" : "Number of the Adjustment"}</FieldLabel>
                    <Input value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} />
                    <p className="khmer-safe mt-1 text-xs text-muted-foreground">
                      {tr("Make and approve it first, then enter its number here.")}{" "}
                      <Link className="text-primary underline" href={form.code === "stock_recount" ? "/cnt/counts" : "/cnt/adjustments"}>{tr("Open")}</Link>
                    </p>
                  </div>
                ) : null}
                <div><FieldLabel required={!named}>Reason</FieldLabel><Textarea rows={3} maxLength={500} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} /></div>
              </>
            ) : (
              <p className="khmer-safe text-sm text-muted-foreground">{tr("A supervisor who did not run this drawer must decide this difference.")}</p>
            )}
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
