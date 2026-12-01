"use client";

import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ChevronLeft, ChevronRight, Download, FileCheck2 } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, Select, StatusBadge, Textarea } from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

interface StepDTO {
  id: string;
  step_key: string;
  sequence_number: number;
  node_type: string;
  title: string;
  actor: string | null;
  action: string;
  observed_result: string | null;
  expected_result: string | null;
  preconditions: string[];
  postconditions: string[];
  business_rules: string[];
  unknowns: string[];
  evidence_links: { id: string; evidence_type: string; media_timestamp_ms: number | null; excerpt: string | null }[];
}

interface VersionDTO {
  id: string;
  version_number: number;
  status: string;
  steps: StepDTO[];
  edges: { id: string; source_step_id: string; target_step_id: string; edge_type: string; label: string | null }[];
}

interface WorkflowDTO {
  id: string;
  name: string;
  module: string;
  summary: string;
  current_version_id: string | null;
}

export default function QAViewerPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { activeOrgId } = useApp();
  const qc = useQueryClient();

  const [stepIdx, setStepIdx] = useState(0);
  const [exportFormat, setExportFormat] = useState<"pdf" | "csv" | "markdown" | "json">("pdf");
  const [issueBody, setIssueBody] = useState("");
  const [issueSent, setIssueSent] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const { data: workflow, error: wfError } = useQuery({
    queryKey: ["workflow", id, activeOrgId],
    queryFn: () => apiFetch<WorkflowDTO>(`/workflows/${id}`),
    enabled: Boolean(id && activeOrgId),
  });

  const { data: version, isLoading, error: verError } = useQuery({
    queryKey: ["version", workflow?.current_version_id, activeOrgId],
    queryFn: () => apiFetch<VersionDTO>(`/versions/${workflow!.current_version_id}`),
    enabled: Boolean(workflow?.current_version_id && activeOrgId),
  });

  const exportPdf = useMutation({
    mutationFn: () =>
      apiFetch(`/versions/${version!.id}/exports`, {
        method: "POST",
        body: JSON.stringify({ format: exportFormat }),
      }),
    onSuccess: () => router.push("/app/exports"),
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Failed to start export"),
  });

  const reportIssue = useMutation({
    mutationFn: () =>
      apiFetch(`/versions/${version!.id}/comments`, {
        method: "POST",
        body: JSON.stringify({
          step_id: version!.steps[stepIdx]?.id,
          body: `[QA Issue] ${issueBody}`,
        }),
      }),
    onSuccess: () => {
      setIssueBody("");
      setIssueSent(true);
      void qc.invalidateQueries({ queryKey: ["version", version?.id] });
    },
  });

  if (wfError || verError) {
    return <ErrorBanner message={(wfError || verError)?.message || "Failed to load workflow version."} />;
  }

  if (isLoading || !workflow || !version) {
    return <div className="text-sm text-muted">Loading QA Journey Viewer...</div>;
  }

  const steps = version.steps;
  const current = steps[stepIdx] || steps[0];
  const progressPct = steps.length > 0 ? Math.round(((stepIdx + 1) / steps.length) * 100) : 0;
  const branches = version.edges.filter((e) => e.source_step_id === current?.id);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold">{workflow.name}</h1>
            <StatusBadge status={version.status} />
            <span className="rounded bg-surface-muted px-2 py-0.5 font-mono text-xs">
              v{version.version_number}
            </span>
          </div>
          <p className="mt-1 text-sm text-muted">{workflow.module} — {workflow.summary}</p>
        </div>
        <div className="flex items-center gap-2">
          <Select
            className="w-36"
            value={exportFormat}
            onChange={(e) => setExportFormat(e.target.value as "pdf" | "csv" | "markdown" | "json")}
          >
            <option value="pdf">PDF</option>
            <option value="csv">CSV</option>
            <option value="markdown">Markdown</option>
            <option value="json">JSON</option>
          </Select>
          <Button onClick={() => exportPdf.mutate()} disabled={exportPdf.isPending}>
            <Download className="h-4 w-4" />
            Export {exportFormat.toUpperCase()}
          </Button>
        </div>
      </div>

      {err && <ErrorBanner message={err} />}

      {/* Progress Bar */}
      <div className="space-y-1">
        <div className="flex justify-between text-xs text-muted">
          <span>Step {stepIdx + 1} of {steps.length}</span>
          <span>{progressPct}% complete</span>
        </div>
        <div className="h-2 w-full rounded-full bg-surface-muted overflow-hidden">
          <div className="h-full bg-indigo-600 transition-all" style={{ width: `${progressPct}%` }} />
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Step Rail */}
        <Card className="lg:col-span-4 p-3 space-y-1 max-h-[600px] overflow-y-auto">
          {steps.map((s, idx) => (
            <button
              key={s.id}
              onClick={() => {
                setStepIdx(idx);
                setIssueSent(false);
              }}
              className={`w-full text-left rounded-lg px-3 py-2.5 text-sm transition-colors ${
                idx === stepIdx
                  ? "bg-indigo-600/10 text-indigo-600 dark:text-indigo-400 font-medium"
                  : "hover:bg-surface-muted text-foreground"
              }`}
            >
              <div className="flex items-center justify-between">
                <span>{s.sequence_number}. {s.title}</span>
                <span className="text-[10px] uppercase text-muted">{s.node_type}</span>
              </div>
            </button>
          ))}
        </Card>

        {/* Active Step Execution Card */}
        <Card className="lg:col-span-8 p-6 space-y-5">
          {current && (
            <>
              <div className="flex items-start justify-between gap-2 border-b border-border pb-4">
                <div>
                  <span className="text-xs font-medium uppercase tracking-wider text-indigo-600">
                    Step {current.sequence_number} • {current.actor || "User"}
                  </span>
                  <h2 className="mt-1 text-xl font-semibold">{current.title}</h2>
                </div>
                <StatusBadge status={current.node_type} />
              </div>

              <div>
                <h3 className="text-xs font-semibold uppercase text-muted">Action to Perform</h3>
                <p className="mt-1 text-sm">{current.action}</p>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <div className="rounded-lg border border-border bg-surface-muted p-4">
                  <h4 className="text-xs font-semibold uppercase text-muted">Observed Result (Demo)</h4>
                  <p className="mt-1 text-sm">{current.observed_result || "Not recorded"}</p>
                </div>
                <div className="rounded-lg border border-indigo-500/20 bg-indigo-500/5 p-4">
                  <h4 className="text-xs font-semibold uppercase text-indigo-600 dark:text-indigo-400">
                    Expected Result (QA Assertion)
                  </h4>
                  <p className="mt-1 text-sm">
                    {current.expected_result || "Unknown / Not explicitly verified"}
                  </p>
                </div>
              </div>

              {current.business_rules.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-muted">Business Rules</h3>
                  <ul className="mt-1 list-disc pl-5 text-sm space-y-1">
                    {current.business_rules.map((r, i) => <li key={i}>{r}</li>)}
                  </ul>
                </div>
              )}

              {current.preconditions.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-muted">Preconditions</h3>
                  <ul className="mt-1 list-disc pl-5 text-sm space-y-1">
                    {current.preconditions.map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
              )}

              <div>
                <h3 className="text-xs font-semibold uppercase text-muted">
                  Supporting Evidence ({current.evidence_links.length})
                </h3>
                <div className="mt-2 space-y-2">
                  {current.evidence_links.length === 0 && (
                    <p className="text-xs text-muted">No attached evidence for this step.</p>
                  )}
                  {current.evidence_links.map((ev) => (
                    <div key={ev.id} className="flex items-start gap-2 rounded-lg border border-border p-3 text-xs">
                      <FileCheck2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
                      <div>
                        <span className="font-semibold">{ev.evidence_type}</span>
                        {ev.media_timestamp_ms !== null && (
                          <span className="ml-2 font-mono text-muted">@{ev.media_timestamp_ms}ms</span>
                        )}
                        {ev.excerpt && <p className="mt-0.5 text-muted">{ev.excerpt}</p>}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {branches.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold uppercase text-muted mb-2">Branches / Next Steps</h3>
                  <div className="flex flex-wrap gap-2">
                    {branches.map((b) => {
                      const targetIdx = steps.findIndex((s) => s.id === b.target_step_id);
                      const targetStep = steps[targetIdx];
                      if (!targetStep) return null;
                      return (
                        <Button
                          key={b.id}
                          variant="outline"
                          size="sm"
                          onClick={() => setStepIdx(targetIdx)}
                        >
                          {b.label || b.edge_type}: {targetStep.title}
                        </Button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="flex items-center justify-between border-t border-border pt-4">
                <Button
                  variant="outline"
                  disabled={stepIdx === 0}
                  onClick={() => setStepIdx((i) => Math.max(0, i - 1))}
                >
                  <ChevronLeft className="h-4 w-4" />
                  Previous
                </Button>
                <Button
                  disabled={stepIdx >= steps.length - 1}
                  onClick={() => setStepIdx((i) => Math.min(steps.length - 1, i + 1))}
                >
                  Next
                  <ChevronRight className="h-4 w-4" />
                </Button>
              </div>

              <div className="border-t border-border pt-4 space-y-2">
                <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase text-muted">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                  Report Discrepancy or Issue on this Step
                </h3>
                <Textarea
                  rows={2}
                  placeholder="Describe missing validation, UI mismatch, or unclear step..."
                  value={issueBody}
                  onChange={(e) => setIssueBody(e.target.value)}
                />
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={!issueBody.trim() || reportIssue.isPending}
                  onClick={() => reportIssue.mutate()}
                >
                  Submit Issue Note
                </Button>
                {issueSent && <p className="text-xs text-emerald-600">Issue reported to reviewers.</p>}
              </div>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
