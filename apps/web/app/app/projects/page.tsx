"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FolderKanban, Plus, Search } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, Input, Select, StatusBadge } from "@/components/ui/primitives";
import { apiFetch, ApiError, setActiveSessionStorage, type ProjectDTO } from "@/lib/api";

export default function ProjectsPage() {
  const router = useRouter();
  const { activeOrgId } = useApp();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [formErr, setFormErr] = useState<string | null>(null);
  const [isOnboarding, setIsOnboarding] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    setIsOnboarding(params.get("onboarding") === "1");
  }, []);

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
    mutationFn: async () => {
      const proj = await apiFetch<ProjectDTO>("/projects", {
        method: "POST",
        body: JSON.stringify({
          name,
          description: description || null,
          base_url: baseUrl.trim() || null,
        }),
      });
      const defaultEnvId = proj.environments[0]?.id;
      let sessionId: string | null = null;
      if (defaultEnvId) {
        const sess = await apiFetch<{ id: string }>("/sessions", {
          method: "POST",
          body: JSON.stringify({
            project_id: proj.id,
            environment_id: defaultEnvId,
            title: `${proj.name} Journey`,
            consent_confirmed: true,
            recording_notice_shown: true,
          }),
        });
        sessionId = sess.id;
        setActiveSessionStorage(sess.id);
      }
      return { proj, sessionId };
    },
    onSuccess: ({ proj, sessionId }) => {
      setName("");
      setDescription("");
      setBaseUrl("");
      setFormErr(null);
      void qc.invalidateQueries({ queryKey: ["projects"] });
      void qc.invalidateQueries({ queryKey: ["sessions"] });
      const qs = new URLSearchParams({ projectId: proj.id, onboarding: "1" });
      if (sessionId) qs.set("sessionId", sessionId);
      router.push(`/app/capture?${qs.toString()}`);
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
          <p className="text-sm text-muted">
            Create a project to automatically set up your Capture Session and jump straight into recording.
          </p>
        </div>
      </div>

      {(isOnboarding || (data && data.items.length === 0)) && (
        <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/5 px-4 py-3 text-xs text-foreground">
          <strong>Step 1 of 2 — Name Your App:</strong> Enter your application name and default page URL below. Clicking{" "}
          <strong>Create Project &amp; Continue</strong> automatically sets up your Session ID &amp; Org credentials and takes you straight to 1-click capture.
        </div>
      )}

      <Card className="p-5">
        <h2 className="text-sm font-semibold">Create New Project</h2>
        {formErr && (
          <div className="mt-2">
            <ErrorBanner message={formErr} />
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="mt-3 grid gap-3 sm:grid-cols-4"
        >
          <Input
            required
            minLength={2}
            placeholder="Application name (e.g. HR Portal)"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <Input
            placeholder="Default App URL (e.g. https://app.example.com)"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
          />
          <Input
            placeholder="Description (optional)"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <Button type="submit" disabled={createMutation.isPending}>
            {createMutation.isPending ? (
              "Setting up..."
            ) : (
              <>
                <Plus className="h-4 w-4" />
                Create Project &amp; Continue
                <ArrowRight className="h-4 w-4" />
              </>
            )}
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
          description="Create your first application project above to move straight to 1-click capture."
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
              <div className="flex gap-2">
                <Link href={`/app/capture?projectId=${proj.id}`}>
                  <Button size="sm">Capture</Button>
                </Link>
                <Link href={`/app/projects/${proj.id}`}>
                  <Button variant="outline" size="sm">Manage</Button>
                </Link>
              </div>
              {proj.status === "active" && (
                <Button variant="ghost" size="sm" onClick={() => archiveMutation.mutate(proj.id)}>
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
