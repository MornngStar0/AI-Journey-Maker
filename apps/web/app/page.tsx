import Link from "next/link";
import { ArrowRight, CheckCircle2, FileText, GitBranch, Layers, ShieldCheck, Video } from "lucide-react";
import { PublicNav } from "@/components/layout/PublicNav";
import { Button, Card } from "@/components/ui/primitives";

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <main>
        <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6">
          <div className="max-w-3xl">
            <span className="inline-flex items-center rounded-full border border-indigo-500/20 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-600 dark:text-indigo-400">
              Application Knowledge &amp; QA Journey Platform
            </span>
            <h1 className="mt-5 text-4xl font-semibold tracking-tight sm:text-5xl">
              From Knowledge Transfer to Testing-Ready Journeys.
            </h1>
            <p className="mt-5 text-lg text-muted">
              Capture live walkthroughs, KT meetings, recordings, and real application interactions. AI Journey Maker synchronizes multimodal evidence into structured, reviewed, and versioned QA workflows.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/register">
                <Button size="lg">
                  Create Organization
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
              <Link href="/how-it-works">
                <Button variant="outline" size="lg">
                  See How It Works
                </Button>
              </Link>
            </div>
          </div>

          <div className="mt-16 grid gap-5 md:grid-cols-3">
            <Card className="p-6">
              <Video className="h-6 w-6 text-indigo-600" />
              <h3 className="mt-4 text-base font-semibold">Synchronized Multi-Source Capture</h3>
              <p className="mt-2 text-sm text-muted">
                Combine Chrome MV3 extension events, meeting recordings, transcripts, and desktop/mobile screenshots on one unified session timeline.
              </p>
            </Card>
            <Card className="p-6">
              <GitBranch className="h-6 w-6 text-indigo-600" />
              <h3 className="mt-4 text-base font-semibold">Evidence-First Journey Builder</h3>
              <p className="mt-2 text-sm text-muted">
                Separates observed results from expected results, surfaces unknowns and contradictions, and links every step to verifiable source evidence.
              </p>
            </Card>
            <Card className="p-6">
              <FileText className="h-6 w-6 text-indigo-600" />
              <h3 className="mt-4 text-base font-semibold">Immutable Versions &amp; PDF Exports</h3>
              <p className="mt-2 text-sm text-muted">
                QA Leads approve frozen workflow versions for testers to follow step-by-step online or export as structured PDF documentation.
              </p>
            </Card>
          </div>
        </section>

        <section className="border-t border-border bg-surface py-16">
          <div className="mx-auto grid max-w-6xl gap-8 px-4 sm:px-6 md:grid-cols-2">
            <div>
              <h2 className="text-2xl font-semibold">Built for QA &amp; Engineering Rigor</h2>
              <p className="mt-3 text-sm text-muted">
                Not a generic meeting summarizer. Every claim is checked against session evidence, governed by role-based approval, and isolated per tenant.
              </p>
            </div>
            <ul className="space-y-3 text-sm">
              {[
                "Multi-tenant isolation with backend RBAC & PostgreSQL RLS",
                "Privacy redaction strips passwords, cards, and auth tokens client-side",
                "Interactive React Flow workflow graph & distraction-free QA Viewer",
                "Resumable Celery processing pipeline with full audit trails",
              ].map((item) => (
                <li key={item} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
        </section>
      </main>
      <footer className="border-t border-border py-8 text-center text-xs text-muted">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 sm:px-6">
          <span>© 2026 AI Journey Maker</span>
          <div className="flex gap-4">
            <Link href="/features" className="hover:text-foreground">Features</Link>
            <Link href="/security" className="hover:text-foreground">Security &amp; Privacy</Link>
            <Link href="/pricing" className="hover:text-foreground">Pricing</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
