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

function isExtensionContextValid(): boolean {
  try {
    return typeof chrome !== "undefined" && Boolean(chrome.runtime?.id);
  } catch {
    return false;
  }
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
  if (!isExtensionContextValid()) {
    showRecordingIndicator(false);
    return;
  }
  try {
    const res = await chrome.storage.local.get(["ajm_session_state"]);
    const state = res.ajm_session_state as ExtensionSessionState | undefined;
    if (!state || !state.active) return;
    if (isDomainExcluded(window.location.href, state.excludedDomains || [])) return;

    await chrome.runtime.sendMessage({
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
  } catch {
    // Extension was reloaded or context invalidated while tab stayed open; stop gracefully until page reload.
    showRecordingIndicator(false);
  }
}

if (isExtensionContextValid()) {
  // Auto-sync auth/org/session context when user is on AI Journey Maker Web App
  try {
    const token = window.localStorage.getItem("ajm_access_token");
    const orgId = window.localStorage.getItem("ajm_active_org_id");
    const sessionId = window.localStorage.getItem("ajm_active_session_id");
    const apiBaseUrl = window.localStorage.getItem("ajm_api_base_url");
    if (token) {
      window.postMessage({ source: "ajm-extension", type: "AJM_EXTENSION_PONG", version: "1.0.0" }, window.location.origin);
      void chrome.runtime.sendMessage({
        type: "AJM_SYNC_CONTEXT",
        context: {
          accessToken: token,
          organizationId: orgId || "",
          ...(sessionId ? { sessionId } : {}),
          ...(apiBaseUrl ? { apiBaseUrl } : {}),
        },
      });
    }
  } catch {
    // Restricted storage contexts are safe to ignore
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window || event.origin !== window.location.origin) return;
    if (!isExtensionContextValid()) return;
    const msg = event.data as { source?: string; type?: string; payload?: Record<string, unknown> } | null;
    if (!msg || msg.source !== "ajm-web-app") return;

    // Require matching token on this origin so arbitrary scripts cannot spoof capture targets
    const pageToken = window.localStorage.getItem("ajm_access_token");
    if (msg.type === "AJM_WEB_PING") {
      window.postMessage({ source: "ajm-extension", type: "AJM_EXTENSION_PONG", version: "1.0.0" }, window.location.origin);
      return;
    }
    if (!pageToken) return;

    if (msg.type === "AJM_WEB_SYNC_CONTEXT" && msg.payload) {
      void chrome.runtime.sendMessage({
        type: "AJM_SYNC_CONTEXT",
        context: {
          apiBaseUrl: typeof msg.payload.apiBaseUrl === "string" ? msg.payload.apiBaseUrl : undefined,
          accessToken: pageToken,
          organizationId:
            typeof msg.payload.organizationId === "string"
              ? msg.payload.organizationId
              : window.localStorage.getItem("ajm_active_org_id") || "",
          sessionId: typeof msg.payload.sessionId === "string" ? msg.payload.sessionId : undefined,
        },
      });
    } else if (msg.type === "AJM_WEB_START_CAPTURE" && msg.payload) {
      chrome.runtime.sendMessage(
        {
          type: "AJM_START_CAPTURE",
          payload: {
            ...msg.payload,
            accessToken: pageToken,
            organizationId:
              typeof msg.payload.organizationId === "string"
                ? msg.payload.organizationId
                : window.localStorage.getItem("ajm_active_org_id") || "",
          },
        },
        (resp) => {
          window.postMessage(
            { source: "ajm-extension", type: "AJM_EXTENSION_STARTED", result: resp },
            window.location.origin
          );
        }
      );
    } else if (msg.type === "AJM_WEB_STOP_CAPTURE") {
      chrome.runtime.sendMessage({ type: "AJM_STOP_CAPTURE" }, (resp) => {
        window.postMessage(
          { source: "ajm-extension", type: "AJM_EXTENSION_STOPPED", result: resp },
          window.location.origin
        );
      });
    }
  });

  chrome.storage.local
    .get(["ajm_session_state"])
    .then((res) => {
      const state = res.ajm_session_state as ExtensionSessionState | undefined;
      const active = Boolean(state?.active && !isDomainExcluded(window.location.href, state.excludedDomains || []));
      showRecordingIndicator(active);
    })
    .catch(() => {
      showRecordingIndicator(false);
    });

  chrome.storage.onChanged.addListener((changes) => {
    if (!isExtensionContextValid()) {
      showRecordingIndicator(false);
      return;
    }
    if (changes.ajm_session_state) {
      const state = changes.ajm_session_state.newValue as ExtensionSessionState | undefined;
      const active = Boolean(state?.active && !isDomainExcluded(window.location.href, state.excludedDomains || []));
      showRecordingIndicator(active);
    }
  });
}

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
