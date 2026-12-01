import { PublicNav } from "@/components/layout/PublicNav";
import { Card } from "@/components/ui/primitives";

export default function SecurityPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <main className="mx-auto max-w-5xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold">Security, Privacy &amp; Governance</h1>
        <p className="mt-2 text-sm text-muted">
          Enterprise-grade controls engineered at every layer of the stack.
        </p>
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          <Card className="p-6">
            <h2 className="text-base font-semibold">Tenant Isolation &amp; RBAC</h2>
            <p className="mt-2 text-sm text-muted">
              Every API request verifies active organization membership and role permissions, backed by PostgreSQL Row-Level Security (`app.current_org_id`).
            </p>
          </Card>
          <Card className="p-6">
            <h2 className="text-base font-semibold">Capture Privacy Boundaries</h2>
            <p className="mt-2 text-sm text-muted">
              Passwords, hidden fields, payment cards, cookies, and auth tokens are masked client-side. Excluded domains are blocked and capture state is always visible.
            </p>
          </Card>
          <Card className="p-6">
            <h2 className="text-base font-semibold">AI Untrusted Input Defense</h2>
            <p className="mt-2 text-sm text-muted">
              Captured transcripts and OCR text are isolated from system prompts, validated against strict schemas, and resolved strictly to session evidence IDs.
            </p>
          </Card>
          <Card className="p-6">
            <h2 className="text-base font-semibold">Retention &amp; Audit Trails</h2>
            <p className="mt-2 text-sm text-muted">
              Organization retention policies govern media and derived artifact lifecycles. All sensitive mutations are logged to `audit_logs`.
            </p>
          </Card>
        </div>
      </main>
    </div>
  );
}
