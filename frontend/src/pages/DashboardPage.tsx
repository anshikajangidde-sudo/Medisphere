import { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiClientError } from "../api/client";
import { DashboardCard } from "../components/DashboardCard";
import { ErrorState, LoadingState } from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { Provider, Speciality } from "../types/api";

export function DashboardPage() {
  const { user } = useAuth();
  const [providers, setProviders] = useState<Provider[]>([]);
  const [specialities, setSpecialities] = useState<Speciality[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [provRes, specRes] = await Promise.all([
        apiRequest<Provider[]>("/providers"),
        apiRequest<Speciality[]>("/specialities"),
      ]);
      setProviders(provRes.data);
      setSpecialities(specRes.data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  if (!user) return null;

  const canSeeResources = ["doctor", "nurse", "reception", "resource_manager", "admin"].includes(user.role);
  const canSeeEmergency = user.role !== "resource_manager";
  const canSeeFamily = ["patient", "family", "reception", "admin"].includes(user.role);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Hospital Operations Dashboard</h1>
          <p className="text-sm text-slate-600">
            Signed in as <strong>{user.display_name}</strong>. Showing workflows permitted for your role.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadSummary()}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          Refresh summary
        </button>
      </div>

      {loading && <LoadingState message="Loading hospital operations summary..." />}
      {error && <ErrorState message={error} onRetry={() => void loadSummary()} />}

      {!loading && !error && (
        <div className="space-y-5">
          {/* Top Row: Top-left Emergency | Top-right Queue (per docs/04_UI_UX_DESIGN.md) */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {canSeeEmergency ? (
              <DashboardCard
                title="Emergency Priority Alerts"
                subtitle="OPD & OT human review queue"
                badge={<StatusBadge label="Human Review Queue" tone="danger" />}
                to="/emergency"
                actionLabel="Open alert review"
                accentClass="border-rose-200"
              >
                <p className="text-slate-600">
                  Submit or review urgent operational requests. Alerts do not replace clinical triage or emergency
                  dispatch.
                </p>
              </DashboardCard>
            ) : (
              <DashboardCard
                title="Emergency Priority Alerts"
                subtitle="Clinical review access restricted"
                badge={<StatusBadge label="Restricted" tone="neutral" />}
                to="/"
                actionLabel="Role scoped"
              >
                <p className="text-xs text-slate-500">
                  Alert details are restricted to permitted clinical and reception roles.
                </p>
              </DashboardCard>
            )}

            <DashboardCard
              title="AI Queue Predictor"
              subtitle="Live queue & approximate waiting-time estimates"
              badge={<StatusBadge label="Approximate Estimate" tone="warning" />}
              to="/queue"
              actionLabel="Open queue details"
              accentClass="border-amber-200"
            >
              <p className="text-slate-600">
                Displays current checked-in queue status and transparent baseline wait estimates with last-updated
                timestamps.
              </p>
            </DashboardCard>
          </div>

          {/* Centre Row: Family Dashboard */}
          {canSeeFamily && (
            <DashboardCard
              title="Family Care Dashboard"
              subtitle="Explicitly authorised family & caregiver appointment coordination"
              badge={<StatusBadge label="Consent Scoped" tone="info" />}
              to="/family"
              actionLabel="Open family care"
              accentClass="border-sky-200"
            >
              <p className="text-slate-600">
                Coordinate appointments only for patients with an active, non-revoked access grant. Family relationship
                alone never grants access.
              </p>
            </DashboardCard>
          )}

          {/* Bottom Row: Bottom-left Bookings | Bottom-right Resource Management */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <DashboardCard
              title="Bookings & Smart Doctor Match"
              subtitle={`${providers.length} active providers across ${specialities.length} specialities`}
              badge={<StatusBadge label="Deterministic Match" tone="success" />}
              to="/bookings"
              actionLabel="Open bookings & doctor match"
              accentClass="border-teal-200"
            >
              <p className="text-slate-600">
                Search eligible doctors by speciality, availability, and preferences, and manage appointments safely.
              </p>
            </DashboardCard>

            {canSeeResources && (
              <DashboardCard
                title="Hospital Resource Management"
                subtitle="Rooms, beds, staff availability, and medicine inventory"
                badge={<StatusBadge label="Audited Inventory" tone="neutral" />}
                to="/resources"
                actionLabel="Open resource management"
              >
                <p className="text-slate-600">
                  Monitor operational bed/room statuses, staff schedules, and medicine stock thresholds and expiry dates.
                </p>
              </DashboardCard>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
