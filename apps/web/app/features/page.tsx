import { PublicNav } from "@/components/layout/PublicNav";
import { Card } from "@/components/ui/primitives";

const FEATURES = [
  {
    title: "Shared Capture Protocol",
    desc: "Normalized event envelopes across Chrome Extension MV3, Tauri Desktop Agent, React Native Mobile Client, and Meeting uploads.",
  },
  {
    title: "Multimodal Processing Pipeline",
    desc: "Audio extraction, Whisper/dev transcription, keyframe deduplication, OCR, visual screen analysis, and multi-anchor timeline sync.",
  },
  {
    title: "Observed vs Expected Separation",
    desc: "Never conflates what happened during a demo with formal expected results; flags missing specs and speaker-UI contradictions.",
  },
  {
    title: "React Flow Journey Builder",
    desc: "Edit nodes, branching edges, preconditions, postconditions, business rules, and inspect linked screenshots side-by-side.",
  },
  {
    title: "QA Interactive Viewer",
    desc: "Step-by-step guided journey execution with branch navigation, evidence links, and issue reporting.",
  },
  {
    title: "Playwright PDF Documentation",
    desc: "Export approved versions into paginated PDFs complete with table of contents, diagram, screenshots, and approval metadata.",
  },
];

export default function FeaturesPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold">Platform Features</h1>
        <p className="mt-2 max-w-2xl text-sm text-muted">
          End-to-end engineering from multi-platform capture to approved QA documentation.
        </p>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {FEATURES.map((f) => (
            <Card key={f.title} className="p-6">
              <h2 className="text-base font-semibold">{f.title}</h2>
              <p className="mt-2 text-sm text-muted">{f.desc}</p>
            </Card>
          ))}
        </div>
      </main>
    </div>
  );
}
