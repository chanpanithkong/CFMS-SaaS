"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Megaphone, Plus } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { moment, platformFetch, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, Select, TableEmpty, Textarea, Th } from "@/components/ui";
import { COMPONENT_NAMES } from "@/lib/status";

const TONES: Record<string, "success" | "info" | "neutral" | "warning" | "danger"> = {
  shown: "success", planned: "info", draft: "neutral", over: "neutral", retired: "neutral", investigating: "danger", identified: "warning", monitoring: "info", resolved: "success",
};
const LEVELS = [
  { value: "critical", label: "Critical: it does not work" },
  { value: "major", label: "Major: it works badly" },
  { value: "minor", label: "Minor: hardly noticed" },
];
/** datetime-local has no time zone; the browser knows it. */
const local = (iso: string) => {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
};

export default function NoticesPage() {
  const { tr, trStatus } = useAuth();
  const { may } = usePlatform();
  const [notices, setNotices] = useState<any[]>([]);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [plans, setPlans] = useState<string[]>([]);
  const [notice, setNotice] = useState<any | null>(null);
  const [incident, setIncident] = useState<any | null>(null);

  const seesPlans = may("PLN", "V");
  const load = useCallback(async () => {
    const [n, i] = await Promise.all([platformFetch("/announcements"), platformFetch("/incidents")]);
    setNotices(n.data);
    setIncidents(i.data);
  }, []);
  const { banner, setBanner, busy, run } = useAction(load);
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
    if (seesPlans) platformFetch("/plans").then((res) => setPlans([...new Set<string>(res.data.map((p: any) => p.code))])).catch(() => {});
  }, [load, setBanner, seesPlans]);

  const editNotice = (n?: any) => {
    const now = Date.now();
    setNotice(
      n
        ? { ...n, starts_at: local(n.starts_at), ends_at: local(n.ends_at), plan: n.audience.plans?.[0] || "" }
        : { title_en: "", title_km: "", body_en: "", body_km: "", plan: "", starts_at: local(new Date(now).toISOString()), ends_at: local(new Date(now + 7 * 86_400_000).toISOString()) }
    );
  };
  const saveNotice = async (publish: boolean) => {
    const { id, plan, title_en, title_km, body_en, body_km, row_version } = notice;
    const body = {
      title_en, title_km, body_en, body_km, row_version, audience: plan ? { plans: [plan] } : { all: true },
      starts_at: notice.starts_at ? new Date(notice.starts_at).toISOString() : undefined, ends_at: notice.ends_at ? new Date(notice.ends_at).toISOString() : undefined,
    };
    const saved = await run(id ? `/announcements/${id}` : "/announcements", body, id ? "PATCH" : "POST");
    if (saved && (!publish || (await run(`/announcements/${saved.id}/publish`, { row_version: saved.row_version }, "POST", "The notice is published.")))) setNotice(null);
  };
  const saveIncident = async () => {
    const { id, status, to, row_version, message_en, message_km, severity, component, publish } = incident;
    const saved = id
      ? await run(to === "resolved" ? `/incidents/${id}/resolve` : `/incidents/${id}/update`, { row_version, status: to || status, message_en, message_km })
      : await run("/incidents", { severity, component, message_en, message_km });
    if (saved && !id && publish) await run(`/incidents/${saved.id}/publish`, { row_version: saved.row_version }, "POST", "The incident is on the status page.");
    if (saved) setIncident(null);
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={Megaphone} title="Notices & Incidents" subtitle="Notices appear inside the workspaces. Incidents appear on the public status page, which also works while the system does not." action={<a href="/status/" target="_blank" rel="noreferrer" className="khmer-safe text-sm font-medium text-primary hover:underline">{tr("Open Status Page")}</a>} />
      <Banner value={banner} />

      <Section title="Incidents" flush actions={may("INC", "C") ? <Button size="sm" variant="secondary" onClick={() => setIncident({ severity: "major", component: "ordering", message_en: "", message_km: "", publish: true })}><Plus className="size-4" />{tr("New Incident")}</Button> : null}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Part</Th>
                <Th>Message</Th>
                <Th>Status</Th>
                <Th>Started</Th>
                <Th>Resolved</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {incidents.length === 0 ? <TableEmpty message="No incidents" colSpan={6} /> : null}
              {incidents.map((i) => (
                <tr key={i.id}>
                  <td className="khmer-safe px-4 py-3 font-medium">{tr(COMPONENT_NAMES[i.component].label)}<p className="text-xs text-muted-foreground">{trStatus(i.severity)}</p></td>
                  <td className="max-w-sm px-4 py-3 text-xs"><p>{i.message_en}</p><p className="khmer-safe text-muted-foreground">{i.message_km}</p></td>
                  <td className="space-y-1 px-4 py-3"><Badge tone={TONES[i.status]} dot>{trStatus(i.status)}</Badge>{i.published_at ? null : <Badge>{tr("Not public")}</Badge>}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(i.started_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(i.resolved_at)}</td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {!i.published_at && may("INC", "M") ? <Button size="sm" disabled={busy} onClick={() => void run(`/incidents/${i.id}/publish`, { row_version: i.row_version })}>{tr("Publish")}</Button> : null}
                      {i.status !== "resolved" && may("INC", "M") ? <Button size="sm" variant="secondary" onClick={() => setIncident({ ...i, to: i.next[0] })}>{tr("Update")}</Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Notices" flush actions={may("NTC", "C") ? <Button size="sm" variant="secondary" onClick={() => editNotice()}><Plus className="size-4" />{tr("New Notice")}</Button> : null}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Title</Th>
                <Th>For</Th>
                <Th>Shown from</Th>
                <Th>Until</Th>
                <Th>Status</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {notices.length === 0 ? <TableEmpty message="No notices" colSpan={6} /> : null}
              {notices.map((n) => (
                <tr key={n.id}>
                  <td className="px-4 py-3"><p className="font-medium">{n.title_en}</p><p className="khmer-safe text-xs text-muted-foreground">{n.title_km}</p></td>
                  <td className="khmer-safe px-4 py-3 text-xs">{n.audience.all ? tr("All companies") : n.audience.plans ? n.audience.plans.join(", ") : `${n.audience.tenants.length} ${tr("companies")}`}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(n.starts_at)}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(n.ends_at)}</td>
                  <td className="px-4 py-3"><Badge tone={TONES[n.status]} dot>{trStatus(n.status)}</Badge></td>
                  <td className="px-4 py-3">
                    <div className="flex justify-end gap-2">
                      {n.status === "draft" && may("NTC", "U") ? <Button size="sm" variant="secondary" onClick={() => editNotice(n)}>{tr("Edit")}</Button> : null}
                      {["shown", "planned"].includes(n.status) && may("NTC", "M") ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/announcements/${n.id}/retire`, { row_version: n.row_version })}>{tr("Retire")}</Button> : null}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={notice !== null}
        onClose={() => setNotice(null)}
        maxWidth="max-w-2xl"
        title={notice?.id ? "Edit Notice" : "New Notice"}
        subtitle="In both languages. A published notice cannot be changed, only retired."
        footer={
          <>
            <Button variant="ghost" onClick={() => setNotice(null)}>{tr("Cancel")}</Button>
            <Button variant="secondary" disabled={busy} onClick={() => void saveNotice(false)}>{tr("Save Draft")}</Button>
            {may("NTC", "M") ? <Button disabled={busy} onClick={() => void saveNotice(true)}>{tr("Publish")}</Button> : null}
          </>
        }
      >
        {notice ? (
          <div className="grid gap-4 sm:grid-cols-2">
            {banner?.tone === "danger" ? <div className="sm:col-span-2"><Banner value={banner} /></div> : null}
            <div><FieldLabel required>Title (English)</FieldLabel><Input value={notice.title_en} maxLength={160} onChange={(e) => setNotice({ ...notice, title_en: e.target.value })} /></div>
            <div><FieldLabel required>Title (Khmer)</FieldLabel><Input value={notice.title_km} maxLength={160} onChange={(e) => setNotice({ ...notice, title_km: e.target.value })} /></div>
            <div><FieldLabel>Text (English)</FieldLabel><Textarea value={notice.body_en} maxLength={2000} onChange={(e) => setNotice({ ...notice, body_en: e.target.value })} /></div>
            <div><FieldLabel>Text (Khmer)</FieldLabel><Textarea value={notice.body_km} maxLength={2000} onChange={(e) => setNotice({ ...notice, body_km: e.target.value })} /></div>
            <div><FieldLabel>Shown from</FieldLabel><Input type="datetime-local" value={notice.starts_at} onChange={(e) => setNotice({ ...notice, starts_at: e.target.value })} /></div>
            <div><FieldLabel required>Until</FieldLabel><Input type="datetime-local" value={notice.ends_at} onChange={(e) => setNotice({ ...notice, ends_at: e.target.value })} /></div>
            <div><FieldLabel>For</FieldLabel><Select value={notice.plan} onChange={(plan) => setNotice({ ...notice, plan })} options={[{ value: "", label: "All companies" }, ...plans.map((p) => ({ value: p, label: p }))]} /></div>
          </div>
        ) : null}
      </Modal>

      <Modal
        open={incident !== null}
        onClose={() => setIncident(null)}
        maxWidth="max-w-2xl"
        title={incident?.id ? "Update Incident" : "New Incident"}
        subtitle="Say what the guests and staff notice, and what they can do now."
        footer={
          <>
            <Button variant="ghost" onClick={() => setIncident(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy} onClick={() => void saveIncident()}>{tr("Save")}</Button>
          </>
        }
      >
        {incident ? (
          <div className="grid gap-4 sm:grid-cols-2">
            {banner?.tone === "danger" ? <div className="sm:col-span-2"><Banner value={banner} /></div> : null}
            {incident.id ? (
              <div className="sm:col-span-2">
                <FieldLabel required>Status</FieldLabel>
                <Select value={incident.to} onChange={(to) => setIncident({ ...incident, to })} options={[incident.status, ...incident.next].map((s: string) => ({ value: s, label: trStatus(s) }))} />
              </div>
            ) : (
              <>
                <div><FieldLabel required>Part</FieldLabel><Select value={incident.component} onChange={(component) => setIncident({ ...incident, component })} options={Object.entries(COMPONENT_NAMES).map(([value, c]) => ({ value, label: c.label }))} /></div>
                <div><FieldLabel required>Severity</FieldLabel><Select value={incident.severity} onChange={(severity) => setIncident({ ...incident, severity })} options={LEVELS} /></div>
              </>
            )}
            <div><FieldLabel required>Text (English)</FieldLabel><Textarea value={incident.message_en} maxLength={2000} onChange={(e) => setIncident({ ...incident, message_en: e.target.value })} /></div>
            <div><FieldLabel required>Text (Khmer)</FieldLabel><Textarea value={incident.message_km} maxLength={2000} onChange={(e) => setIncident({ ...incident, message_km: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
