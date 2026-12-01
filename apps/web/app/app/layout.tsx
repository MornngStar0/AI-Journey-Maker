import { AppShell } from "@/components/layout/AppShell";

export default function AppWorkspaceLayout({ children }: { children: React.ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
