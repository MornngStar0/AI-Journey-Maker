import { describe, expect, it } from "vitest";
import { getDesktopCapabilityMatrix, normalizeDesktopWindowEvent } from "../src/captureProtocol";

describe("Desktop Capture Agent", () => {
  it("reports OS capability matrices accurately without covert capabilities", () => {
    const win = getDesktopCapabilityMatrix("windows");
    expect(win.accessibility_api).toContain("UIA");
    const mac = getDesktopCapabilityMatrix("macos");
    expect(mac.screen_capture_api).toBe("ScreenCaptureKit");
    const lin = getDesktopCapabilityMatrix("linux");
    expect(lin.ui_tree_supported).toBe(false);
  });

  it("emits Capture Protocol v1.0 desktop window_change events", () => {
    const ev = normalizeDesktopWindowEvent({
      sessionId: "11111111-1111-1111-1111-111111111111",
      sourceId: "22222222-2222-2222-2222-222222222222",
      sequenceNumber: 1,
      windowTitle: "ERP Order Entry",
      appName: "ERPClient.exe",
      startedAtMs: 1000,
      nowMs: 3200,
      eventId: "33333333-3333-3333-3333-333333333333",
    });
    expect(ev.platform).toBe("desktop");
    expect(ev.event_type).toBe("window_change");
    expect(ev.relative_time_ms).toBe(2200);
    expect(ev.redaction.rules).toContain("no_keylogging");
  });
});
