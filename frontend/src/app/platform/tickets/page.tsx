"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { LifeBuoy } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { moment, platformFetch } from "@/components/platform/session";
import { Badge, PageHeader, Section, Select, TableEmpty, Th } from "@/components/ui";
import { SEVERITY_TONES } from "@/lib/plans";

const SHOWN = [
  { value: "open", label: "Not finished" },
  { value: "waiting_client", label: "Waiting for the company" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
  { value: "", label: "All statuses" },
];

export default function TicketQueuePage() {
  const { tr, trStatus } = useAuth();
  const [status, setStatus] = useState("open");
  const [rows, setRows] = useState<any[]>([]);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    const load = () => platformFetch(`/support/tickets?status=${status}`).then((res) => setRows(res.data)).catch((err) => setBanner({ tone: "danger", text: err?.message }));
    void load();
    const timer = setInterval(load, 60_000);
    return () => clearInterval(timer);
  }, [status]);

  const late = rows.filter((t) => t.missed && !t.first_responded_at).length;
  return (
    <div className="space-y-6">
      <PageHeader icon={LifeBuoy} title="Support Tickets" subtitle="Tickets without an answer come first, in the order in which their time ends" />
      <Banner value={banner} />
      {late ? <Banner value={{ tone: "danger", text: `${tr("Late tickets")}: ${late}` }} /> : null}
      <Section title="Tickets" flush actions={<div className="w-56"><Select value={status} onChange={setStatus} options={SHOWN} /></div>}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Ticket</Th>
                <Th>Company</Th>
                <Th>Severity</Th>
                <Th>Status</Th>
                <Th>Answer before</Th>
                <Th>Agent</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No tickets" colSpan={6} /> : null}
              {rows.map((t) => (
                <tr key={t.id} className="hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <Link href={`/platform/tickets/${t.id}`} className="khmer-safe font-medium text-primary hover:underline">{t.subject}</Link>
                    <p className="font-mono text-xs text-muted-foreground">{t.doc_no}</p>
                  </td>
                  <td className="khmer-safe px-4 py-3">{t.company}<p className="text-xs text-muted-foreground">{t.plan_code}</p></td>
                  <td className="px-4 py-3"><Badge tone={SEVERITY_TONES[t.severity]}>{trStatus(t.severity)}</Badge></td>
                  <td className="px-4 py-3"><Badge dot>{trStatus(t.status)}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">
                    {t.first_responded_at ? <span className="khmer-safe text-muted-foreground">{tr("Answered")}</span> : moment(t.first_response_due_at)}
                    {t.missed ? <span className="ml-2"><Badge tone="danger">{tr("Late")}</Badge></span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs">{t.agent_name || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
