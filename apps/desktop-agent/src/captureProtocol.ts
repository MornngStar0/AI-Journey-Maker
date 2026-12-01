export type DesktopOS = "windows" | "macos" | "linux";

export interface PlatformCapabilityReport {
  os: DesktopOS;
  screen_capture_api: string;
  accessibility_api: string;
  window_metadata_supported: boolean;
  ui_tree_supported: boolean;
  permission_status: "granted" | "prompt_required" | "unsupported";
  limitations: string[];
}

export function getDesktopCapabilityMatrix(os: DesktopOS): PlatformCapabilityReport {
  if (os === "windows") {
    return {
      os: "windows",
      screen_capture_api: "Windows.Graphics.Capture (WGC)",
      accessibility_api: "Windows UI Automation (UIA)",
      window_metadata_supported: true,
      ui_tree_supported: true,
      permission_status: "prompt_required",
      limitations: [
        "Elevated (Administrator) target windows cannot be inspected by a standard-privilege capture agent.",
        "User must explicitly start recording; covert monitoring is disabled.",
      ],
    };
  }
  if (os === "macos") {
    return {
      os: "macos",
      screen_capture_api: "ScreenCaptureKit",
      accessibility_api: "AXUIElement (Accessibility API)",
      window_metadata_supported: true,
      ui_tree_supported: true,
      permission_status: "prompt_required",
      limitations: [
        "Requires macOS Screen Recording and Accessibility TCC permissions granted in System Settings.",
      ],
    };
  }
  return {
    os: "linux",
    screen_capture_api: "xdg-desktop-portal + PipeWire",
    accessibility_api: "AT-SPI2 (D-Bus)",
    window_metadata_supported: true,
    ui_tree_supported: false,
    permission_status: "prompt_required",
    limitations: [
      "Wayland compositors restrict global window geometry and cross-app AT-SPI inspection depending on desktop environment.",
    ],
  };
}

export interface DesktopWindowEventInput {
  sessionId: string;
  sourceId: string;
  sequenceNumber: number;
  windowTitle: string;
  appName: string;
  startedAtMs: number;
  nowMs?: number;
  eventId?: string;
}

export function normalizeDesktopWindowEvent(input: DesktopWindowEventInput) {
  const now = input.nowMs ?? Date.now();
  return {
    event_id: input.eventId ?? crypto.randomUUID(),
    session_id: input.sessionId,
    source_id: input.sourceId,
    platform: "desktop" as const,
    event_type: "window_change" as const,
    sequence_number: input.sequenceNumber,
    occurred_at: new Date(now).toISOString(),
    relative_time_ms: Math.max(0, now - input.startedAtMs),
    page_url: null,
    page_title: input.windowTitle,
    element: {
      label: input.appName,
      role: "window",
      accessible_name: input.windowTitle,
    },
    action: {
      type: "window_change",
      description: `Switched focus to ${input.appName}: ${input.windowTitle}`,
    },
    screenshot_ref: null,
    redaction: {
      applied: true,
      rules: ["no_keylogging", "window_title_only"],
    },
    payload: {
      app_name: input.appName,
    },
  };
}
