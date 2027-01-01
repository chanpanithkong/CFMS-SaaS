"use client";

import React, { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { LanguageMenu } from "@/components/language-menu";
import { apiFetch, setStoredTokens } from "@/lib/api";

/** Where an agent of the support arrives from the console, and where they stand when the access is over. */
export default function SupportSessionPage() {
  const router = useRouter();
  const { refreshMe, tr } = useAuth();
  const [banner, setBanner] = useState<BannerState>(null);
  const used = useRef(false);

  useEffect(() => {
    if (used.current) return;
    used.current = true;
    const code = window.location.hash.slice(1);
    // The code works once; it does not stay in the history of the browser
    window.history.replaceState(null, "", "/support-session");
    if (!code) return setBanner({ tone: "info", text: "This support access has ended. Ask the company for a new approval." });
    apiFetch("/support/sessions/open", { method: "POST", skipAuth: true, body: JSON.stringify({ code }) })
      .then(async ({ data }) => {
        setStoredTokens(data.access_token, null, null);
        await refreshMe();
        router.replace("/");
      })
      .catch((err) => setBanner({ tone: "danger", text: err?.message }));
  }, [refreshMe, router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-background p-6">
      <div className="w-full max-w-sm rounded-xl border border-border bg-card p-6 shadow-sm">
        <div className="mb-4 flex justify-end"><LanguageMenu /></div>
        <h1 className="khmer-safe mb-4 text-2xl font-semibold tracking-tight">{tr("Support Access")}</h1>
        <Banner value={banner} />
      </div>
    </main>
  );
}
