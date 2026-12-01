import { redactFieldInteraction } from "../privacy/redactor";
import type { CaptureEventEnvelope, CaptureEventType, ExtensionSessionState } from "../shared/protocol";

export function extractAccessibleElement(target: HTMLElement): {
  label: string | null;
  role: string | null;
  accessible_name: string | null;
  tag_name: string;
} {
  const ariaLabel = target.getAttribute("aria-label");
  const text = (target.innerText || target.textContent || "").trim().slice(0, 120);
  const role = target.getAttribute("role") || target.tagName.toLowerCase();
  const placeholder = target.getAttribute("placeholder");
  const label = ariaLabel || text || placeholder || null;
  return {
    label,
    role,
    accessible_name: ariaLabel || label,
    tag_name: target.tagName.toLowerCase(),
  };
}

export function buildCaptureEvent(params: {
  state: ExtensionSessionState;
  eventType: CaptureEventType;
  sequenceNumber: number;
  pageUrl: string;
  pageTitle: string;
  element?: CaptureEventEnvelope["element"];
  actionType: string;
  actionDescription: string;
  redactionApplied?: boolean;
  redactionRules?: string[];
  payload?: Record<string, unknown>;
  nowMs?: number;
  eventId?: string;
}): CaptureEventEnvelope {
  const now = params.nowMs ?? Date.now();
  return {
    event_id: params.eventId ?? crypto.randomUUID(),
    session_id: params.state.sessionId,
    source_id: params.state.sourceId,
    platform: "web",
    event_type: params.eventType,
    sequence_number: params.sequenceNumber,
    occurred_at: new Date(now).toISOString(),
    relative_time_ms: Math.max(0, now - params.state.startedAtMs),
    page_url: params.pageUrl.slice(0, 2048),
    page_title: params.pageTitle.slice(0, 512),
    element: params.element ?? null,
    action: {
      type: params.actionType,
      description: params.actionDescription.slice(0, 1024),
    },
    screenshot_ref: null,
    redaction: {
      applied: params.redactionApplied ?? true,
      rules: params.redactionRules ?? ["password_mask", "token_strip"],
    },
    payload: params.payload ?? {},
  };
}

export function sanitizeInputEvent(el: HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement) {
  const inputType = "type" in el ? el.type : "select";
  return redactFieldInteraction({
    inputType,
    name: el.name,
    id: el.id,
    autocomplete: el.getAttribute("autocomplete") || "",
    value: el.value,
  });
}
