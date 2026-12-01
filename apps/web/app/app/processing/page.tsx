"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowRight, RotateCcw, XCircle } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, StatusBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

interface ProcessingJobDTO {
  id: string;
  session_id: string;
  status: string;
  current_stage: string | null;
  stage_states: Record<string, { status: string; started_at?: string; completed_at?: string; error?: string | null }>;
  progress_pct: number | null;
  error_message: string | null;
  created_at: string;
}

const ORDERED_STAGES = [
  "upload_validation",
  "audio_extraction",
  "transcription",
  "keyframe_extraction",
  "ocr",
  "visual_analysis",
  "timeline_synchronization",
  "ai_workflow_extraction",
];

export default function ProcessingCenterPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();

  const { data: jobs, isLoading, error } = useQuery({
    queryKey: ["processing-jobs", activeOrgId],
    queryFn: () => apiFetch<ProcessingJobDTO[]>("/jobs"),
    enabled: Boolean(activeOrgId),
    refetchInterval: 4000,
  });

  const retryJob = useMutation({
    mutationFn: (id: string) => apiFetch(`/jobs/${id}/retry`, { method: "POST" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["processing-jobs"] }),
  });

  const cancelJob = useMutation({
    mutationFn: (id: string) => apiFetch(`/jobs/${id}/cancel`, { method: "POST" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["processing-jobs"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Processing Center</h1>
        <p className="text-sm text-muted">
          Stage-by-stage multimodal pipeline status with safe resumable retries.
        </p>
      </div>

      {error && <ErrorBanner message="Failed to load processing jobs." />}
      {isLoading && <div className="text-sm text-muted">Loading jobs...</div>}

      {!isLoading && jobs && jobs.length === 0 && (
        <EmptyState
          icon={<Activity className="h-6 w-6" />}
          title="No processing jobs yet"
          description="Create a capture session and start processing from Capture Center."
        />
      )}

      <div className="space-y-4">
        {jobs?.map((job) => (
          <Card key={job.id} className="p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold">Job {job.id.slice(0, 8)}</span>
                  <StatusBadge status={job.status} />
                  {job.progress_pct !== null ? (
                    <span className="text-xs text-muted">{job.progress_pct}%</span>
                  ) : (
                    <span className="text-xs text-muted">Processing...</span>
                  )}
                </div>
                <p className="mt-0.5 font-mono text-xs text-muted">Session: {job.session_id}</p>
              </div>
              <div className="flex flex-wrap gap-2">
                {(() => {
                  const summary = job.stage_states?.ai_workflow_extraction as
                    | { summary?: { workflow_id?: string } }
                    | undefined;
                  const wfId = summary?.summary?.workflow_id;
                  if (job.status === "completed" && wfId) {
                    return (
                      <>
                        <Link href={`/app/workflows/${wfId}/builder`}>
                          <Button size="sm">
                            Open Journey &amp; Bug Notes
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Button>
                        </Link>
                        <Link href={`/app/workflows/${wfId}/viewer`}>
                          <Button size="sm" variant="outline">QA Viewer</Button>
                        </Link>
                      </>
                    );
                  }
                  return null;
                })()}
                {(job.status === "failed" || job.status === "cancelled") && (
                  <Button size="sm" variant="outline" onClick={() => retryJob.mutate(job.id)}>
                    <RotateCcw className="h-3.5 w-3.5" />
                    Retry
                  </Button>
                )}
                {(job.status === "queued" || job.status === "running") && (
                  <Button size="sm" variant="danger" onClick={() => cancelJob.mutate(job.id)}>
                    <XCircle className="h-3.5 w-3.5" />
                    Cancel
                  </Button>
                )}
              </div>
            </div>

            {job.error_message && <div className="mt-3"><ErrorBanner message={job.error_message} /></div>}

            <div className="mt-4 grid gap-2 sm:grid-cols-4">
              {ORDERED_STAGES.map((stage) => {
                const st = job.stage_states?.[stage];
                return (
                  <div key={stage} className="rounded-lg border border-border p-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-medium truncate">{stage.replace(/_/g, " ")}</span>
                      <StatusBadge status={st?.status || "pending"} />
                    </div>
                    {st?.completed_at && (
                      <div className="mt-1 text-[10px] text-muted">
                        Done {new Date(st.completed_at).toLocaleTimeString()}
                      </div>
                    )}
                    {st?.error && <div className="mt-1 text-[10px] text-rose-500">{st.error}</div>}
                  </div>
                );
              })}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
