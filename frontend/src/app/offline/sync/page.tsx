"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CloudUpload, RefreshCw } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { Badge, BadgeTone, Button, FieldLabel, Input, Modal, PageHeader, PaginationBar, Section, StatCard, TableEmpty, Th } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { moment } from "@/lib/moment";

const STATES: Record<string, { label: string; tone: BadgeTone }> = {
  ready: { label: "Ready", tone: "success" },
  silent: { label: "Not connected", tone: "warning" },
  expired: { label: "Time is over", tone: "danger" },
  ended: { label: "Ended", tone: "neutral" },
};
const UPLOADS: Record<string, { label: string; tone: BadgeTone }> = {
  received: { label: "Being posted", tone: "warning" },
  partially_applied: { label: "Not all posted", tone: "danger" },
  applied: { label: "Posted", tone: "success" },
  rejected: { label: "Rejected", tone: "neutral" },
};

/** UI-OFF-02: the tablets that may sell without internet, and what came in from them. */
export default function SyncPage() {
  const { user, can, tr } = useAuth();
  const [leases, setLeases] = useState<any[]>([]);
  const [status, setStatus] = useState<any | null>(null);
  const [batches, setBatches] = useState<any[]>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [shown, setShown] = useState<any | null>(null);
  const [ending, setEnding] = useState<any | null>(null);
  const [rejecting, setRejecting] = useState<any | null>(null);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const [fault, setFault] = useState<BannerState>(null);

  const load = useCallback(async () => {
    try {
      const [l, s, b] = await Promise.all([apiFetch("/offline/leases?active=true"), apiFetch("/offline/batches/status"), apiFetch(`/offline/batches?page=${page}&page_size=20`)]);
      setLeases(l.data);
      setStatus(s.data);
      setBatches(b.data);
      setTotal(b.meta.total);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, [page]);
  useEffect(() => {
    if (!user) return;
    void load();
    const timer = setInterval(() => void load(), 30_000);
    return () => clearInterval(timer);
  }, [user, load]);

  const send = async (path: string, body: unknown, done: string) => {
    setBusy(true);
    setFault(null);
    setBanner(null);
    try {
      const res = await apiFetch(path, { method: "POST", body: JSON.stringify(body) });
      setBanner({ tone: "success", text: done });
      setEnding(null);
      setRejecting(null);
      setReason("");
      await load();
      return res.data;
    } catch (err: any) {
      const value: BannerState = { tone: "danger", text: err?.message };
      setFault(value);
      if (!ending && !rejecting) setBanner(value);
    } finally {
      setBusy(false);
    }
  };
  const inspect = async (id: string) => {
    setFault(null);
    try {
      setShown((await apiFetch(`/offline/batches/${id}`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const retry = async () => {
    const next = await send(`/offline/batches/${shown.id}/process`, { row_version: shown.row_version }, "The upload was processed again.");
    if (next) setShown(next);
  };
  const waiting = (b: any) => ["received", "partially_applied"].includes(b.status);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={CloudUpload}
        title="Offline Uploads"
        subtitle="Which registers can go on without internet, and the sales they have sent in afterwards"
        action={<Button variant="outline" size="sm" onClick={() => void load()}><RefreshCw className="h-3.5 w-3.5" />{tr("Refresh")}</Button>}
      />
      <Banner value={banner} />
      {status ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatCard label="Receipts Still on Tablets" value={status.on_tablets} icon={CloudUpload} tone={status.on_tablets ? "warning" : "primary"} />
          <StatCard label="Received, Not Posted" value={status.unposted} icon={CloudUpload} tone={status.unposted ? "warning" : "primary"} />
          <StatCard label="Differences to Decide" value={status.open_conflicts} icon={CloudUpload} tone={status.open_conflicts ? "warning" : "primary"} footer={status.open_conflicts ? <Link className="khmer-safe text-primary underline" href="/offline/conflicts">{tr("Open")}</Link> : undefined} />
          <StatCard label="Last Upload" value={<span className="text-base">{moment(status.last_upload_at)}</span>} icon={CloudUpload} />
        </div>
      ) : null}

      <Section title="Registers Ready for a Cut" description="A tablet signs in here by itself as soon as its drawer is open. It renews every two minutes while it is connected." flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>Register</Th><Th>State</Th><Th>Good Until</Th><Th align="right">Receipts Left</Th><Th align="right">Not Uploaded</Th><Th>Last Seen</Th><Th>Last Upload</Th><Th align="right">Actions</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {leases.length === 0 ? <TableEmpty message="No register is set up to sell without internet now" colSpan={8} /> : null}
              {leases.map((l) => (
                <tr key={l.id}>
                  <td className="px-4 py-3 font-medium">{l.terminal_code}<p className="text-xs font-normal text-muted-foreground">{l.shift_no}</p></td>
                  <td className="px-4 py-3"><Badge tone={STATES[l.state].tone}>{STATES[l.state].label}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(l.expires_at)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{l.receipts_left}</td>
                  <td className={`px-4 py-3 text-right tabular-nums ${l.pending_events + l.unposted ? "font-semibold text-warning" : ""}`}>{l.pending_events + l.unposted}</td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(l.last_seen_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(l.last_upload_at)}</td>
                  <td className="px-4 py-3 text-right">
                    {can("OFF", "execute") ? <Button size="sm" variant="ghost" onClick={() => { setFault(null); setReason(""); setEnding(l); }}>{tr("End")}</Button> : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Uploads" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>Upload</Th><Th>Register</Th><Th>Received</Th><Th>Status</Th><Th align="right">Sales Posted</Th><Th align="right">Cash</Th><Th align="right">Actions</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {batches.length === 0 ? <TableEmpty message="Nothing was sold without internet yet" colSpan={7} /> : null}
              {batches.map((b) => (
                <tr key={b.id}>
                  <td className="px-4 py-3 font-medium">{b.doc_no}</td>
                  <td className="px-4 py-3">{b.terminal_code}</td>
                  <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(b.created_at)}</td>
                  <td className="px-4 py-3"><Badge tone={UPLOADS[b.status].tone}>{UPLOADS[b.status].label}</Badge></td>
                  <td className="px-4 py-3 text-right tabular-nums">{b.posted} / {b.event_count}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{Number(b.cash_total).toFixed(2)}</td>
                  <td className="px-4 py-3 text-right"><Button size="sm" variant="ghost" onClick={() => void inspect(b.id)}>{tr("View")}</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationBar page={page} pageSize={20} total={total} onPageChange={setPage} />
      </Section>

      <Modal
        open={shown !== null && rejecting === null}
        onClose={() => setShown(null)}
        title="Upload"
        subtitle={shown ? `${shown.doc_no} · ${shown.terminal_code}` : ""}
        maxWidth="max-w-3xl"
        footer={
          shown && waiting(shown) && can("OFF", "execute") ? (
            <>
              {shown.posted === 0 && can("OFF", "update") ? <Button variant="danger" onClick={() => { setFault(null); setReason(""); setRejecting(shown); }}>{tr("Reject")}</Button> : null}
              <Button disabled={busy} onClick={() => void retry()}>{tr("Process Again")}</Button>
            </>
          ) : undefined
        }
      >
        {shown ? (
          <div className="space-y-4">
            <Banner value={fault} />
            {shown.reject_reason ? <p className="khmer-safe text-sm">{tr("Reason")}: {shown.reject_reason}</p> : null}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead><tr><Th>Sold at</Th><Th>Receipt</Th><Th align="right">Total</Th><Th>Result</Th></tr></thead>
                <tbody className="divide-y divide-border">
                  {shown.events.map((e: any) => (
                    <tr key={e.id}>
                      <td className="whitespace-nowrap px-4 py-3 tabular-nums">{moment(e.occurred_at)}</td>
                      <td className="px-4 py-3 font-medium">{e.receipt_no || `#${e.device_sequence}`}</td>
                      <td className="px-4 py-3 text-right tabular-nums">{Number(e.total).toFixed(2)}</td>
                      <td className="khmer-safe px-4 py-3">{e.receipt_id ? <Badge tone="success">Posted</Badge> : <span className="text-danger">{tr(e.last_error || "Waiting")}</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}
      </Modal>

      <Modal
        open={ending !== null || rejecting !== null}
        onClose={() => { setEnding(null); setRejecting(null); }}
        title={ending ? "End Offline Selling on This Register" : "Reject This Upload"}
        subtitle={ending ? "Use this for a lost or broken tablet. Sales that still arrive from it later are posted all the same." : "Only for sales that are not business of this outlet, such as a training run. Nothing of it will be posted."}
        footer={
          <>
            <Button variant="ghost" onClick={() => { setEnding(null); setRejecting(null); }}>{tr("Cancel")}</Button>
            <Button
              variant="danger"
              disabled={busy || !reason.trim()}
              onClick={async () => {
                if (ending) await send(`/offline/leases/${ending.id}/revoke`, { row_version: ending.row_version, reason }, "Offline selling has ended on this register.");
                else if (await send(`/offline/batches/${rejecting.id}/reject`, { row_version: rejecting.row_version, reason }, "The upload is rejected.")) setShown(null);
              }}
            >
              {tr(ending ? "End" : "Reject")}
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <Banner value={fault} />
          {ending && (ending.state !== "ready" || ending.pending_events > 0) ? <p className="khmer-safe text-sm font-medium text-warning">{tr("This tablet may still hold receipts. Count the drawer with that in mind.")}</p> : null}
          <div><FieldLabel required>Reason</FieldLabel><Input value={reason} maxLength={200} onChange={(e) => setReason(e.target.value)} /></div>
        </div>
      </Modal>
    </div>
  );
}
