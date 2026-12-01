import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { EmptyState, ErrorBanner, StatusBadge } from "@/components/ui/primitives";
import { Providers } from "@/components/providers";
import LandingPage from "@/app/page";

describe("AI Journey Maker Web UI", () => {
  it("renders status badges, error banners, and empty states", () => {
    render(
      <div>
        <StatusBadge status="approved" />
        <ErrorBanner message="Upload rejected" />
        <EmptyState icon={<span>icon</span>} title="Nothing here" description="Create item" />
      </div>
    );
    expect(screen.getByText("approved")).toBeInTheDocument();
    expect(screen.getByText("Upload rejected")).toBeInTheDocument();
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });

  it("renders the public landing page with core positioning", () => {
    render(
      <Providers>
        <LandingPage />
      </Providers>
    );
    expect(
      screen.getByText("From Knowledge Transfer to Testing-Ready Journeys.")
    ).toBeInTheDocument();
  });
});
