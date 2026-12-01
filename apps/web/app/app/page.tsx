"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity, CheckSquare, FolderKanban, GitBranch, Plus, Radio } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, StatusBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

interface DashboardSummary {
  counts: {
    projects: number;
    active_sessions: number;
    processing_sessions: number;
    generated_workflows: number;
    pending_reviews: number;
  };
  recent_projects: { id: string; name: string; status: string; updated_at: string }[];
  recent_activities: { id: string; action: string; resource_type: string; created_at: string }[];
  recent_jobs: { id: string; session_id: string; status: string; current_stage: string | null; progress_pct: number | null }[];
}

export default function DashboardPage() {
  const { user, activeOrgId } = useApp();
  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard-summary", activeOrgId],
    queryFn: () => apiFetch<DashboardSummary>("/dashboard/summary"),
    enabled: Boolean(activeOrgId),
  });

  const statCards = [
    { label: "Projects", value: data?.counts.projects ?? 0, icon: FolderKanban, href: "/app/projects" },
    { label: "Active Captures", value: data?.counts.active_sessions ?? 0, icon: Radio, href: "/app/capture" },
    { label: "Processing Jobs", value: data?.counts.processing_sessions ?? 0, icon: Activity, href: "/app/processing" },
    { label: "Workflows", value: data?.counts.generated_workflows ?? 0, icon: GitBranch, href: "/app/workflows" },
    { label: "Pending Reviews", value: data?.counts.pending_reviews ?? 0, icon: CheckSquare, href: "/app/reviews" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Welcome back, {user?.full_name}</h1>
          <p className="text-sm text-muted">
            Monitor capture sessions, processing pipelines, and testing-ready journeys.
          </p>
        </div>
        <div className="flex gap-2">
          <Link href="/app/projects">
            <Button variant="outline" size="sm">
              <Plus className="h-4 w-4" />
              New Project
            </Button>
          </Link>
          <Link href="/app/capture">
            <Button size="sm">
              <Radio className="h-4 w-4" />
              Start Capture
            </Button>
          </Link>
        </div>
      </div>

      {error && <ErrorBanner message="Could not load dashboard metrics." />}

      {!isLoading && data && data.counts.projects === 0 && (
        <Card className="border-indigo-500/30 bg-indigo-500/5 p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400">
                Quick Start Setup
              </div>
              <h2 className="mt-1 text-base font-semibold">Create your first project to start capturing in 1 click</h2>
              <p className="mt-1 text-xs text-muted">
                Add your application name and default page URL — we will automatically create a capture session and connect your browser extension.
              </p>
            </div>
            <Link href="/app/projects?onboarding=1">
              <Button size="sm">
                <Plus className="h-4 w-4" />
                Create Your First Project
              </Button>
            </Link>
          </div>
        </Card>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {statCards.map((c) => {
          const Icon = c.icon;
          return (
            <Link key={c.label} href={c.href}>
              <Card className="p-4 transition-colors hover:border-indigo-500/40">
                <div className="flex items-center justify-between text-muted">
                  <span className="text-xs font-medium">{c.label}</span>
                  <Icon className="h-4 w-4" />
                </div>
                <div className="mt-2 text-2xl font-semibold">
                  {isLoading ? "—" : c.value}
                </div>
              </Card>
            </Link>
          );
        })}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent Projects</h2>
            <Link href="/app/projects" className="text-xs text-indigo-600 hover:underline">View all</Link>
          </div>
          <div className="mt-4 space-y-3">
            {data?.recent_projects.length === 0 && (
              <p className="text-xs text-muted">No projects yet. Create one to start capturing.</p>
            )}
            {data?.recent_projects.map((p) => (
              <Link
                key={p.id}
                href={`/app/projects/${p.id}`}
                className="flex items-center justify-between rounded-lg border border-border p-3 hover:bg-surface-muted"
              >
                <span className="text-sm font-medium">{p.name}</span>
                <StatusBadge status={p.status} />
              </Link>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Processing Status</h2>
            <Link href="/app/processing" className="text-xs text-indigo-600 hover:underline">Open center</Link>
          </div>
          <div className="mt-4 space-y-3">
            {data?.recent_jobs.length === 0 && (
              <p className="text-xs text-muted">No processing jobs triggered yet.</p>
            )}
            {data?.recent_jobs.map((j) => (
              <div key={j.id} className="rounded-lg border border-border p-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-muted">{j.id.slice(0, 8)}</span>
                  <StatusBadge status={j.status} />
                </div>
                <div className="mt-1 text-xs text-foreground">
                  Stage: {j.current_stage || "queued"} {j.progress_pct !== null ? `(${j.progress_pct}%)` : ""}
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent Activity</h2>
            <Link href="/app/admin" className="text-xs text-indigo-600 hover:underline">Audit logs</Link>
          </div>
          <div className="mt-4 space-y-3">
            {data?.recent_activities.length === 0 && (
              <p className="text-xs text-muted">No recent organization events.</p>
            )}
            {data?.recent_activities.map((a) => (
              <div key={a.id} className="flex items-center justify-between text-xs border-b border-border pb-2 last:border-0">
                <div>
                  <span className="font-medium text-foreground">{a.action}</span>
                  <span className="ml-1 text-muted">({a.resource_type})</span>
                </div>
                <span className="text-muted">{new Date(a.created_at).toLocaleDateString()}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
