export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const TOKEN_KEY = "ajm_access_token";
const REFRESH_KEY = "ajm_refresh_token";
const ORG_KEY = "ajm_active_org_id";
const SESSION_KEY = "ajm_active_session_id";
const API_URL_KEY = "ajm_api_base_url";

export function getStoredToken(): string | null {
  if (typeof window === "undefined" || !window.localStorage?.getItem) return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getStoredRefreshToken(): string | null {
  if (typeof window === "undefined" || !window.localStorage?.getItem) return null;
  return window.localStorage.getItem(REFRESH_KEY);
}

export function getStoredOrgId(): string | null {
  if (typeof window === "undefined" || !window.localStorage?.getItem) return null;
  return window.localStorage.getItem(ORG_KEY);
}

export function setAuthStorage(accessToken: string, refreshToken: string, orgId?: string | null): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
  localStorage.setItem(API_URL_KEY, API_BASE_URL);
  if (orgId) {
    localStorage.setItem(ORG_KEY, orgId);
  }
}

export function setActiveOrgStorage(orgId: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(ORG_KEY, orgId);
  localStorage.setItem(API_URL_KEY, API_BASE_URL);
}

export function setActiveSessionStorage(sessionId: string | null): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(API_URL_KEY, API_BASE_URL);
  if (sessionId) {
    localStorage.setItem(SESSION_KEY, sessionId);
  } else {
    localStorage.removeItem(SESSION_KEY);
  }
}

export function clearAuthStorage(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(ORG_KEY);
  localStorage.removeItem(SESSION_KEY);
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string
  ) {
    super(message);
  }
}

let activeRefreshPromise: Promise<string | null> | null = null;

async function refreshAccessTokenOnce(): Promise<string | null> {
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }
  const refreshToken = getStoredRefreshToken();
  if (!refreshToken) {
    return null;
  }

  activeRefreshPromise = (async () => {
    try {
      const refreshResp = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
        credentials: "include",
      });
      if (!refreshResp.ok) {
        clearAuthStorage();
        return null;
      }
      const refData = await refreshResp.json();
      setAuthStorage(refData.access_token, refData.refresh_token);
      return refData.access_token as string;
    } catch {
      return null;
    } finally {
      activeRefreshPromise = null;
    }
  })();

  return activeRefreshPromise;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { orgId?: string | null; skipAuth?: boolean } = {}
): Promise<T> {
  const { orgId, skipAuth, headers, ...rest } = options;
  const token = skipAuth ? null : getStoredToken();
  const activeOrg = orgId !== undefined ? orgId : getStoredOrgId();

  const mergedHeaders: Record<string, string> = {
    ...(rest.body && !(rest.body instanceof FormData) ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(activeOrg ? { "X-Organization-Id": activeOrg } : {}),
    ...(headers as Record<string, string> | undefined),
  };

  let resp = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: "include",
  });

  if (resp.status === 401 && !skipAuth && getStoredRefreshToken()) {
    const latestToken = getStoredToken();
    const newAccessToken =
      latestToken && token && latestToken !== token ? latestToken : await refreshAccessTokenOnce();
    if (newAccessToken) {
      mergedHeaders.Authorization = `Bearer ${newAccessToken}`;
      resp = await fetch(`${API_BASE_URL}${path}`, {
        ...rest,
        headers: mergedHeaders,
        credentials: "include",
      });
    }
  }

  if (!resp.ok) {
    let code = `HTTP_${resp.status}`;
    let message = resp.statusText || "Request failed";
    try {
      const errBody = await resp.json();
      if (errBody?.error) {
        code = errBody.error.code || code;
        message = errBody.error.message || message;
      } else if (errBody?.detail) {
        message = String(errBody.detail);
      }
    } catch {
      // keep fallback
    }
    throw new ApiError(resp.status, code, message);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return resp.json() as Promise<T>;
}

export interface MembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: string;
  status: string;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  memberships: MembershipSummary[];
}

export interface EnvironmentDTO {
  id: string;
  project_id: string;
  name: string;
  env_type: string;
  base_url: string | null;
}

export interface ProjectDTO {
  id: string;
  organization_id: string;
  name: string;
  slug: string;
  description: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  environments: EnvironmentDTO[];
}
