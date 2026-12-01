"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, StatusBadge } from "@/components/ui/primitives";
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

export default function ExportsPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();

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

  const createExport = useMutation({
    mutationFn: (versionId: string) =>
      apiFetch(`/versions/${versionId}/exports`, {
        method: "POST",
        body: JSON.stringify({ format: "pdf" }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["exports"] }),
  });

  const handleDownload = async (exportId: string) => {
    const token = getStoredToken();
    const resp = await fetch(`${API_BASE_URL}/exports/${exportId}/download`, {
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(activeOrgId ? { "X-Organization-Id": activeOrgId } : {}),
      },
      credentials: "include",
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `journey-${exportId}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">PDF Exports</h1>
        <p className="text-sm text-muted">
          Generate and download formatted QA documentation with screenshots and approval history.
        </p>
      </div>

      {workflows && workflows.length > 0 && (
        <Card className="p-4">
          <h2 className="text-sm font-semibold mb-3">Quick Export Workflow</h2>
          <div className="flex flex-wrap gap-2">
            {workflows.map(
              (w) =>
                w.current_version_id && (
                  <Button
                    key={w.id}
                    variant="outline"
                    size="sm"
                    onClick={() => createExport.mutate(w.current_version_id!)}
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Export {w.name}
                  </Button>
                )
            )}
          </div>
        </Card>
      )}

      {error && <ErrorBanner message="Failed to load exports." />}
      {isLoading && <div className="text-sm text-muted">Loading export history...</div>}

      {!isLoading && exportsList && exportsList.length === 0 && (
        <EmptyState
          icon={<Download className="h-6 w-6" />}
          title="No PDF exports generated yet"
          description="Trigger a PDF export from a workflow above or from the QA Interactive Viewer."
        />
      )}

      <div className="space-y-3">
        {exportsList?.map((exp) => (
          <Card key={exp.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
            <div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-sm font-medium">{exp.id.slice(0, 8)}</span>
                <StatusBadge status={exp.status} />
                <span className="text-xs uppercase text-muted">{exp.format}</span>
              </div>
              <p className="mt-1 font-mono text-xs text-muted">Version: {exp.version_id}</p>
              {exp.error_message && <p className="mt-1 text-xs text-rose-500">{exp.error_message}</p>}
            </div>
            <div className="flex items-center gap-2">
              {exp.file_size_bytes && (
                <span className="text-xs text-muted">{Math.round(exp.file_size_bytes / 1024)} KB</span>
              )}
              {exp.status === "completed" ? (
                <Button size="sm" onClick={() => void handleDownload(exp.id)}>
                  <Download className="h-3.5 w-3.5" />
                  Download PDF
                </Button>
              ) : (
                <Button size="sm" variant="outline" onClick={() => createExport.mutate(exp.version_id)}>
                  Retry
                </Button>
              )}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
