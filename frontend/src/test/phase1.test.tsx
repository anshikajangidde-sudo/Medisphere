import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorState, PermissionDeniedState } from "../components/StateViews";
import { DashboardCard } from "../components/DashboardCard";

describe("Medisphere Phase 1 UI components", () => {
  it("renders StatusBadge with explicit text label", () => {
    render(<StatusBadge label="Human Review Queue" tone="danger" />);
    expect(screen.getByText("Human Review Queue")).toBeInTheDocument();
  });

  it("renders EmptyState, ErrorState, and PermissionDeniedState", () => {
    render(
      <div>
        <EmptyState title="No items" description="Nothing to show yet." />
        <ErrorState message="Something failed" />
        <PermissionDeniedState />
      </div>
    );
    expect(screen.getByText("No items")).toBeInTheDocument();
    expect(screen.getByText("Something failed")).toBeInTheDocument();
    expect(screen.getByText("Access Restricted")).toBeInTheDocument();
  });

  it("renders DashboardCard link", () => {
    render(
      <MemoryRouter>
        <DashboardCard title="Bookings" subtitle="Appointments" to="/bookings" actionLabel="Open bookings">
          <p>Booking summary</p>
        </DashboardCard>
      </MemoryRouter>
    );
    expect(screen.getByRole("link", { name: /open bookings/i })).toHaveAttribute("href", "/bookings");
  });
});
