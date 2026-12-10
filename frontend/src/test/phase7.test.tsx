import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DashboardPage } from "../pages/DashboardPage";
import { EmergencyPage } from "../pages/EmergencyPage";

const mockAuthState = {
  user: {
    id: "u1",
    email: "patient.ananya@medisphere.demo",
    display_name: "Ananya Rao (Demo)",
    role: "patient" as const,
    is_active: true,
    patient_id: "p1",
    provider_id: null,
  },
  loading: false,
  login: vi.fn(),
  logout: vi.fn(),
  refreshProfile: vi.fn(),
};

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockAuthState,
}));

vi.mock("../api/client", () => ({
  ApiClientError: class extends Error {
    status = 400;
    code = "ERR";
    details = [];
  },
  apiRequest: vi.fn(async (path: string) => {
    if (path === "/providers") return { data: [], meta: {} };
    if (path === "/specialities") return { data: [], meta: {} };
    if (path === "/appointments") return { data: [], meta: {} };
    if (path === "/queue") return { data: [], meta: {} };
    if (path === "/alerts") return { data: [], meta: {} };
    if (path === "/family/access-grants") return { data: [], meta: {} };
    return { data: [], meta: {} };
  }),
}));

describe("Medisphere Role-aware Dashboard & Safety UI", () => {
  it("hides Resource Management card from patient role on Dashboard", async () => {
    render(
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    );
    expect(await screen.findByText("Emergency Priority Alerts")).toBeInTheDocument();
    expect(screen.getByText("AI Queue Predictor")).toBeInTheDocument();
    expect(screen.getByText("Family Care Dashboard")).toBeInTheDocument();
    expect(screen.getByText("Bookings & Smart Doctor Match")).toBeInTheDocument();
    expect(screen.queryByText("Hospital Resource Management")).not.toBeInTheDocument();
  });

  it("displays critical emergency safety notice on EmergencyPage", async () => {
    render(
      <MemoryRouter>
        <EmergencyPage />
      </MemoryRouter>
    );
    expect(await screen.findByText(/Critical Safety Notice/i)).toBeInTheDocument();
    expect(screen.getByText(/Human Clinical Review Queue/i)).toBeInTheDocument();
  });
});
