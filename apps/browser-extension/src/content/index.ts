import { buildCaptureEvent, extractAccessibleElement, sanitizeInputEvent } from "../capture/domCapture";
import { isDomainExcluded } from "../privacy/redactor";
import type { ExtensionSessionState } from "../shared/protocol";

const BADGE_ID = "ajm-recording-badge";

function showRecordingIndicator(active: boolean): void {
  const existing = document.getElementById(BADGE_ID);
  if (!active) {
    existing?.remove();
    return;
  }
  if (existing) return;
  const badge = document.createElement("div");
  badge.id = BADGE_ID;
  badge.textContent = "AI Journey Maker: Recording Active";
  Object.assign(badge.style, {
    position: "fixed",
    bottom: "16px",
    right: "16px",
    zIndex: "2147483647",
    backgroundColor: "#DC2626",
    color: "#FFFFFF",
    padding: "6px 12px",
    borderRadius: "9999px",
    fontSize: "12px",
    fontFamily: "system-ui, sans-serif",
    fontWeight: "600",
    boxShadow: "0 4px 12px rgba(0,0,0,0.2)",
    pointerEvents: "none",
  });
  document.documentElement.appendChild(badge);
}

async function emitToBackground(payload: {
  eventType: "click" | "input" | "form_submit" | "navigation" | "selection";
  element?: { label: string | null; role: string | null; accessible_name: string | null; tag_name: string };
  actionType: string;
  actionDescription: string;
  redactionApplied?: boolean;
  redactionRules?: string[];
  extraPayload?: Record<string, unknown>;
}): Promise<void> {
  const res = await chrome.storage.local.get(["ajm_session_state"]);
  const state = res.ajm_session_state as ExtensionSessionState | undefined;
  if (!state || !state.active) return;
  if (isDomainExcluded(window.location.href, state.excludedDomains || [])) return;

  chrome.runtime.sendMessage({
    type: "AJM_RECORD_EVENT",
    event: buildCaptureEvent({
      state,
      eventType: payload.eventType,
      sequenceNumber: state.nextSequence,
      pageUrl: window.location.href,
      pageTitle: document.title,
      element: payload.element ?? null,
      actionType: payload.actionType,
      actionDescription: payload.actionDescription,
      redactionApplied: payload.redactionApplied ?? true,
      redactionRules: payload.redactionRules ?? ["standard_pii_check"],
      payload: payload.extraPayload ?? {},
    }),
  });
}

chrome.storage.local.get(["ajm_session_state"]).then((res) => {
  const state = res.ajm_session_state as ExtensionSessionState | undefined;
  const active = Boolean(state?.active && !isDomainExcluded(window.location.href, state.excludedDomains || []));
  showRecordingIndicator(active);
});

chrome.storage.onChanged.addListener((changes) => {
  if (changes.ajm_session_state) {
    const state = changes.ajm_session_state.newValue as ExtensionSessionState | undefined;
    const active = Boolean(state?.active && !isDomainExcluded(window.location.href, state.excludedDomains || []));
    showRecordingIndicator(active);
  }
});

document.addEventListener(
  "click",
  (ev) => {
    const target = ev.target as HTMLElement | null;
    if (!target || target.id === BADGE_ID) return;
    const elMeta = extractAccessibleElement(target);
    void emitToBackground({
      eventType: "click",
      element: elMeta,
      actionType: "click",
      actionDescription: `Clicked ${elMeta.accessible_name || elMeta.tag_name}`,
    });
  },
  true
);

document.addEventListener(
  "change",
  (ev) => {
    const target = ev.target;
    if (
      target instanceof HTMLInputElement ||
      target instanceof HTMLTextAreaElement ||
      target instanceof HTMLSelectElement
    ) {
      const elMeta = extractAccessibleElement(target);
      const redaction = sanitizeInputEvent(target);
      const isSelect = target instanceof HTMLSelectElement;
      void emitToBackground({
        eventType: isSelect ? "selection" : "input",
        element: elMeta,
        actionType: isSelect ? "selection" : "input",
        actionDescription: `${isSelect ? "Selected" : "Entered value in"} ${elMeta.accessible_name || elMeta.tag_name}`,
        redactionApplied: true,
        redactionRules: redaction.rules,
        extraPayload: { redacted: redaction.sensitive, preview: redaction.safeValue },
      });
    }
  },
  true
);

document.addEventListener(
  "submit",
  (ev) => {
    const target = ev.target as HTMLElement | null;
    if (!target) return;
    const elMeta = extractAccessibleElement(target);
    void emitToBackground({
      eventType: "form_submit",
      element: elMeta,
      actionType: "form_submit",
      actionDescription: `Submitted form ${elMeta.accessible_name || ""}`.trim(),
    });
  },
  true
);
