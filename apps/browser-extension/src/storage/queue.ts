import type { CaptureEventEnvelope, ExtensionSessionState } from "../shared/protocol";

export interface StorageAdapter {
  get<T>(keys: string[]): Promise<Record<string, T>>;
  set(items: Record<string, unknown>): Promise<void>;
}

const STATE_KEY = "ajm_session_state";
const QUEUE_KEY = "ajm_pending_events";
const MAX_QUEUE_SIZE = 2000;

export const defaultSessionState: ExtensionSessionState = {
  active: false,
  apiBaseUrl: "http://localhost:8000/api/v1",
  accessToken: "",
  organizationId: "",
  sessionId: "",
  sourceId: "",
  startedAtMs: 0,
  nextSequence: 1,
  excludedDomains: ["accounts.google.com", "login.microsoftonline.com"],
  captureScreenshots: true,
};

export function createChromeStorageAdapter(): StorageAdapter {
  return {
    get: <T>(keys: string[]) => chrome.storage.local.get(keys) as Promise<Record<string, T>>,
    set: (items: Record<string, unknown>) => chrome.storage.local.set(items),
  };
}

export class DurableEventQueue {
  constructor(private readonly storage: StorageAdapter) {}

  async getState(): Promise<ExtensionSessionState> {
    const res = await this.storage.get<ExtensionSessionState>([STATE_KEY]);
    return res[STATE_KEY] ? { ...defaultSessionState, ...res[STATE_KEY] } : { ...defaultSessionState };
  }

  async setState(state: ExtensionSessionState): Promise<void> {
    await this.storage.set({ [STATE_KEY]: state });
  }

  async enqueue(event: CaptureEventEnvelope): Promise<number> {
    const existing = await this.listEvents();
    const updated = [...existing, event].slice(-MAX_QUEUE_SIZE);
    await this.storage.set({ [QUEUE_KEY]: updated });
    return updated.length;
  }

  async listEvents(): Promise<CaptureEventEnvelope[]> {
    const res = await this.storage.get<CaptureEventEnvelope[]>([QUEUE_KEY]);
    return Array.isArray(res[QUEUE_KEY]) ? res[QUEUE_KEY] : [];
  }

  async removeEvents(eventIds: string[]): Promise<number> {
    const idSet = new Set(eventIds);
    const remaining = (await this.listEvents()).filter((ev) => !idSet.has(ev.event_id));
    await this.storage.set({ [QUEUE_KEY]: remaining });
    return remaining.length;
  }

  async flushBatch(
    fetcher: typeof fetch = fetch,
    batchSize = 50
  ): Promise<{ sent: number; remaining: number; error?: string }> {
    const state = await this.getState();
    const queue = await this.listEvents();
    if (queue.length === 0) {
      return { sent: 0, remaining: 0 };
    }
    if (!state.apiBaseUrl || !state.sessionId) {
      return { sent: 0, remaining: queue.length, error: "Capture Session ID is required." };
    }

    const batch = queue.slice(0, batchSize);
    const targetSession = batch[0].session_id;
    const sessionBatch = batch.filter((e) => e.session_id === targetSession);

    try {
      const resp = await fetcher(`${state.apiBaseUrl}/sessions/${targetSession}/events/batch`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          ...(state.accessToken ? { Authorization: `Bearer ${state.accessToken}` } : {}),
          ...(state.organizationId ? { "X-Organization-Id": state.organizationId } : {}),
        },
        body: JSON.stringify({ events: sessionBatch }),
      });

      if (!resp.ok) {
        return { sent: 0, remaining: queue.length, error: `HTTP ${resp.status}` };
      }
      const remaining = await this.removeEvents(sessionBatch.map((e) => e.event_id));
      return { sent: sessionBatch.length, remaining };
    } catch (err) {
      return {
        sent: 0,
        remaining: queue.length,
        error: err instanceof Error ? err.message : "Network error",
      };
    }
  }
}
