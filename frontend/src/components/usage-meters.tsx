"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";
import { LIMIT_NAMES } from "@/lib/plans";

/** FR-152: present and highest use against each limit. The number of orders is advice and never turns red. */
export function UsageMeters({ meters }: { meters: any[] }) {
  const { tr } = useAuth();
  return (
    <ul className="grid gap-5 sm:grid-cols-2">
      {meters.map((m) => {
        const tone = m.advice_only ? "bg-info" : m.percent > 100 ? "bg-danger" : m.percent >= 80 ? "bg-warning" : "bg-primary";
        const name = tr(LIMIT_NAMES[m.code].label);
        return (
          <li key={m.code}>
            <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
              <span className="khmer-safe font-medium">{name}</span>
              <span className="tabular-nums">
                {m.used.toLocaleString("en-US")} / {m.limit === null ? tr("No limit") : m.limit.toLocaleString("en-US")}
              </span>
            </div>
            <div role="meter" aria-label={name} aria-valuemin={0} aria-valuemax={m.limit ?? undefined} aria-valuenow={m.used} className="h-2 overflow-hidden rounded-full bg-muted">
              <div className={`h-full rounded-full ${tone}`} style={{ width: `${Math.min(100, m.percent ?? 0)}%` }} />
            </div>
            <p className="khmer-safe mt-1 text-xs text-muted-foreground">
              {tr("Highest in this period")}: {m.peak.toLocaleString("en-US")}
              {m.percent !== null ? ` · ${m.percent}%` : ""}
            </p>
          </li>
        );
      })}
    </ul>
  );
}
