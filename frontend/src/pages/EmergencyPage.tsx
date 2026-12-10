import { useCallback, useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiClientError } from "../api/client";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PermissionDeniedState,
  SuccessBanner,
} from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { AlertStatus, EmergencyAlertItem, Patient } from "../types/api";

function alertTone(status: AlertStatus) {
  switch (status) {
    case "New":
    case "Escalated":
      return "danger";
    case "Acknowledged":
    case "Under Review":
      return "warning";
    case "Resolved":
      return "success";
    default:
      return "neutral";
  }
}

export function EmergencyPage() {
  const { user } = useAuth();
  const [alerts, setAlerts] = useState<EmergencyAlertItem[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Submit form state
  const [sourceArea, setSourceArea] = useState<"OPD" | "OT" | "Other">("OPD");
  const [patientId, setPatientId] = useState("");
  const [priorityLabel, setPriorityLabel] = useState("Urgent Review");
  const [summary, setSummary] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Resolution state
  const [resolveTargetId, setResolveTargetId] = useState<string | null>(null);
  const [resolutionNote, setResolutionNote] = useState("");

  const isDenied = user?.role === "resource_manager";
  const isClinicalReviewer = user ? ["doctor", "nurse"].includes(user.role) : false;

  const loadAlerts = useCallback(async () => {
    if (isDenied) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const alertRes = await apiRequest<EmergencyAlertItem[]>("/alerts");
      setAlerts(alertRes.data);

      if (user && ["reception", "doctor", "nurse", "admin"].includes(user.role)) {
        try {
          const patRes = await apiRequest<Patient[]>("/patients");
          setPatients(patRes.data);
        } catch {
          setPatients([]);
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load alerts.");
    } finally {
      setLoading(false);
    }
  }, [isDenied, user]);

  useEffect(() => {
    void loadAlerts();
  }, [loadAlerts]);

  if (isDenied) {
    return (
      <PermissionDeniedState message="Emergency alerts are restricted to clinical, reception, and patient/family roles." />
    );
  }

  const handleSubmitAlert = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await apiRequest<EmergencyAlertItem>("/alerts", {
        method: "POST",
        body: JSON.stringify({
          patient_id: patientId || user?.patient_id || null,
          source_area: sourceArea,
          summary,
          priority_label: priorityLabel.trim() || null,
        }),
      });
      setSuccessMsg("Request submitted to the human clinical review queue.");
      setSummary("");
      await loadAlerts();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not submit alert.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleAcknowledge = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/alerts/${id}/acknowledge`, { method: "POST" });
      setSuccessMsg("Alert acknowledged.");
      await loadAlerts();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to acknowledge alert.");
    }
  };

  const handleEscalate = async (id: string) => {
    setError(null);
    try {
      await apiRequest(`/alerts/${id}/escalate`, {
        method: "POST",
        body: JSON.stringify({ reason: "Operational escalation requested by staff" }),
      });
      setSuccessMsg("Alert escalated.");
      await loadAlerts();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to escalate alert.");
    }
  };

  const handleResolveSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!resolveTargetId) return;
    setError(null);
    try {
      await apiRequest(`/alerts/${resolveTargetId}/resolve`, {
        method: "POST",
        body: JSON.stringify({
          resolution_note: resolutionNote,
          disposition_status: "Resolved",
        }),
      });
      setSuccessMsg("Clinical disposition recorded and alert resolved.");
      setResolveTargetId(null);
      setResolutionNote("");
      await loadAlerts();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to resolve alert.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Emergency Priority Alerts</h1>
          <p className="text-sm text-slate-600">
            Flag potentially urgent OPD or OT requests for human clinical review.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAlerts()}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          Refresh Queue
        </button>
      </div>

      <div className="rounded-lg border border-rose-300 bg-rose-50 px-4 py-3 text-xs text-rose-950">
        <strong>Critical Safety Notice:</strong> Medisphere is <strong>not</strong> an emergency service or
        automated triage tool. If someone may be experiencing a medical emergency, follow established hospital
        emergency procedures or contact local emergency services immediately.
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadAlerts()} />}

      {/* Submit Urgent Review Request */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-base font-semibold text-slate-900">Submit Request for Human Clinical Review</h2>
        <form onSubmit={handleSubmitAlert} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div>
            <label htmlFor="alert-source" className="block text-xs font-semibold text-slate-700">
              Source Area *
            </label>
            <select
              id="alert-source"
              value={sourceArea}
              onChange={(e) => setSourceArea(e.target.value as "OPD" | "OT" | "Other")}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="OPD">OPD</option>
              <option value="OT">OT</option>
              <option value="Other">Other</option>
            </select>
          </div>

          <div>
            <label htmlFor="alert-priority" className="block text-xs font-semibold text-slate-700">
              Human Priority Label
            </label>
            <input
              id="alert-priority"
              type="text"
              value={priorityLabel}
              onChange={(e) => setPriorityLabel(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          {patients.length > 0 && (
            <div>
              <label htmlFor="alert-patient" className="block text-xs font-semibold text-slate-700">
                Patient Reference (optional)
              </label>
              <select
                id="alert-patient"
                value={patientId}
                onChange={(e) => setPatientId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">Unspecified</option>
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.display_name} ({p.patient_reference})
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="sm:col-span-3">
            <label htmlFor="alert-summary" className="block text-xs font-semibold text-slate-700">
              Request Summary *
            </label>
            <textarea
              id="alert-summary"
              required
              minLength={5}
              rows={2}
              placeholder="Describe the situation requiring human clinical review (synthetic info only)..."
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="sm:col-span-3">
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-rose-700 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-800 disabled:opacity-60"
            >
              {submitting ? "Submitting..." : "Submit Alert to Review Queue"}
            </button>
          </div>
        </form>
      </section>

      {/* Review Queue */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-base font-semibold text-slate-900">Human Clinical Review Queue</h2>
        <div className="mt-4">
          {loading ? (
            <LoadingState message="Loading alerts..." />
          ) : alerts.length === 0 ? (
            <EmptyState
              title="No emergency alerts"
              description="No urgent review requests are currently visible for your account."
            />
          ) : (
            <div className="space-y-3">
              {alerts.map((alert) => (
                <div key={alert.id} className="rounded-lg border border-slate-200 p-4">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <StatusBadge label={alert.status} tone={alertTone(alert.status)} />
                        <StatusBadge label={alert.review_queue} tone="info" />
                        {alert.priority_label && (
                          <StatusBadge label={alert.priority_label} tone="warning" />
                        )}
                        {!alert.is_clinically_assessed && (
                          <StatusBadge label="Not Clinically Assessed" tone="neutral" />
                        )}
                      </div>
                      <p className="mt-2 text-sm font-medium text-slate-900">{alert.summary}</p>
                      <p className="mt-1 text-xs text-slate-500">
                        Source: {alert.source_area} &middot; Submitted by {alert.submitter_name} at{" "}
                        {new Date(alert.created_at).toLocaleString()}
                        {alert.patient_name ? ` · Patient: ${alert.patient_name}` : ""}
                      </p>
                      {alert.resolution_note && (
                        <p className="mt-2 rounded bg-emerald-50 px-2.5 py-1.5 text-xs text-emerald-900">
                          <strong>Clinical Disposition:</strong> {alert.resolution_note}
                        </p>
                      )}
                    </div>

                    <div className="flex flex-wrap gap-1.5">
                      {isClinicalReviewer && alert.status === "New" && (
                        <button
                          type="button"
                          onClick={() => void handleAcknowledge(alert.id)}
                          className="rounded-md border border-sky-300 px-2.5 py-1 text-xs font-medium text-sky-800 hover:bg-sky-50"
                        >
                          Acknowledge
                        </button>
                      )}
                      {user &&
                        ["doctor", "nurse", "reception", "admin"].includes(user.role) &&
                        !["Escalated", "Resolved"].includes(alert.status) && (
                          <button
                            type="button"
                            onClick={() => void handleEscalate(alert.id)}
                            className="rounded-md border border-amber-300 px-2.5 py-1 text-xs font-medium text-amber-900 hover:bg-amber-50"
                          >
                            Escalate
                          </button>
                        )}
                      {isClinicalReviewer &&
                        ["Acknowledged", "Under Review", "Escalated"].includes(alert.status) && (
                          <button
                            type="button"
                            onClick={() => setResolveTargetId(alert.id)}
                            className="rounded-md border border-emerald-300 px-2.5 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-50"
                          >
                            Record Disposition
                          </button>
                        )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {resolveTargetId && (
        <form
          onSubmit={handleResolveSubmit}
          className="rounded-xl border border-emerald-200 bg-emerald-50 p-4"
        >
          <h3 className="text-sm font-semibold text-emerald-950">Record Human Clinical Disposition</h3>
          <textarea
            required
            minLength={3}
            rows={2}
            placeholder="Enter clinician review disposition note..."
            value={resolutionNote}
            onChange={(e) => setResolutionNote(e.target.value)}
            className="mt-2 w-full rounded-lg border border-emerald-300 bg-white px-3 py-2 text-sm"
          />
          <div className="mt-3 flex gap-2">
            <button
              type="submit"
              className="rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
            >
              Mark Resolved
            </button>
            <button
              type="button"
              onClick={() => setResolveTargetId(null)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
            >
              Cancel
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
