import { describe, expect, it } from "vitest";
import { buildCaptureEvent } from "../src/capture/domCapture";
import { isDomainExcluded, redactFieldInteraction } from "../src/privacy/redactor";
import { DurableEventQueue, type StorageAdapter } from "../src/storage/queue";
import type { ExtensionSessionState } from "../src/shared/protocol";

function makeMemoryStorage(): StorageAdapter {
  const store: Record<string, unknown> = {};
  return {
    async get<T>(keys: string[]) {
      const out: Record<string, T> = {};
      for (const k of keys) {
        if (k in store) out[k] = store[k] as T;
      }
      return out;
    },
    async set(items: Record<string, unknown>) {
      Object.assign(store, items);
    },
  };
}

const sampleState: ExtensionSessionState = {
  active: true,
  apiBaseUrl: "http://localhost:8000/api/v1",
  accessToken: "jwt-token",
  organizationId: "11111111-1111-1111-1111-111111111111",
  sessionId: "22222222-2222-2222-2222-222222222222",
  sourceId: "33333333-3333-3333-3333-333333333333",
  startedAtMs: 1000,
  nextSequence: 1,
  excludedDomains: ["accounts.google.com", "bank.internal"],
  captureScreenshots: true,
};

describe("Browser Extension Capture & Privacy", () => {
  it("masks password, hidden, card, and token values", () => {
    const pw = redactFieldInteraction({ inputType: "password", name: "pass", value: "Secret123!" });
    expect(pw.sensitive).toBe(true);
    expect(pw.safeValue).toBe("[REDACTED]");

    const bearer = redactFieldInteraction({ inputType: "text", name: "note", value: "Bearer abc.def.ghi" });
    expect(bearer.sensitive).toBe(true);
    expect(bearer.safeValue).toContain("Bearer [REDACTED]");
  });

  it("enforces excluded domains", () => {
    expect(isDomainExcluded("https://accounts.google.com/signin", sampleState.excludedDomains)).toBe(true);
    expect(isDomainExcluded("https://qa.hr.example.com/employees", sampleState.excludedDomains)).toBe(false);
  });

  it("queues normalized events durably and retries on network failure", async () => {
    const queue = new DurableEventQueue(makeMemoryStorage());
    await queue.setState(sampleState);
    const ev = buildCaptureEvent({
      state: sampleState,
      eventType: "click",
      sequenceNumber: 1,
      pageUrl: "https://qa.hr.example.com/employees",
      pageTitle: "Employees",
      element: { label: "Add Employee", role: "button", accessible_name: "Add Employee" },
      actionType: "click",
      actionDescription: "Clicked Add Employee",
      nowMs: 2500,
      eventId: "44444444-4444-4444-4444-444444444444",
    });
    expect(ev.relative_time_ms).toBe(1500);
    await queue.enqueue(ev);

    // Simulated offline failure keeps event in durable storage
    const failFetch = (async () => {
      throw new Error("Offline");
    }) as unknown as typeof fetch;
    const failed = await queue.flushBatch(failFetch);
    expect(failed.sent).toBe(0);
    expect(failed.remaining).toBe(1);

    // Retry succeeds and clears queue
    const okFetch = (async () => ({ ok: true, status: 200 })) as unknown as typeof fetch;
    const ok = await queue.flushBatch(okFetch);
    expect(ok.sent).toBe(1);
    expect(ok.remaining).toBe(0);
  });
});
