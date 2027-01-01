"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Building2, KeyRound, LogOut } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { LanguageMenu } from "@/components/language-menu";
import { Badge, Button, FieldLabel, Input } from "@/components/ui";
import { ApiClientError, readFile } from "@/lib/api";

/** The operator's team. Its sign-in has nothing in common with that of a company, so it has its own key and ends with the window. */
const KEY = "cfms_platform_token";

interface Person {
  id: string;
  full_name: string;
  role_name: string;
  rights: Record<string, string>;
}

const PlatformContext = createContext<{ me: Person; may: (module: string, letter: string) => boolean } | null>(null);

export function usePlatform() {
  const ctx = useContext(PlatformContext);
  if (!ctx) throw new Error("usePlatform must be used inside PlatformShell");
  return ctx;
}

export async function platformFetch<T = any>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  const token = window.sessionStorage.getItem(KEY);
  const form = options.body instanceof FormData;
  const res = await fetch(`/api/v1/platform${path}`, {
    method: options.method || (options.body === undefined ? "GET" : "POST"),
    headers: { ...(form ? {} : { "Content-Type": "application/json" }), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: options.body === undefined ? undefined : form ? (options.body as FormData) : JSON.stringify(options.body),
    cache: "no-store",
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (json?.code === "INVALID_TOKEN" && token) {
      window.sessionStorage.removeItem(KEY);
      window.location.assign("/platform");
    }
    const error = json?.error || json?.detail || {};
    throw new ApiClientError({ status: res.status, code: error.code || json?.code || `HTTP_${res.status}`, message: error.message || "The request failed. Try again.", details: error.details });
  }
  return json as T;
}

export async function platformFile(path: string) {
  const token = window.sessionStorage.getItem(KEY);
  return readFile(await fetch(`/api/v1/platform${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : {}, cache: "no-store" }), "file");
}

/** One change at a time, with its result in the banner. */
export function useAction(reload: () => Promise<void>) {
  const [banner, setBanner] = useState<BannerState>(null);
  const [busy, setBusy] = useState(false);
  const run = async (path: string, body: unknown, method = "POST", done = "The change is saved."): Promise<any | null> => {
    setBusy(true);
    setBanner(null);
    try {
      const { data } = await platformFetch(path, { method, body });
      await reload();
      setBanner({ tone: "success", text: done });
      return data;
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
      return null;
    } finally {
      setBusy(false);
    }
  };
  return { banner, setBanner, busy, run };
}

const NAV = [
  { href: "/platform", label: "Companies", module: "TEN", letter: "V" },
  { href: "/platform/health", label: "Health", module: "PAD", letter: "V" },
  { href: "/platform/tickets", label: "Support Tickets", module: "TCK", letter: "V" },
  { href: "/platform/billing", label: "Invoices & Payments", module: "SUB", letter: "V" },
  { href: "/platform/overdue", label: "Overdue Accounts", module: "SUB", letter: "V" },
  { href: "/platform/credit-notes", label: "Credit Notes", module: "SUB", letter: "V" },
  { href: "/platform/plans", label: "Plans & Extras", module: "PLN", letter: "V" },
  { href: "/platform/notices", label: "Notices & Incidents", module: "NTC", letter: "V" },
  { href: "/platform/releases", label: "Feature Releases", module: "FLG", letter: "V" },
  { href: "/platform/new", label: "New Company", module: "TEN", letter: "C" },
  { href: "/platform/users", label: "Platform Users", module: "USR", letter: "V" },
  { href: "/platform/audit", label: "Audit & Isolation", module: "PAD", letter: "V" },
];

export function PlatformShell({ children }: { children: React.ReactNode }) {
  const { tr } = useAuth();
  const pathname = usePathname();
  const [me, setMe] = useState<Person | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!window.sessionStorage.getItem(KEY)) return setReady(true);
    platformFetch("/auth/me")
      .then((res) => setMe(res.data))
      .catch(() => {})
      .finally(() => setReady(true));
  }, []);

  if (!ready) return null;
  if (!me) return <PlatformSignIn onDone={setMe} />;

  const may = (module: string, letter: string) => (me.rights[module] || "").includes(letter);
  const signOut = async () => {
    await platformFetch("/auth/logout", { method: "POST" }).catch(() => {});
    window.sessionStorage.removeItem(KEY);
    setMe(null);
  };

  return (
    <PlatformContext.Provider value={{ me, may }}>
      <div className="min-h-screen bg-background">
        <header className="border-b border-border bg-card">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
            <span className="khmer-safe flex items-center gap-2 font-semibold">
              <Building2 className="size-5 text-primary" />
              {tr("Platform Console")}
            </span>
            <nav aria-label={tr("Main menu")} className="order-last flex w-full gap-1 overflow-x-auto">
              {NAV.filter((n) => may(n.module, n.letter)).map((n) => {
                const active = pathname === n.href || (n.href === "/platform/tickets" && pathname.startsWith(`${n.href}/`)) || (n.href === "/platform" && pathname.startsWith("/platform/companies"));
                return (
                  <Link
                    key={n.href}
                    href={n.href}
                    aria-current={active ? "page" : undefined}
                    className={`khmer-safe whitespace-nowrap rounded-lg px-3 py-1.5 text-sm ${active ? "bg-accent font-medium text-primary" : "text-muted-foreground hover:text-foreground"}`}
                  >
                    {tr(n.label)}
                  </Link>
                );
              })}
            </nav>
            <div className="ml-auto flex items-center gap-2">
              <span className="hidden text-sm sm:inline">{me.full_name}</span>
              <Badge>{me.role_name}</Badge>
              <LanguageMenu />
              <Button variant="ghost" size="sm" aria-label={tr("Sign Out")} onClick={() => void signOut()}>
                <LogOut className="size-4" />
              </Button>
            </div>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </div>
    </PlatformContext.Provider>
  );
}

function PlatformSignIn({ onDone }: { onDone: (me: Person) => void }) {
  const { tr } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [own, setOwn] = useState("");
  const [askCode, setAskCode] = useState(false);
  const [setup, setSetup] = useState<{ setup_token: string; needs_password: boolean; secret: string | null } | null>(null);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<BannerState>(null);

  const submit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setBusy(true);
      setBanner(null);
      try {
        const { data } = setup
          ? await platformFetch("/auth/setup", { body: { setup_token: setup.setup_token, code, new_password: own || undefined } })
          : await platformFetch("/auth/login", { body: { email, password, code: askCode ? code : undefined } });
        if (data.setup_required) setSetup(data);
        else if (data.mfa_required) setAskCode(true);
        else {
          window.sessionStorage.setItem(KEY, data.access_token);
          onDone(data.user);
        }
      } catch (err: any) {
        if (err?.code === "INVALID_CHALLENGE") setSetup(null);
        setCode("");
        setBanner({ tone: "danger", text: err?.message });
      } finally {
        setBusy(false);
      }
    },
    [setup, code, own, email, password, askCode, onDone]
  );

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-sm rounded-xl border border-border bg-card p-6 shadow-sm">
        <div className="mb-4 flex justify-end">
          <LanguageMenu />
        </div>
        <h1 className="khmer-safe text-2xl font-semibold tracking-tight">{tr("Platform Console")}</h1>
        <p className="khmer-safe mb-6 mt-1 text-sm text-muted-foreground">{tr("For the team that runs the platform. Staff of a company sign in at the address of their company.")}</p>
        <Banner value={banner} />
        <form onSubmit={submit} className="mt-4 space-y-4">
          {setup ? (
            <>
              {setup.secret ? (
                <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs">
                  <p className="khmer-safe font-semibold">{tr("Add this key to your authenticator app, then type the code it shows.")}</p>
                  <p className="mt-1 break-all font-mono text-sm font-bold text-primary">{setup.secret}</p>
                </div>
              ) : null}
              {setup.needs_password ? (
                <div>
                  <FieldLabel required>New Password</FieldLabel>
                  <Input type="password" autoComplete="new-password" minLength={12} value={own} onChange={(e) => setOwn(e.target.value)} required />
                  <p className="khmer-safe mt-1 text-xs text-muted-foreground">{tr("At least 12 characters, with letters and digits or signs.")}</p>
                </div>
              ) : null}
            </>
          ) : (
            <>
              <div>
                <FieldLabel required>Email Address</FieldLabel>
                <Input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
              </div>
              <div>
                <FieldLabel required>Password</FieldLabel>
                <Input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              </div>
            </>
          )}
          {setup || askCode ? (
            <div>
              <FieldLabel required>6-Digit Authenticator Code</FieldLabel>
              <Input inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} autoFocus required />
            </div>
          ) : null}
          <Button type="submit" size="lg" className="w-full" disabled={busy}>
            <KeyRound className="size-4" />
            {tr("Sign In")}
          </Button>
        </form>
      </div>
    </main>
  );
}

export { moment } from "@/lib/moment";

export const TENANT_TONES: Record<string, "success" | "warning" | "danger" | "info" | "neutral"> = {
  trial: "info", active: "success", past_due: "warning", restricted: "warning", suspended: "danger", closing: "warning", closed: "neutral", provisioning: "neutral",
};
