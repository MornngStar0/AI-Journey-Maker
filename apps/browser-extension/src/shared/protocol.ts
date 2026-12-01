export type CaptureEventType =
  | "navigation"
  | "click"
  | "input"
  | "selection"
  | "scroll"
  | "form_submit"
  | "screenshot"
  | "custom";

export interface CaptureEventEnvelope {
  event_id: string;
  session_id: string;
  source_id: string;
  platform: "web";
  event_type: CaptureEventType;
  sequence_number: number;
  occurred_at: string;
  relative_time_ms: number;
  page_url?: string | null;
  page_title?: string | null;
  element?: {
    label?: string | null;
    role?: string | null;
    accessible_name?: string | null;
    selector_hint?: string | null;
    tag_name?: string | null;
  } | null;
  action: {
    type: string;
    description: string;
  };
  screenshot_ref?: string | null;
  redaction: {
    applied: boolean;
    rules: string[];
  };
  payload: Record<string, unknown>;
}

export interface ExtensionSessionState {
  active: boolean;
  apiBaseUrl: string;
  accessToken: string;
  organizationId: string;
  sessionId: string;
  sourceId: string;
  startedAtMs: number;
  nextSequence: number;
  excludedDomains: string[];
  captureScreenshots: boolean;
}
