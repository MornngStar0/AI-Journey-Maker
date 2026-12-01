"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  CheckSquare,
  Download,
  FolderKanban,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Radio,
  Search,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useApp } from "@/components/providers";
import { Button, Select } from "@/components/ui/primitives";

const NAV_ITEMS = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard },
  { href: "/app/projects", label: "Projects", icon: FolderKanban },
  { href: "/app/capture", label: "Capture Center", icon: Radio },
  { href: "/app/processing", label: "Processing", icon: Activity },
  { href: "/app/workflows", label: "Workflows", icon: GitBranch },
  { href: "/app/reviews", label: "Review Queue", icon: CheckSquare },
  { href: "/app/exports", label: "Downloads & Exports", icon: Download },
  { href: "/app/search", label: "Search", icon: Search },
  { href: "/app/admin", label: "Org Admin", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, activeOrgId, setActiveOrgId, theme, toggleTheme, logout } = useApp();
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickSearch, setQuickSearch] = useState("");

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted">
        Loading workspace...
      </div>
    );
  }

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (quickSearch.trim()) {
      router.push(`/app/search?q=${encodeURIComponent(quickSearch.trim())}`);
    }
  };

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-60 border-r border-border bg-surface transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-4">
          <Link href="/app" className="flex items-center gap-2 font-semibold">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <GitBranch className="h-4 w-4" />
            </span>
            <span className="text-sm">AI Journey Maker</span>
          </Link>
          <button onClick={() => setMobileOpen(false)} className="lg:hidden text-muted">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="p-3 border-b border-border">
          <label className="mb-1 block text-[11px] font-medium uppercase tracking-wider text-muted">
            Organization
          </label>
          <Select
            aria-label="Organization selector"
            value={activeOrgId || ""}
            onChange={(e) => setActiveOrgId(e.target.value)}
          >
            {user.memberships.length === 0 && <option value="">No Organization</option>}
            {user.memberships.map((m) => (
              <option key={m.organization_id} value={m.organization_id}>
                {m.organization_name} ({m.role})
              </option>
            ))}
          </Select>
        </div>

        <nav className="space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/app"
                ? pathname === "/app"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-600/10 text-indigo-600 dark:text-indigo-400"
                    : "text-muted hover:bg-surface-muted hover:text-foreground"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="absolute bottom-0 left-0 right-0 border-t border-border p-3">
          <div className="mb-2 truncate text-xs font-medium text-foreground">{user.full_name}</div>
          <div className="mb-3 truncate text-[11px] text-muted">{user.email}</div>
          <Button
            variant="outline"
            size="sm"
            className="w-full"
            onClick={async () => {
              await logout();
              router.push("/login");
            }}
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-border bg-surface/90 px-4 backdrop-blur lg:px-6">
          <div className="flex items-center gap-3 flex-1">
            <button onClick={() => setMobileOpen(true)} className="lg:hidden text-muted">
              <Menu className="h-5 w-5" />
            </button>
            <form onSubmit={handleQuickSearch} className="relative max-w-md flex-1">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input
                type="search"
                value={quickSearch}
                onChange={(e) => setQuickSearch(e.target.value)}
                placeholder="Search workflows, steps, business rules, or transcripts..."
                className="h-9 w-full rounded-lg border border-border bg-background pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </form>
          </div>
          <button
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="rounded-lg border border-border p-2 text-muted hover:bg-surface-muted hover:text-foreground"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </header>

        <main className="flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
