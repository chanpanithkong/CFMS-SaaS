"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { LifeBuoy } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { moment, platformFetch, platformFile, useAction, usePlatform } from "@/components/platform/session";
import { FileButton, useFileViewer } from "@/components/file-viewer";
import { TicketTalk } from "@/components/ticket-talk";
import { Badge, Button, FieldLabel, Input, PageHeader, Section, Select, statusToTone, Textarea } from "@/components/ui";
import { SEVERITIES, SEVERITY_TONES } from "@/lib/plans";

const LENGTHS = [
  { value: "0.5", label: "30 minutes" },
  { value: "1", label: "1 hour" },
  { value: "2", label: "2 hours" },
  { value: "4", label: "4 hours" },
];

export default function TicketPage() {
  const { id } = useParams<{ id: string }>();
  const { tr, trStatus } = useAuth();
  const { me, may } = usePlatform();
  const [ticket, setTicket] = useState<any | null>(null);
  const [agents, setAgents] = useState<any[]>([]);
  const [answer, setAnswer] = useState("");
  const [reason, setReason] = useState("");
  const [hours, setHours] = useState("1");

  const load = useCallback(async () => setTicket((await platformFetch(`/support/tickets/${id}`)).data), [id]);
  const { banner, setBanner, busy, run } = useAction(load);
  const files = useFileViewer(platformFile, (text) => setBanner({ tone: "danger", text }));
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
    platformFetch("/support/agents").then((res) => setAgents(res.data)).catch(() => {});
    // The company answers a request for access while this page is open
    const timer = setInterval(() => void load().catch(() => {}), 20_000);
    return () => clearInterval(timer);
  }, [load, setBanner]);

  if (!ticket) return <Banner value={banner} />;
  const url = `/support/tickets/${id}`;
  const open = ["open", "in_progress", "waiting_client"].includes(ticket.status);
  const mine = ticket.grants.find((g: any) => g.agent_id === me.id && ["requested", "approved", "active"].includes(g.status));
  const send = async (action: string, extra: Record<string, unknown> = {}) => {
    if (await run(`${url}/${action}`, { body: answer, ...extra })) setAnswer("");
  };
  const start = async (grant: any) => {
    // Opened before the answer arrives, otherwise the browser takes it for an advertisement
    const tab = window.open("", "_blank");
    const started = await run(`/support/access-grants/${grant.id}/start`, {}, "POST", "The workspace is open. Everything you open there is shown to the company.");
    if (!started) tab?.close();
    else if (tab) {
      tab.opener = null;
      tab.location.href = started.entry_url;
    } else window.location.href = started.entry_url; // new tabs are blocked in this browser
  };

  return (
    <div className="space-y-6">
      <PageHeader
        icon={LifeBuoy}
        title={ticket.subject}
        subtitle={`${ticket.doc_no} · ${ticket.company} · ${ticket.plan_code || "—"}`}
        badge={<><Badge tone={SEVERITY_TONES[ticket.severity]}>{trStatus(ticket.severity)}</Badge><Badge dot>{trStatus(ticket.status)}</Badge>{ticket.missed ? <Badge tone="danger">{tr("Late")}</Badge> : null}</>}
        action={ticket.status === "resolved" && may("TCK", "M") ? <Button variant="secondary" disabled={busy} onClick={() => void run(`${url}/close`, {})}>{tr("Close Ticket")}</Button> : null}
      />
      <Banner value={banner} />
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Section title="Conversation">
            <TicketTalk messages={ticket.messages} onFile={(file) => void files.open(`/support/files/${file}`)} />
            {open && may("TCK", "M") ? (
              <div className="mt-5 space-y-3">
                <Textarea value={answer} maxLength={4000} aria-label={tr("Answer")} placeholder="Write your answer" onChange={(e) => setAnswer(e.target.value)} />
                <div className="flex flex-wrap gap-2">
                  <Button disabled={busy || !answer.trim()} onClick={() => void send("reply")}>{tr("Send Answer")}</Button>
                  <Button variant="secondary" disabled={busy || !answer.trim()} onClick={() => void send("reply", { wait_for_client: true })}>{tr("Send and Wait for the Company")}</Button>
                  <Button variant="success" disabled={busy || !answer.trim()} onClick={() => void send("resolve")}>{tr("Send and Resolve")}</Button>
                  <FileButton disabled={busy} onFile={(form) => void run(`${url}/files`, form)} />
                </div>
              </div>
            ) : null}
          </Section>
        </div>
        <div className="space-y-6">
          <Section title="Details">
            <dl className="space-y-3 text-sm">
              {[
                { label: "Asked by", value: ticket.requester_name },
                { label: "Page", value: ticket.screen || "—" },
                { label: "Created", value: moment(ticket.created_at) },
                { label: "Answer before", value: moment(ticket.first_response_due_at) },
                { label: "First answer", value: moment(ticket.first_responded_at) },
              ].map((f) => (
                <div key={f.label}>
                  <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
                  <dd className="khmer-safe break-words font-medium">{f.value}</dd>
                </div>
              ))}
            </dl>
            {open && may("TCK", "M") ? (
              <div className="mt-4 space-y-4 border-t border-border pt-4">
                <div>
                  <FieldLabel>Severity</FieldLabel>
                  <Select value={ticket.severity} onChange={(severity) => void run(`${url}/severity`, { severity })} options={SEVERITIES} />
                </div>
                <div>
                  <FieldLabel>Agent</FieldLabel>
                  <Select
                    value={ticket.assigned_to || ""}
                    onChange={(agent_id) => void run(`${url}/assign`, { agent_id })}
                    options={[...(agents.some((a) => a.id === ticket.assigned_to) || !ticket.assigned_to ? [] : [{ value: ticket.assigned_to, label: ticket.agent_name }]), ...agents.map((a) => ({ value: a.id, label: a.full_name }))]}
                    placeholder="Nobody yet"
                  />
                </div>
              </div>
            ) : null}
          </Section>
          <Section title="Support Access" description="Only the company can allow it. You can look and change nothing.">
            <ul className="space-y-3 text-sm">
              {ticket.grants.map((g: any) => (
                <li key={g.id} className="rounded-lg border border-border p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium">{g.agent_name}</span>
                    <Badge tone={statusToTone(g.status)} dot>{trStatus(g.status)}</Badge>
                  </div>
                  <p className="khmer-safe mt-1 text-xs text-muted-foreground">{g.reason}</p>
                  {["approved", "active"].includes(g.status) ? <p className="khmer-safe mt-1 text-xs">{tr("Ends at")} {moment(g.expires_at)}</p> : null}
                  {g.agent_id === me.id && ["approved", "active"].includes(g.status) ? (
                    <div className="mt-2 flex gap-2">
                      <Button size="sm" disabled={busy} onClick={() => void start(g)}>{tr("Open Workspace")}</Button>
                      {g.status === "active" ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/support/access-grants/${g.id}/end`, {})}>{tr("End Access")}</Button> : null}
                    </div>
                  ) : null}
                </li>
              ))}
            </ul>
            {open && !mine && may("TCK", "C") ? (
              <div className="mt-4 space-y-3">
                <div><FieldLabel required>Reason</FieldLabel><Input value={reason} maxLength={300} onChange={(e) => setReason(e.target.value)} /></div>
                <div><FieldLabel required>How long</FieldLabel><Select value={hours} onChange={setHours} options={LENGTHS} /></div>
                <Button variant="secondary" disabled={busy || !reason.trim()} onClick={async () => (await run(`${url}/access-requests`, { reason, hours }, "POST", "The company has been asked. You see the answer here.")) && setReason("")}>{tr("Ask for Access")}</Button>
              </div>
            ) : null}
          </Section>
        </div>
      </div>
      {files.viewer}
    </div>
  );
}
