"use client";

import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { moment, platformFetch, usePlatform } from "@/components/platform/session";
import { Button, PageHeader, PaginationBar, Section, TableEmpty, Th } from "@/components/ui";

export default function PlatformAuditPage() {
  const { tr } = useAuth();
  const { may } = usePlatform();
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [checks, setChecks] = useState(0);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    platformFetch(`/audit-events?page=${page}`)
      .then((res) => {
        setRows(res.items);
        setTotal(res.total);
      })
      .catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [page, checks]);

  const verifyChain = async () => {
    try {
      const { data } = await platformFetch("/audit-events/verify-chain", { method: "POST" });
      setBanner(
        data.intact
          ? { tone: "success", text: `${tr("The audit trail is unchanged.")} (${data.checked})` }
          : { tone: "danger", text: `${tr("The audit trail was changed at entry")} ${data.first_broken_seq}.` }
      );
      setChecks((n) => n + 1);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const checkIsolation = async () => {
    try {
      const { data } = await platformFetch("/isolation-checks");
      const open = data.tables.filter((t: any) => !t.ok).map((t: any) => t.table);
      setBanner(
        data.passed
          ? { tone: "success", text: `${tr("Every company table is protected.")} (${data.tables.length})` }
          : { tone: "danger", text: `${tr("Tables without protection")}: ${open.join(", ")}` }
      );
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        icon={ShieldCheck}
        title="Audit & Isolation"
        subtitle="Everything the platform team did, and whether the companies are kept apart in the database"
        action={
          <>
            {may("DGV", "V") ? <Button variant="secondary" onClick={() => void checkIsolation()}>{tr("Check Separation")}</Button> : null}
            <Button variant="secondary" onClick={() => void verifyChain()}>{tr("Check Audit Trail")}</Button>
          </>
        }
      />
      <Banner value={banner} />
      <Section flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>No.</Th>
                <Th>Time</Th>
                <Th>Person</Th>
                <Th>Action</Th>
                <Th>Detail</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty colSpan={5} /> : null}
              {rows.map((e) => (
                <tr key={e.seq}>
                  <td className="tabular-nums px-4 py-2.5 text-xs">{e.seq}</td>
                  <td className="whitespace-nowrap px-4 py-2.5 text-xs">{moment(e.occurred_at)}</td>
                  <td className="px-4 py-2.5 text-xs">{e.actor}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{e.action_code}</td>
                  <td className="max-w-md break-words px-4 py-2.5 text-xs text-muted-foreground">
                    {Object.entries(e.detail || {}).map(([k, v]) => `${k}: ${v}`).join(" · ") || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {total > 25 ? <PaginationBar page={page} pageSize={25} total={total} onPageChange={setPage} /> : null}
      </Section>
    </div>
  );
}
