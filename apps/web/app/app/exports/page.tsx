"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Chrome, Download, FileText } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, Select, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, API_BASE_URL, getStoredToken } from "@/lib/api";

interface ExportDTO {
  id: string;
  version_id: string;
  format: string;
  status: string;
  file_size_bytes: number | null;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
}

interface WorkflowDTO {
  id: string;
  name: string;
  current_version_id: string | null;
}

interface SessionDTO {
  id: string;
  title: string;
  status: string;
  event_count: number;
  screenshot_count: number;
  transcript_count: number;
}

const EXT_MAP: Record<string, string> = {
  pdf: "pdf",
  json: "json",
  markdown: "md",
  csv: "csv",
};

export default function ExportsPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [selectedFormat, setSelectedFormat] = useState<"pdf" | "csv" | "markdown" | "json">("pdf");
  const [downloadErr, setDownloadErr] = useState<string | null>(null);

  const { data: exportsList, isLoading, error } = useQuery({
    queryKey: ["exports", activeOrgId],
    queryFn: () => apiFetch<ExportDTO[]>("/exports"),
    enabled: Boolean(activeOrgId),
    refetchInterval: 4000,
  });

  const { data: workflows } = useQuery({
    queryKey: ["workflows", activeOrgId],
    queryFn: () => apiFetch<WorkflowDTO[]>("/workflows"),
    enabled: Boolean(activeOrgId),
  });

  const { data: sessions } = useQuery({
    queryKey: ["sessions", activeOrgId],
    queryFn: () => apiFetch<SessionDTO[]>("/sessions"),
    enabled: Boolean(activeOrgId),
  });

  const createExport = useMutation({
    mutationFn: ({ versionId, format }: { versionId: string; format: string }) =>
      apiFetch(`/versions/${versionId}/exports`, {
        method: "POST",
        body: JSON.stringify({ format }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["exports"] }),
  });

  const triggerAuthenticatedDownload = async (path: string, filename: string) => {
    setDownloadErr(null);
    try {
      const token = getStoredToken();
      const resp = await fetch(`${API_BASE_URL}${path}`, {
        headers: {
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          ...(activeOrgId ? { "X-Organization-Id": activeOrgId } : {}),
        },
        credentials: "include",
      });
      if (!resp.ok) {
        setDownloadErr(`Download failed (HTTP ${resp.status})`);
        return;
      }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setDownloadErr("Network error while downloading file.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Downloads &amp; Exports</h1>
        <p className="text-sm text-muted">
          Download journey documentation (PDF, CSV, Markdown, JSON), session evidence ZIP bundles, and capture clients.
        </p>
      </div>

      {downloadErr && <ErrorBanner message={downloadErr} />}

      {/* Workflow Multi-Format Export */}
      {workflows && workflows.length > 0 && (
        <Card className="p-5 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-semibold">Generate Workflow Download</h2>
            <Select
              aria-label="Export format"
              className="w-48"
              value={selectedFormat}
              onChange={(e) => setSelectedFormat(e.target.value as "pdf" | "csv" | "markdown" | "json")}
            >
              <option value="pdf">PDF Documentation (.pdf)</option>
              <option value="csv">QA Test Cases (.csv)</option>
              <option value="markdown">Markdown Spec (.md)</option>
              <option value="json">Workflow Schema v1.0 (.json)</option>
            </Select>
          </div>
          <div className="flex flex-wrap gap-2">
            {workflows.map(
              (w) =>
                w.current_version_id && (
                  <Button
                    key={w.id}
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      createExport.mutate({ versionId: w.current_version_id!, format: selectedFormat })
                    }
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Export {w.name} ({selectedFormat.toUpperCase()})
                  </Button>
                )
            )}
          </div>
        </Card>
      )}

      {/* Session Evidence Bundles & Client Packages */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Archive className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold">Capture Session Evidence Bundles (.zip)</h2>
          </div>
          {(!sessions || sessions.length === 0) && (
            <p className="text-xs text-muted">No capture sessions available yet.</p>
          )}
          <div className="space-y-2">
            {sessions?.slice(0, 6).map((s) => (
              <div key={s.id} className="flex items-center justify-between rounded-lg border border-border p-3 text-xs">
                <div>
                  <div className="font-medium text-foreground">{s.title}</div>
                  <div className="text-muted">
                    {s.event_count} events • {s.screenshot_count} screenshots • {s.transcript_count} transcript segments
                  </div>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    void triggerAuthenticatedDownload(`/sessions/${s.id}/bundle`, `session-${s.id}-bundle.zip`)
                  }
                >
                  <Download className="h-3.5 w-3.5" />
                  ZIP
                </Button>
              </div>
            ))}
          </div>
        </Card>

        <Card className="p-5 space-y-3">
          <div className="flex items-center gap-2">
            <Chrome className="h-4 w-4 text-indigo-600" />
            <h2 className="text-sm font-semibold">Capture Client Packages</h2>
          </div>
          <div className="rounded-lg border border-border p-3 text-xs space-y-2">
            <div className="flex items-center justify-between">
              <div>
                <div className="font-semibold text-foreground">Chrome Browser Extension (MV3)</div>
                <div className="text-muted">Load unpacked via chrome://extensions (Developer Mode)</div>
              </div>
              <Button
                size="sm"
                onClick={() =>
                  void triggerAuthenticatedDownload(
                    "/clients/browser-extension/download",
                    "ai-journey-maker-chrome-extension.zip"
                  )
                }
              >
                <Download className="h-3.5 w-3.5" />
                Download .zip
              </Button>
            </div>
          </div>
          <div className="rounded-lg border border-border p-3 text-xs text-muted">
            <div className="font-semibold text-foreground">Desktop Agent (Tauri) &amp; Mobile Client (React Native)</div>
            <p className="mt-1">
              Source packages and platform adapters reside in <code className="font-mono">apps/desktop-agent</code> and{" "}
              <code className="font-mono">apps/mobile</code> (require Rust/Tauri or Android/Xcode toolchains to compile native installers).
            </p>
          </div>
        </Card>
      </div>

      {/* Export History */}
      {error && <ErrorBanner message="Failed to load exports." />}
      {isLoading && <div className="text-sm text-muted">Loading export history...</div>}

      {!isLoading && exportsList && exportsList.length === 0 && (
        <EmptyState
          icon={<Download className="h-6 w-6" />}
          title="No workflow exports generated yet"
          description="Select a format above to export a workflow as PDF, CSV, Markdown, or JSON."
        />
      )}

      <div className="space-y-3">
        {exportsList?.map((exp) => {
          const ext = EXT_MAP[exp.format] || "pdf";
          return (
            <Card key={exp.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-medium">{exp.id.slice(0, 8)}</span>
                  <StatusBadge status={exp.status} />
                  <span className="rounded bg-surface-muted px-2 py-0.5 text-xs font-medium uppercase">
                    {exp.format}
                  </span>
                </div>
                <p className="mt-1 font-mono text-xs text-muted">Version: {exp.version_id}</p>
                {exp.error_message && <p className="mt-1 text-xs text-rose-500">{exp.error_message}</p>}
              </div>
              <div className="flex items-center gap-2">
                {exp.file_size_bytes !== null && (
                  <span className="text-xs text-muted">
                    {exp.file_size_bytes >= 1024
                      ? `${Math.round(exp.file_size_bytes / 1024)} KB`
                      : `${exp.file_size_bytes} B`}
                  </span>
                )}
                {exp.status === "completed" ? (
                  <Button
                    size="sm"
                    onClick={() =>
                      void triggerAuthenticatedDownload(
                        `/exports/${exp.id}/download`,
                        `journey-${exp.id}.${ext}`
                      )
                    }
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download {exp.format.toUpperCase()}
                  </Button>
                ) : (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => createExport.mutate({ versionId: exp.version_id, format: exp.format })}
                  >
                    Retry
                  </Button>
                )}
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
