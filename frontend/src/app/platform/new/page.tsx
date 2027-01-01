"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Circle, Plus, XCircle } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { InvitationLink } from "@/components/platform/invitation-link";
import { platformFetch } from "@/components/platform/session";
import { Button, FieldLabel, Input, PageHeader, Section, Select } from "@/components/ui";

const STEPS: Record<string, { label: string }> = {
  tenant: { label: "Company and address" },
  roles: { label: "Roles and permissions" },
  outlet: { label: "First outlet" },
  terminal: { label: "First register" },
  owner: { label: "Invitation for the owner" },
  subscription: { label: "Trial of the plan" },
  finish: { label: "Checklist and opening" },
};

const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
const EMPTY = { company_name: "", workspace_address: "", outlet_name: "", outlet_code: "MAIN", owner_email: "", plan_code: "STARTER" };

export default function NewCompanyPage() {
  const { tr } = useAuth();
  const [form, setForm] = useState(EMPTY);
  const [operationKey, setOperationKey] = useState("");
  const [plans, setPlans] = useState<any[]>([]);
  const [run, setRun] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    setOperationKey(newKey());
    platformFetch("/plans?offered=true").then((res) => setPlans(res.data)).catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, []);

  const send = async (path: string, body: unknown) => {
    setBusy(true);
    setBanner(null);
    try {
      const { data } = await platformFetch(path, { body });
      setRun(data);
      if (data.status === "failed") setBanner({ tone: "danger", text: "A step failed. The workspace stays closed until the run is complete." });
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    } finally {
      setBusy(false);
    }
  };
  const field = (name: keyof typeof EMPTY) => ({ value: form[name], onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [name]: e.target.value }) });
  const restart = () => {
    setRun(null);
    setForm(EMPTY);
    setOperationKey(newKey());
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={Plus} title="New Company" subtitle="Creates an empty workspace. The owner enters the company details, the menu and the staff." />
      <Banner value={banner} />
      {run ? (
        <Section title={run.company_name} description={run.hostname}>
          <ol className="mb-5 space-y-2">
            {run.steps.map((s: any) => (
              <li key={s.code} className="khmer-safe flex items-center gap-2.5 text-sm">
                {s.done ? <CheckCircle2 className="size-4 text-success" /> : s.failed ? <XCircle className="size-4 text-danger" /> : <Circle className="size-4 text-muted-foreground" />}
                {tr(STEPS[s.code].label)}
                {s.failed ? <span className="font-mono text-xs text-danger">{run.last_error_code}</span> : null}
              </li>
            ))}
          </ol>
          {run.invitation_url ? <InvitationLink url={run.invitation_url} email={run.owner_email} /> : null}
          <div className="mt-5 flex flex-wrap gap-2">
            {run.status === "failed" ? (
              <Button disabled={busy} onClick={() => void send(`/provisioning-runs/${run.id}/retry`, {})}>{tr("Try Again")}</Button>
            ) : (
              <Link href={`/platform/companies/${run.tenant_id}`} className="khmer-safe inline-flex min-h-9 items-center rounded-lg border border-border px-4 text-sm font-medium hover:bg-accent">{tr("Open Company")}</Link>
            )}
            <Button variant="ghost" onClick={restart}>{tr("Create Another")}</Button>
          </div>
        </Section>
      ) : (
        <Section>
          <form onSubmit={(e) => { e.preventDefault(); void send("/provisioning-runs", { ...form, operation_key: operationKey }); }} className="grid gap-4 sm:grid-cols-2">
            <div>
              <FieldLabel required>Company Name</FieldLabel>
              <Input {...field("company_name")} maxLength={200} required />
            </div>
            <div>
              <FieldLabel required>Workspace Address</FieldLabel>
              <Input {...field("workspace_address")} minLength={3} maxLength={40} autoCapitalize="none" spellCheck={false} required />
              <p className="khmer-safe mt-1 text-xs text-muted-foreground">{tr("3 to 40 letters a-z, digits or hyphens. It cannot be changed here later.")}</p>
            </div>
            <div>
              <FieldLabel required>First Outlet Name</FieldLabel>
              <Input {...field("outlet_name")} maxLength={200} required />
            </div>
            <div>
              <FieldLabel required>Outlet Code</FieldLabel>
              <Input {...field("outlet_code")} maxLength={16} required />
            </div>
            <div>
              <FieldLabel required>Email of the Owner</FieldLabel>
              <Input type="email" {...field("owner_email")} maxLength={160} required />
            </div>
            <div>
              <FieldLabel required>Plan</FieldLabel>
              <Select
                value={form.plan_code}
                onChange={(plan_code) => setForm({ ...form, plan_code })}
                options={plans.map((p) => ({ value: p.code, label: Number(p.monthly_price) ? `${p.code} · ${p.currency} ${Number(p.monthly_price).toFixed(2)}` : p.code }))}
              />
            </div>
            <div className="sm:col-span-2">
              <Button type="submit" disabled={busy || !operationKey}>{busy ? tr("Creating...") : tr("Create Workspace")}</Button>
            </div>
          </form>
        </Section>
      )}
    </div>
  );
}
