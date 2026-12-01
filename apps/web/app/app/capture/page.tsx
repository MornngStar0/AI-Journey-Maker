"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  FolderPlus,
  Play,
  Radio,
  Sparkles,
  Square,
  Upload,
  Video,
} from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Card, EmptyState, ErrorBanner, Input, Select, StatusBadge, Textarea } from "@/components/ui/primitives";
import {
  API_BASE_URL,
  apiFetch,
  ApiError,
  getStoredToken,
  setActiveSessionStorage,
  type ProjectDTO,
} from "@/lib/api";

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

function normalizeUrl(raw: string): string {
  const trimmed = raw.trim();
  if (!trimmed) return "";
  if (/^https?:\/\//i.test(trimmed)) return trimmed;
  return `https://${trimmed}`;
}

export default function CaptureCenterPage() {
  const router = useRouter();
  const { activeOrgId } = useApp();
  const qc = useQueryClient();

  const [projectId, setProjectId] = useState("");
  const [envId, setEnvId] = useState("");
  const [title, setTitle] = useState("");
  const [consent, setConsent] = useState(true);
  const [selectedSessionId, setSelectedSessionId] = useState("");
  const [targetUrl, setTargetUrl] = useState("");
  const [transcriptFormat, setTranscriptFormat] = useState<"txt" | "vtt" | "srt" | "json">("txt");
  const [transcriptText, setTranscriptText] = useState("");
  const [eventTitle, setEventTitle] = useState("Clicked Submit Order");
  const [err, setErr] = useState<string | null>(null);
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const [extensionConnected, setExtensionConnected] = useState(false);
  const [extensionRecording, setExtensionRecording] = useState(false);
  const [screenRecording, setScreenRecording] = useState(false);
  const [autoShotCount, setAutoShotCount] = useState(0);
  const [liveSpeechCount, setLiveSpeechCount] = useState(0);
  const [showManual, setShowManual] = useState(true);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const screenshotTimerRef = useRef<number | null>(null);
  const speechRecRef = useRef<{ stop: () => void } | null>(null);
  const speechSegmentsRef = useRef<{ speaker_label: string; text: string; start_ms: number; end_ms: number }[]>([]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const pId = params.get("projectId");
    const sId = params.get("sessionId");
    const onboarding = params.get("onboarding");
    if (pId) setProjectId(pId);
    if (sId) setSelectedSessionId(sId);
    if (onboarding === "1") setShowManual(false);
  }, []);

  const { data: projectsData, isLoading: projectsLoading, error: projectsError } = useQuery({
    queryKey: ["projects", activeOrgId],
    queryFn: () => apiFetch<{ items: ProjectDTO[] }>("/projects"),
    enabled: Boolean(activeOrgId),
  });

  const { data: sessions } = useQuery({
    queryKey: ["sessions", activeOrgId],
    queryFn: () => apiFetch<CaptureSessionDTO[]>("/sessions"),
    enabled: Boolean(activeOrgId),
    refetchInterval: extensionRecording || screenRecording ? 3000 : false,
  });

  const selectedProject = projectsData?.items.find((p) => p.id === (projectId || projectsData.items[0]?.id));
  const projectSessions = sessions?.filter((s) => !selectedProject || s.project_id === selectedProject.id);
  const activeSession =
    sessions?.find((s) => s.id === selectedSessionId) ||
    projectSessions?.[0] ||
    sessions?.[0];

  // Auto-populate Target URL from selected project environment
  useEffect(() => {
    if (!selectedProject) return;
    const envWithUrl =
      selectedProject.environments.find((e) => e.id === envId && e.base_url) ||
      selectedProject.environments.find((e) => e.base_url);
    if (envWithUrl?.base_url && !targetUrl) {
      setTargetUrl(envWithUrl.base_url);
    }
  }, [selectedProject, envId, targetUrl]);

  // Listen for Extension acknowledgements & ping extension on load
  useEffect(() => {
    const onMessage = (event: MessageEvent) => {
      if (event.source !== window || event.origin !== window.location.origin) return;
      const msg = event.data as { source?: string; type?: string; result?: { ok?: boolean; error?: string } } | null;
      if (!msg || msg.source !== "ajm-extension") return;
      if (msg.type === "AJM_EXTENSION_PONG") {
        setExtensionConnected(true);
      } else if (msg.type === "AJM_EXTENSION_STARTED") {
        setExtensionConnected(true);
        if (msg.result?.ok) {
          setExtensionRecording(true);
          setUploadStatus("Extension auto-synced & recording started! Perform your workflow in the opened tab.");
          void qc.invalidateQueries({ queryKey: ["sessions"] });
        } else if (msg.result?.error) {
          setErr(msg.result.error);
        }
      } else if (msg.type === "AJM_EXTENSION_STOPPED") {
        setExtensionRecording(false);
        setUploadStatus("Recording stopped and queued browser events synced.");
        void qc.invalidateQueries({ queryKey: ["sessions"] });
      }
    };
    const ping = () => window.postMessage({ source: "ajm-web-app", type: "AJM_WEB_PING" }, window.location.origin);
    window.addEventListener("message", onMessage);
    window.addEventListener("focus", ping);
    ping();
    const retryPing = window.setInterval(ping, 2500);
    return () => {
      window.clearInterval(retryPing);
      window.removeEventListener("focus", ping);
      window.removeEventListener("message", onMessage);
    };
  }, [qc]);

  // Keep localStorage + Extension synced automatically with active org/session/token
  const syncContextToExtension = useCallback(
    (sessionId: string) => {
      setActiveSessionStorage(sessionId);
      window.postMessage(
        {
          source: "ajm-web-app",
          type: "AJM_WEB_SYNC_CONTEXT",
          payload: {
            apiBaseUrl: API_BASE_URL,
            organizationId: activeOrgId || "",
            sessionId,
          },
        },
        window.location.origin
      );
    },
    [activeOrgId]
  );

  useEffect(() => {
    if (activeSession?.id) {
      syncContextToExtension(activeSession.id);
    }
  }, [activeSession?.id, syncContextToExtension]);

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
    mutationFn: (customTitle?: string) => {
      const pId = projectId || projectsData?.items[0]?.id;
      const eId = envId || selectedProject?.environments[0]?.id;
      if (!pId || !eId) throw new Error("Select a project and environment first");
      return apiFetch<CaptureSessionDTO>("/sessions", {
        method: "POST",
        body: JSON.stringify({
          project_id: pId,
          environment_id: eId,
          title: customTitle || title || `${selectedProject?.name || "App"} Journey`,
          consent_confirmed: consent,
          recording_notice_shown: true,
        }),
      });
    },
    onSuccess: (s) => {
      setTitle("");
      setSelectedSessionId(s.id);
      syncContextToExtension(s.id);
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

  const ensureMutableSession = async (): Promise<CaptureSessionDTO | null> => {
    if (activeSession && activeSession.status !== "completed") {
      return activeSession;
    }
    try {
      return await createSession.mutateAsync(`${selectedProject?.name || "App"} Meeting ${new Date().toLocaleTimeString()}`);
    } catch {
      return null;
    }
  };

  const launchAndStartCapture = async () => {
    setErr(null);
    const sess = await ensureMutableSession();
    if (!sess) return;

    syncContextToExtension(sess.id);

    // Ensure a web capture source exists on the session even if extension isn't installed yet
    if (!sess.sources.some((src) => src.platform === "web")) {
      try {
        await apiFetch(`/sessions/${sess.id}/sources`, {
          method: "POST",
          body: JSON.stringify({ platform: "web", source_name: "Web Capture Client" }),
        });
        void qc.invalidateQueries({ queryKey: ["sessions"] });
      } catch {
        // non-blocking
      }
    }

    // Signal extension to auto-start recording using synced token, org ID & session ID
    window.postMessage(
      {
        source: "ajm-web-app",
        type: "AJM_WEB_START_CAPTURE",
        payload: {
          apiBaseUrl: API_BASE_URL,
          organizationId: activeOrgId || "",
          sessionId: sess.id,
          platform: "web",
          sourceName: "Chrome Extension MV3",
        },
      },
      window.location.origin
    );
    setExtensionRecording(true);

    const launchUrl = normalizeUrl(targetUrl);
    if (launchUrl) {
      window.open(launchUrl, "_blank", "noopener");
      setUploadStatus(`Session synced! Opened ${launchUrl} — perform your walkthrough, then return here and generate your QA journey.`);
    } else {
      setUploadStatus("Capture started & synced to extension! Open your target app tab to record steps.");
    }
  };

  const stopExtensionCapture = () => {
    window.postMessage({ source: "ajm-web-app", type: "AJM_WEB_STOP_CAPTURE" }, window.location.origin);
    setExtensionRecording(false);
    setUploadStatus("Stop signal sent to browser extension. Ready to generate QA journey.");
  };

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
              page_url: normalizeUrl(targetUrl) || "https://app.example.com/workflow",
              page_title: selectedProject?.name || "Application Workspace",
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

  const handleMediaFileUpload = async (file: File, targetSessionId?: string) => {
    const sessId = targetSessionId || activeSession?.id;
    if (!sessId) return;
    setErr(null);
    setUploadStatus(`Uploading ${file.name}...`);
    try {
      const init = await apiFetch<{ asset_id: string; upload_url: string }>("/uploads/initiate", {
        method: "POST",
        body: JSON.stringify({
          session_id: sessId,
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
      void qc.invalidateQueries({ queryKey: ["session-assets"] });
      return init.asset_id;
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Media upload failed");
      setUploadStatus(null);
      return null;
    }
  };

  const stopScreenMeetingRecording = () => {
    if (screenshotTimerRef.current !== null) {
      window.clearInterval(screenshotTimerRef.current);
      screenshotTimerRef.current = null;
    }
    try {
      speechRecRef.current?.stop();
    } catch {
      // ignore speech stop errors
    }
    speechRecRef.current = null;
    const rec = recorderRef.current;
    if (rec && rec.state !== "inactive") {
      rec.stop();
    }
    setScreenRecording(false);
  };

  const startScreenMeetingRecording = async () => {
    if (!navigator.mediaDevices?.getDisplayMedia) {
      setErr("Screen recording requires Chrome/Edge on localhost or HTTPS.");
      return;
    }
    const sess = await ensureMutableSession();
    if (!sess) return;

    setErr(null);
    setAutoShotCount(0);
    setLiveSpeechCount(0);
    speechSegmentsRef.current = [];
    const startedAtMs = Date.now();

    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: true,
      });
      mediaStreamRef.current = stream;
      recordedChunksRef.current = [];

      // Ensure meeting source exists & record its ID for auto-screenshots
      let meetingSourceId = sess.sources.find((s) => s.platform === "meeting")?.id;
      if (!meetingSourceId) {
        const src = await apiFetch<{ id: string }>(`/sessions/${sess.id}/sources`, {
          method: "POST",
          body: JSON.stringify({ platform: "meeting", source_name: "Meet / Screen Auto Capture" }),
        });
        meetingSourceId = src.id;
      }

      // Offscreen video + canvas for automatic 10-second PNG screenshots
      const videoEl = document.createElement("video");
      videoEl.srcObject = stream;
      videoEl.muted = true;
      videoEl.playsInline = true;
      await videoEl.play().catch(() => undefined);

      const canvas = document.createElement("canvas");
      let shotsUploaded = 0;
      const snapAndUpload = async () => {
        if (videoEl.videoWidth === 0 || videoEl.videoHeight === 0) return;
        const maxW = 1280;
        const scale = Math.min(1, maxW / videoEl.videoWidth);
        canvas.width = Math.round(videoEl.videoWidth * scale);
        canvas.height = Math.round(videoEl.videoHeight * scale);
        const ctx2d = canvas.getContext("2d");
        if (!ctx2d) return;
        ctx2d.drawImage(videoEl, 0, 0, canvas.width, canvas.height);
        const dataUrl = canvas.toDataURL("image/png");
        shotsUploaded += 1;
        const shotSeq = shotsUploaded;
        setAutoShotCount(shotSeq);
        await apiFetch(`/sessions/${sess.id}/screenshots`, {
          method: "POST",
          body: JSON.stringify({
            source_id: meetingSourceId,
            relative_time_ms: Math.max(0, Date.now() - startedAtMs),
            image_base64: dataUrl,
            width: canvas.width,
            height: canvas.height,
            filename: `meet-auto-${shotSeq}.png`,
          }),
        }).catch(() => undefined);
        void qc.invalidateQueries({ queryKey: ["sessions"] });
      };

      // Initial snapshot after 1.5s, then automatically every 10 seconds
      window.setTimeout(() => void snapAndUpload(), 1500);
      screenshotTimerRef.current = window.setInterval(() => void snapAndUpload(), 10_000);

      // Start live browser speech-to-text if available in Chrome/Edge
      type SpeechRecInstance = {
        continuous: boolean;
        interimResults: boolean;
        lang: string;
        onresult: ((ev: { results: ArrayLike<{ isFinal: boolean; 0?: { transcript?: string } }> }) => void) | null;
        onerror: (() => void) | null;
        start: () => void;
        stop: () => void;
      };
      const w = window as unknown as {
        SpeechRecognition?: new () => SpeechRecInstance;
        webkitSpeechRecognition?: new () => SpeechRecInstance;
      };
      const SpeechCtor = w.SpeechRecognition || w.webkitSpeechRecognition;
      if (SpeechCtor) {
        try {
          const recSpeech = new SpeechCtor();
          recSpeech.continuous = true;
          recSpeech.interimResults = false;
          recSpeech.lang = "en-US";
          recSpeech.onresult = (ev) => {
            for (let i = speechSegmentsRef.current.length; i < ev.results.length; i++) {
              const res = ev.results[i];
              const text = res?.[0]?.transcript?.trim();
              if (res?.isFinal && text) {
                const nowMs = Math.max(500, Date.now() - startedAtMs);
                speechSegmentsRef.current.push({
                  speaker_label: "Meeting Speaker",
                  text,
                  start_ms: Math.max(0, nowMs - 4000),
                  end_ms: nowMs,
                });
                setLiveSpeechCount(speechSegmentsRef.current.length);
              }
            }
          };
          recSpeech.onerror = () => undefined;
          recSpeech.start();
          speechRecRef.current = recSpeech;
        } catch {
          // Speech recognition optional
        }
      }

      const mimeType = MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")
        ? "video/webm;codecs=vp9,opus"
        : "video/webm";
      const recorder = new MediaRecorder(stream, { mimeType });
      recorderRef.current = recorder;

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) recordedChunksRef.current.push(ev.data);
      };

      recorder.onstop = () => {
        if (screenshotTimerRef.current !== null) {
          window.clearInterval(screenshotTimerRef.current);
          screenshotTimerRef.current = null;
        }
        try {
          speechRecRef.current?.stop();
        } catch {
          // ignore
        }
        speechRecRef.current = null;
        mediaStreamRef.current?.getTracks().forEach((t) => t.stop());
        mediaStreamRef.current = null;
        videoEl.srcObject = null;
        setScreenRecording(false);

        void (async () => {
          const durationSec = Math.max(1, Math.round((Date.now() - startedAtMs) / 1000));
          const blob = new Blob(recordedChunksRef.current, { type: "video/webm" });
          const recName = `meet-capture-${Date.now()}.webm`;
          let uploadedAssetId: string | null | undefined = null;
          if (blob.size > 0) {
            const recFile = new File([blob], recName, { type: "video/webm" });
            uploadedAssetId = await handleMediaFileUpload(recFile, sess.id);
          }

          setUploadStatus("Saving meeting transcript & notes...");
          const segmentsToUpload =
            speechSegmentsRef.current.length > 0
              ? speechSegmentsRef.current
              : [
                  {
                    speaker_label: "Meeting Summary",
                    text: `Recorded live screen/meeting session '${recName}' (${durationSec}s) with ${shotsUploaded} automatic screenshots every 10s.`,
                    start_ms: 0,
                    end_ms: durationSec * 1000,
                  },
                ];
          await apiFetch("/meetings/upload", {
            method: "POST",
            body: JSON.stringify({
              session_id: sess.id,
              ...(uploadedAssetId ? { media_asset_id: uploadedAssetId } : {}),
              format: "json",
              content: JSON.stringify(segmentsToUpload),
            }),
          }).catch(() => undefined);

          setUploadStatus("Running AI Pipeline to generate Journey Notes & QA Issues...");
          const job = await apiFetch<{
            status: string;
            stage_states?: { ai_workflow_extraction?: { summary?: { workflow_id?: string } } };
          }>(`/sessions/${sess.id}/process`, { method: "POST" }).catch(() => null);

          const wfId = job?.stage_states?.ai_workflow_extraction?.summary?.workflow_id;
          if (wfId) {
            router.push(`/app/workflows/${wfId}/builder`);
          } else {
            router.push("/app/processing");
          }
        })();
      };

      stream.getVideoTracks()[0]?.addEventListener("ended", () => {
        stopScreenMeetingRecording();
      });

      recorder.start(1000);
      setScreenRecording(true);
      setUploadStatus("Recording Google Meet / Screen tab! Auto-screenshots every 10s + live speech notes active.");
    } catch (e) {
      if (screenshotTimerRef.current !== null) {
        window.clearInterval(screenshotTimerRef.current);
        screenshotTimerRef.current = null;
      }
      setScreenRecording(false);
      setErr(e instanceof Error ? e.message : "Screen/Meet recording permission cancelled.");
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
      {/* Header + Live Status */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Capture Center</h1>
          <p className="text-sm text-muted">
            One-click launch syncs your Organization, Token, and Session directly to the browser extension.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
              extensionConnected
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                : "border-border bg-surface-muted text-muted"
            }`}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            {extensionConnected ? "Extension Auto-Synced" : "Extension Optional / Load from Exports"}
          </span>
          {activeSession?.status === "active" && (
            <div className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs font-semibold text-rose-600">
              <span className="h-2 w-2 animate-pulse rounded-full bg-rose-600" />
              Recording: {activeSession.title}
            </div>
          )}
        </div>
      </div>

      {/* 3-Step Visual Progress */}
      <div className="grid gap-3 sm:grid-cols-3 text-xs">
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 px-3.5 py-2.5">
          <div className="font-semibold text-emerald-700 dark:text-emerald-400">1. Project &amp; Session Ready</div>
          <div className="text-muted truncate">{selectedProject ? selectedProject.name : "Select or create a project"}</div>
        </div>
        <div className="rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-3.5 py-2.5">
          <div className="font-semibold text-indigo-700 dark:text-indigo-300">2. Open Target Page &amp; Record</div>
          <div className="text-muted">Auto-fetches Session ID &amp; credentials in 1 click</div>
        </div>
        <div className="rounded-lg border border-border bg-surface px-3.5 py-2.5">
          <div className="font-semibold text-foreground">3. Generate QA Journey</div>
          <div className="text-muted">Click Finish to build steps &amp; PDF exports</div>
        </div>
      </div>

      {err && <ErrorBanner message={err} />}
      {projectsError && (
        <ErrorBanner message="Could not load projects from the API. Verify the backend server is running on port 8000." />
      )}
      {uploadStatus && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-700 dark:text-emerald-400">
          {uploadStatus}
        </div>
      )}

      {!projectsLoading && projectsData && projectsData.items.length === 0 ? (
        <EmptyState
          icon={<FolderPlus className="h-6 w-6" />}
          title="Create a project before starting capture"
          description="Create your application project and default URL — we will set up your capture session automatically."
          action={
            <Link href="/app/projects?onboarding=1">
              <Button size="sm">Create Your First Project</Button>
            </Link>
          }
        />
      ) : (
        <>
          {/* Primary 1-Click Quick Launch Card */}
          <Card className="border-indigo-500/30 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">Quick Capture Launch</h2>
                <p className="text-xs text-muted">
                  {activeSession ? (
                    <>
                      Active Session: <strong className="text-foreground">{activeSession.title}</strong> • Events:{" "}
                      <strong>{activeSession.event_count}</strong> • Screenshots:{" "}
                      <strong>{activeSession.screenshot_count}</strong>
                      {screenRecording && (
                        <span className="ml-2 font-semibold text-rose-600">
                          • Live Auto-Shots (10s): {autoShotCount} • Speech Notes: {liveSpeechCount}
                        </span>
                      )}
                    </>
                  ) : (
                    "Click below to create a session and open your target page automatically."
                  )}
                </p>
              </div>
              {activeSession && <StatusBadge status={activeSession.status} />}
            </div>

            <div className="grid gap-3 sm:grid-cols-12 items-end">
              <div className="sm:col-span-3">
                <label className="mb-1 block text-xs font-medium text-muted">Project</label>
                <Select
                  value={projectId || selectedProject?.id || ""}
                  onChange={(e) => {
                    setProjectId(e.target.value);
                    setEnvId("");
                    setTargetUrl("");
                  }}
                >
                  {projectsData?.items.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </Select>
              </div>
              <div className="sm:col-span-5">
                <label className="mb-1 block text-xs font-medium text-muted">
                  Default Target Page / App URL
                </label>
                <Input
                  placeholder="https://your-app.com (opens in browser)"
                  value={targetUrl}
                  onChange={(e) => setTargetUrl(e.target.value)}
                />
              </div>
              <div className="sm:col-span-4 flex flex-wrap gap-2">
                <Button onClick={() => void launchAndStartCapture()} className="flex-1">
                  <ExternalLink className="h-4 w-4" />
                  Open App &amp; Start Recording
                </Button>
                {extensionRecording && (
                  <Button variant="outline" onClick={stopExtensionCapture} title="Stop & flush extension queue">
                    <Square className="h-4 w-4 text-rose-600" />
                    Stop
                  </Button>
                )}
              </div>
            </div>

            {activeSession && (
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3 text-xs">
                <div className="flex flex-wrap items-center gap-2 text-muted">
                  <span>
                    Session ID: <code className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-foreground">{activeSession.id}</code>
                  </span>
                  {!extensionConnected && (
                    <Link href="/app/exports" className="text-indigo-600 hover:underline font-medium">
                      (Reload or download Extension .zip)
                    </Link>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  {screenRecording ? (
                    <Button variant="danger" size="sm" onClick={stopScreenMeetingRecording}>
                      <Square className="h-3.5 w-3.5" />
                      Stop &amp; Save Meet Recording
                    </Button>
                  ) : (
                    <Button variant="outline" size="sm" onClick={() => void startScreenMeetingRecording()}>
                      <Video className="h-3.5 w-3.5 text-rose-600" />
                      Record Meet / Screen Tab
                    </Button>
                  )}
                  <Button
                    variant="secondary"
                    onClick={() => triggerProcess.mutate()}
                    disabled={triggerProcess.isPending}
                  >
                    <Sparkles className="h-4 w-4 text-indigo-600" />
                    {triggerProcess.isPending ? "Generating..." : "Run AI Processing Pipeline"}
                  </Button>
                </div>
              </div>
            )}
          </Card>

          {/* Toggle Manual / Advanced Controls */}
          <div className="flex justify-between items-center">
            <button
              type="button"
              onClick={() => setShowManual((v) => !v)}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-foreground"
            >
              {showManual ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
              {showManual ? "Hide Manual Capture & Meeting Uploads" : "Show Manual Capture, Session IDs & Meeting Uploads"}
            </button>
          </div>

          {showManual && (
            <div className="space-y-6">
              <Card className="p-5">
                <h2 className="text-sm font-semibold">1. Create Capture Session</h2>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    createSession.mutate(undefined);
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
                    {!selectedProject && <option value="">Select project...</option>}
                    {projectsData?.items.map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </Select>
                  <Select
                    value={envId || selectedProject?.environments[0]?.id || ""}
                    onChange={(e) => setEnvId(e.target.value)}
                  >
                    {!selectedProject && <option value="">Select environment...</option>}
                    {selectedProject?.environments.map((env) => (
                      <option key={env.id} value={env.id}>{env.name}</option>
                    ))}
                  </Select>
                  <Input
                    required
                    placeholder="Session title (e.g. Order Checkout KT)"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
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
                        <span>
                          Events: <strong>{activeSession.event_count}</strong> | Screenshots:{" "}
                          <strong>{activeSession.screenshot_count}</strong> | Transcripts:{" "}
                          <strong>{activeSession.transcript_count}</strong>
                        </span>
                        <StatusBadge status={activeSession.status} />
                      </div>
                      {activeSession.sources.map((src) => (
                        <div key={src.id} className="flex items-center justify-between rounded border border-border px-3 py-2">
                          <span>
                            {src.source_name} ({src.platform}) —{" "}
                            <span className="font-mono">{src.id.slice(0, 8)}</span>
                          </span>
                          <StatusBadge status={src.status} />
                        </div>
                      ))}
                    </div>

                    <div className="border-t border-border pt-3 flex flex-wrap gap-2 justify-between items-center">
                      <div className="flex gap-2 flex-1">
                        <Input
                          value={eventTitle}
                          onChange={(e) => setEventTitle(e.target.value)}
                          placeholder="Interaction description"
                        />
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
                            <span>
                              {a.original_filename} ({a.asset_type})
                            </span>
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
                      <label className="mb-1 block text-xs font-medium text-muted">
                        Meeting Recording (MP4, WebM, MOV, MP3, WAV, M4A)
                      </label>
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
                        <Select
                          className="w-28"
                          value={transcriptFormat}
                          onChange={(e) => setTranscriptFormat(e.target.value as "txt" | "vtt" | "srt" | "json")}
                        >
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
                        <Button onClick={() => triggerProcess.mutate()} disabled={triggerProcess.isPending}>
                          <Play className="h-4 w-4" />
                          {triggerProcess.isPending ? "Starting..." : "Run AI Processing Pipeline"}
                        </Button>
                      </div>
                    </div>
                  </Card>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
