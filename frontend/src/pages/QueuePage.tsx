import { useCallback, useEffect, useState } from "react";
import { apiRequest, ApiClientError } from "../api/client";
import { EmptyState, ErrorState, LoadingState, SuccessBanner } from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { Appointment, QueueEntry, QueueStatus } from "../types/api";

function queueTone(status: QueueStatus) {
  switch (status) {
    case "Waiting":
      return "warning";
    case "Called":
      return "info";
    case "InConsultation":
      return "success";
    case "Completed":
      return "neutral";
    default:
      return "danger";
  }
}

export function QueuePage() {
  const { user } = useAuth();
  const [entries, setEntries] = useState<QueueEntry[]>([]);
  const [checkInCandidates, setCheckInCandidates] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [lastRefreshed, setLastRefreshed] = useState<string | null>(null);

  const canManageQueue = user ? ["doctor", "nurse", "reception", "admin"].includes(user.role) : false;
  const canCheckIn = user ? ["patient", "nurse", "reception", "admin"].includes(user.role) : false;

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const queueRes = await apiRequest<QueueEntry[]>("/queue");
      setEntries(queueRes.data);
      setLastRefreshed(new Date().toLocaleTimeString());

      if (canCheckIn) {
        const apptRes = await apiRequest<Appointment[]>("/appointments");
        setCheckInCandidates(apptRes.data.filter((a) => a.status === "Confirmed"));
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load queue.");
    } finally {
      setLoading(false);
    }
  }, [canCheckIn]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const handleCheckIn = async (appointmentId: string) => {
    setError(null);
    try {
      await apiRequest<QueueEntry>("/queue/check-in", {
        method: "POST",
        body: JSON.stringify({ appointment_id: appointmentId }),
      });
      setSuccessMsg("Patient checked into queue and estimate calculated.");
      await loadQueue();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Check-in failed.");
    }
  };

  const handleStatusChange = async (entryId: string, nextStatus: QueueStatus) => {
    setError(null);
    try {
      await apiRequest<QueueEntry>(`/queue/${entryId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ queue_status: nextStatus }),
      });
      setSuccessMsg(`Queue entry updated to ${nextStatus}.`);
      await loadQueue();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update queue status.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Queue & AI Queue Predictor</h1>
          <p className="text-sm text-slate-600">
            Transparent baseline waiting-time estimates. Estimates are approximate and never override clinical triage.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastRefreshed && <span className="text-xs text-slate-500">Refreshed {lastRefreshed}</span>}
          <button
            type="button"
            onClick={() => void loadQueue()}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            Refresh Queue
          </button>
        </div>
      </div>

      <div className="rounded-lg border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs text-sky-900">
        <strong>Estimate Notice:</strong> Waiting times use a transparent baseline (queue position &times; 15 min
        average consultation). They are approximate and not a guaranteed consultation time.
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadQueue()} />}

      {canCheckIn && checkInCandidates.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">Ready for Check-In</h2>
          <p className="text-xs text-slate-500">Confirmed appointments eligible for queue check-in.</p>
          <div className="mt-3 divide-y divide-slate-100">
            {checkInCandidates.map((appt) => (
              <div key={appt.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5">
                <div className="text-sm">
                  <span className="font-medium text-slate-900">{appt.patient_name}</span> &middot;{" "}
                  <span className="text-slate-600">{appt.provider_name}</span>{" "}
                  <span className="text-xs text-slate-500">({new Date(appt.start_at).toLocaleString()})</span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleCheckIn(appt.id)}
                  className="rounded-lg bg-teal-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-800"
                >
                  Check In
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h2 className="text-base font-semibold text-slate-900">Active & Recent Queue</h2>
        <div className="mt-4">
          {loading ? (
            <LoadingState message="Loading queue..." />
          ) : entries.length === 0 ? (
            <EmptyState
              title="No queue entries"
              description="Checked-in appointments will appear here with approximate waiting-time estimates."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Patient</th>
                    <th className="py-2 pr-4">Provider</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">Estimated Wait</th>
                    <th className="py-2 pr-4">Last Calculated</th>
                    {canManageQueue && <th className="py-2 text-right">Actions</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {entries.map((entry) => {
                    const est = entry.latest_estimate;
                    const waitLabel =
                      est && est.estimated_wait_minutes !== null
                        ? `~${est.estimated_wait_minutes} min (approx.)`
                        : "Estimate unavailable";
                    return (
                      <tr key={entry.id}>
                        <td className="py-3 pr-4">
                          <div className="font-medium text-slate-900">{entry.patient_name}</div>
                          <div className="text-xs text-slate-500">
                            Pos #{entry.position_order} &middot; {entry.priority_source}
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-slate-700">{entry.provider_name}</td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={entry.queue_status} tone={queueTone(entry.queue_status)} />
                        </td>
                        <td className="py-3 pr-4">
                          <div className="text-xs font-semibold text-slate-800">{waitLabel}</div>
                          {est?.explanation && (
                            <div className="max-w-xs text-[11px] text-slate-500">{est.explanation}</div>
                          )}
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-600">
                          {est ? new Date(est.calculated_at).toLocaleTimeString() : "—"}
                        </td>
                        {canManageQueue && (
                          <td className="py-3 text-right">
                            <div className="flex justify-end gap-1.5">
                              {entry.queue_status === "Waiting" && (
                                <button
                                  type="button"
                                  onClick={() => void handleStatusChange(entry.id, "Called")}
                                  className="rounded-md border border-sky-300 px-2 py-1 text-xs font-medium text-sky-800 hover:bg-sky-50"
                                >
                                  Call
                                </button>
                              )}
                              {(entry.queue_status === "Waiting" || entry.queue_status === "Called") && (
                                <button
                                  type="button"
                                  onClick={() => void handleStatusChange(entry.id, "InConsultation")}
                                  className="rounded-md border border-teal-300 px-2 py-1 text-xs font-medium text-teal-800 hover:bg-teal-50"
                                >
                                  Start
                                </button>
                              )}
                              {entry.queue_status === "InConsultation" && (
                                <button
                                  type="button"
                                  onClick={() => void handleStatusChange(entry.id, "Completed")}
                                  className="rounded-md border border-emerald-300 px-2 py-1 text-xs font-medium text-emerald-800 hover:bg-emerald-50"
                                >
                                  Complete
                                </button>
                              )}
                            </div>
                          </td>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
