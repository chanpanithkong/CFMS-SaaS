"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Users } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { moment, platformFetch, usePlatform } from "@/components/platform/session";
import { Badge, Button, FieldLabel, Input, PageHeader, Section, Select, Th } from "@/components/ui";

const ROLES = [
  { value: "PADM", label: "Platform administrator" },
  { value: "PSUP", label: "Support agent" },
  { value: "PFIN", label: "Platform billing officer" },
  { value: "POPS", label: "Platform operations engineer" },
];
const EMPTY = { email: "", full_name: "", role_code: "PSUP" };

export default function PlatformUsersPage() {
  const { tr } = useAuth();
  const { me } = usePlatform();
  const [rows, setRows] = useState<any[]>([]);
  const [form, setForm] = useState(EMPTY);
  const [created, setCreated] = useState<any | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);

  const load = useCallback(() => platformFetch("/users").then((res) => setRows(res.data)).catch((err) => setBanner({ tone: "danger", text: err?.message })), []);
  useEffect(() => void load(), [load]);

  const save = async (path: string, method: string, body: unknown) => {
    setBanner(null);
    try {
      const { data } = await platformFetch(path, { method, body });
      await load();
      return data;
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };
  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    const data = await save("/users", "POST", form);
    if (data) {
      setCreated(data);
      setForm(EMPTY);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader icon={Users} title="Platform Users" subtitle="The team that runs the platform. These accounts open no company." />
      <Banner value={banner} />
      {created ? (
        <div className="rounded-lg border border-info/25 bg-info-soft p-4">
          <p className="khmer-safe text-sm">{tr("Temporary password")} · {created.email}: <span className="font-mono font-bold">{created.temporary_password}</span></p>
          <p className="khmer-safe mt-1 text-xs text-muted-foreground">{tr("Give this to the person yourself. It is shown only once and works until they choose their own password.")}</p>
        </div>
      ) : null}
      <Section title="New Account">
        <form onSubmit={create} className="grid items-end gap-4 sm:grid-cols-4">
          <div>
            <FieldLabel required>Full Name</FieldLabel>
            <Input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} maxLength={160} required />
          </div>
          <div>
            <FieldLabel required>Email Address</FieldLabel>
            <Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
          </div>
          <div>
            <FieldLabel required>Role</FieldLabel>
            <Select value={form.role_code} onChange={(role_code) => setForm({ ...form, role_code })} options={ROLES} />
          </div>
          <Button type="submit">{tr("Create Account")}</Button>
        </form>
      </Section>
      <Section title="Accounts" flush>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr>
                <Th>Full Name</Th>
                <Th>Role</Th>
                <Th>2FA</Th>
                <Th>Last sign-in</Th>
                <Th>Actions</Th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium">{u.full_name}</p>
                    <p className="text-xs text-muted-foreground">{u.email}</p>
                  </td>
                  <td className="khmer-safe px-4 py-3 text-xs">{tr(u.role_name)}</td>
                  <td className="px-4 py-3"><Badge tone={u.enrolled ? "success" : "warning"}>{u.enrolled ? "Enabled" : "Not set up yet"}</Badge></td>
                  <td className="whitespace-nowrap px-4 py-3 text-xs">{moment(u.last_sign_in_at)}</td>
                  <td className="px-4 py-3">
                    {u.id === me.id ? null : (
                      <Button size="sm" variant={u.is_active ? "danger" : "secondary"} onClick={() => void save(`/users/${u.id}`, "PATCH", { row_version: u.row_version, is_active: !u.is_active })}>
                        {tr(u.is_active ? "Block" : "Unblock")}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
