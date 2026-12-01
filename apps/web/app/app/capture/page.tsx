"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Play, Radio, Upload } from "lucide-react";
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
import { apiFetch, API_BASE_URL, ApiError, getStoredToken, type ProjectDTO } from "@/lib/api";

interface CaptureSessionDTO {
  id: string;
  project_id: string;
  environment_id: string;
  title: string;
  status: string;
  event_count: number;
  screenshot_count: number;
  transcript_count: number;
  sources: { id: string; platform: string; source_name: string; status: string }[];
}

export default function CaptureCenterPage() {
  const { activeOrgId } = useApp();
  const router = useRouter();
  const qc = useQueryClient();

  const [projectId, setProjectId] = useState("");
  const [envId, setEnvId] = useState("");
  const [title, setTitle] = useState("");
  const [consent, setConsent] = useState(true);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [transcriptText, setTranscriptText] = useState("");
  const [transcriptFormat, setTranscriptFormat] = useState<"vtt" | "txt" | "srt" | "json">("txt");
  const [eventTitle, setEventTitle] = useState("Clicked Submit Order");
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: projectsData } = useQuery({
    queryKey: ["projects", activeOrgId],
    queryFn: () => apiFetch<{ items: ProjectDTO[] }>("/projects"),
    enabled: Boolean(activeOrgId),
  });

  const { data: sessions } = useQuery({
    queryKey: ["sessions", activeOrgId],
    queryFn: () => apiFetch<CaptureSessionDTO[]>("/sessions"),
    enabled: Boolean(activeOrgId),
  });

  const selectedProject = projectsData?.items.find((p) => p.id === (projectId || projectsData.items[0]?.id));
  const activeSession = sessions?.find((s) => s.id === (selectedSessionId || sessions[0]?.id));

  const { data: sessionAssets } = useQuery({
    queryKey: ["session-assets", activeSession?.id, activeOrgId],
    queryFn: () =>
      apiFetch<
        { id: string; original_filename: string; asset_type: string; file_size_bytes: number; download_url: string | null }[]
      >(`/sessions/${activeSession!.id}/assets`),
    enabled: Boolean(activeSession?.id && activeOrgId),
  });

  const downloadBundle = async (sessionId: string) => {
    const token = getStoredToken();
    const resp = await fetch(`${API_BASE_URL}/sessions/${sessionId}/bundle`, {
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
    a.download = `session-${sessionId}-bundle.zip`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const createSession = useMutation({
    mutationFn: () => {
      const pId = projectId || projectsData?.items[0]?.id;
      const eId = envId || selectedProject?.environments[0]?.id;
      if (!pId || !eId) throw new Error("Select a project and environment first");
      return apiFetch<CaptureSessionDTO>("/sessions", {
        method: "POST",
        body: JSON.stringify({
          project_id: pId,
          environment_id: eId,
          title,
          consent_confirmed: consent,
          recording_notice_shown: true,
        }),
      });
    },
    onSuccess: (s) => {
      setTitle("");
      setSelectedSessionId(s.id);
      setErr(null);
      void qc.invalidateQueries({ queryKey: ["sessions"] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : String(e)),
  });

  const registerSource = useMutation({
    mutationFn: (platform: "web" | "desktop" | "android" | "ios" | "meeting") =>
      apiFetch(`/sessions/${activeSession!.id}/sources`, {
        method: "POST",
        body: JSON.stringify({ platform, source_name: `${platform.toUpperCase()} Capture Client` }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["sessions"] }),
  });

  const uploadTranscript = useMutation({
    mutationFn: () =>
      apiFetch("/meetings/upload", {
        method: "POST",
        body: JSON.stringify({
          session_id: activeSession!.id,
          format: transcriptFormat,
          content: transcriptText,
        }),
      }),
    onSuccess: () => {
      setTranscriptText("");
      setUploadStatus("Transcript segments saved to session.");
      void qc.invalidateQueries({ queryKey: ["sessions"] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Transcript upload failed"),
  });

  const ingestSampleEvent = useMutation({
    mutationFn: async () => {
      let srcId = activeSession?.sources[0]?.id;
      if (!srcId) {
        const src = await apiFetch<{ id: string }>(`/sessions/${activeSession!.id}/sources`, {
          method: "POST",
          body: JSON.stringify({ platform: "web", source_name: "Web Capture" }),
        });
        srcId = src.id;
      }
      return apiFetch(`/sessions/${activeSession!.id}/events/batch`, {
        method: "POST",
        body: JSON.stringify({
          events: [
            {
              event_id: crypto.randomUUID(),
              session_id: activeSession!.id,
              source_id: srcId,
              platform: "web",
              event_type: "click",
              sequence_number: (activeSession?.event_count || 0) + 1,
              occurred_at: new Date().toISOString(),
              relative_time_ms: ((activeSession?.event_count || 0) + 1) * 1500,
              page_url: "https://app.example.com/workflow",
              page_title: "Application Workspace",
              element: { label: eventTitle, role: "button", accessible_name: eventTitle },
              action: { type: "click", description: eventTitle },
              redaction: { applied: true, rules: ["password_mask"] },
              payload: {},
            },
          ],
        }),
      });
    },
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["sessions"] }),
  });

  const handleMediaFileUpload = async (file: File) => {
    if (!activeSession) return;
    setErr(null);
    setUploadStatus(`Initiating upload for ${file.name}...`);
    try {
      const init = await apiFetch<{ asset_id: string; upload_url: string }>("/uploads/initiate", {
        method: "POST",
        body: JSON.stringify({
          session_id: activeSession.id,
          asset_type: file.type.startsWith("audio/") ? "audio" : "video",
          filename: file.name,
          mime_type: file.type || "video/webm",
          file_size_bytes: file.size,
        }),
      });
      const putUrl = init.upload_url.startsWith("http")
        ? init.upload_url
        : `${API_BASE_URL.replace(/\/api\/v1$/, "")}${init.upload_url}`;
      const putResp = await fetch(putUrl, {
        method: "PUT",
        headers: { "Content-Type": file.type || "application/octet-stream" },
        body: file,
      });
      if (!putResp.ok) throw new Error(`Upload PUT failed (${putResp.status})`);
      await apiFetch(`/uploads/${init.asset_id}/complete`, { method: "POST", body: JSON.stringify({}) });
      setUploadStatus(`Uploaded & verified: ${file.name}`);
      void qc.invalidateQueries({ queryKey: ["sessions"] });
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Media upload failed");
      setUploadStatus(null);
    }
  };

  const triggerProcess = useMutation({
    mutationFn: () =>
      apiFetch(`/sessions/${activeSession!.id}/process`, {
        method: "POST",
      }),
    onSuccess: () => router.push("/app/processing"),
    onError: (e) => setErr(e instanceof ApiError ? e.message : "Failed to start processing"),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Capture Center</h1>
          <p className="text-sm text-muted">
            Coordinate web extension, desktop/mobile clients, meeting recordings, and transcripts.
          </p>
        </div>
        {activeSession?.status === "active" && (
          <div className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs font-semibold text-rose-600">
            <span className="h-2 w-2 animate-pulse rounded-full bg-rose-600" />
            Recording Active: {activeSession.title}
          </div>
        )}
      </div>

      {err && <ErrorBanner message={err} />}
      {uploadStatus && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-700 dark:text-emerald-400">
          {uploadStatus}
        </div>
      )}

      <Card className="p-5">
        <h2 className="text-sm font-semibold">1. Create Capture Session</h2>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createSession.mutate();
          }}
          className="mt-3 grid gap-3 sm:grid-cols-4"
        >
          <Select
            value={projectId || selectedProject?.id || ""}
            onChange={(e) => {
              setProjectId(e.target.value);
              setEnvId("");
            }}
          >
            {projectsData?.items.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </Select>
          <Select value={envId || selectedProject?.environments[0]?.id || ""} onChange={(e) => setEnvId(e.target.value)}>
            {selectedProject?.environments.map((env) => (
              <option key={env.id} value={env.id}>{env.name}</option>
            ))}
          </Select>
          <Input required placeholder="Session title (e.g. Order Checkout KT)" value={title} onChange={(e) => setTitle(e.target.value)} />
          <Button type="submit" disabled={createSession.isPending || !selectedProject}>
            <Radio className="h-4 w-4" />
            Create Session
          </Button>
        </form>
        <label className="mt-3 flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          I confirm participants were notified and consented to authorized application &amp; meeting capture.
        </label>
      </Card>

      {activeSession && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold">2. Active Session &amp; Capture Sources</h2>
                <p className="font-mono text-xs text-muted">ID: {activeSession.id}</p>
              </div>
              <Select
                className="w-52"
                value={activeSession.id}
                onChange={(e) => setSelectedSessionId(e.target.value)}
              >
                {sessions?.map((s) => (
                  <option key={s.id} value={s.id}>{s.title} ({s.status})</option>
                ))}
              </Select>
            </div>

            <div className="flex flex-wrap gap-2">
              {(["web", "desktop", "android", "ios", "meeting"] as const).map((plat) => (
                <Button key={plat} variant="outline" size="sm" onClick={() => registerSource.mutate(plat)}>
                  Connect {plat}
                </Button>
              ))}
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex items-center justify-between rounded-lg bg-surface-muted p-3">
                <span>Events: <strong>{activeSession.event_count}</strong> | Screenshots: <strong>{activeSession.screenshot_count}</strong> | Transcripts: <strong>{activeSession.transcript_count}</strong></span>
                <StatusBadge status={activeSession.status} />
              </div>
              {activeSession.sources.map((src) => (
                <div key={src.id} className="flex items-center justify-between rounded border border-border px-3 py-2">
                  <span>{src.source_name} ({src.platform}) — <span className="font-mono">{src.id.slice(0, 8)}</span></span>
                  <StatusBadge status={src.status} />
                </div>
              ))}
            </div>

            <div className="border-t border-border pt-3 flex flex-wrap gap-2 justify-between items-center">
              <div className="flex gap-2 flex-1">
                <Input value={eventTitle} onChange={(e) => setEventTitle(e.target.value)} placeholder="Interaction description" />
                <Button variant="secondary" size="sm" onClick={() => ingestSampleEvent.mutate()}>
                  Record Event
                </Button>
              </div>
              <Button variant="outline" size="sm" onClick={() => void downloadBundle(activeSession.id)}>
                <Download className="h-3.5 w-3.5" />
                Download Session ZIP
              </Button>
            </div>
            {sessionAssets && sessionAssets.length > 0 && (
              <div className="border-t border-border pt-3 space-y-1.5 text-xs">
                <div className="font-semibold text-muted">Uploaded Media Assets</div>
                {sessionAssets.map((a) => (
                  <div key={a.id} className="flex items-center justify-between rounded border border-border px-2.5 py-1.5">
                    <span>{a.original_filename} ({a.asset_type})</span>
                    {a.download_url && (
                      <a
                        href={
                          a.download_url.startsWith("http")
                            ? a.download_url
                            : `${API_BASE_URL.replace(/\/api\/v1$/, "")}${a.download_url}`
                        }
                        download={a.original_filename}
                        className="inline-flex items-center gap-1 text-indigo-600 hover:underline font-medium"
                      >
                        <Download className="h-3 w-3" />
                        Download
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Card>

          <Card className="p-5 space-y-4">
            <h2 className="text-sm font-semibold">3. Upload Recording &amp; Transcript</h2>
            <div>
              <label className="mb-1 block text-xs font-medium text-muted">Meeting Recording (MP4, WebM, MOV, MP3, WAV, M4A)</label>
              <input
                type="file"
                accept="video/*,audio/*"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) void handleMediaFileUpload(file);
                }}
                className="block w-full text-xs text-muted file:mr-3 file:rounded-lg file:border file:border-border file:bg-surface-muted file:px-3 file:py-1.5 file:text-xs file:font-medium"
              />
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-muted">Transcript Content</label>
                <Select className="w-28" value={transcriptFormat} onChange={(e) => setTranscriptFormat(e.target.value as "txt" | "vtt" | "srt" | "json")}>
                  <option value="txt">TXT</option>
                  <option value="vtt">VTT</option>
                  <option value="srt">SRT</option>
                  <option value="json">JSON</option>
                </Select>
              </div>
              <Textarea
                rows={4}
                placeholder="BA: First open the Customer Dashboard and click New Account..."
                value={transcriptText}
                onChange={(e) => setTranscriptText(e.target.value)}
              />
              <div className="flex justify-between">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!transcriptText.trim() || uploadTranscript.isPending}
                  onClick={() => uploadTranscript.mutate()}
                >
                  <Upload className="h-3.5 w-3.5" />
                  Upload Transcript
                </Button>
                <Button
                  onClick={() => triggerProcess.mutate()}
                  disabled={triggerProcess.isPending}
                >
                  <Play className="h-4 w-4" />
                  {triggerProcess.isPending ? "Starting..." : "Run AI Processing Pipeline"}
                </Button>
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
