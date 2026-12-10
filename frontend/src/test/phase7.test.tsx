import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DashboardPage } from "../pages/DashboardPage";
import { EmergencyPage } from "../pages/EmergencyPage";
import { FamilyCarePage } from "../pages/FamilyCarePage";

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
    if (path === "/patients") {
      return {
        data: [
          {
            id: "p1",
            user_id: "u1",
            patient_reference: "SYNTH-PAT-001",
            display_name: "Ananya Rao (Demo)",
            date_of_birth: null,
            contact_details: null,
            created_at: "2026-12-10T00:00:00Z",
            updated_at: "2026-12-10T00:00:00Z",
          },
        ],
        meta: {},
      };
    }
    if (path === "/family/members") return { data: [], meta: {} };
    if (path === "/family/access-grants") {
      return {
        data: [
          {
            id: "g1",
            patient_id: "p1",
            patient_name: "Ananya Rao (Demo)",
            family_user_id: "f1",
            family_user_name: "Priya Rao",
            family_user_email: "family.priya@medisphere.demo",
            granted_by_user_id: "u1",
            relationship_label: "Sister",
            permissions: ["view_appointments", "manage_appointments"],
            status: "Active",
            granted_at: "2026-12-10T00:00:00Z",
            expires_at: null,
            revoked_at: null,
          },
        ],
        meta: {},
      };
    }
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

  it("renders manual empty family member form and edit grant panel on FamilyCarePage", async () => {
    render(
      <MemoryRouter>
        <FamilyCarePage />
      </MemoryRouter>
    );
    const emailInput = (await screen.findByLabelText(/Family Member Email/i)) as HTMLInputElement;
    expect(emailInput.value).toBe("");
    expect(screen.getByLabelText(/Full Name/i)).toBeInTheDocument();

    const editBtn = screen.getByRole("button", { name: /^Edit$/i });
    fireEvent.click(editBtn);
    expect(screen.getByText(/Edit Access Grant/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Save Changes/i })).toBeInTheDocument();
  });
});
