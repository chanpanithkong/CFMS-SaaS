"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Circle, Rocket } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { Banner, BannerState } from "@/components/banner";
import { Badge, Button, PageHeader, Section } from "@/components/ui";
import { apiFetch } from "@/lib/api";

interface Task {
  id: string;
  task_code: string;
  completed_at: string | null;
  ready: boolean;
}

const TASKS: Record<string, { title: string; help: string; href: string }> = {
  company_profile: { title: "Complete the company profile", help: "Legal name, tax status, phone, address and receipt text. Receipts are printed only when these are complete.", href: "/settings" },
  first_menu: { title: "Enter the first menu item", help: "One item with a size and a price is enough to begin.", href: "/mnu/menu-items" },
  pair_terminal: { title: "Pair a register", help: "Connect the first register to its outlet.", href: "/iam/terminals" },
  test_order: { title: "Take a test order", help: "Take one order from the counter to the kitchen.", href: "/ord/workspace" },
  first_close: { title: "Close the first shift", help: "Open a drawer, count it and close the shift.", href: "/fin/workspace" },
};

export default function OnboardingPage() {
  const { user, can, tr, trStatus } = useAuth();
  const [tasks, setTasks] = useState<Task[]>([]);
  const [workspace, setWorkspace] = useState<any | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);
  const mayManage = can("TEN", "manage");

  const load = useCallback(async () => {
    try {
      const [list, current] = await Promise.all([apiFetch("/workspace/onboarding-tasks"), apiFetch("/workspace/current")]);
      setTasks(list.data);
      setWorkspace(current.data);
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  }, []);

  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  const run = async (path: string, done: string) => {
    setBanner(null);
    try {
      await apiFetch(path, { method: "POST" });
      setBanner({ tone: "success", text: done });
      await load();
    } catch (err: any) {
      setBanner({ tone: "danger", text: err?.message });
    }
  };

  const finished = tasks.filter((t) => t.completed_at).length;

  return (
    <div className="space-y-6">
      <PageHeader
        icon={Rocket}
        title="Company & Go-Live"
        subtitle="The steps from an empty workspace to the first day of sales"
        badge={workspace ? <Badge tone={workspace.live_at ? "success" : "info"} dot>{workspace.live_at ? "Live" : "Preparing"}</Badge> : null}
        action={
          mayManage && workspace && !workspace.live_at ? (
            <Button disabled={finished < tasks.length} onClick={() => void run("/workspace/go-live", "The company is live.")}>
              <Rocket className="size-4" />
              {tr("Go Live")}
            </Button>
          ) : null
        }
      />
      <Banner value={banner} />

      <Section title="Start-up Checklist" description={`${finished} / ${tasks.length}`} flush>
        <ul className="divide-y divide-border">
          {tasks.map((t) => {
            const info = TASKS[t.task_code];
            return (
              <li key={t.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3.5">
                {t.completed_at ? <CheckCircle2 className="size-5 shrink-0 text-success" /> : <Circle className="size-5 shrink-0 text-muted-foreground" />}
                <div className="min-w-0 flex-1 basis-60">
                  <Link href={info.href} className="khmer-safe text-sm font-medium text-foreground hover:text-primary hover:underline">
                    {tr(info.title)}
                  </Link>
                  <p className="khmer-safe text-xs text-muted-foreground">{tr(info.help)}</p>
                </div>
                {t.completed_at ? (
                  <Badge tone="success">Done</Badge>
                ) : t.ready && mayManage ? (
                  <Button size="sm" onClick={() => void run(`/workspace/onboarding-tasks/${t.id}/complete`, "Task completed.")}>
                    {tr("Mark as Done")}
                  </Button>
                ) : (
                  <Badge tone="neutral">Not finished yet</Badge>
                )}
              </li>
            );
          })}
          {tasks.length === 0 ? <li className="khmer-safe px-5 py-6 text-sm text-muted-foreground">{tr("This company has no open start-up tasks.")}</li> : null}
        </ul>
      </Section>

      {workspace ? (
        <Section title="Workspace">
          <dl className="grid gap-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="khmer-safe text-xs text-muted-foreground">{tr("Address")}</dt>
              {workspace.domains.map((d: any) => (
                <dd key={d.hostname} className="break-all font-medium">{d.hostname}</dd>
              ))}
            </div>
            <div>
              <dt className="khmer-safe text-xs text-muted-foreground">{tr("Status")}</dt>
              <dd className="font-medium">
                <Badge tone={["trial", "active"].includes(workspace.status) ? "success" : "warning"}>{trStatus(workspace.status)}</Badge>
              </dd>
            </div>
            {workspace.trial_ends_at ? (
              <div>
                <dt className="khmer-safe text-xs text-muted-foreground">{tr("Trial ends")}</dt>
                <dd className="font-medium">{new Date(workspace.trial_ends_at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })}</dd>
              </div>
            ) : null}
          </dl>
        </Section>
      ) : null}
    </div>
  );
}
