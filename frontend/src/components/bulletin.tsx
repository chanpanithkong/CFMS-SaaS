"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CreditCard, Eye, Megaphone, ShieldCheck, X } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { day, money as amount, STEP_NAMES } from "@/lib/billing";

const READ = "cfms_read_notices";
const readNotices = (): string[] => JSON.parse(window.localStorage.getItem(READ) || "[]");

/** For the owner: an invoice that is late, the end of the trial, the end of the contract. */
function moneyNews(b: any, tr: (text: string) => string) {
  if (!b) return null;
  if (b.kind === "overdue") {
    const next = b.next_step ? ` ${tr("Next")}: ${tr(STEP_NAMES[b.next_step].label)}, ${day(b.next_on)}.` : "";
    return { tone: "danger", href: "/subscription/invoices", link: "Pay Now", text: `${tr("An invoice is overdue")}: ${b.doc_no} · ${amount(b.currency, b.left)} · ${b.days} ${tr("days late")}.${next}` };
  }
  if (b.kind === "trial") return { tone: "warning", href: "/subscription", link: "Choose a Plan", text: `${tr("Your trial ends soon. Days left")}: ${b.days}` };
  if (b.kind === "expired") return { tone: "danger", href: "/subscription", link: "Choose a Plan", text: tr("Your trial has ended. Choose a plan to go on. All your data is still here.") };
  if (b.kind === "cancelling") return { tone: "warning", href: "/subscription", link: "Resume", text: `${tr("Your subscription is cancelled. Last day of service")}: ${day(b.until, -1)}` };
  return { tone: "danger", href: "/help/tickets", link: "Help & Tickets", text: tr("Your subscription has ended. Write to us if you want to come back.") };
}

/** Above every page: that the support is looking, that it asks to look, and the notices of the operator. Asked once a minute. */
export function Bulletin() {
  const { user, support, locale, tr, refreshMe } = useAuth();
  const pathname = usePathname();
  const [news, setNews] = useState<any | null>(null);
  const [read, setRead] = useState<string[]>([]);
  const [left, setLeft] = useState(0);

  useEffect(() => {
    if (!user) return;
    setRead(readNotices());
    const load = () => apiFetch("/workspace/bulletin").then((res) => setNews(res.data)).catch(() => {});
    void load();
    const timer = setInterval(load, 60_000);
    return () => clearInterval(timer);
  }, [user]);

  useEffect(() => {
    if (!support) return;
    const show = () => setLeft(Math.max(0, Math.ceil((new Date(support.expires_at).getTime() - Date.now()) / 60_000)));
    show();
    const timer = setInterval(show, 10_000);
    return () => clearInterval(timer);
  }, [support]);

  const end = async () => {
    await apiFetch("/support/sessions/end", { method: "POST" }).catch(() => {});
    await refreshMe();
    window.location.assign("/support-session");
  };
  const hide = (id: string) => {
    const next = [...readNotices(), id].slice(-50);
    window.localStorage.setItem(READ, JSON.stringify(next));
    setRead(next);
  };
  const money = moneyNews(news?.billing, tr);
  const notices = (news?.announcements || []).filter((a: any) => !read.includes(a.id));

  return (
    <>
      {support ? (
        <div role="status" className="sticky top-14 z-20 flex flex-wrap items-center gap-3 border-b border-warning/30 bg-warning-soft px-4 py-2.5 text-sm text-warning lg:px-5">
          <Eye className="size-4 shrink-0" />
          <p className="khmer-safe min-w-0 flex-1 font-medium">
            {tr("Support access")}: {support.agent} · {support.ticket} · {support.reason} · {tr("View only")} · {left} {tr("minutes left")}
          </p>
          <Button size="sm" variant="outline" onClick={() => void end()}>{tr("End Access")}</Button>
        </div>
      ) : null}
      {news?.support_requests && pathname !== "/help/access" ? (
        <div role="alert" className="flex flex-wrap items-center gap-3 border-b border-info/25 bg-info-soft px-4 py-2.5 text-sm text-info lg:px-5">
          <ShieldCheck className="size-4 shrink-0" />
          <p className="khmer-safe min-w-0 flex-1 font-medium">{tr("The support asks for access to your workspace.")}</p>
          <Link href="/help/access" className="khmer-safe font-semibold underline">{tr("Look at the Request")}</Link>
        </div>
      ) : null}
      {money ? (
        <div role={money.tone === "danger" ? "alert" : "status"} className={`flex flex-wrap items-center gap-3 border-b px-4 py-2.5 text-sm lg:px-5 ${money.tone === "danger" ? "border-danger/25 bg-danger-soft text-danger" : "border-warning/30 bg-warning-soft text-warning"}`}>
          <CreditCard className="size-4 shrink-0" />
          <p className="khmer-safe min-w-0 flex-1 font-medium">{money.text}</p>
          {pathname === money.href ? null : <Link href={money.href} className="khmer-safe font-semibold underline">{tr(money.link)}</Link>}
        </div>
      ) : null}
      {notices.map((a: any) => (
        <div key={a.id} role="status" className="flex items-start gap-3 border-b border-border bg-accent/50 px-4 py-2.5 text-sm lg:px-5">
          <Megaphone className="mt-0.5 size-4 shrink-0 text-primary" />
          <div className="khmer-safe min-w-0 flex-1">
            <p className="font-semibold">{locale === "km" ? a.title_km : a.title_en}</p>
            {a.body_en ? <p className="whitespace-pre-wrap text-xs text-muted-foreground">{locale === "km" ? a.body_km : a.body_en}</p> : null}
          </div>
          <button type="button" aria-label={tr("Hide notice")} onClick={() => hide(a.id)} className="grid size-7 shrink-0 place-items-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground"><X className="size-4" /></button>
        </div>
      ))}
    </>
  );
}
