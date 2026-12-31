"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Building2, Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { moment, platformFetch, TENANT_TONES, usePlatform } from "@/components/platform/session";
import { Badge, Button, Input, PageHeader, PaginationBar, Section, Select, TableEmpty, Th } from "@/components/ui";

const STATUSES = [
  { value: "", label: "All statuses" },
  { value: "trial", label: "Trial" },
  { value: "active", label: "Active" },
  { value: "past_due", label: "Past due" },
  { value: "restricted", label: "Restricted" },
  { value: "suspended", label: "Suspended" },
  { value: "closing", label: "Closing" },
  { value: "closed", label: "Closed" },
];

export default function CompaniesPage() {
  const router = useRouter();
  const { tr, trStatus } = useAuth();
  const { may } = usePlatform();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      platformFetch(`/tenants?${new URLSearchParams({ q, status, page: String(page) })}`)
        .then((res) => {
          setRows(res.items);
          setTotal(res.total);
        })
        .catch((err) => setBanner({ tone: "danger", text: err?.message }));
    }, 200);
    return () => clearTimeout(timer);
  }, [q, status, page]);

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Building2}
        title="Companies"
        subtitle="Every company has its own workspace, staff, menu and data"
        action={
          may("TEN", "C") ? (
            <Button onClick={() => router.push("/platform/new")}>
              <Plus className="size-4" />
              {tr("New Company")}
            </Button>
          ) : null
        }
      />
      <Banner value={banner} />
      <Section
        flush
        title="All Companies"
        actions={
          <>
            <Input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Search name, code or address" aria-label={tr("Search name, code or address")} />
            <div className="w-44">
              <Select value={status} onChange={(v) => { setStatus(v); setPage(1); }} options={STATUSES} />
            </div>
          </>
        }
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Company</Th>
                <Th>Address</Th>
                <Th>Plan</Th>
                <Th>Status</Th>
                <Th>Created</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No company found" colSpan={5} /> : null}
              {rows.map((t) => (
                <tr key={t.id} className="hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <Link href={`/platform/companies/${t.id}`} className="khmer-safe font-medium text-primary hover:underline">{t.name}</Link>
                    <p className="font-mono text-xs text-muted-foreground">{t.code}</p>
                  </td>
                  <td className="px-4 py-3 text-xs">{t.hostname || "—"}</td>
                  <td className="px-4 py-3 text-xs">{t.plan_code || "—"}</td>
                  <td className="px-4 py-3"><Badge tone={TENANT_TONES[t.status]} dot>{trStatus(t.status)}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(t.created_at)}</td>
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
