export type CapturePlatform = "web" | "desktop" | "android" | "ios" | "meeting";

export type CaptureEventType =
  | "navigation"
  | "click"
  | "input"
  | "selection"
  | "scroll"
  | "form_submit"
  | "screen_change"
  | "window_change"
  | "app_change"
  | "screenshot"
  | "custom";

export interface CaptureElementMeta {
  label?: string | null;
  role?: string | null;
  accessible_name?: string | null;
  selector_hint?: string | null;
  tag_name?: string | null;
}

export interface CaptureActionMeta {
  type: string;
  description: string;
}

export interface CaptureRedactionMeta {
  applied: boolean;
  rules: string[];
}

export interface CaptureEventEnvelope {
  event_id: string;
  session_id: string;
  source_id: string;
  platform: CapturePlatform;
  event_type: CaptureEventType;
  sequence_number: number;
  occurred_at: string;
  relative_time_ms: number;
  page_url?: string | null;
  page_title?: string | null;
  element?: CaptureElementMeta | null;
  action: CaptureActionMeta;
  screenshot_ref?: string | null;
  redaction: CaptureRedactionMeta;
  payload: Record<string, unknown>;
}

export interface CaptureEventBatchRequest {
  events: CaptureEventEnvelope[];
}
