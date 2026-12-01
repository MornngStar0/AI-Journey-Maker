import { describe, expect, it } from "vitest";
import { buildMobileScreenEvent, getMobileCapabilities } from "../src/platformCapabilities";

describe("Mobile Capture Client", () => {
  it("documents Android MediaProjection and iOS ReplayKit sandbox limits accurately", () => {
    const android = getMobileCapabilities("android");
    expect(android.screen_capture_mechanism).toContain("MediaProjection");
    expect(android.cross_app_ui_events_supported).toBe(false);

    const ios = getMobileCapabilities("ios");
    expect(ios.screen_capture_mechanism).toContain("ReplayKit");
    expect(ios.cross_app_ui_events_supported).toBe(false);
  });

  it("normalizes mobile screen_change events to Capture Protocol", () => {
    const ev = buildMobileScreenEvent({
      platform: "android",
      sessionId: "11111111-1111-1111-1111-111111111111",
      sourceId: "22222222-2222-2222-2222-222222222222",
      sequenceNumber: 1,
      screenLabel: "Checkout Summary",
      startedAtMs: 5000,
      nowMs: 7500,
      eventId: "33333333-3333-3333-3333-333333333333",
    });
    expect(ev.platform).toBe("android");
    expect(ev.relative_time_ms).toBe(2500);
  });
});
