"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, GitFork, Plus, Redo2, Save, Send, Undo2 } from "lucide-react";
import { useApp } from "@/components/providers";
import {
  Button,
  Card,
  ErrorBanner,
  Input,
  Select,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

interface EvidenceItem {
  id: string;
  evidence_type: string;
  target_id: string | null;
  media_timestamp_ms: number | null;
  excerpt: string | null;
}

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
  confidence: number;
  review_status: string;
  position_x: number;
  position_y: number;
  evidence_links: EvidenceItem[];
}

interface EdgeDTO {
  id: string;
  source_step_id: string;
  target_step_id: string;
  edge_type: string;
  label: string | null;
}

interface VersionDTO {
  id: string;
  workflow_id: string;
  version_number: number;
  status: string;
  is_immutable: boolean;
  steps: StepDTO[];
  edges: EdgeDTO[];
  validation_report: {
    evidence_coverage?: number;
    missing_evidence_steps?: string[];
    contradictions?: string[];
    gaps?: string[];
  };
}

interface WorkflowDTO {
  id: string;
  name: string;
  module: string;
  current_version_id: string | null;
  versions: { id: string; version_number: number; status: string; is_immutable: boolean }[];
}

const NODE_COLORS: Record<string, string> = {
  start: "#10b981",
  action: "#4f46e5",
  decision: "#f59e0b",
  system_result: "#0ea5e9",
  end: "#64748b",
  unknown: "#ef4444",
};

export default function JourneyBuilderPage() {
  const { id } = useParams<{ id: string }>();
  const { activeOrgId } = useApp();
  const qc = useQueryClient();

  const [versionId, setVersionId] = useState<string>("");
  const [selectedStepId, setSelectedStepId] = useState<string | null>(null);
  const [saveState, setSaveState] = useState<"saved" | "saving" | "unsaved">("saved");
  const [err, setErr] = useState<string | null>(null);
  const [undoStack, setUndoStack] = useState<StepDTO[]>([]);
  const [redoStack, setRedoStack] = useState<StepDTO[]>([]);

  // Step Editor Form state
  const [editTitle, setEditTitle] = useState("");
  const [editNodeType, setEditNodeType] = useState("action");
  const [editActor, setEditActor] = useState("");
  const [editAction, setEditAction] = useState("");
  const [editObserved, setEditObserved] = useState("");
  const [editExpected, setEditExpected] = useState("");
  const [editRules, setEditRules] = useState("");
  const [editPreconditions, setEditPreconditions] = useState("");
  const [editPostconditions, setEditPostconditions] = useState("");

  const { data: workflow } = useQuery({
    queryKey: ["workflow", id, activeOrgId],
    queryFn: () => apiFetch<WorkflowDTO>(`/workflows/${id}`),
    enabled: Boolean(id && activeOrgId),
  });

  const activeVersionId = versionId || workflow?.current_version_id || workflow?.versions[0]?.id || "";

  const { data: version, isLoading } = useQuery({
    queryKey: ["version", activeVersionId, activeOrgId],
    queryFn: () => apiFetch<VersionDTO>(`/versions/${activeVersionId}`),
    enabled: Boolean(activeVersionId && activeOrgId),
  });

  const [nodes, setNodes, onNodesChange] = useNodesState<Node>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);

  useEffect(() => {
    if (!version) return;
    setNodes(
      version.steps.map((s) => ({
        id: s.id,
        position: { x: s.position_x, y: s.position_y },
        data: {
          label: `${s.sequence_number}. ${s.title}`,
        },
        style: {
          border: `2px solid ${NODE_COLORS[s.node_type] || "#4f46e5"}`,
          borderRadius: 10,
          padding: 10,
          background: "var(--surface)",
          color: "var(--fg)",
          fontSize: 12,
          width: 220,
        },
      }))
    );
    setEdges(
      version.edges.map((e) => ({
        id: e.id,
        source: e.source_step_id,
        target: e.target_step_id,
        label: e.label || e.edge_type,
        animated: e.edge_type !== "next",
      }))
    );
    if (!selectedStepId && version.steps[0]) {
      setSelectedStepId(version.steps[0].id);
    }
  }, [version, setNodes, setEdges, selectedStepId]);

  const selectedStep = useMemo(
    () => version?.steps.find((s) => s.id === selectedStepId) || null,
    [version, selectedStepId]
  );

  useEffect(() => {
    if (!selectedStep) return;
    setEditTitle(selectedStep.title);
    setEditNodeType(selectedStep.node_type);
    setEditActor(selectedStep.actor || "");
    setEditAction(selectedStep.action);
    setEditObserved(selectedStep.observed_result || "");
    setEditExpected(selectedStep.expected_result || "");
    setEditRules(selectedStep.business_rules.join("\n"));
    setEditPreconditions(selectedStep.preconditions.join("\n"));
    setEditPostconditions(selectedStep.postconditions.join("\n"));
  }, [selectedStep]);

  const updateStepMutation = useMutation({
    mutationFn: (payload: Record<string, unknown>) =>
      apiFetch<StepDTO>(`/versions/${activeVersionId}/steps/${selectedStepId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onMutate: () => setSaveState("saving"),
    onSuccess: () => {
      setSaveState("saved");
      setErr(null);
      void qc.invalidateQueries({ queryKey: ["version", activeVersionId] });
    },
    onError: (e) => {
      setSaveState("unsaved");
      setErr(e instanceof ApiError ? e.message : "Failed to save step");
    },
  });

  const handleSaveStep = () => {
    if (!selectedStep || version?.is_immutable) return;
    setUndoStack((prev) => [...prev.slice(-10), selectedStep]);
    setRedoStack([]);
    updateStepMutation.mutate({
      title: editTitle,
      node_type: editNodeType,
      actor: editActor || null,
      action: editAction,
      observed_result: editObserved || null,
      expected_result: editExpected || null,
      business_rules: editRules.split("\n").map((x) => x.trim()).filter(Boolean),
      preconditions: editPreconditions.split("\n").map((x) => x.trim()).filter(Boolean),
      postconditions: editPostconditions.split("\n").map((x) => x.trim()).filter(Boolean),
    });
  };

  const handleUndo = () => {
    const prev = undoStack[undoStack.length - 1];
    if (!prev || !selectedStep || version?.is_immutable) return;
    setUndoStack((u) => u.slice(0, -1));
    setRedoStack((r) => [...r, selectedStep]);
    updateStepMutation.mutate({
      title: prev.title,
      node_type: prev.node_type,
      actor: prev.actor,
      action: prev.action,
      observed_result: prev.observed_result,
      expected_result: prev.expected_result,
      business_rules: prev.business_rules,
      preconditions: prev.preconditions,
      postconditions: prev.postconditions,
    });
  };

  const handleRedo = () => {
    const next = redoStack[redoStack.length - 1];
    if (!next || !selectedStep || version?.is_immutable) return;
    setRedoStack((r) => r.slice(0, -1));
    setUndoStack((u) => [...u, selectedStep]);
    updateStepMutation.mutate({
      title: next.title,
      node_type: next.node_type,
      actor: next.actor,
      action: next.action,
      observed_result: next.observed_result,
      expected_result: next.expected_result,
      business_rules: next.business_rules,
      preconditions: next.preconditions,
      postconditions: next.postconditions,
    });
  };

  const addStepMutation = useMutation({
    mutationFn: () => {
      const nextSeq = (version?.steps.length || 0) + 1;
      return apiFetch(`/versions/${activeVersionId}/steps`, {
        method: "POST",
        body: JSON.stringify({
          step_key: `step_${String(nextSeq).padStart(3, "0")}_${Date.now().toString().slice(-3)}`,
          sequence_number: nextSeq,
          node_type: "action",
          title: `New Step ${nextSeq}`,
          actor: "User",
          action: "Describe user action",
          position_x: 160 + (nextSeq % 3) * 260,
          position_y: 100 + Math.floor(nextSeq / 3) * 160,
        }),
      });
    },
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["version", activeVersionId] }),
  });

  const onConnect = useCallback(
    async (conn: Connection) => {
      if (!conn.source || !conn.target || version?.is_immutable) return;
      setEdges((eds) => addEdge(conn, eds));
      await apiFetch(`/versions/${activeVersionId}/edges`, {
        method: "POST",
        body: JSON.stringify({
          source_step_id: conn.source,
          target_step_id: conn.target,
          edge_type: "next",
        }),
      });
      void qc.invalidateQueries({ queryKey: ["version", activeVersionId] });
    },
    [activeVersionId, setEdges, qc, version?.is_immutable]
  );

  const forkDraftMutation = useMutation({
    mutationFn: () => apiFetch<VersionDTO>(`/workflows/${id}/versions`, { method: "POST" }),
    onSuccess: (newV) => {
      setVersionId(newV.id);
      void qc.invalidateQueries({ queryKey: ["workflow", id] });
    },
  });

  const submitReviewMutation = useMutation({
    mutationFn: () =>
      apiFetch(`/versions/${activeVersionId}/submit-review`, {
        method: "POST",
        body: JSON.stringify({ notes: "Submitted from Journey Builder" }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["version", activeVersionId] }),
  });

  if (isLoading || !workflow || !version) {
    return <div className="text-sm text-muted">Loading Journey Builder...</div>;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-semibold">{workflow.name} — Journey Builder</h1>
            <StatusBadge status={version.status} />
            <span className="text-xs text-muted flex items-center gap-1">
              <Check className="h-3.5 w-3.5 text-emerald-500" />
              {saveState === "saving" ? "Saving..." : saveState === "saved" ? "Saved" : "Unsaved"}
            </span>
          </div>
          <p className="text-xs text-muted">
            Version v{version.version_number} {version.is_immutable ? "(Immutable Approved Snapshot)" : "(Editable Draft)"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Select className="w-40" value={version.id} onChange={(e) => setVersionId(e.target.value)}>
            {workflow.versions.map((v) => (
              <option key={v.id} value={v.id}>
                v{v.version_number} ({v.status})
              </option>
            ))}
          </Select>
          <Button variant="outline" size="sm" onClick={handleUndo} disabled={undoStack.length === 0 || version.is_immutable}>
            <Undo2 className="h-3.5 w-3.5" />
          </Button>
          <Button variant="outline" size="sm" onClick={handleRedo} disabled={redoStack.length === 0 || version.is_immutable}>
            <Redo2 className="h-3.5 w-3.5" />
          </Button>
          {!version.is_immutable && (
            <>
              <Button variant="outline" size="sm" onClick={() => addStepMutation.mutate()}>
                <Plus className="h-3.5 w-3.5" />
                Add Step
              </Button>
              <Button size="sm" onClick={() => submitReviewMutation.mutate()}>
                <Send className="h-3.5 w-3.5" />
                Submit Review
              </Button>
            </>
          )}
          {version.is_immutable && (
            <Button size="sm" onClick={() => forkDraftMutation.mutate()}>
              <GitFork className="h-3.5 w-3.5" />
              Fork New Draft
            </Button>
          )}
          <Link href={`/app/workflows/${workflow.id}/viewer`}>
            <Button variant="secondary" size="sm">QA Viewer</Button>
          </Link>
        </div>
      </div>

      {err && <ErrorBanner message={err} />}

      <div className="grid gap-4 lg:grid-cols-12">
        {/* React Flow Canvas */}
        <Card className="lg:col-span-7 h-[620px] overflow-hidden">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onNodeClick={(_, node) => setSelectedStepId(node.id)}
            onNodeDragStop={async (_, node) => {
              if (version.is_immutable) return;
              await apiFetch(`/versions/${version.id}/steps/${node.id}`, {
                method: "PATCH",
                body: JSON.stringify({ position_x: node.position.x, position_y: node.position.y }),
              });
            }}
            fitView
          >
            <Background />
            <Controls />
            <MiniMap />
          </ReactFlow>
        </Card>

        {/* Step & Evidence Inspector */}
        <Card className="lg:col-span-5 p-4 h-[620px] overflow-y-auto space-y-4">
          {selectedStep ? (
            <>
              <div className="flex items-center justify-between border-b border-border pb-2">
                <div>
                  <span className="font-mono text-xs text-muted">{selectedStep.step_key}</span>
                  <h2 className="text-sm font-semibold">Step {selectedStep.sequence_number} Inspector</h2>
                </div>
                <StatusBadge status={selectedStep.review_status} />
              </div>

              <div className="space-y-3 text-xs">
                <div>
                  <label className="mb-1 block font-medium">Title</label>
                  <Input disabled={version.is_immutable} value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-medium">Node Type</label>
                    <Select disabled={version.is_immutable} value={editNodeType} onChange={(e) => setEditNodeType(e.target.value)}>
                      <option value="start">start</option>
                      <option value="action">action</option>
                      <option value="decision">decision</option>
                      <option value="system_result">system_result</option>
                      <option value="end">end</option>
                      <option value="unknown">unknown</option>
                    </Select>
                  </div>
                  <div>
                    <label className="mb-1 block font-medium">Actor</label>
                    <Input disabled={version.is_immutable} value={editActor} onChange={(e) => setEditActor(e.target.value)} />
                  </div>
                </div>
                <div>
                  <label className="mb-1 block font-medium">Action</label>
                  <Textarea rows={2} disabled={version.is_immutable} value={editAction} onChange={(e) => setEditAction(e.target.value)} />
                </div>
                <div>
                  <label className="mb-1 block font-medium">Observed Result (Actual)</label>
                  <Textarea rows={2} disabled={version.is_immutable} value={editObserved} onChange={(e) => setEditObserved(e.target.value)} />
                </div>
                <div>
                  <label className="mb-1 block font-medium">Expected Result (Verified Spec Only)</label>
                  <Textarea
                    rows={2}
                    disabled={version.is_immutable}
                    placeholder="Leave blank if unverified"
                    value={editExpected}
                    onChange={(e) => setEditExpected(e.target.value)}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-medium">Business Rules (one per line)</label>
                  <Textarea rows={2} disabled={version.is_immutable} value={editRules} onChange={(e) => setEditRules(e.target.value)} />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="mb-1 block font-medium">Preconditions</label>
                    <Textarea rows={2} disabled={version.is_immutable} value={editPreconditions} onChange={(e) => setEditPreconditions(e.target.value)} />
                  </div>
                  <div>
                    <label className="mb-1 block font-medium">Postconditions</label>
                    <Textarea rows={2} disabled={version.is_immutable} value={editPostconditions} onChange={(e) => setEditPostconditions(e.target.value)} />
                  </div>
                </div>

                {!version.is_immutable && (
                  <Button className="w-full" size="sm" onClick={handleSaveStep}>
                    <Save className="h-3.5 w-3.5" />
                    Save Step Changes
                  </Button>
                )}

                <div className="border-t border-border pt-3">
                  <h3 className="font-semibold text-foreground mb-2">
                    Linked Evidence ({selectedStep.evidence_links.length})
                  </h3>
                  {selectedStep.evidence_links.length === 0 ? (
                    <p className="text-muted">No linked evidence for this step.</p>
                  ) : (
                    <div className="space-y-2">
                      {selectedStep.evidence_links.map((ev) => (
                        <div key={ev.id} className="rounded border border-border bg-surface-muted p-2">
                          <div className="flex justify-between font-medium">
                            <span>{ev.evidence_type}</span>
                            {ev.media_timestamp_ms !== null && (
                              <span className="font-mono text-[11px]">{ev.media_timestamp_ms} ms</span>
                            )}
                          </div>
                          {ev.excerpt && <p className="mt-1 text-muted">{ev.excerpt}</p>}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </>
          ) : (
            <p className="text-sm text-muted">Select a node on the canvas to inspect and edit.</p>
          )}
        </Card>
      </div>
    </div>
  );
}
