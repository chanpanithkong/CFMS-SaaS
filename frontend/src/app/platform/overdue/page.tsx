"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlarmClock } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { platformFetch, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, StatCard, TableEmpty, Th } from "@/components/ui";
import { day, money, STEP_NAMES } from "@/lib/billing";

const BANDS = ["1-14", "15-29", "30-89", "90+"];

export default function OverduePage() {
  const { tr } = useAuth();
  const { may } = usePlatform();
  const [rows, setRows] = useState<any[]>([]);
  const [pause, setPause] = useState<any | null>(null);
  const load = useCallback(async () => setRows((await platformFetch("/billing/dunning-events")).data), []);
  const { banner, setBanner, busy, run } = useAction(load);
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [load, setBanner]);
  const sum = (list: any[]) => list.reduce((total, r) => total + Number(r.left), 0);

  return (
    <div className="space-y-6">
      <PageHeader icon={AlarmClock} title="Overdue Accounts" subtitle="Reminders on day 1, 3 and 7, read-only settings on day 15, no new sales on day 30, closed on day 90" />
      {pause ? null : <Banner value={banner} />}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {BANDS.map((b) => {
          const inside = rows.filter((r) => r.band === b);
          return <StatCard key={b} label={`${b} ${tr("days")}`} value={money(rows[0]?.currency || "USD", sum(inside))} subvalue={<>{tr("Invoices")}: {inside.length}</>} icon={AlarmClock} tone={inside.length ? "danger" : "neutral"} />;
        })}
      </div>
      <Section title="Overdue Accounts" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>Company</Th><Th>Invoice</Th><Th align="right">Left to pay</Th><Th align="right">Days</Th><Th>Last step</Th><Th>Next step</Th><Th align="right">Actions</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="Nobody is late" colSpan={7} /> : null}
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="khmer-safe px-4 py-3 font-medium">{r.company}<p className="text-xs font-normal text-muted-foreground">{r.contact}</p></td>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{r.doc_no}<p className="khmer-safe font-sans text-muted-foreground">{tr("Due")} {day(r.due_on)}</p></td>
                  <td className="whitespace-nowrap px-4 py-3 text-right font-medium tabular-nums">{money(r.currency, r.left)}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.days_overdue}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{r.last_step ? tr(STEP_NAMES[r.last_step].label) : "—"}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">
                    {r.next_step ? <>{tr(STEP_NAMES[r.next_step].label)}<p className="text-muted-foreground">{day(r.next_on)}</p></> : "—"}
                    {r.pause_until ? <Badge tone="info">{`${tr("Paused until")} ${day(r.pause_until)}`}</Badge> : null}
                  </td>
                  <td className="px-4 py-3 text-right">{may("SUB", "M") ? <Button size="sm" variant="secondary" onClick={() => { setBanner(null); setPause({ ...r, until: "", reason: "" }); }}>{tr("Pause")}</Button> : null}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      <Modal
        open={pause !== null}
        onClose={() => setPause(null)}
        title="Pause the Schedule"
        subtitle="The days of the pause do not count. A step that has already happened stays."
        footer={
          <>
            <Button variant="ghost" onClick={() => setPause(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy || !pause?.until || !pause?.reason.trim()} onClick={async () => (await run(`/billing/invoices/${pause.id}/pause`, { row_version: pause.row_version, until: pause.until, reason: pause.reason })) && setPause(null)}>{tr("Pause")}</Button>
          </>
        }
      >
        {pause ? (
          <div className="space-y-4">
            <Banner value={banner} />
            <div><FieldLabel required>Last day of the pause</FieldLabel><Input type="date" value={pause.until} onChange={(e) => setPause({ ...pause, until: e.target.value })} /></div>
            <div><FieldLabel required>Reason</FieldLabel><Input value={pause.reason} maxLength={300} onChange={(e) => setPause({ ...pause, reason: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
