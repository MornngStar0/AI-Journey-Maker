"use client";

import { useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, Input, Select, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, ApiError, type ProjectDTO } from "@/lib/api";

export default function ProjectDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [envName, setEnvName] = useState("");
  const [envType, setEnvType] = useState("staging");
  const [baseUrl, setBaseUrl] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const { data: project, isLoading } = useQuery({
    queryKey: ["project", id, activeOrgId],
    queryFn: () => apiFetch<ProjectDTO>(`/projects/${id}`),
    enabled: Boolean(id && activeOrgId),
  });

  const { data: workflows } = useQuery({
    queryKey: ["workflows", id, activeOrgId],
    queryFn: () => apiFetch<{ id: string; name: string; status: string; current_version_id: string | null }[]>(`/workflows?project_id=${id}`),
    enabled: Boolean(id && activeOrgId),
  });

  const addEnv = useMutation({
    mutationFn: () =>
      apiFetch(`/projects/${id}/environments`, {
        method: "POST",
        body: JSON.stringify({ name: envName, env_type: envType, base_url: baseUrl || null }),
      }),
    onSuccess: () => {
      setEnvName("");
      setBaseUrl("");
      setErr(null);
      void qc.invalidateQueries({ queryKey: ["project", id] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Failed to add environment"),
  });

  if (isLoading || !project) {
    return <div className="text-sm text-muted">Loading project...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl font-semibold">{project.name}</h1>
            <StatusBadge status={project.status} />
          </div>
          <p className="mt-1 text-sm text-muted">{project.description || "Application project workspace"}</p>
        </div>
        <Link href={`/app/capture?projectId=${project.id}`}>
          <Button size="sm">New Capture Session</Button>
        </Link>
      </div>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Application Environments</h2>
        {err && <div className="mt-2"><ErrorBanner message={err} /></div>}
        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {project.environments.map((env) => (
            <div key={env.id} className="rounded-lg border border-border p-3">
              <div className="flex items-center justify-between">
                <span className="font-medium text-sm">{env.name}</span>
                <StatusBadge status={env.env_type} />
              </div>
              <div className="mt-1 truncate text-xs text-muted">{env.base_url || "No base URL set"}</div>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            addEnv.mutate();
          }}
          className="mt-5 grid gap-3 border-t border-border pt-4 sm:grid-cols-4"
        >
          <Input required placeholder="Environment name (e.g. Staging)" value={envName} onChange={(e) => setEnvName(e.target.value)} />
          <Select value={envType} onChange={(e) => setEnvType(e.target.value)}>
            <option value="development">Development</option>
            <option value="qa">QA</option>
            <option value="staging">Staging</option>
            <option value="production">Production</option>
          </Select>
          <Input placeholder="https://staging.example.com" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} />
          <Button type="submit" disabled={addEnv.isPending}>
            <Plus className="h-4 w-4" />
            Add Environment
          </Button>
        </form>
      </Card>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Project Workflows</h2>
        <div className="mt-3 space-y-2">
          {(!workflows || workflows.length === 0) && (
            <p className="text-xs text-muted">No workflows generated for this project yet.</p>
          )}
          {workflows?.map((w) => (
            <div key={w.id} className="flex items-center justify-between rounded-lg border border-border p-3">
              <div>
                <div className="text-sm font-medium">{w.name}</div>
                <StatusBadge status={w.status} />
              </div>
              <div className="flex gap-2">
                <Link href={`/app/workflows/${w.id}/builder`}>
                  <Button variant="outline" size="sm">Builder</Button>
                </Link>
                <Link href={`/app/workflows/${w.id}/viewer`}>
                  <Button size="sm">QA Viewer</Button>
                </Link>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
