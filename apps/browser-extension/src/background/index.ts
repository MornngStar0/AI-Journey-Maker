import { createChromeStorageAdapter, DurableEventQueue } from "../storage/queue";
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
  if (!state.active || !state.captureScreenshots || !state.accessToken) return;
  if (!["click", "form_submit", "navigation"].includes(event.event_type)) return;

  try {
    const dataUrl = await chrome.tabs.captureVisibleTab({ format: "png" });
    await fetch(`${state.apiBaseUrl}/sessions/${state.sessionId}/screenshots`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${state.accessToken}`,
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
