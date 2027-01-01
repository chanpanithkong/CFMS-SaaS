"use client";

import React, { useCallback, useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { Badge, Button, Modal, PageHeader, Section, statusToTone, TableEmpty, Th } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { moment } from "@/lib/moment";

/** UI-PAD-07: the company decides who of the support may look, and sees what was looked at. */
export default function AccessPage() {
  const { user, roles, tr, trStatus } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [asked, setAsked] = useState<any | null>(null);
  const [seen, setSeen] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const decides = roles.includes("OWN") || roles.includes("ADM");

  const load = useCallback(async () => {
    try {
      setRows((await apiFetch("/support/access-grants")).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, []);
  useEffect(() => {
    if (!user) return;
    void load();
    const timer = setInterval(load, 30_000);
    return () => clearInterval(timer);
  }, [user, load]);

  const act = async (id: string, action: string, done: string) => {
    setBusy(true);
    try {
      await apiFetch(`/support/access-grants/${id}/${action}`, { method: "POST" });
      setBanner({ tone: "success", text: done });
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
    setBusy(false);
    setAsked(null);
    await load();
  };
  const show = async (id: string) => {
    try {
      setSeen((await apiFetch(`/support/access-grants/${id}/history`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={ShieldCheck} title="Support Access" subtitle="Nobody of the support can look into your workspace unless you allow it. They can change nothing, and telephone numbers of guests stay hidden." />
      <Banner value={banner} />
      <Section title="Requests and History" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Agent</Th>
                <Th>Ticket</Th>
                <Th>Reason</Th>
                <Th>Status</Th>
                <Th>Start</Th>
                <Th>End</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="The support has never asked for access" colSpan={7} /> : null}
              {rows.map((g) => (
                <tr key={g.id}>
                  <td className="px-4 py-3 font-medium">{g.agent_name}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{g.ticket_subject}<p className="font-mono text-muted-foreground">{g.ticket_no}</p></td>
                  <td className="khmer-safe px-4 py-3 text-xs">{g.reason}</td>
                  <td className="px-4 py-3"><Badge tone={statusToTone(g.status)} dot>{trStatus(g.status)}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(g.starts_at)}</td>
                  <td className="khmer-safe whitespace-nowrap px-4 py-3 text-xs">{g.ended_at ? moment(g.ended_at) : g.status === "requested" ? `${g.minutes} ${tr("minutes")}` : moment(g.expires_at)}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {g.status === "requested" && decides ? <Button size="sm" onClick={() => setAsked(g)}>{tr("Decide")}</Button> : null}
                      {["approved", "active"].includes(g.status) && decides ? <Button size="sm" variant="danger" disabled={busy} onClick={() => void act(g.id, "revoke", "The access has ended.")}>{tr("End Now")}</Button> : null}
                      {g.starts_at ? <Button size="sm" variant="secondary" onClick={() => void show(g.id)}>{tr("Opened Pages")}</Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={asked !== null}
        onClose={() => setAsked(null)}
        title="Allow Support Access?"
        subtitle="They can look at your workspace and change nothing. You can end it at any time and see every page they open."
        footer={
          <>
            <Button variant="danger" disabled={busy} onClick={() => void act(asked.id, "reject", "The request is refused.")}>{tr("Refuse")}</Button>
            <Button disabled={busy} onClick={() => void act(asked.id, "approve", "The access is allowed.")}>{tr("Allow")}</Button>
          </>
        }
      >
        {asked ? (
          <dl className="grid gap-4 text-sm sm:grid-cols-2">
            {[
              { label: "Agent", value: asked.agent_name },
              { label: "Ticket", value: `${asked.ticket_no} · ${asked.ticket_subject}` },
              { label: "Reason", value: asked.reason },
              { label: "Ends, if you allow it now", value: moment(new Date(Date.now() + asked.minutes * 60_000).toISOString()) },
            ].map((f) => (
              <div key={f.label}>
                <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
                <dd className="khmer-safe break-words font-medium">{f.value}</dd>
              </div>
            ))}
          </dl>
        ) : null}
      </Modal>

      <Modal open={seen !== null} onClose={() => setSeen(null)} maxWidth="max-w-2xl" title="Opened Pages" subtitle={seen ? `${seen.agent_name} · ${moment(seen.starts_at)} – ${moment(seen.ended_at || seen.expires_at)}` : ""}>
        {seen ? (
          <ul className="divide-y divide-border text-sm">
            {seen.pages.length === 0 ? <li className="khmer-safe py-2 text-muted-foreground">{tr("Nothing was opened")}</li> : null}
            {seen.pages.map((p: any) => (
              <li key={`${p.page}${p.refused}`} className="flex flex-wrap items-center gap-2 py-2.5">
                <span className="break-all font-mono text-xs">{p.page}</span>
                {p.refused ? <Badge tone="danger">{tr("Refused")}</Badge> : null}
                <span className="ml-auto text-xs text-muted-foreground">{moment(p.first_at)}</span>
              </li>
            ))}
          </ul>
        ) : null}
      </Modal>
    </div>
  );
}
