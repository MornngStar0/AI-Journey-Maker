import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";

export const metadata: Metadata = {
  title: "AI Journey Maker — From Knowledge Transfer to Testing-Ready Journeys",
  description:
    "Transform KT sessions, recordings, transcripts, and live app captures into structured, evidence-backed QA journeys.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
