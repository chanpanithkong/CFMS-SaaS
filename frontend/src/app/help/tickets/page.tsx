"use client";

import React, { useCallback, useEffect, useState } from "react";
import { LifeBuoy, Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { FileButton, useFileViewer } from "@/components/file-viewer";
import { TicketTalk } from "@/components/ticket-talk";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, Select, TableEmpty, Textarea, Th } from "@/components/ui";
import { apiFetch, fetchFile } from "@/lib/api";
import { moment } from "@/lib/moment";
import { SEVERITIES, SEVERITY_TONES } from "@/lib/plans";

export default function HelpTicketsPage() {
  const { user, can, tr, trStatus } = useAuth();
  const [rows, setRows] = useState<any[]>([]);
  const [fresh, setFresh] = useState<any | null>(null);
  const [ticket, setTicket] = useState<any | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);
  const files = useFileViewer(fetchFile, (text) => setBanner({ tone: "danger", text }));
  const mayWrite = can("PAD", "create");

  const load = useCallback(async () => {
    try {
      setRows((await apiFetch("/support/tickets")).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, []);
  useEffect(() => {
    if (!user) return;
    void load();
    if (new URLSearchParams(window.location.search).get("new") === "plan") {
      setFresh({ subject: tr("We would like a larger plan"), body: "", severity: "low", screen: "/subscription/usage" });
    }
    // Only when the page opens
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, load]);

  const show = async (id: string) => {
    try {
      setAnswer("");
      setTicket((await apiFetch(`/support/tickets/${id}`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const send = async (path: string, body: unknown, after: (data: any) => void) => {
    setBusy(true);
    setBanner(null);
    try {
      after((await apiFetch(path, { method: "POST", body: body instanceof FormData ? body : JSON.stringify(body) })).data);
      await load();
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        icon={LifeBuoy}
        title="Help & Tickets"
        subtitle="Questions and problems for the team that runs the system"
        action={mayWrite ? <Button onClick={() => setFresh({ subject: "", body: "", severity: "normal", screen: "" })}><Plus className="size-4" />{tr("New Ticket")}</Button> : null}
      />
      {fresh || ticket ? null : <Banner value={banner} />}
      <Section title="Tickets" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Ticket</Th>
                <Th>Severity</Th>
                <Th>Status</Th>
                <Th>Answer before</Th>
                <Th>Created</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.length === 0 ? <TableEmpty message="No tickets" colSpan={5} /> : null}
              {rows.map((t) => (
                <tr key={t.id} className="hover:bg-muted/40">
                  <td className="px-4 py-3">
                    <button type="button" onClick={() => void show(t.id)} className="khmer-safe text-left font-medium text-primary hover:underline">{t.subject}</button>
                    <p className="font-mono text-xs text-muted-foreground">{t.doc_no}</p>
                  </td>
                  <td className="px-4 py-3"><Badge tone={SEVERITY_TONES[t.severity]}>{trStatus(t.severity)}</Badge></td>
                  <td className="px-4 py-3"><Badge dot>{trStatus(t.status)}</Badge></td>
                  <td className="khmer-safe whitespace-nowrap px-4 py-3 text-xs">{t.first_responded_at ? tr("Answered") : moment(t.first_response_due_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(t.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={fresh !== null}
        onClose={() => setFresh(null)}
        title="New Ticket"
        subtitle="Never write a password or a card number here."
        footer={
          <>
            <Button variant="ghost" onClick={() => setFresh(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy || !fresh?.subject.trim() || !fresh?.body.trim()} onClick={() => void send("/support/tickets", fresh, () => setFresh(null))}>{tr("Send")}</Button>
          </>
        }
      >
        {fresh ? (
          <div className="space-y-4">
            <Banner value={banner} />
            <div><FieldLabel required>Subject</FieldLabel><Input value={fresh.subject} maxLength={200} onChange={(e) => setFresh({ ...fresh, subject: e.target.value })} /></div>
            <div><FieldLabel required>How bad is it?</FieldLabel><Select value={fresh.severity} onChange={(severity) => setFresh({ ...fresh, severity })} options={SEVERITIES} /></div>
            <div><FieldLabel required>What happened?</FieldLabel><Textarea rows={6} value={fresh.body} maxLength={4000} onChange={(e) => setFresh({ ...fresh, body: e.target.value })} /></div>
            <div><FieldLabel>On which page?</FieldLabel><Input value={fresh.screen} maxLength={200} onChange={(e) => setFresh({ ...fresh, screen: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>

      <Modal open={ticket !== null} onClose={() => setTicket(null)} maxWidth="max-w-2xl" title={ticket?.subject || ""} subtitle={ticket ? `${ticket.doc_no} · ${trStatus(ticket.status)}` : ""}>
        {ticket ? (
          <div className="space-y-4">
            <Banner value={banner} />
            <TicketTalk messages={ticket.messages} onFile={(id) => void files.open(`/support/files/${id}`)} />
            {mayWrite && ticket.status !== "closed" ? (
              <div className="space-y-3">
                <Textarea value={answer} maxLength={4000} aria-label={tr("Answer")} placeholder="Write your answer" onChange={(e) => setAnswer(e.target.value)} />
                <div className="flex flex-wrap gap-2">
                <Button disabled={busy || !answer.trim()} onClick={() => void send(`/support/tickets/${ticket.id}/${ticket.status === "resolved" ? "reopen" : "reply"}`, { body: answer }, (data) => { setTicket(data); setAnswer(""); })}>
                  {tr(ticket.status === "resolved" ? "Not Solved: Open Again" : "Send Answer")}
                </Button>
                {ticket.status === "resolved" ? null : <FileButton disabled={busy} onFile={(form) => void send(`/support/tickets/${ticket.id}/files`, form, () => void show(ticket.id))} />}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </Modal>
      {files.viewer}
    </div>
  );
}
