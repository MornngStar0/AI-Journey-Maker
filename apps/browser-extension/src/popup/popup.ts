import { createChromeStorageAdapter, DurableEventQueue } from "../storage/queue";
import { startCaptureSession, stopCaptureSession } from "../storage/captureClient";

interface SessionSummary {
  id: string;
  title: string;
  status: string;
}

const queue = new DurableEventQueue(createChromeStorageAdapter());
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

async function syncFromOpenTabs(): Promise<{ found: boolean }> {
  try {
    const tabs = await chrome.tabs.query({});
    const candidateTabs = tabs.filter(
      (t) =>
        t.id &&
        t.url &&
        (t.url.startsWith("http://localhost:") || t.url.startsWith("http://127.0.0.1:") || t.url.includes("/app"))
    );

    for (const tab of candidateTabs) {
      if (!tab.id) continue;
      try {
        const results = await chrome.scripting.executeScript({
          target: { tabId: tab.id },
          func: () => ({
            token: window.localStorage.getItem("ajm_access_token") || "",
            orgId: window.localStorage.getItem("ajm_active_org_id") || "",
            sessionId: window.localStorage.getItem("ajm_active_session_id") || "",
            apiBaseUrl: window.localStorage.getItem("ajm_api_base_url") || "",
          }),
        });
        const data = results?.[0]?.result as
          | { token: string; orgId: string; sessionId: string; apiBaseUrl: string }
          | undefined;
        if (data?.token) {
          const prev = await queue.getState();
          await queue.setState({
            ...prev,
            accessToken: data.token,
            organizationId: data.orgId || prev.organizationId,
            sessionId: data.sessionId || prev.sessionId,
            apiBaseUrl: (data.apiBaseUrl || prev.apiBaseUrl).trim().replace(/\/$/, ""),
          });
          return { found: true };
        }
      } catch {
        // Ignore restricted tabs
      }
    }
  } catch {
    // Ignore query failures
  }

  // Fallback: refresh via browser auth cookie even if web tab was closed
  const prev = await queue.getState();
  try {
    const refResp = await fetch(`${prev.apiBaseUrl}/auth/refresh`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({}),
    });
    if (refResp.ok) {
      const ref = await refResp.json();
      await queue.setState({
        ...prev,
        accessToken: ref.access_token || prev.accessToken,
        organizationId: ref.user?.memberships?.[0]?.organization_id || prev.organizationId,
      });
      return { found: true };
    }
  } catch {
    // Offline or not logged in via cookie
  }
  return { found: false };
}

async function loadSessionsIntoDropdown(): Promise<void> {
  const state = await queue.getState();
  const sel = $<HTMLSelectElement>("session-select");
  const authStatus = $("auth-status");

  try {
    const resp = await fetch(`${state.apiBaseUrl}/sessions`, {
      credentials: "include",
      headers: {
        ...(state.accessToken ? { Authorization: `Bearer ${state.accessToken}` } : {}),
        ...(state.organizationId ? { "X-Organization-Id": state.organizationId } : {}),
      },
    });
    if (resp.status === 401) {
      authStatus.textContent = "Sign in at localhost:3000 (or paste Session ID)";
      sel.innerHTML = '<option value="">Not signed in</option>';
      return;
    }
    if (!resp.ok) {
      authStatus.textContent = "Ready (Paste Session ID below)";
      sel.innerHTML = '<option value="">Paste Session ID below</option>';
      return;
    }
    const sessions = (await resp.json()) as SessionSummary[];
    authStatus.textContent = "Connected (Auto-synced Org & Token)";
    if (sessions.length === 0) {
      sel.innerHTML = '<option value="">No sessions yet — Paste Session ID below</option>';
      return;
    }
    sel.innerHTML = "";
    for (const s of sessions) {
      const opt = document.createElement("option");
      opt.value = s.id;
      opt.textContent = `${s.title} (${s.status})`;
      sel.appendChild(opt);
    }
    const currentId = $<HTMLInputElement>("session-id").value.trim() || state.sessionId;
    const preferred = sessions.find((s) => s.id === currentId) || sessions[0];
    if (preferred) {
      sel.value = preferred.id;
      if (!currentId) {
        $<HTMLInputElement>("session-id").value = preferred.id;
        await queue.setState({ ...state, sessionId: preferred.id });
      }
    }
  } catch {
    authStatus.textContent = "Backend unreachable on API Base URL";
  }
}

async function refreshUI() {
  const state = await queue.getState();
  const events = await queue.listEvents();

  $<HTMLInputElement>("api-url").value = state.apiBaseUrl;
  $<HTMLInputElement>("access-token").value = state.accessToken;
  $<HTMLInputElement>("org-id").value = state.organizationId;
  $<HTMLInputElement>("session-id").value = state.sessionId;
  $<HTMLInputElement>("excluded-domains").value = state.excludedDomains.join(",");
  $<HTMLInputElement>("chk-screenshots").checked = state.captureScreenshots;
  $("queue-count").textContent = String(events.length);

  const badge = $("rec-badge");
  if (state.active) {
    badge.textContent = "Recording";
    badge.classList.add("active");
  } else {
    badge.textContent = "Idle";
    badge.classList.remove("active");
  }

  await loadSessionsIntoDropdown();
}

$<HTMLSelectElement>("session-select").addEventListener("change", async (e) => {
  const id = (e.target as HTMLSelectElement).value;
  $<HTMLInputElement>("session-id").value = id;
  const state = await queue.getState();
  await queue.setState({ ...state, sessionId: id });
});

$<HTMLInputElement>("session-id").addEventListener("input", async (e) => {
  const id = (e.target as HTMLInputElement).value.trim();
  const state = await queue.getState();
  await queue.setState({ ...state, sessionId: id });
});

$("btn-sync").addEventListener("click", async () => {
  $("status-msg").textContent = "Syncing token, org, and sessions...";
  const res = await syncFromOpenTabs();
  await refreshUI();
  $("status-msg").textContent = res.found
    ? "Synced credentials & active session!"
    : "Open http://localhost:3000 (signed in) or paste Capture Session ID.";
});

$("btn-start").addEventListener("click", async () => {
  const apiBaseUrl = $<HTMLInputElement>("api-url").value.trim().replace(/\/$/, "");
  const accessToken = $<HTMLInputElement>("access-token").value.trim();
  const organizationId = $<HTMLInputElement>("org-id").value.trim();
  const sessionId =
    $<HTMLInputElement>("session-id").value.trim() || $<HTMLSelectElement>("session-select").value.trim();
  const platform = $<HTMLSelectElement>("source-platform").value;
  const captureScreenshots = $<HTMLInputElement>("chk-screenshots").checked;
  const excludedDomains = $<HTMLInputElement>("excluded-domains")
    .value.split(",")
    .map((d) => d.trim())
    .filter(Boolean);

  if (!sessionId) {
    $("status-msg").textContent = "Please paste or select a Capture Session ID.";
    return;
  }

  $("status-msg").textContent = "Connecting capture source...";
  const res = await startCaptureSession(queue, {
    apiBaseUrl,
    accessToken,
    organizationId,
    sessionId,
    platform,
    sourceName: platform === "meeting" ? "Virtual Meeting Tab Capture" : "Chrome Extension MV3",
    captureScreenshots,
    excludedDomains,
  });
  if (res.ok) {
    $("status-msg").textContent = "Capture active! Recording indicator visible on tabs.";
  } else {
    $("status-msg").textContent = res.error || "Failed to start capture.";
  }
  await refreshUI();
});

$("btn-stop").addEventListener("click", async () => {
  const res = await stopCaptureSession(queue);
  $("status-msg").textContent = res.error
    ? `Stopped. Pending events: ${res.remaining} (${res.error})`
    : `Stopped and uploaded ${res.sent} events.`;
  await refreshUI();
});

$("btn-flush").addEventListener("click", async () => {
  const res = await queue.flushBatch();
  $("status-msg").textContent = res.error
    ? `Upload failed: ${res.error}. Remaining: ${res.remaining}`
    : `Uploaded ${res.sent} events. Remaining: ${res.remaining}`;
  await refreshUI();
});

void (async () => {
  await syncFromOpenTabs();
  await refreshUI();
})();
