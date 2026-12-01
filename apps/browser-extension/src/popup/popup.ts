import { createChromeStorageAdapter, DurableEventQueue } from "../storage/queue";

const queue = new DurableEventQueue(createChromeStorageAdapter());

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

async function refreshUI() {
  const state = await queue.getState();
  const events = await queue.listEvents();

  $<HTMLInputElement>("api-url").value = state.apiBaseUrl;
  $<HTMLInputElement>("access-token").value = state.accessToken;
  $<HTMLInputElement>("org-id").value = state.organizationId;
  $<HTMLInputElement>("session-id").value = state.sessionId;
  $<HTMLInputElement>("excluded-domains").value = state.excludedDomains.join(",");
  $("queue-count").textContent = String(events.length);

  const badge = $("rec-badge");
  if (state.active) {
    badge.textContent = "Recording";
    badge.classList.add("active");
  } else {
    badge.textContent = "Idle";
    badge.classList.remove("active");
  }
}

$("btn-start").addEventListener("click", async () => {
  const apiBaseUrl = $<HTMLInputElement>("api-url").value.trim().replace(/\/$/, "");
  const accessToken = $<HTMLInputElement>("access-token").value.trim();
  const organizationId = $<HTMLInputElement>("org-id").value.trim();
  const sessionId = $<HTMLInputElement>("session-id").value.trim();
  const excludedDomains = $<HTMLInputElement>("excluded-domains")
    .value.split(",")
    .map((d) => d.trim())
    .filter(Boolean);

  if (!accessToken || !sessionId) {
    $("status-msg").textContent = "Access token and Session ID are required.";
    return;
  }

  $("status-msg").textContent = "Registering browser capture source...";
  try {
    const resp = await fetch(`${apiBaseUrl}/sessions/${sessionId}/sources`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${accessToken}`,
        ...(organizationId ? { "X-Organization-Id": organizationId } : {}),
      },
      body: JSON.stringify({
        platform: "web",
        source_name: "Chrome Extension MV3",
        device_info: { userAgent: navigator.userAgent },
      }),
    });
    if (!resp.ok) {
      $("status-msg").textContent = `Failed to register source (HTTP ${resp.status}).`;
      return;
    }
    const src = await resp.json();
    await queue.setState({
      active: true,
      apiBaseUrl,
      accessToken,
      organizationId,
      sessionId,
      sourceId: src.id,
      startedAtMs: Date.now(),
      nextSequence: 1,
      excludedDomains,
      captureScreenshots: true,
    });
    $("status-msg").textContent = "Capture active. Recording indicator visible on tabs.";
    await refreshUI();
  } catch (err) {
    $("status-msg").textContent = `Error: ${err instanceof Error ? err.message : "Network failure"}`;
  }
});

$("btn-stop").addEventListener("click", async () => {
  const state = await queue.getState();
  state.active = false;
  await queue.setState(state);
  const res = await queue.flushBatch();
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

void refreshUI();
