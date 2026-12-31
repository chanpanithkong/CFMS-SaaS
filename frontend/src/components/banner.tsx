"use client";

import React from "react";
import { useAuth } from "@/components/auth-provider";

export type BannerState = { tone: "success" | "danger" | "info"; text: string } | null;

const TONES = {
  success: "border-success/25 bg-success-soft text-success",
  danger: "border-danger/25 bg-danger-soft text-danger",
  info: "border-info/25 bg-info-soft text-info",
};

export function Banner({ value }: { value: BannerState }) {
  const { tr } = useAuth();
  if (!value) return null;
  return (
    <div role={value.tone === "danger" ? "alert" : "status"} className={`khmer-safe rounded-xl border px-4 py-3 text-sm font-medium ${TONES[value.tone]}`}>
      {tr(value.text)}
    </div>
  );
}
