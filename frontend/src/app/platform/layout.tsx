import type { Metadata } from "next";
import { PlatformShell } from "@/components/platform/session";

export const metadata: Metadata = { title: "Platform Console" };

export default function PlatformLayout({ children }: { children: React.ReactNode }) {
  return <PlatformShell>{children}</PlatformShell>;
}
