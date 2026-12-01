"use client";

import { useState } from "react";
import { PublicNav } from "@/components/layout/PublicNav";
import { Button, Card, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch, ApiError } from "@/lib/api";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await apiFetch("/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({ token, new_password: newPassword }),
        skipAuth: true,
      });
      setDone(true);
    } catch (error) {
      setErr(error instanceof ApiError ? error.message : "Reset failed");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <div className="mx-auto flex max-w-md px-4 py-16">
        <Card className="w-full p-6">
          <h1 className="text-xl font-semibold">Set new password</h1>
          <form onSubmit={onSubmit} className="mt-4 space-y-4">
            {err && <ErrorBanner message={err} />}
            <Input required placeholder="Reset token" value={token} onChange={(e) => setToken(e.target.value)} />
            <Input
              required
              type="password"
              minLength={8}
              placeholder="New password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
            <Button type="submit" className="w-full">Update Password</Button>
            {done && <p className="text-xs text-emerald-600">Password updated. You may now sign in.</p>}
          </form>
        </Card>
      </div>
    </div>
  );
}
