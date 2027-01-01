"use client";

import React from "react";
import { Paperclip } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { moment } from "@/lib/moment";

export function TicketTalk({ messages, onFile }: { messages: any[]; onFile: (id: string) => void }) {
  const { tr } = useAuth();
  return (
    <ol className="space-y-3">
      {messages.map((m) => (
        <li key={m.id} className={`rounded-xl border px-4 py-3 text-sm ${m.from_support ? "border-primary/20 bg-accent/50 sm:ml-10" : "border-border bg-card sm:mr-10"}`}>
          <p className="khmer-safe mb-1 text-xs text-muted-foreground">
            <span className="font-semibold text-foreground">{m.author_name}</span> · {tr(m.from_support ? "Support" : "Company")} · {moment(m.created_at)}
          </p>
          {m.body ? <p className="khmer-safe whitespace-pre-wrap break-words">{m.body}</p> : null}
          {(m.files || []).map((f: any) => (
            <button key={f.id} type="button" onClick={() => onFile(f.id)} className="mt-1 flex max-w-full items-center gap-2 text-left text-primary hover:underline">
              <Paperclip className="size-4 shrink-0" />
              <span className="truncate">{f.filename}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{Math.max(1, Math.round(f.size_bytes / 1024))} KB</span>
            </button>
          ))}
        </li>
      ))}
    </ol>
  );
}
