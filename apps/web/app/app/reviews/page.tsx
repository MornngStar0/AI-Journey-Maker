"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CheckSquare, MessageSquare, XCircle } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, Input, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

interface WorkflowDTO {
  id: string;
  name: string;
  module: string;
  status: string;
  current_version_id: string | null;
}

interface VersionDTO {
  id: string;
  workflow_id: string;
  version_number: number;
  status: string;
  is_immutable: boolean;
  validation_report: {
    evidence_coverage?: number;
    missing_evidence_steps?: string[];
    contradictions?: string[];
    gaps?: string[];
  };
  steps: { id: string; step_key: string; title: string; review_status: string; unknowns: string[] }[];
  reviews: { id: string; decision: string; summary_notes: string | null; created_at: string }[];
  comments: { id: string; body: string; created_at: string }[];
}

export default function ReviewsPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [selectedVerId, setSelectedVerId] = useState<string>("");
  const [notes, setNotes] = useState("");
  const [commentText, setCommentText] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const { data: workflows, isLoading } = useQuery({
    queryKey: ["workflows", activeOrgId],
    queryFn: () => apiFetch<WorkflowDTO[]>("/workflows"),
    enabled: Boolean(activeOrgId),
  });

  const activeVerId = selectedVerId || workflows?.[0]?.current_version_id || "";

  const { data: version } = useQuery({
    queryKey: ["version-review", activeVerId, activeOrgId],
    queryFn: () => apiFetch<VersionDTO>(`/versions/${activeVerId}`),
    enabled: Boolean(activeVerId && activeOrgId),
  });

  const decide = useMutation({
    mutationFn: (action: "approve" | "request-changes" | "reject") =>
      apiFetch(`/versions/${activeVerId}/${action}`, {
        method: "POST",
        body: JSON.stringify({ notes: notes || null }),
      }),
    onSuccess: () => {
      setNotes("");
      setErr(null);
      void qc.invalidateQueries({ queryKey: ["workflows"] });
      void qc.invalidateQueries({ queryKey: ["version-review", activeVerId] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Action failed"),
  });

  const postComment = useMutation({
    mutationFn: () =>
      apiFetch(`/versions/${activeVerId}/comments`, {
        method: "POST",
        body: JSON.stringify({ body: commentText }),
      }),
    onSuccess: () => {
      setCommentText("");
      void qc.invalidateQueries({ queryKey: ["version-review", activeVerId] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Review Queue &amp; Sign-Off</h1>
        <p className="text-sm text-muted">
          Inspect evidence coverage, missing info, contradictions, and approve immutable QA versions.
        </p>
      </div>

      {err && <ErrorBanner message={err} />}
      {isLoading && <div className="text-sm text-muted">Loading review queue...</div>}

      {!isLoading && (!workflows || workflows.length === 0) && (
        <EmptyState
          icon={<CheckSquare className="h-6 w-6" />}
          title="No workflows awaiting review"
          description="Generate a workflow from a capture session to begin QA Lead review."
        />
      )}

      {workflows && workflows.length > 0 && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-4 p-3 space-y-2">
            {workflows.map((w) => (
              <button
                key={w.id}
                onClick={() => w.current_version_id && setSelectedVerId(w.current_version_id)}
                className={`w-full rounded-lg border p-3 text-left transition-colors ${
                  w.current_version_id === activeVerId
                    ? "border-indigo-500 bg-indigo-500/5"
                    : "border-border hover:bg-surface-muted"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-medium">{w.name}</span>
                  <StatusBadge status={w.status} />
                </div>
                <div className="mt-1 text-xs text-muted">{w.module}</div>
              </button>
            ))}
          </Card>

          <Card className="lg:col-span-8 p-5 space-y-5">
            {version ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-3">
                  <div>
                    <h2 className="text-base font-semibold">
                      Version v{version.version_number} Validation Summary
                    </h2>
                    <p className="text-xs text-muted">
                      Evidence Coverage: {Math.round((version.validation_report?.evidence_coverage ?? 0) * 100)}%
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={version.status} />
                    <Link href={`/app/workflows/${version.workflow_id}/builder`}>
                      <Button variant="outline" size="sm">Edit in Builder</Button>
                    </Link>
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-3 text-xs">
                  <div className="rounded-lg border border-border p-3">
                    <div className="font-semibold">Missing Evidence Steps</div>
                    <div className="mt-1 text-muted">
                      {version.validation_report?.missing_evidence_steps?.length
                        ? version.validation_report.missing_evidence_steps.join(", ")
                        : "None"}
                    </div>
                  </div>
                  <div className="rounded-lg border border-border p-3">
                    <div className="font-semibold">Uncertain Steps</div>
                    <div className="mt-1 text-muted">
                      {version.steps.filter((s) => s.review_status === "uncertain" || s.unknowns.length > 0).length} flagged
                    </div>
                  </div>
                  <div className="rounded-lg border border-border p-3">
                    <div className="font-semibold">Contradictions</div>
                    <div className="mt-1 text-muted">
                      {version.validation_report?.contradictions?.length || 0} detected
                    </div>
                  </div>
                </div>

                {!version.is_immutable && (
                  <div className="space-y-3 rounded-lg border border-border bg-surface-muted p-4">
                    <Input
                      placeholder="Review decision notes (optional)..."
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" onClick={() => decide.mutate("approve")}>
                        <CheckCircle2 className="h-4 w-4" />
                        Approve &amp; Publish
                      </Button>
                      <Button variant="outline" size="sm" onClick={() => decide.mutate("request-changes")}>
                        Request Changes
                      </Button>
                      <Button variant="danger" size="sm" onClick={() => decide.mutate("reject")}>
                        <XCircle className="h-4 w-4" />
                        Reject
                      </Button>
                    </div>
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-semibold uppercase text-muted mb-2">Reviewer Comments &amp; Issues</h3>
                  <div className="space-y-2 mb-3">
                    {version.comments.length === 0 && <p className="text-xs text-muted">No comments yet.</p>}
                    {version.comments.map((c) => (
                      <div key={c.id} className="rounded border border-border p-2.5 text-xs">
                        <p>{c.body}</p>
                        <span className="text-[10px] text-muted">{new Date(c.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <Input
                      placeholder="Add review comment..."
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                    />
                    <Button
                      variant="secondary"
                      size="sm"
                      disabled={!commentText.trim()}
                      onClick={() => postComment.mutate()}
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      Comment
                    </Button>
                  </div>
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase text-muted mb-2">Review History</h3>
                  <div className="space-y-1.5 text-xs">
                    {version.reviews.map((r) => (
                      <div key={r.id} className="flex justify-between border-b border-border pb-1">
                        <span><strong>{r.decision}</strong> — {r.summary_notes || "No notes"}</span>
                        <span className="text-muted">{new Date(r.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </>
            ) : (
              <p className="text-sm text-muted">Select a workflow to review.</p>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
