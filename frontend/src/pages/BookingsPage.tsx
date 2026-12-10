import { useCallback, useEffect, useState, type FormEvent } from "react";
import { apiRequest, ApiClientError } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState, SuccessBanner } from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type {
  Appointment,
  DoctorMatchItem,
  DoctorMatchResponse,
  Patient,
  Speciality,
} from "../types/api";

function appointmentTone(status: Appointment["status"]) {
  switch (status) {
    case "Confirmed":
      return "success";
    case "CheckedIn":
      return "info";
    case "Completed":
      return "neutral";
    case "Cancelled":
    case "NoShow":
      return "danger";
    default:
      return "warning";
  }
}

export function BookingsPage() {
  const { user } = useAuth();
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [specialities, setSpecialities] = useState<Speciality[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Doctor Match form state
  const [selectedSpeciality, setSelectedSpeciality] = useState("");
  const [matchDate, setMatchDate] = useState(() => {
    const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
    return tomorrow.toISOString().slice(0, 10);
  });
  const [preferredLanguage, setPreferredLanguage] = useState("");
  const [preferredLocation, setPreferredLocation] = useState("");
  const [matching, setMatching] = useState(false);
  const [matchError, setMatchError] = useState<string | null>(null);
  const [matchResult, setMatchResult] = useState<DoctorMatchResponse | null>(null);

  // Selected slot confirmation
  const [selectedMatch, setSelectedMatch] = useState<{
    provider: DoctorMatchItem;
    slot: { start_at: string; end_at: string };
  } | null>(null);
  const [selectedPatientId, setSelectedPatientId] = useState("");
  const [bookingReason, setBookingReason] = useState("");
  const [bookingBusy, setBookingBusy] = useState(false);

  // Cancel confirmation
  const [cancelTarget, setCancelTarget] = useState<Appointment | null>(null);
  const [cancelBusy, setCancelBusy] = useState(false);

  const canBook = user ? ["patient", "family", "reception", "admin"].includes(user.role) : false;

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [apptRes, specRes] = await Promise.all([
        apiRequest<Appointment[]>("/appointments"),
        apiRequest<Speciality[]>("/specialities"),
      ]);
      setAppointments(apptRes.data);
      setSpecialities(specRes.data);
      if (specRes.data.length > 0 && !selectedSpeciality) {
        setSelectedSpeciality(specRes.data[0].id);
      }
      if (user && ["reception", "admin", "family"].includes(user.role)) {
        try {
          const patRes = await apiRequest<Patient[]>("/patients");
          setPatients(patRes.data);
          if (patRes.data.length > 0 && !selectedPatientId) {
            setSelectedPatientId(patRes.data[0].id);
          }
        } catch {
          setPatients([]);
        }
      } else if (user?.patient_id) {
        setSelectedPatientId(user.patient_id);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load bookings.");
    } finally {
      setLoading(false);
    }
  }, [selectedPatientId, selectedSpeciality, user]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleFindDoctors = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedSpeciality) return;
    setMatching(true);
    setMatchError(null);
    setSelectedMatch(null);
    try {
      const startIso = `${matchDate}T08:00:00Z`;
      const endIso = `${matchDate}T18:00:00Z`;
      const res = await apiRequest<DoctorMatchResponse>("/doctor-matches", {
        method: "POST",
        body: JSON.stringify({
          speciality_id: selectedSpeciality,
          preferred_time_range: { start: startIso, end: endIso },
          preferences: {
            preferred_language: preferredLanguage.trim() || null,
            preferred_location: preferredLocation.trim() || null,
          },
          slot_duration_minutes: 30,
        }),
      });
      setMatchResult(res.data);
    } catch (err) {
      setMatchError(err instanceof ApiClientError ? err.message : "Doctor matching failed.");
    } finally {
      setMatching(false);
    }
  };

  const handleConfirmBooking = async () => {
    if (!selectedMatch) return;
    const patientIdToBook = selectedPatientId || user?.patient_id;
    if (!patientIdToBook) {
      setMatchError("Please select a patient record before confirming.");
      return;
    }
    setBookingBusy(true);
    setMatchError(null);
    try {
      await apiRequest<Appointment>("/appointments", {
        method: "POST",
        body: JSON.stringify({
          patient_id: patientIdToBook,
          provider_id: selectedMatch.provider.provider_id,
          speciality_id: selectedMatch.provider.speciality_id,
          start_at: selectedMatch.slot.start_at,
          end_at: selectedMatch.slot.end_at,
          reason: bookingReason.trim() || null,
        }),
      });
      setSuccessMsg(`Appointment confirmed with ${selectedMatch.provider.display_name}.`);
      setSelectedMatch(null);
      setBookingReason("");
      await loadData();
    } catch (err) {
      setMatchError(err instanceof ApiClientError ? err.message : "Booking could not be confirmed.");
    } finally {
      setBookingBusy(false);
    }
  };

  const handleCancelConfirm = async () => {
    if (!cancelTarget) return;
    setCancelBusy(true);
    try {
      await apiRequest<Appointment>(`/appointments/${cancelTarget.id}/cancel`, { method: "POST" });
      setSuccessMsg(`Appointment with ${cancelTarget.provider_name} cancelled.`);
      setCancelTarget(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not cancel appointment.");
      setCancelTarget(null);
    } finally {
      setCancelBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Bookings & Smart Doctor Match</h1>
          <p className="text-sm text-slate-600">
            Find eligible doctors by speciality and availability, then confirm your booking.
          </p>
        </div>
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {/* Smart Doctor Match Section */}
      {canBook && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Smart Doctor Match</h2>
              <p className="text-xs text-slate-500">
                Deterministic matching by speciality, schedule availability, and optional preferences.
              </p>
            </div>
            <StatusBadge label="Administrative Recommendation" tone="info" />
          </div>

          <form onSubmit={handleFindDoctors} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="match-speciality" className="block text-xs font-semibold text-slate-700">
                Speciality *
              </label>
              <select
                id="match-speciality"
                value={selectedSpeciality}
                onChange={(e) => setSelectedSpeciality(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {specialities.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="match-date" className="block text-xs font-semibold text-slate-700">
                Preferred Date (UTC) *
              </label>
              <input
                id="match-date"
                type="date"
                value={matchDate}
                onChange={(e) => setMatchDate(e.target.value)}
                required
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="match-lang" className="block text-xs font-semibold text-slate-700">
                Preferred Language (optional)
              </label>
              <input
                id="match-lang"
                type="text"
                placeholder="e.g. Hindi, Tamil, English"
                value={preferredLanguage}
                onChange={(e) => setPreferredLanguage(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="match-loc" className="block text-xs font-semibold text-slate-700">
                Preferred Location (optional)
              </label>
              <input
                id="match-loc"
                type="text"
                placeholder="e.g. OPD Wing A"
                value={preferredLocation}
                onChange={(e) => setPreferredLocation(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="sm:col-span-2 lg:col-span-4">
              <button
                type="submit"
                disabled={matching}
                className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
              >
                {matching ? "Searching available slots..." : "Find Matching Doctors"}
              </button>
            </div>
          </form>

          {matchError && <div className="mt-4"><ErrorState message={matchError} /></div>}

          {matchResult && (
            <div className="mt-5 space-y-3">
              <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
                {matchResult.safety_notice}
              </p>

              {matchResult.matches.length === 0 ? (
                <EmptyState
                  title="No matching doctors available"
                  description="Try choosing a different date or clearing optional preferences."
                />
              ) : (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                  {matchResult.matches.map((prov) => (
                    <div key={prov.provider_id} className="rounded-lg border border-slate-200 p-4">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <h3 className="text-sm font-semibold text-slate-900">{prov.display_name}</h3>
                          <p className="text-xs text-slate-500">
                            {prov.speciality_name} &middot; {prov.department_name}
                            {prov.location ? ` (${prov.location})` : ""}
                          </p>
                        </div>
                        <StatusBadge label={`Match score ${prov.score}`} tone="success" />
                      </div>

                      <ul className="mt-2 list-disc pl-4 text-xs text-slate-600">
                        {prov.reasons.map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>

                      <div className="mt-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          Available Slots (click to select)
                        </p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {prov.available_slots.map((slot) => {
                            const isSelected =
                              selectedMatch?.provider.provider_id === prov.provider_id &&
                              selectedMatch?.slot.start_at === slot.start_at;
                            const label = new Date(slot.start_at).toLocaleTimeString([], {
                              hour: "2-digit",
                              minute: "2-digit",
                            });
                            return (
                              <button
                                key={slot.start_at}
                                type="button"
                                onClick={() => setSelectedMatch({ provider: prov, slot })}
                                className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
                                  isSelected
                                    ? "border-teal-700 bg-teal-700 text-white"
                                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                                }`}
                              >
                                {label}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {selectedMatch && (
                <div className="rounded-lg border border-teal-200 bg-teal-50 p-4">
                  <h4 className="text-sm font-semibold text-teal-950">Confirm Selected Appointment</h4>
                  <p className="mt-1 text-xs text-teal-900">
                    {selectedMatch.provider.display_name} ({selectedMatch.provider.speciality_name}) on{" "}
                    {new Date(selectedMatch.slot.start_at).toLocaleString()}
                  </p>
                  <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                    {patients.length > 0 && (
                      <div>
                        <label htmlFor="book-patient" className="block text-xs font-semibold text-teal-950">
                          Patient *
                        </label>
                        <select
                          id="book-patient"
                          value={selectedPatientId}
                          onChange={(e) => setSelectedPatientId(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-teal-300 bg-white px-3 py-1.5 text-sm"
                        >
                          {patients.map((p) => (
                            <option key={p.id} value={p.id}>
                              {p.display_name} ({p.patient_reference})
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                    <div>
                      <label htmlFor="book-reason" className="block text-xs font-semibold text-teal-950">
                        Visit Reason (optional)
                      </label>
                      <input
                        id="book-reason"
                        type="text"
                        value={bookingReason}
                        onChange={(e) => setBookingReason(e.target.value)}
                        placeholder="e.g. Routine consultation"
                        className="mt-1 w-full rounded-lg border border-teal-300 bg-white px-3 py-1.5 text-sm"
                      />
                    </div>
                  </div>
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={bookingBusy}
                      onClick={() => void handleConfirmBooking()}
                      className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                    >
                      {bookingBusy ? "Confirming..." : "Confirm Booking"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setSelectedMatch(null)}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
                    >
                      Clear
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* Appointments List */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Appointments</h2>
          <button
            type="button"
            onClick={() => void loadData()}
            className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>

        <div className="mt-4">
          {loading ? (
            <LoadingState message="Loading appointments..." />
          ) : appointments.length === 0 ? (
            <EmptyState
              title="No appointments found"
              description="Use Smart Doctor Match above to schedule an appointment."
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <tr>
                    <th className="py-2 pr-4">Patient</th>
                    <th className="py-2 pr-4">Doctor & Speciality</th>
                    <th className="py-2 pr-4">Scheduled Time</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {appointments.map((appt) => {
                    const isCancellable =
                      canBook && ["Requested", "Confirmed", "CheckedIn"].includes(appt.status);
                    return (
                      <tr key={appt.id}>
                        <td className="py-3 pr-4 font-medium text-slate-900">{appt.patient_name}</td>
                        <td className="py-3 pr-4">
                          <div className="font-medium text-slate-900">{appt.provider_name}</div>
                          <div className="text-xs text-slate-500">
                            {appt.speciality_name} &middot; {appt.department_name}
                          </div>
                        </td>
                        <td className="py-3 pr-4 text-xs text-slate-700">
                          {new Date(appt.start_at).toLocaleString()}
                        </td>
                        <td className="py-3 pr-4">
                          <StatusBadge label={appt.status} tone={appointmentTone(appt.status)} />
                        </td>
                        <td className="py-3 text-right">
                          {isCancellable && (
                            <button
                              type="button"
                              onClick={() => setCancelTarget(appt)}
                              className="rounded-md border border-rose-300 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50"
                            >
                              Cancel
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </section>

      <ConfirmDialog
        open={cancelTarget !== null}
        title="Cancel Appointment"
        description={
          cancelTarget
            ? `Are you sure you want to cancel ${cancelTarget.patient_name}'s appointment with ${cancelTarget.provider_name}?`
            : ""
        }
        confirmLabel="Confirm Cancellation"
        destructive
        busy={cancelBusy}
        onConfirm={() => void handleCancelConfirm()}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
