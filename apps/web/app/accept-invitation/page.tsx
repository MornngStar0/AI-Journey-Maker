"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { PublicNav } from "@/components/layout/PublicNav";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

export default function AcceptInvitationPage() {
  const router = useRouter();
  const { refreshMe } = useApp();
  const [token, setToken] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiFetch("/invitations/accept", {
        method: "POST",
        body: JSON.stringify({ token }),
      });
      await refreshMe();
      setSuccess(true);
      setTimeout(() => router.push("/app"), 1000);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to accept invitation. Sign in first.");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <div className="mx-auto flex max-w-md px-4 py-16">
        <Card className="w-full p-6">
          <h1 className="text-xl font-semibold">Accept Organization Invitation</h1>
          <p className="mt-1 text-xs text-muted">Sign in first, then enter your invitation token.</p>
          <form onSubmit={onSubmit} className="mt-4 space-y-4">
            {error && <ErrorBanner message={error} />}
            <Input required placeholder="Invitation token" value={token} onChange={(e) => setToken(e.target.value)} />
            <Button type="submit" className="w-full">Accept Invitation</Button>
            {success && <p className="text-xs text-emerald-600">Invitation accepted! Redirecting...</p>}
          </form>
        </Card>
      </div>
    </div>
  );
}
