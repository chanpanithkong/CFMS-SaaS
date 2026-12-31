"use client";

import React, { useState } from "react";
import { Copy } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button, Input } from "@/components/ui";

export function InvitationLink({ url, email }: { url: string; email: string }) {
  const { tr } = useAuth();
  const [copied, setCopied] = useState(false);
  return (
    <div className="rounded-lg border border-info/25 bg-info-soft p-4">
      <p className="khmer-safe text-sm font-semibold text-foreground">{tr("Invitation for the owner")}: {email}</p>
      <p className="khmer-safe mb-3 mt-1 text-xs text-muted-foreground">
        {tr("Send this link to the owner yourself. It is shown only once, works once and ends after 7 days.")}
      </p>
      <div className="flex gap-2">
        <Input readOnly value={url} aria-label={tr("Invitation link")} onFocus={(e) => e.target.select()} />
        <Button
          variant="secondary"
          onClick={() => void navigator.clipboard?.writeText(url).then(() => setCopied(true), () => {})}
        >
          <Copy className="size-4" />
          {tr(copied ? "Copied" : "Copy")}
        </Button>
      </div>
    </div>
  );
}
