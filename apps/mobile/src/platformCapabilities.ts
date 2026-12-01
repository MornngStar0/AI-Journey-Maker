export type MobilePlatform = "android" | "ios";

export interface MobileCapabilityInfo {
  platform: MobilePlatform;
  screen_capture_mechanism: string;
  cross_app_ui_events_supported: boolean;
  requires_foreground_notification: boolean;
  limitations: string[];
}

export function getMobileCapabilities(platform: MobilePlatform): MobileCapabilityInfo {
  if (platform === "android") {
    return {
      platform: "android",
      screen_capture_mechanism: "MediaProjection API (User Consent Dialog + Foreground Service)",
      cross_app_ui_events_supported: false,
      requires_foreground_notification: true,
      limitations: [
        "Cross-app UI hierarchy is not captured without explicit AccessibilityService.",
        "Displays persistent Android foreground notification while MediaProjection is active.",
      ],
    };
  }
  return {
    platform: "ios",
    screen_capture_mechanism: "ReplayKit Broadcast Extension / Recording & Screenshot Import",
    cross_app_ui_events_supported: false,
    requires_foreground_notification: true,
    limitations: [
      "iOS app sandboxing strictly prohibits inspecting UI trees or touches in other applications.",
      "Supports user-initiated ReplayKit recording or screenshot/video import with timestamps.",
    ],
  };
}

export function buildMobileScreenEvent(params: {
  platform: MobilePlatform;
  sessionId: string;
  sourceId: string;
  sequenceNumber: number;
  screenLabel: string;
  startedAtMs: number;
  nowMs?: number;
  eventId?: string;
}) {
  const now = params.nowMs ?? Date.now();
  return {
    event_id: params.eventId ?? crypto.randomUUID(),
    session_id: params.sessionId,
    source_id: params.sourceId,
    platform: params.platform,
    event_type: "screen_change" as const,
    sequence_number: params.sequenceNumber,
    occurred_at: new Date(now).toISOString(),
    relative_time_ms: Math.max(0, now - params.startedAtMs),
    page_url: null,
    page_title: params.screenLabel,
    element: { label: params.screenLabel, role: "screen", accessible_name: params.screenLabel },
    action: { type: "screen_change", description: `Captured ${params.platform} screen: ${params.screenLabel}` },
    screenshot_ref: null,
    redaction: { applied: true, rules: ["os_sandbox_compliant"] },
    payload: {},
  };
}
