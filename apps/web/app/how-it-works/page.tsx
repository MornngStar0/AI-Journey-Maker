import { PublicNav } from "@/components/layout/PublicNav";
import { Card } from "@/components/ui/primitives";

const STAGES = [
  "1. Create Project & Environments (Dev, QA, Staging, Production)",
  "2. Start Capture Session with Explicit Consent & Visible Recording State",
  "3. Capture Web/Desktop/Mobile Interactions + Upload KT Recording & Transcript",
  "4. Synchronize Sources on One Session Timeline & Run Evidence-First AI Extraction",
  "5. Review Contradictions & Unknowns in React Flow Journey Builder",
  "6. Approve Immutable Version for QA Interactive Viewer & PDF Export",
];

export default function HowItWorksPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <main className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold">How AI Journey Maker Works</h1>
        <p className="mt-2 text-sm text-muted">
          A deterministic, auditable workflow from initial knowledge transfer to QA sign-off.
        </p>
        <div className="mt-8 space-y-4">
          {STAGES.map((stage) => (
            <Card key={stage} className="p-5">
              <p className="text-sm font-medium">{stage}</p>
            </Card>
          ))}
        </div>
      </main>
    </div>
  );
}
