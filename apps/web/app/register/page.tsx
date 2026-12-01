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
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Valid email required"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  organization_name: z.string().min(2, "Organization name is required"),
});

type FormValues = z.infer<typeof schema>;

export default function RegisterPage() {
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
        "/auth/register",
        { method: "POST", body: JSON.stringify(values), skipAuth: true }
      );
      setSessionTokens(res.access_token, res.refresh_token, res.user);
      router.push("/app/projects?onboarding=1");
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Registration failed");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <div className="mx-auto flex max-w-md px-4 py-14">
        <Card className="w-full p-6">
          <h1 className="text-xl font-semibold">Create your workspace</h1>
          <p className="mt-1 text-sm text-muted">Start capturing and documenting application journeys</p>
          <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
            {serverError && <ErrorBanner message={serverError} />}
            <div>
              <label className="mb-1 block text-xs font-medium">Full Name</label>
              <Input placeholder="Priya Sharma" {...register("full_name")} />
              {errors.full_name && <p className="mt-1 text-xs text-rose-500">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Work Email</label>
              <Input type="email" placeholder="priya@acme.com" {...register("email")} />
              {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Password</label>
              <Input type="password" placeholder="Minimum 8 characters" {...register("password")} />
              {errors.password && <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>}
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">Organization Name</label>
              <Input placeholder="Acme QA Engineering" {...register("organization_name")} />
              {errors.organization_name && (
                <p className="mt-1 text-xs text-rose-500">{errors.organization_name.message}</p>
              )}
            </div>
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? "Creating workspace..." : "Create Account"}
            </Button>
            <p className="text-center text-xs text-muted">
              Already have an account?{" "}
              <Link href="/login" className="text-indigo-600 hover:underline">Sign in</Link>
            </p>
          </form>
        </Card>
      </div>
    </div>
  );
}
