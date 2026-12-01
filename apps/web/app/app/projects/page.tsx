"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FolderKanban, Plus, Search } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, Input, Select, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, ApiError, type ProjectDTO } from "@/lib/api";

export default function ProjectsPage() {
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [formErr, setFormErr] = useState<string | null>(null);

  const { data, isLoading, error } = useQuery({
    queryKey: ["projects", activeOrgId, search, statusFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (search.trim()) params.set("q", search.trim());
      if (statusFilter) params.set("status", statusFilter);
      return apiFetch<{ items: ProjectDTO[]; total: number }>(`/projects?${params.toString()}`);
    },
    enabled: Boolean(activeOrgId),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiFetch<ProjectDTO>("/projects", {
        method: "POST",
        body: JSON.stringify({ name, description: description || null }),
      }),
    onSuccess: () => {
      setName("");
      setDescription("");
      setFormErr(null);
      void qc.invalidateQueries({ queryKey: ["projects"] });
    },
    onError: (err) => setFormErr(err instanceof ApiError ? err.message : "Failed to create project"),
  });

  const archiveMutation = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/projects/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: "archived" }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["projects"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Projects</h1>
          <p className="text-sm text-muted">Manage target applications and testing environments.</p>
        </div>
      </div>

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Create New Project</h2>
        {formErr && <div className="mt-2"><ErrorBanner message={formErr} /></div>}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="mt-3 grid gap-3 sm:grid-cols-3"
        >
          <Input
            required
            minLength={2}
            placeholder="Application name (e.g. HR Portal)"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Input
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Button type="submit" disabled={createMutation.isPending}>
            <Plus className="h-4 w-4" />
            {createMutation.isPending ? "Creating..." : "Create Project"}
          </Button>
        </form>
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
          <Input
            className="pl-9"
            placeholder="Filter projects..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select className="w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </Select>
      </div>

      {error && <ErrorBanner message="Failed to load projects." />}
      {isLoading && <div className="text-sm text-muted">Loading projects...</div>}

      {!isLoading && data && data.items.length === 0 && (
        <EmptyState
          icon={<FolderKanban className="h-6 w-6" />}
          title="No projects found"
          description="Create your first application project above to configure environments and start capture sessions."
        />
      )}

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {data?.items.map((proj) => (
          <Card key={proj.id} className="flex flex-col justify-between p-5">
            <div>
              <div className="flex items-start justify-between gap-2">
                <Link href={`/app/projects/${proj.id}`} className="text-base font-semibold hover:text-indigo-600">
                  {proj.name}
                </Link>
                <StatusBadge status={proj.status} />
              </div>
              <p className="mt-1 text-xs text-muted">{proj.description || "No description"}</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {proj.environments.map((env) => (
                  <span key={env.id} className="rounded bg-surface-muted px-2 py-0.5 text-[11px] text-foreground">
                    {env.name}
                  </span>
                ))}
              </div>
            </div>
            <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
              <Link href={`/app/projects/${proj.id}`}>
                <Button variant="outline" size="sm">Manage</Button>
              </Link>
              {proj.status === "active" && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => archiveMutation.mutate(proj.id)}
                >
                  Archive
                </Button>
              )}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
