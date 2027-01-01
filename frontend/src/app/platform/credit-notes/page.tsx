"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Download, FileMinus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { useFileViewer } from "@/components/file-viewer";
import { platformFetch, platformFile, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, PageHeader, PaginationBar, Section, statusToTone, TableEmpty, Th } from "@/components/ui";
import { CREDIT_REASONS, money } from "@/lib/billing";

export default function CreditNotesPage() {
  const { tr, trStatus } = useAuth();
  const { me, may } = usePlatform();
  const [page, setPage] = useState(1);
  const [list, setList] = useState<{ items: any[]; total: number }>({ items: [], total: 0 });
  const load = useCallback(async () => setList(await platformFetch(`/billing/credit-notes?page=${page}&page_size=25`)), [page]);
  const { banner, setBanner, busy, run } = useAction(load);
  const files = useFileViewer(platformFile, (text) => setBanner({ tone: "danger", text }));
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [load, setBanner]);
  const act = (n: any, action: string) => void run(`/billing/credit-notes/${n.id}/${action}`, { row_version: n.row_version });

  return (
    <div className="space-y-6">
      <PageHeader icon={FileMinus} title="Credit Notes" subtitle="One person prepares it from an invoice, another approves it. The invoice itself never changes." />
      <Banner value={banner} />
      <Section title="Credit Notes" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead><tr><Th>Credit Note</Th><Th>Company</Th><Th>Reason</Th><Th align="right">Total with tax</Th><Th align="right">Used</Th><Th>Prepared / Approved</Th><Th>Status</Th><Th align="right">Actions</Th></tr></thead>
            <tbody className="divide-y divide-border">
              {list.items.length === 0 ? <TableEmpty message="No credit notes" colSpan={8} /> : null}
              {list.items.map((n) => (
                <tr key={n.id}>
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs">{n.doc_no}<p className="text-muted-foreground">{n.invoice_no}</p></td>
                  <td className="khmer-safe px-4 py-3 font-medium">{n.company}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{tr(CREDIT_REASONS.find((r) => r.value === n.reason_code)?.label || n.reason_code)}<p className="text-muted-foreground">{n.note}</p></td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(n.currency, n.total)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-right tabular-nums">{money(n.currency, n.applied)}</td>
                  <td className="px-4 py-3 text-xs">{n.requester}<p>{n.approver || "—"}</p></td>
                  <td className="px-4 py-3"><Badge tone={statusToTone(n.status)} dot>{trStatus(n.status)}</Badge></td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {n.status === "draft" && may("SUB", "M") && n.created_by !== me.id ? <Button size="sm" disabled={busy} onClick={() => act(n, "approve")}>{tr("Approve")}</Button> : null}
                      {n.status === "draft" && n.created_by === me.id ? <span className="khmer-safe text-xs text-muted-foreground">{tr("Another person approves it")}</span> : null}
                      {n.status === "approved" && may("SUB", "M") ? <Button size="sm" disabled={busy} onClick={() => act(n, "issue")}>{tr("Issue")}</Button> : null}
                      {n.status === "issued" ? <Button size="sm" variant="ghost" aria-label={`${tr("Download")} ${n.doc_no}`} onClick={() => void files.open(`/billing/credit-notes/${n.id}/pdf`)}><Download className="size-4" /></Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <PaginationBar page={page} pageSize={25} total={list.total} onPageChange={setPage} />
      </Section>
    </div>
  );
}
