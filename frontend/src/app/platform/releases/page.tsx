"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, Rocket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner } from "@/components/banner";
import { platformFetch, useAction, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, Modal, PageHeader, Section, Select, TableEmpty, Th } from "@/components/ui";

export default function ReleasesPage() {
  const { tr } = useAuth();
  const { may } = usePlatform();
  const [flags, setFlags] = useState<any[]>([]);
  const [companies, setCompanies] = useState<any[]>([]);
  const [fresh, setFresh] = useState<any | null>(null);
  const [flag, setFlag] = useState<any | null>(null);

  const load = useCallback(async () => setFlags((await platformFetch("/feature-flags")).data), []);
  const { banner, setBanner, busy, run } = useAction(load);
  useEffect(() => {
    load().catch((err) => setBanner({ tone: "danger", text: err?.message }));
    platformFetch("/tenants?page_size=100").then((res) => setCompanies(res.items)).catch(() => {});
  }, [load, setBanner]);

  const nameOf = (id: string) => companies.find((c) => c.id === id)?.name || id;
  return (
    <div className="space-y-6">
      <PageHeader
        icon={Rocket}
        title="Feature Releases"
        subtitle="First a few chosen companies, then a part of all. A company that has a feature keeps it while the part grows."
        action={may("FLG", "C") ? <Button onClick={() => setFresh({ code: "", note: "", removal_due_on: "" })}><Plus className="size-4" />{tr("New Feature")}</Button> : null}
      />
      <Banner value={banner} />
      <Section title="Features" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Feature</Th>
                <Th align="right">Part of all companies</Th>
                <Th>Chosen companies</Th>
                <Th align="right">On for</Th>
                <Th>Remove before</Th>
                <Th align="right">Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {flags.length === 0 ? <TableEmpty message="No features are being released" colSpan={6} /> : null}
              {flags.map((f) => (
                <tr key={f.id}>
                  <td className="px-4 py-3"><p className="font-mono text-xs font-semibold">{f.code}</p><p className="khmer-safe text-xs text-muted-foreground">{f.note}</p></td>
                  <td className="px-4 py-3 text-right tabular-nums">{f.rollout_percent}%</td>
                  <td className="khmer-safe px-4 py-3 text-xs">{f.pilots.join(", ") || "—"}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{f.enabled_for} / {f.companies}</td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{f.removal_due_on} {f.overdue ? <Badge tone="warning">{tr("Overdue")}</Badge> : null}</td>
                  <td className="px-4 py-3">
                    {may("FLG", "M") ? (
                      <div className="flex justify-end gap-2">
                        <Button size="sm" variant="secondary" onClick={() => setFlag({ ...f })}>{tr("Change")}</Button>
                        {f.rollout_percent || f.tenant_allowlist.length ? (
                          <Button size="sm" variant="danger" disabled={busy} onClick={() => void run(`/feature-flags/${f.id}/rollout`, { row_version: f.row_version, rollout_percent: 0, tenant_allowlist: [] }, "POST", "The feature is off for everybody within a minute.")}>{tr("Switch Off")}</Button>
                        ) : (
                          <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(`/feature-flags/${f.id}`, undefined, "DELETE")}>{tr("Delete")}</Button>
                        )}
                      </div>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Modal
        open={fresh !== null}
        onClose={() => setFresh(null)}
        title="New Feature"
        subtitle="It starts switched off."
        footer={
          <>
            <Button variant="ghost" onClick={() => setFresh(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy} onClick={async () => (await run("/feature-flags", fresh)) && setFresh(null)}>{tr("Save")}</Button>
          </>
        }
      >
        {fresh ? (
          <div className="space-y-4">
            {banner?.tone === "danger" ? <Banner value={banner} /> : null}
            <div><FieldLabel required>Name in the code</FieldLabel><Input value={fresh.code} maxLength={48} spellCheck={false} onChange={(e) => setFresh({ ...fresh, code: e.target.value.toLowerCase() })} /></div>
            <div><FieldLabel>Note</FieldLabel><Input value={fresh.note} maxLength={300} onChange={(e) => setFresh({ ...fresh, note: e.target.value })} /></div>
            <div><FieldLabel required>Remove before</FieldLabel><Input type="date" value={fresh.removal_due_on} onChange={(e) => setFresh({ ...fresh, removal_due_on: e.target.value })} /></div>
          </div>
        ) : null}
      </Modal>

      <Modal
        open={flag !== null}
        onClose={() => setFlag(null)}
        title={flag?.code || ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setFlag(null)}>{tr("Cancel")}</Button>
            <Button disabled={busy} onClick={async () => (await run(`/feature-flags/${flag.id}/rollout`, { row_version: flag.row_version, rollout_percent: flag.rollout_percent, tenant_allowlist: flag.tenant_allowlist })) && setFlag(null)}>{tr("Save")}</Button>
          </>
        }
      >
        {flag ? (
          <div className="space-y-4">
            {banner?.tone === "danger" ? <Banner value={banner} /> : null}
            <div><FieldLabel required>Part of all companies (%)</FieldLabel><Input inputMode="numeric" value={flag.rollout_percent} onChange={(e) => setFlag({ ...flag, rollout_percent: e.target.value })} /></div>
            <div>
              <FieldLabel>Chosen companies</FieldLabel>
              <Select
                value=""
                placeholder="Add a company"
                onChange={(id) => setFlag({ ...flag, tenant_allowlist: [...flag.tenant_allowlist, id] })}
                options={companies.filter((c) => !flag.tenant_allowlist.includes(c.id)).map((c) => ({ value: c.id, label: c.name }))}
              />
              <ul className="mt-2 flex flex-wrap gap-2">
                {flag.tenant_allowlist.map((id: string) => (
                  <li key={id}>
                    <Button size="xs" variant="outline" aria-label={`${tr("Remove")}: ${nameOf(id)}`} onClick={() => setFlag({ ...flag, tenant_allowlist: flag.tenant_allowlist.filter((x: string) => x !== id) })}>{nameOf(id)} ×</Button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}
