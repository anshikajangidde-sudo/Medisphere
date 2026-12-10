import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { LoadingState } from "./components/StateViews";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { ModulePlaceholderPage } from "./pages/ModulePlaceholderPage";
import type { ReactNode } from "react";

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="mx-auto mt-16 max-w-md px-4">
        <LoadingState message="Verifying session..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <AppShell>{children}</AppShell>;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <DashboardPage />
          </ProtectedRoute>
        }
      />
      <Route
        path="/bookings"
        element={
          <ProtectedRoute>
            <ModulePlaceholderPage
              title="Bookings & Smart Doctor Match"
              phaseLabel="Phase 2"
              description="Appointment booking and deterministic doctor matching module."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/queue"
        element={
          <ProtectedRoute>
            <ModulePlaceholderPage
              title="Queue & AI Queue Predictor"
              phaseLabel="Phase 3"
              description="Patient check-in queue and baseline waiting-time estimation module."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/resources"
        element={
          <ProtectedRoute>
            <ModulePlaceholderPage
              title="Hospital Resource Management"
              phaseLabel="Phase 4"
              description="Rooms, beds, staff availability, and medicine inventory module."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/emergency"
        element={
          <ProtectedRoute>
            <ModulePlaceholderPage
              title="Emergency Priority Alerts"
              phaseLabel="Phase 5"
              description="OPD and OT urgent-request submission and human review queue."
            />
          </ProtectedRoute>
        }
      />
      <Route
        path="/family"
        element={
          <ProtectedRoute>
            <ModulePlaceholderPage
              title="Family Care Dashboard"
              phaseLabel="Phase 6"
              description="Explicitly authorised family and caregiver appointment coordination."
            />
          </ProtectedRoute>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
