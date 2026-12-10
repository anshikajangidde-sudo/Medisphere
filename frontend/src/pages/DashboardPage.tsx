import { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiClientError } from "../api/client";
import { DashboardCard } from "../components/DashboardCard";
import { ErrorState, LoadingState } from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type {
  Appointment,
  EmergencyAlertItem,
  FamilyGrantItem,
  MedicineItem,
  Provider,
  QueueEntry,
  ResourceItem,
  Speciality,
} from "../types/api";

export function DashboardPage() {
  const { user } = useAuth();
  const [providers, setProviders] = useState<Provider[]>([]);
  const [specialities, setSpecialities] = useState<Speciality[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [queueEntries, setQueueEntries] = useState<QueueEntry[]>([]);
  const [alerts, setAlerts] = useState<EmergencyAlertItem[]>([]);
  const [grants, setGrants] = useState<FamilyGrantItem[]>([]);
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [inventory, setInventory] = useState<MedicineItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSummary = useCallback(async () => {
    if (!user) return;
    setLoading(true);
    setError(null);
    try {
      const [provRes, specRes, apptRes, queueRes] = await Promise.all([
        apiRequest<Provider[]>("/providers"),
        apiRequest<Speciality[]>("/specialities"),
        apiRequest<Appointment[]>("/appointments"),
        apiRequest<QueueEntry[]>("/queue"),
      ]);
      setProviders(provRes.data);
      setSpecialities(specRes.data);
      setAppointments(apptRes.data);
      setQueueEntries(queueRes.data);

      if (user.role !== "resource_manager") {
        const alertRes = await apiRequest<EmergencyAlertItem[]>("/alerts");
        setAlerts(alertRes.data);
      }
      if (["patient", "family", "reception", "admin"].includes(user.role)) {
        const grantRes = await apiRequest<FamilyGrantItem[]>("/family/access-grants");
        setGrants(grantRes.data);
      }
      if (["doctor", "nurse", "reception", "resource_manager", "admin"].includes(user.role)) {
        const resResp = await apiRequest<ResourceItem[]>("/resources");
        setResources(resResp.data);
      }
      if (["doctor", "nurse", "resource_manager", "admin"].includes(user.role)) {
        const invResp = await apiRequest<MedicineItem[]>("/inventory/items");
        setInventory(invResp.data);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load dashboard data.");
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  if (!user) return null;

  const canSeeResources = ["doctor", "nurse", "reception", "resource_manager", "admin"].includes(user.role);
  const canSeeEmergency = user.role !== "resource_manager";
  const canSeeFamily = ["patient", "family", "reception", "admin"].includes(user.role);

  const newAlertsCount = alerts.filter((a) => a.status === "New" || a.status === "Escalated").length;
  const activeQueue = queueEntries.filter((q) => ["Waiting", "Called", "InConsultation"].includes(q.queue_status));
  const nextWaitEntry = activeQueue.find((q) => q.latest_estimate);
  const upcomingAppts = appointments.filter((a) => ["Requested", "Confirmed", "CheckedIn"].includes(a.status));
  const activeGrants = grants.filter((g) => g.status === "Active");
  const availableResources = resources.filter((r) => r.status === "Available").length;
  const lowStockCount = inventory.filter((i) => i.is_low_stock).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Hospital Operations Dashboard</h1>
          <p className="text-sm text-slate-600">
            Signed in as <strong>{user.display_name}</strong>. Showing operational summaries for your role.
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
                subtitle={`${alerts.length} total visible alerts`}
                badge={
                  <StatusBadge
                    label={newAlertsCount > 0 ? `${newAlertsCount} Attention Needed` : "Queue Clear"}
                    tone={newAlertsCount > 0 ? "danger" : "success"}
                  />
                }
                to="/emergency"
                actionLabel="Open alert review"
                accentClass="border-rose-200"
              >
                <p className="text-slate-600">
                  Submit or review OPD/OT urgent requests. Alerts require human clinical review and never replace
                  emergency services.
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
              subtitle={`${activeQueue.length} active queue entry(ies)`}
              badge={
                <StatusBadge
                  label={
                    nextWaitEntry?.latest_estimate?.estimated_wait_minutes !== null &&
                    nextWaitEntry?.latest_estimate?.estimated_wait_minutes !== undefined
                      ? `~${nextWaitEntry.latest_estimate.estimated_wait_minutes} min (approx.)`
                      : "Estimate unavailable"
                  }
                  tone="warning"
                />
              }
              to="/queue"
              actionLabel="Open queue details"
              accentClass="border-amber-200"
            >
              <p className="text-slate-600">
                {nextWaitEntry?.latest_estimate
                  ? `Last updated ${new Date(nextWaitEntry.latest_estimate.calculated_at).toLocaleTimeString()}. Approximate baseline estimate.`
                  : "Check in a confirmed appointment to calculate an approximate waiting-time estimate."}
              </p>
            </DashboardCard>
          </div>

          {/* Centre Row: Family Dashboard */}
          {canSeeFamily && (
            <DashboardCard
              title="Family Care Dashboard"
              subtitle={`${activeGrants.length} active consent grant(s)`}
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
              subtitle={`${upcomingAppts.length} upcoming appointment(s) · ${providers.length} active providers (${specialities.length} specialities)`}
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
                subtitle={`${availableResources}/${resources.length} rooms & beds available`}
                badge={
                  <StatusBadge
                    label={lowStockCount > 0 ? `${lowStockCount} Low Stock Alert` : "Stock Adequate"}
                    tone={lowStockCount > 0 ? "warning" : "success"}
                  />
                }
                to="/resources"
                actionLabel="Open resource management"
              >
                <p className="text-slate-600">
                  Monitor operational room/bed statuses, staff schedules, and audited medicine inventory thresholds.
                </p>
              </DashboardCard>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
