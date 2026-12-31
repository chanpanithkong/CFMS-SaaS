"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { KeyRound } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { LanguageMenu } from "@/components/language-menu";
import { Button, FieldLabel, Input } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface Invitation {
  company: string;
  email: string;
}

export default function InvitationPage() {
  const router = useRouter();
  const { applySessionBundle, tr } = useAuth();
  const [token, setToken] = useState("");
  const [invitation, setInvitation] = useState<Invitation | null>(null);
  const [fullName, setFullName] = useState("");
  const [loginName, setLoginName] = useState("");
  const [password, setPassword] = useState("");
  const [repeated, setRepeated] = useState("");
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);

  useEffect(() => {
    // The token stands behind '#', so it never reaches a server log
    const raw = window.location.hash.slice(1);
    setToken(raw);
    apiFetch("/security/invitations/check", { method: "POST", skipAuth: true, body: JSON.stringify({ token: raw }) })
      .then(({ data }) => {
        setInvitation(data);
        setLoginName(data.email);
      })
      .catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, []);

  const accept = async (e: React.FormEvent) => {
    e.preventDefault();
    if (password !== repeated) return setBanner({ tone: "danger", text: "The two passwords are not the same." });
    setBusy(true);
    setBanner(null);
    try {
      const { data } = await apiFetch("/security/invitations/accept", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({ token, full_name: fullName, login_name: loginName, password }),
      });
      applySessionBundle(data);
      router.replace("/account");
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
      setBusy(false);
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-md rounded-xl border border-border bg-card p-6 shadow-sm">
        <div className="mb-4 flex justify-end">
          <LanguageMenu />
        </div>
        <h1 className="khmer-safe text-2xl font-semibold tracking-tight text-foreground">{invitation ? invitation.company : tr("Invitation")}</h1>
        <p className="khmer-safe mb-6 mt-1 text-sm text-muted-foreground">{tr("Make your account. Next, you connect an authenticator app to protect the company.")}</p>
        <Banner value={banner} />
        {invitation ? (
          <form onSubmit={accept} className="mt-4 space-y-4">
            <div>
              <FieldLabel required>Your Full Name</FieldLabel>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} autoComplete="name" maxLength={160} autoFocus required />
            </div>
            <div>
              <FieldLabel required>Login Name</FieldLabel>
              <Input value={loginName} onChange={(e) => setLoginName(e.target.value)} autoComplete="username" autoCapitalize="none" required />
            </div>
            <div>
              <FieldLabel required>Password</FieldLabel>
              <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" minLength={12} required />
              <p className="khmer-safe mt-1 text-xs text-muted-foreground">{tr("At least 12 characters, with letters and digits or signs.")}</p>
            </div>
            <div>
              <FieldLabel required>Repeat New Password</FieldLabel>
              <Input type="password" value={repeated} onChange={(e) => setRepeated(e.target.value)} autoComplete="new-password" minLength={12} required />
            </div>
            <Button type="submit" size="lg" className="w-full" disabled={busy}>
              <KeyRound className="size-4" />
              {tr("Create Account")}
            </Button>
          </form>
        ) : null}
      </div>
    </main>
  );
}
