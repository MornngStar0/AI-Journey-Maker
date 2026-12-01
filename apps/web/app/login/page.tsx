"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { PublicNav } from "@/components/layout/PublicNav";
import { useApp } from "@/components/providers";
import { Button, Card, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch, ApiError, type UserProfile } from "@/lib/api";

const schema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Password is required"),
});

type FormValues = z.infer<typeof schema>;

export default function LoginPage() {
  const router = useRouter();
  const { setSessionTokens } = useApp();
  const [serverError, setServerError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: FormValues) => {
    setServerError(null);
    try {
      const res = await apiFetch<{ access_token: string; refresh_token: string; user: UserProfile }>(
        "/auth/login",
        { method: "POST", body: JSON.stringify(values), skipAuth: true }
      );
      setSessionTokens(res.access_token, res.refresh_token, res.user);
      router.push("/app");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Login failed");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <div className="mx-auto flex max-w-md px-4 py-16">
        <Card className="w-full p-6">
          <h1 className="text-xl font-semibold">Sign in to AI Journey Maker</h1>
          <p className="mt-1 text-sm text-muted">Access your organization workspace</p>
          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
            {serverError && <ErrorBanner message={serverError} />}
            <div>
              <label className="mb-1 block text-xs font-medium">Email</label>
              <Input type="email" placeholder="ba@company.com" {...register("email")} />
              {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Password</label>
              <Input type="password" placeholder="••••••••" {...register("password")} />
              {errors.password && <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>}
            </div>
            <div className="flex items-center justify-between text-xs">
              <Link href="/forgot-password" className="text-indigo-600 hover:underline">
                Forgot password?
              </Link>
              <Link href="/register" className="text-muted hover:text-foreground">
                Create account
              </Link>
            </div>
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? "Signing in..." : "Sign in"}
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
