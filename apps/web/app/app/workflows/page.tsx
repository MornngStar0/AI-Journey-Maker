"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { GitBranch, Play } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, StatusBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

interface WorkflowDTO {
  id: string;
  name: string;
  module: string;
  summary: string;
  status: string;
  current_version_id: string | null;
  versions: { id: string; version_number: number; status: string; is_immutable: boolean }[];
}

export default function WorkflowsPage() {
  const { activeOrgId } = useApp();
  const { data, isLoading, error } = useQuery({
    queryKey: ["workflows", activeOrgId],
    queryFn: () => apiFetch<WorkflowDTO[]>("/workflows"),
    enabled: Boolean(activeOrgId),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Workflows &amp; Journeys</h1>
        <p className="text-sm text-muted">
          Edit AI-extracted journeys in the React Flow Builder or execute approved flows in QA Viewer.
        </p>
      </div>

      {error && <ErrorBanner message="Failed to load workflows." />}
      {isLoading && <div className="text-sm text-muted">Loading workflows...</div>}

      {!isLoading && data && data.length === 0 && (
        <EmptyState
          icon={<GitBranch className="h-6 w-6" />}
          title="No workflows yet"
          description="Capture and process a session in Capture Center to generate your first evidence-backed workflow."
          action={
            <Link href="/app/capture">
              <Button size="sm">Go to Capture Center</Button>
            </Link>
          }
        />
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {data?.map((wf) => (
          <Card key={wf.id} className="p-5 flex flex-col justify-between">
            <div>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold">{wf.name}</h2>
                  <p className="text-xs text-muted">Module: {wf.module}</p>
                </div>
                <StatusBadge status={wf.status} />
              </div>
              <p className="mt-2 text-sm text-muted">{wf.summary || "No summary provided."}</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {wf.versions.map((v) => (
                  <span key={v.id} className="rounded border border-border px-2 py-0.5 text-[11px]">
                    v{v.version_number} ({v.status})
                  </span>
                ))}
              </div>
            </div>
            <div className="mt-4 flex gap-2 border-t border-border pt-3">
              <Link href={`/app/workflows/${wf.id}/builder`}>
                <Button variant="outline" size="sm">
                  <GitBranch className="h-3.5 w-3.5" />
                  Journey Builder
                </Button>
              </Link>
              <Link href={`/app/workflows/${wf.id}/viewer`}>
                <Button size="sm">
                  <Play className="h-3.5 w-3.5" />
                  QA Viewer
                </Button>
              </Link>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
