"use client";

import { useState } from "react";
import { PublicNav } from "@/components/layout/PublicNav";
import { Button, Card, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState<string | null>(null);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
      skipAuth: true,
    });
    setMessage("If an account exists for that email, password reset instructions have been issued.");
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <div className="mx-auto flex max-w-md px-4 py-16">
        <Card className="w-full p-6">
          <h1 className="text-xl font-semibold">Reset your password</h1>
          <form onSubmit={onSubmit} className="mt-4 space-y-4">
            <Input
              type="email"
              required
              placeholder="you@company.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
            <Button type="submit" className="w-full">Send Reset Instructions</Button>
            {message && <p className="text-xs text-emerald-600">{message}</p>}
          </form>
        </Card>
      </div>
    </div>
  );
}
