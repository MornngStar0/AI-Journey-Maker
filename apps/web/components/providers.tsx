"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  apiFetch,
  clearAuthStorage,
  getStoredOrgId,
  getStoredRefreshToken,
  getStoredToken,
  setActiveOrgStorage,
  setAuthStorage,
  type UserProfile,
} from "@/lib/api";

interface AppContextValue {
  user: UserProfile | null;
  activeOrgId: string | null;
  loading: boolean;
  theme: "light" | "dark";
  toggleTheme: () => void;
  setActiveOrgId: (orgId: string) => void;
  refreshMe: () => Promise<void>;
  setSessionTokens: (access: string, refresh: string, user: UserProfile) => void;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            staleTime: 10_000,
          },
        },
      })
  );
  const [user, setUser] = useState<UserProfile | null>(null);
  const [activeOrgId, setActiveOrgIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [theme, setTheme] = useState<"light" | "dark">("light");

  useEffect(() => {
    const savedTheme =
      typeof window !== "undefined" && window.localStorage?.getItem
        ? (window.localStorage.getItem("ajm_theme") as "light" | "dark" | null)
        : null;
    if (savedTheme === "dark") {
      setTheme("dark");
      document.documentElement.classList.add("dark");
    }
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => {
      const next = prev === "light" ? "dark" : "light";
      localStorage.setItem("ajm_theme", next);
      document.documentElement.classList.toggle("dark", next === "dark");
      return next;
    });
  }, []);

  const refreshMe = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch<UserProfile>("/auth/me");
      setUser(me);
      const savedOrg = getStoredOrgId();
      const validSaved = me.memberships.find((m) => m.organization_id === savedOrg);
      const chosen = validSaved?.organization_id || me.memberships[0]?.organization_id || null;
      if (chosen) {
        setActiveOrgStorage(chosen);
      }
      setActiveOrgIdState(chosen);
    } catch {
      clearAuthStorage();
      setUser(null);
      setActiveOrgIdState(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshMe();
  }, [refreshMe]);

  const setActiveOrgId = useCallback(
    (orgId: string) => {
      setActiveOrgStorage(orgId);
      setActiveOrgIdState(orgId);
      void queryClient.invalidateQueries();
    },
    [queryClient]
  );

  const setSessionTokens = useCallback((access: string, refresh: string, profile: UserProfile) => {
    const orgId = profile.memberships[0]?.organization_id || null;
    setAuthStorage(access, refresh, orgId);
    setUser(profile);
    setActiveOrgIdState(orgId);
    setLoading(false);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: getStoredRefreshToken() }),
      });
    } catch {
      // ignore network error during logout
    }
    clearAuthStorage();
    setUser(null);
    setActiveOrgIdState(null);
    queryClient.clear();
  }, [queryClient]);

  return (
    <QueryClientProvider client={queryClient}>
      <AppContext.Provider
        value={{
          user,
          activeOrgId,
          loading,
          theme,
          toggleTheme,
          setActiveOrgId,
          refreshMe,
          setSessionTokens,
          logout,
        }}
      >
        {children}
      </AppContext.Provider>
    </QueryClientProvider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside Providers");
  return ctx;
}
