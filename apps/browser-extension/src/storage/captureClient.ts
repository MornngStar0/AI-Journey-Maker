import type { DurableEventQueue } from "./queue";

export interface StartCaptureOptions {
  apiBaseUrl?: string;
  accessToken?: string;
  organizationId?: string;
  sessionId?: string;
  platform?: string;
  sourceName?: string;
  captureScreenshots?: boolean;
  excludedDomains?: string[];
}

export async function resolveSessionAndAuth(
  apiBaseUrl: string,
  sessionId: string,
  initialToken: string,
  initialOrgId: string
): Promise<{ accessToken: string; organizationId: string }> {
  let accessToken = initialToken;
  let organizationId = initialOrgId;

  if (!accessToken) {
    try {
      const refResp = await fetch(`${apiBaseUrl}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (refResp.ok) {
        const ref = await refResp.json();
        accessToken = ref.access_token || "";
        if (!organizationId && ref.user?.memberships?.[0]?.organization_id) {
          organizationId = ref.user.memberships[0].organization_id;
        }
      }
    } catch {
      // Fall back to direct session-context cookie lookup
    }
  }

  try {
    const ctxResp = await fetch(`${apiBaseUrl}/sessions/${sessionId}/extension-context`, {
      credentials: "include",
      headers: {
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
    });
    if (ctxResp.ok) {
      const data = (await ctxResp.json()) as { organization_id?: string };
      if (data.organization_id) {
        organizationId = data.organization_id;
      }
    }
  } catch {
    // Let register call surface any connectivity issue cleanly
  }

  return { accessToken, organizationId };
}

export async function startCaptureSession(
  queue: DurableEventQueue,
  payload: StartCaptureOptions
): Promise<{ ok: boolean; sourceId?: string; sessionId?: string; error?: string }> {
  const prev = await queue.getState();
  const apiBaseUrl = (payload.apiBaseUrl || prev.apiBaseUrl || "http://localhost:8000/api/v1")
    .trim()
    .replace(/\/$/, "");
  const sessionId = (payload.sessionId || prev.sessionId || "").trim();
  if (!sessionId) {
    return { ok: false, error: "Please enter or select a Capture Session ID." };
  }

  const resolved = await resolveSessionAndAuth(
    apiBaseUrl,
    sessionId,
    (payload.accessToken ?? prev.accessToken ?? "").trim(),
    (payload.organizationId ?? prev.organizationId ?? "").trim()
  );
  const { accessToken, organizationId } = resolved;

  try {
    const resp = await fetch(`${apiBaseUrl}/sessions/${sessionId}/sources`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
        ...(organizationId ? { "X-Organization-Id": organizationId } : {}),
      },
      body: JSON.stringify({
        platform: payload.platform === "meeting" ? "meeting" : "web",
        source_name: payload.sourceName || "Chrome Extension MV3",
        device_info: { userAgent: typeof navigator !== "undefined" ? navigator.userAgent : "extension" },
      }),
    });
    if (resp.status === 401) {
      return { ok: false, error: "Please sign in at http://localhost:3000 first, then click Start Capture." };
    }
    if (!resp.ok) {
      let detail = `HTTP ${resp.status}`;
      try {
        const body = await resp.json();
        detail = body?.error?.message || body?.detail || detail;
      } catch {
        // keep HTTP status
      }
      return { ok: false, error: `Failed to register source (${detail}).` };
    }
    const src = await resp.json();
    await queue.setState({
      ...prev,
      active: true,
      apiBaseUrl,
      accessToken,
      organizationId,
      sessionId,
      sourceId: src.id,
      startedAtMs: Date.now(),
      nextSequence: 1,
      excludedDomains: payload.excludedDomains ?? prev.excludedDomains,
      captureScreenshots: payload.captureScreenshots ?? prev.captureScreenshots,
    });
    return { ok: true, sourceId: src.id, sessionId };
  } catch (err) {
    return { ok: false, error: err instanceof Error ? err.message : "Network error connecting to API" };
  }
}

export async function stopCaptureSession(
  queue: DurableEventQueue
): Promise<{ ok: boolean; sent: number; remaining: number; error?: string }> {
  const state = await queue.getState();
  state.active = false;
  await queue.setState(state);
  const res = await queue.flushBatch();
  return { ok: !res.error, ...res };
}
