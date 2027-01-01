"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Download, Paperclip } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Button, Modal } from "@/components/ui";
import { saveBlob } from "@/lib/api";

export const ACCEPTED = "image/png,image/jpeg,image/webp,application/pdf";

/** A picture opens on the page; a PDF goes to the downloads. */
export function useFileViewer(get: (path: string) => Promise<{ blob: Blob; name: string }>, onError: (text: string) => void) {
  const { tr } = useAuth();
  const [shown, setShown] = useState<{ url: string; name: string; blob: Blob } | null>(null);
  useEffect(() => () => { if (shown) URL.revokeObjectURL(shown.url); }, [shown]);
  const close = useCallback(() => setShown(null), []);

  const open = async (path: string) => {
    try {
      const { blob, name } = await get(path);
      if (blob.type.startsWith("image/")) setShown({ url: URL.createObjectURL(blob), name, blob });
      else saveBlob(blob, name);
    } catch (err: any) {
      onError(err?.message);
    }
  };
  const viewer = (
    <Modal
      open={shown !== null}
      onClose={close}
      maxWidth="max-w-3xl"
      title={shown?.name || ""}
      footer={<Button variant="secondary" onClick={() => shown && saveBlob(shown.blob, shown.name)}><Download className="size-4" />{tr("Download")}</Button>}
    >
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {shown ? <img src={shown.url} alt={shown.name} className="mx-auto max-h-[65vh] rounded-lg object-contain" /> : null}
    </Modal>
  );
  return { open, viewer };
}

/** Sends the chosen file at once. */
export function FileButton({ onFile, disabled }: { onFile: (form: FormData) => void; disabled?: boolean }) {
  const { tr } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  return (
    <>
      <input
        ref={input}
        type="file"
        accept={ACCEPTED}
        className="hidden"
        aria-label={tr("Attach File")}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) {
            const form = new FormData();
            form.append("file", file);
            onFile(form);
          }
          e.target.value = "";
        }}
      />
      <Button variant="outline" disabled={disabled} onClick={() => input.current?.click()}><Paperclip className="size-4" />{tr("Attach File")}</Button>
    </>
  );
}
