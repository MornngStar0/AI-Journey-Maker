import { createChromeStorageAdapter, DurableEventQueue } from "../storage/queue";
import { startCaptureSession, stopCaptureSession } from "../storage/captureClient";
import type { CaptureEventEnvelope } from "../shared/protocol";

const queue = new DurableEventQueue(createChromeStorageAdapter());
const FLUSH_ALARM = "ajm_flush_events";

chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create(FLUSH_ALARM, { periodInMinutes: 1 });
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name === FLUSH_ALARM) {
    await queue.flushBatch();
  }
});

async function maybeCaptureScreenshot(event: CaptureEventEnvelope): Promise<void> {
  const state = await queue.getState();
  if (!state.active || !state.captureScreenshots) return;
  if (!["click", "form_submit", "navigation"].includes(event.event_type)) return;

  try {
    const dataUrl = await chrome.tabs.captureVisibleTab({ format: "png" });
    await fetch(`${state.apiBaseUrl}/sessions/${state.sessionId}/screenshots`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(state.accessToken ? { Authorization: `Bearer ${state.accessToken}` } : {}),
        ...(state.organizationId ? { "X-Organization-Id": state.organizationId } : {}),
      },
      body: JSON.stringify({
        source_id: state.sourceId,
        relative_time_ms: event.relative_time_ms,
        image_base64: dataUrl,
        filename: `web-${event.sequence_number}.png`,
      }),
    });
  } catch {
    // Active tab screenshot permission may be unavailable on restricted URLs; continue event logging safely
  }
}

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === "AJM_SYNC_CONTEXT" && message.context) {
    (async () => {
      const prev = await queue.getState();
      const ctx = message.context as Partial<{
        apiBaseUrl: string;
        accessToken: string;
        organizationId: string;
        sessionId: string;
      }>;
      await queue.setState({
        ...prev,
        apiBaseUrl: (ctx.apiBaseUrl || prev.apiBaseUrl).trim().replace(/\/$/, ""),
        accessToken: ctx.accessToken !== undefined ? ctx.accessToken : prev.accessToken,
        organizationId: ctx.organizationId !== undefined ? ctx.organizationId : prev.organizationId,
        sessionId: ctx.sessionId !== undefined ? ctx.sessionId : prev.sessionId,
      });
      sendResponse({ ok: true });
    })();
    return true;
  }

  if (message?.type === "AJM_START_CAPTURE") {
    startCaptureSession(queue, message.payload || {}).then((res) => sendResponse(res));
    return true;
  }

  if (message?.type === "AJM_STOP_CAPTURE") {
    stopCaptureSession(queue).then((res) => sendResponse(res));
    return true;
  }

  if (message?.type === "AJM_RECORD_EVENT" && message.event) {
    (async () => {
      const state = await queue.getState();
      if (!state.active) {
        sendResponse({ ok: false, reason: "inactive" });
        return;
      }
      const ev: CaptureEventEnvelope = {
        ...message.event,
        sequence_number: state.nextSequence,
      };
      state.nextSequence += 1;
      await queue.setState(state);
      const count = await queue.enqueue(ev);
      void maybeCaptureScreenshot(ev);
      if (count >= 10) {
        await queue.flushBatch();
      }
      sendResponse({ ok: true, queued: count });
    })();
    return true;
  }

  if (message?.type === "AJM_FLUSH_NOW") {
    queue.flushBatch().then((res) => sendResponse(res));
    return true;
  }

  return false;
});
