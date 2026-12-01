import Link from "next/link";
import { PublicNav } from "@/components/layout/PublicNav";
import { Button, Card } from "@/components/ui/primitives";

const PLANS = [
  { name: "Starter", price: "$0", desc: "For small QA squads evaluating capture-to-journey workflows.", items: ["Up to 3 projects", "Chrome MV3 extension", "Local & PDF export"] },
  { name: "Team", price: "$49 / seat", desc: "Full multimodal AI pipeline, approvals, and multi-env governance.", items: ["Unlimited projects", "Meeting + Desktop + Mobile clients", "Immutable versioning & audit logs"] },
  { name: "Enterprise", price: "Custom", desc: "Dedicated cloud deployment, custom retention, and SSO readiness.", items: ["PostgreSQL RLS + custom KMS", "Custom AI provider policies", "Dedicated SLA support"] },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-background text-foreground">
      <PublicNav />
      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <h1 className="text-3xl font-semibold">Plans Ready for Growing QA Teams</h1>
        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {PLANS.map((p) => (
            <Card key={p.name} className="flex flex-col justify-between p-6">
              <div>
                <h2 className="text-lg font-semibold">{p.name}</h2>
                <p className="mt-2 text-2xl font-bold">{p.price}</p>
                <p className="mt-2 text-sm text-muted">{p.desc}</p>
                <ul className="mt-5 space-y-2 text-sm">
                  {p.items.map((it) => (
                    <li key={it}>• {it}</li>
                  ))}
                </ul>
              </div>
              <Link href="/register" className="mt-6 block">
                <Button className="w-full">Get Started</Button>
              </Link>
            </Card>
          ))}
        </div>
      </main>
    </div>
  );
}
