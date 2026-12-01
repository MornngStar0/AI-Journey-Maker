"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, Input, StatusBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

interface SearchResults {
  query: string;
  projects: { id: string; name: string; status: string }[];
  workflows: { id: string; name: string; module: string; status: string }[];
  steps: { id: string; version_id: string; title: string; action: string }[];
  transcripts: { id: string; session_id: string; speaker: string | null; text: string; start_ms: number }[];
}

function SearchContent() {
  const params = useSearchParams();
  const initialQ = params.get("q") || "";
  const [queryText, setQueryText] = useState(initialQ);
  const [submittedQ, setSubmittedQ] = useState(initialQ);
  const { activeOrgId } = useApp();

  const { data, isFetching } = useQuery({
    queryKey: ["knowledge-search", activeOrgId, submittedQ],
    queryFn: () => apiFetch<SearchResults>(`/search?q=${encodeURIComponent(submittedQ)}`),
    enabled: Boolean(activeOrgId && submittedQ.trim()),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Application Knowledge Search</h1>
        <p className="text-sm text-muted">
          Search across projects, workflows, step actions, business rules, and session transcripts.
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          setSubmittedQ(queryText.trim());
        }}
        className="flex gap-2"
      >
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
          <Input
            className="pl-9"
            placeholder="Search application knowledge..."
            value={queryText}
            onChange={(e) => setQueryText(e.target.value)}
          />
        </div>
        <Button type="submit" disabled={!queryText.trim()}>Search</Button>
      </form>

      {isFetching && <div className="text-sm text-muted">Searching...</div>}

      {data && (
        <div className="grid gap-5 md:grid-cols-2">
          <Card className="p-5">
            <h2 className="text-sm font-semibold mb-3">Workflows ({data.workflows.length})</h2>
            <div className="space-y-2">
              {data.workflows.map((w) => (
                <Link key={w.id} href={`/app/workflows/${w.id}/viewer`} className="flex justify-between rounded border border-border p-2.5 text-sm hover:bg-surface-muted">
                  <span>{w.name}</span>
                  <StatusBadge status={w.status} />
                </Link>
              ))}
              {data.workflows.length === 0 && <p className="text-xs text-muted">No matching workflows.</p>}
            </div>
          </Card>

          <Card className="p-5">
            <h2 className="text-sm font-semibold mb-3">Workflow Steps ({data.steps.length})</h2>
            <div className="space-y-2">
              {data.steps.map((s) => (
                <div key={s.id} className="rounded border border-border p-2.5 text-xs">
                  <div className="font-semibold">{s.title}</div>
                  <div className="text-muted">{s.action}</div>
                </div>
              ))}
              {data.steps.length === 0 && <p className="text-xs text-muted">No matching steps.</p>}
            </div>
          </Card>

          <Card className="p-5 md:col-span-2">
            <h2 className="text-sm font-semibold mb-3">Transcript Excerpts ({data.transcripts.length})</h2>
            <div className="space-y-2">
              {data.transcripts.map((t) => (
                <div key={t.id} className="rounded border border-border p-2.5 text-xs">
                  <span className="font-semibold">{t.speaker || "Speaker"}:</span> {t.text}
                </div>
              ))}
              {data.transcripts.length === 0 && <p className="text-xs text-muted">No matching transcript segments.</p>}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="text-sm text-muted">Loading search...</div>}>
      <SearchContent />
    </Suspense>
  );
}
