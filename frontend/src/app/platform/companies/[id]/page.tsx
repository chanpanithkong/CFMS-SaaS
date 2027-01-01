"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Building2 } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { InvitationLink } from "@/components/platform/invitation-link";
import { moment, platformFetch, TENANT_TONES, usePlatform } from "@/components/platform/session";
import { CompanySubscription } from "@/components/platform/company-subscription";
import { UsageMeters } from "@/components/usage-meters";
import { LIMIT_NAMES } from "@/lib/plans";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, Select, TableEmpty, Th } from "@/components/ui";

const ACTIONS: Record<string, { label: string; help: string; danger?: boolean }> = {
  activate: { label: "Activate", help: "The trial ends and the company goes on as a client." },
  reactivate: { label: "Reactivate", help: "Works at once." },
  restrict: { label: "Restrict", help: "Selling goes on, settings become read-only. It starts at the next trading cutoff.", danger: true },
  suspend: { label: "Suspend", help: "Only the owner can sign in, to pay and to look at the data. It starts at the next trading cutoff, so the open shift can be closed.", danger: true },
  close: { label: "Close", help: "Ends the contract. Once closed, the address stays blocked for 12 months.", danger: true },
};
const REASONS = [
  { value: "client_request", label: "The company asked for it" },
  { value: "payment", label: "Payment" },
  { value: "trial_end", label: "End of the trial" },
  { value: "abuse", label: "Abuse" },
  { value: "support", label: "Support" },
];

/** What the present status allows, in the words of the buttons. */
function actionsFor(company: any): string[] {
  if (company.planned_status) return ["reactivate"];
  return (company.allowed as string[]).map((to) => {
    if (to === "active") return company.status === "trial" ? "activate" : "reactivate";
    return { restricted: "restrict", suspended: "suspend", closing: "close", closed: "close" }[to] || "";
  }).filter(Boolean);
}

export default function CompanyPage() {
  const { id } = useParams<{ id: string }>();
  const { tr, trStatus } = useAuth();
  const { may } = usePlatform();
  const [company, setCompany] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [invitation, setInvitation] = useState<any | null>(null);
  const [action, setAction] = useState<string | null>(null);
  const [reason, setReason] = useState("client_request");
  const [note, setNote] = useState("");
  const [usage, setUsage] = useState<any | null>(null);
  const [exception, setException] = useState<any | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);
  const seesUsage = may("PLN", "V");

  const load = useCallback(async () => {
    try {
      const [one, events] = await Promise.all([platformFetch(`/tenants/${id}`), platformFetch(`/tenants/${id}/history`)]);
      setCompany(one.data);
      setHistory(events.data);
      if (seesUsage) setUsage((await platformFetch(`/tenants/${id}/usage`)).data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, [id, seesUsage]);
  useEffect(() => void load(), [load]);

  const act = async () => {
    try {
      await platformFetch(`/tenants/${id}/${action}`, { body: { row_version: company.row_version, reason, note } });
      setBanner({ tone: "success", text: "The change is saved." });
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
    setAction(null);
    setNote("");
    await load();
  };
  const propose = async () => {
    try {
      await platformFetch("/entitlement-overrides", { body: { ...exception, tenant_id: id } });
      setException(null);
      setBanner({ tone: "success", text: "The exception is proposed. Another person approves it under Plans & Extras." });
    } catch (err: any) {
      setException({ ...exception, error: err?.message });
    }
  };
  const renew = async () => {
    try {
      setInvitation((await platformFetch(`/tenants/${id}/owner-invitation`, { method: "POST", body: {} })).data);
      await load();
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };

  if (!company) return <Banner value={banner} />;
  const facts: { label: string; value: React.ReactNode }[] = [
    { label: "Address", value: company.url ? <a className="break-all text-primary hover:underline" href={company.url}>{company.hostname}</a> : "—" },
    { label: "Plan", value: company.plan_code || "—" },
    { label: "Trial ends", value: company.status === "trial" ? moment(company.trial_ends_at) : "—" },
    { label: "Company profile", value: tr(company.profile_complete ? "Complete" : "Not complete") },
    { label: "Start-up Checklist", value: company.live_at ? `${tr("Live")} · ${moment(company.live_at)}` : `${company.tasks_done} / ${company.tasks_total}` },
    { label: "Owner", value: company.owner ? `${company.owner.email} · ${tr(company.owner.accepted_at ? "Accepted" : "Invited")}` : "—" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Building2}
        title={company.name}
        subtitle={company.code}
        badge={<Badge tone={TENANT_TONES[company.status]} dot>{trStatus(company.status)}</Badge>}
        action={
          may("TEN", "M")
            ? actionsFor(company).map((a) => (
                <Button key={a} variant={ACTIONS[a].danger ? "danger" : "secondary"} onClick={() => setAction(a)}>
                  {tr(company.planned_status ? "Cancel Planned Change" : ACTIONS[a].label)}
                </Button>
              ))
            : null
        }
      />
      <Banner value={banner} />
      {company.planned_status ? (
        <Banner value={{ tone: "info", text: `${tr("Planned")}: ${trStatus(company.planned_status)} · ${moment(company.planned_at)}` }} />
      ) : null}
      {invitation ? <InvitationLink url={invitation.invitation_url} email={invitation.owner_email} /> : null}

      <Section
        title="Company"
        actions={may("TEN", "M") && company.owner && !company.owner.accepted_at ? <Button size="sm" variant="secondary" onClick={() => void renew()}>{tr("New Invitation Link")}</Button> : null}
      >
        <dl className="grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-3">
          {facts.map((f) => (
            <div key={f.label}>
              <dt className="khmer-safe text-xs text-muted-foreground">{tr(f.label)}</dt>
              <dd className="khmer-safe font-medium">{f.value}</dd>
            </div>
          ))}
        </dl>
      </Section>

      {usage ? (
        <Section
          title="Usage"
          description={`${usage.plan?.code} · ${tr("Version")} ${usage.plan?.version} · ${usage.period_start} – ${usage.period_end}`}
          actions={may("PLN", "C") ? <Button size="sm" variant="secondary" onClick={() => setException({ feature_code: "max_terminals", limit_value: "", ends_on: "", reason: "" })}>{tr("Propose Exception")}</Button> : null}
        >
          <UsageMeters meters={usage.meters} />
        </Section>
      ) : null}

      {may("SUB", "V") && company.plan_code ? <CompanySubscription tenantId={id} onChange={load} /> : null}

      <Section title="History" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>In effect from</Th>
                <Th>Change</Th>
                <Th>Reason</Th>
                <Th>By</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {history.length === 0 ? <TableEmpty colSpan={4} /> : null}
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(h.effective_at)}</td>
                  <td className="khmer-safe px-4 py-3">{h.from_status ? `${trStatus(h.from_status)} → ` : ""}{trStatus(h.to_status)}</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{tr(REASONS.find((r) => r.value === h.reason_code)?.label || h.reason_code)}{h.note ? ` · ${h.note}` : ""}</td>
                  <td className="px-4 py-3 text-xs">{h.by || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={action !== null}
        onClose={() => setAction(null)}
        title={action ? ACTIONS[action].label : ""}
        subtitle={action ? ACTIONS[action].help : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setAction(null)}>{tr("Cancel")}</Button>
            <Button variant={action && ACTIONS[action].danger ? "danger" : "primary"} onClick={() => void act()}>{tr("Confirm")}</Button>
          </>
        }
      >
        <div className="space-y-4">
          <div>
            <FieldLabel required>Reason</FieldLabel>
            <Select value={reason} onChange={setReason} options={REASONS} />
          </div>
          <div>
            <FieldLabel>Note</FieldLabel>
            <Input value={note} onChange={(e) => setNote(e.target.value)} maxLength={300} />
          </div>
        </div>
      </Modal>

      <Modal
        open={exception !== null}
        onClose={() => setException(null)}
        title="Propose Exception"
        subtitle="Another limit for this company until a date. Another person must approve it."
        footer={
          <>
            <Button variant="ghost" onClick={() => setException(null)}>{tr("Cancel")}</Button>
            <Button onClick={() => void propose()}>{tr("Propose")}</Button>
          </>
        }
      >
        {exception ? (
          <div className="space-y-4">
            {exception.error ? <Banner value={{ tone: "danger", text: exception.error }} /> : null}
            <div>
              <FieldLabel required>Limit</FieldLabel>
              <Select value={exception.feature_code} onChange={(feature_code) => setException({ ...exception, feature_code })} options={["max_outlets", "max_terminals", "max_users"].map((c) => ({ value: c, label: LIMIT_NAMES[c].label }))} />
            </div>
            <div><FieldLabel required>New limit</FieldLabel><Input inputMode="numeric" value={exception.limit_value} onChange={(e) => setException({ ...exception, limit_value: e.target.value })} /></div>
            <div><FieldLabel required>Ends on</FieldLabel><Input type="date" value={exception.ends_on} onChange={(e) => setException({ ...exception, ends_on: e.target.value })} /></div>
            <div><FieldLabel required>Reason</FieldLabel><Input value={exception.reason} maxLength={300} onChange={(e) => setException({ ...exception, reason: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
