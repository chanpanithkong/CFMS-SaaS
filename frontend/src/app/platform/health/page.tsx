"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Activity, AlertTriangle, LifeBuoy, MonitorSmartphone } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { moment, platformFetch } from "@/components/platform/session";
import { Badge, PageHeader, Section, StatCard, TableEmpty, Th } from "@/components/ui";

export default function HealthPage() {
  const { tr } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [sum, setSum] = useState<any | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    const load = () =>
      platformFetch("/tenant-health")
        .then((res) => {
          setRows(res.data);
          setSum(res.meta);
          setBanner(null);
        })
        .catch((err) => setBanner({ tone: "danger", text: err?.message }));
    void load();
    const timer = setInterval(load, 60_000);
    return () => clearInterval(timer);
  }, []);

  return (
    <div className="space-y-6">
      <PageHeader icon={Activity} title="Health" subtitle="Measured every minute. A company with more than 2% failed requests for ten minutes comes first." />
      <Banner value={banner} />
      {sum ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard label="Companies in trouble" value={sum.in_trouble} subvalue={`/ ${sum.companies}`} icon={AlertTriangle} tone={sum.in_trouble ? "danger" : "success"} />
          <StatCard label="Registers in use" value={sum.active_terminals} icon={MonitorSmartphone} />
          <StatCard label="Late tickets" value={sum.missed_tickets} subvalue={`/ ${sum.open_tickets}`} icon={LifeBuoy} tone={sum.missed_tickets ? "danger" : "success"} />
          <StatCard label="Open incidents" value={sum.open_incidents} icon={AlertTriangle} tone={sum.open_incidents ? "warning" : "success"} />
        </div>
      ) : null}
      <Section title="Companies" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Company</Th>
                <Th>Plan</Th>
                <Th align="right">Failed requests</Th>
                <Th align="right">Registers in use</Th>
                <Th align="right">Not yet synchronised</Th>
                <Th>Last order</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No company found" colSpan={6} /> : null}
              {rows.map((h) => (
                <tr key={h.tenant_id} className={h.in_trouble ? "bg-danger-soft/50" : ""}>
                  <td className="px-4 py-3">
                    <Link href={`/platform/companies/${h.tenant_id}`} className="khmer-safe font-medium text-primary hover:underline">{h.company}</Link>
                    {h.in_trouble ? <span className="ml-2"><Badge tone="danger" dot>{tr("In trouble")}</Badge></span> : null}
                  </td>
                  <td className="px-4 py-3 text-xs">{h.plan_code || "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{h.error_rate === null ? "—" : `${h.error_rate}%`}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{h.active_terminals ?? "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{h.unsynced_batches ?? "—"}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(h.last_order_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
