import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { apiRequest, ApiClientError } from "../api/client";
import { ConfirmDialog } from "../components/ConfirmDialog";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PermissionDeniedState,
  SuccessBanner,
} from "../components/StateViews";
import { StatusBadge } from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import type { Appointment, FamilyGrantItem, GrantedPatientItem, Patient } from "../types/api";

export function FamilyCarePage() {
  const { user } = useAuth();
  const [grantedPatients, setGrantedPatients] = useState<GrantedPatientItem[]>([]);
  const [grants, setGrants] = useState<FamilyGrantItem[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Create grant form
  const [targetPatientId, setTargetPatientId] = useState("");
  const [familyEmail, setFamilyEmail] = useState("family.priya@medisphere.demo");
  const [allowManage, setAllowManage] = useState(true);
  const [creating, setCreating] = useState(false);

  // Revoke confirmation
  const [revokeTarget, setRevokeTarget] = useState<FamilyGrantItem | null>(null);
  const [revoking, setRevoking] = useState(false);

  const canUsePage = user ? ["patient", "family", "reception", "admin"].includes(user.role) : false;
  const canGrantOrRevoke = user ? ["patient", "reception", "admin"].includes(user.role) : false;

  const loadData = useCallback(async () => {
    if (!canUsePage || !user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [grantsRes, apptsRes] = await Promise.all([
        apiRequest<FamilyGrantItem[]>("/family/access-grants"),
        apiRequest<Appointment[]>("/appointments"),
      ]);
      setGrants(grantsRes.data);
      setAppointments(apptsRes.data);

      if (user.role === "family") {
        const famPatRes = await apiRequest<GrantedPatientItem[]>("/family/patients");
        setGrantedPatients(famPatRes.data);
      } else {
        const patRes = await apiRequest<Patient[]>("/patients");
        setPatients(patRes.data);
        if (patRes.data.length > 0 && !targetPatientId) {
          setTargetPatientId(patRes.data[0].id);
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load family care data.");
    } finally {
      setLoading(false);
    }
  }, [canUsePage, targetPatientId, user]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!canUsePage) {
    return (
      <PermissionDeniedState message="Family care access grants are managed only by patients, family accounts, reception, and administrators." />
    );
  }

  const handleCreateGrant = async (e: FormEvent) => {
    e.preventDefault();
    const patId = targetPatientId || user?.patient_id;
    if (!patId) return;
    setCreating(true);
    setError(null);
    try {
      const permissions = allowManage
        ? ["view_appointments", "manage_appointments"]
        : ["view_appointments"];
      await apiRequest<FamilyGrantItem>("/family/access-grants", {
        method: "POST",
        body: JSON.stringify({
          patient_id: patId,
          family_email: familyEmail,
          permissions,
        }),
      });
      setSuccessMsg("Family access grant created.");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not create access grant.");
    } finally {
      setCreating(false);
    }
  };

  const handleConfirmRevoke = async () => {
    if (!revokeTarget) return;
    setRevoking(true);
    try {
      await apiRequest<FamilyGrantItem>(`/family/access-grants/${revokeTarget.id}/revoke`, {
        method: "POST",
      });
      setSuccessMsg(`Access grant for ${revokeTarget.family_user_name} revoked.`);
      setRevokeTarget(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to revoke access grant.");
      setRevokeTarget(null);
    } finally {
      setRevoking(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Family Care Dashboard</h1>
          <p className="text-sm text-slate-600">
            Explicitly consented family and caregiver access. Family relationship alone never grants access.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadData()}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          Refresh
        </button>
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {loading ? (
        <LoadingState message="Loading family care workspace..." />
      ) : (
        <div className="space-y-6">
          {/* Family user: granted patients & their appointments */}
          {user?.role === "family" && (
            <>
              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <h2 className="text-base font-semibold text-slate-900">Authorised Patient Profiles</h2>
                <div className="mt-4">
                  {grantedPatients.length === 0 ? (
                    <EmptyState
                      title="No active patient grants"
                      description="Ask a patient or reception desk to grant you explicit access."
                    />
                  ) : (
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      {grantedPatients.map((gp) => (
                        <div key={gp.patient_id} className="rounded-lg border border-sky-200 bg-sky-50 p-4">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="text-sm font-semibold text-slate-900">{gp.display_name}</h3>
                              <p className="text-xs text-slate-600">Ref: {gp.patient_reference}</p>
                            </div>
                            <StatusBadge label="Granted" tone="success" />
                          </div>
                          <div className="mt-2 flex flex-wrap gap-1">
                            {gp.permissions.map((perm) => (
                              <StatusBadge key={perm} label={perm} tone="info" />
                            ))}
                          </div>
                          {gp.permissions.includes("manage_appointments") && (
                            <div className="mt-3">
                              <Link to="/bookings" className="text-xs font-semibold text-teal-800 hover:underline">
                                Coordinate appointments &rarr;
                              </Link>
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <h2 className="text-base font-semibold text-slate-900">Permitted Appointments</h2>
                <div className="mt-4">
                  {appointments.length === 0 ? (
                    <EmptyState
                      title="No permitted appointments"
                      description="Upcoming appointments for your granted patients will appear here."
                    />
                  ) : (
                    <ul className="divide-y divide-slate-100 text-sm">
                      {appointments.map((a) => (
                        <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                          <div>
                            <span className="font-medium text-slate-900">{a.patient_name}</span> with{" "}
                            <span className="text-slate-700">{a.provider_name}</span> (
                            {new Date(a.start_at).toLocaleString()})
                          </div>
                          <StatusBadge label={a.status} tone="info" />
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>
            </>
          )}

          {/* Patient / Reception / Admin: Grant Access Form */}
          {canGrantOrRevoke && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">Grant Family / Caregiver Access</h2>
              <form onSubmit={handleCreateGrant} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
                {patients.length > 0 && (
                  <div>
                    <label htmlFor="grant-patient" className="block text-xs font-semibold text-slate-700">
                      Patient *
                    </label>
                    <select
                      id="grant-patient"
                      value={targetPatientId}
                      onChange={(e) => setTargetPatientId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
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
                  <label htmlFor="grant-email" className="block text-xs font-semibold text-slate-700">
                    Family Account Email *
                  </label>
                  <input
                    id="grant-email"
                    type="email"
                    required
                    value={familyEmail}
                    onChange={(e) => setFamilyEmail(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div className="flex items-end">
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                    <input
                      type="checkbox"
                      checked={allowManage}
                      onChange={(e) => setAllowManage(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Allow creating &amp; cancelling appointments
                  </label>
                </div>

                <div className="sm:col-span-3">
                  <button
                    type="submit"
                    disabled={creating}
                    className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    {creating ? "Granting..." : "Create Access Grant"}
                  </button>
                </div>
              </form>
            </section>
          )}

          {/* Grants table */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Access Grants</h2>
            <div className="mt-4">
              {grants.length === 0 ? (
                <EmptyState title="No access grants" description="No family access grants recorded." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                      <tr>
                        <th className="py-2 pr-4">Patient</th>
                        <th className="py-2 pr-4">Family Member</th>
                        <th className="py-2 pr-4">Permissions</th>
                        <th className="py-2 pr-4">Status</th>
                        {canGrantOrRevoke && <th className="py-2 text-right">Actions</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {grants.map((g) => (
                        <tr key={g.id}>
                          <td className="py-3 pr-4 font-medium text-slate-900">{g.patient_name}</td>
                          <td className="py-3 pr-4">
                            <div className="text-slate-900">{g.family_user_name}</div>
                            <div className="text-xs text-slate-500">{g.family_user_email}</div>
                          </td>
                          <td className="py-3 pr-4 text-xs text-slate-600">{g.permissions.join(", ")}</td>
                          <td className="py-3 pr-4">
                            <StatusBadge
                              label={g.status}
                              tone={g.status === "Active" ? "success" : "danger"}
                            />
                          </td>
                          {canGrantOrRevoke && (
                            <td className="py-3 text-right">
                              {g.status === "Active" && (
                                <button
                                  type="button"
                                  onClick={() => setRevokeTarget(g)}
                                  className="rounded-md border border-rose-300 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50"
                                >
                                  Revoke
                                </button>
                              )}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </section>
        </div>
      )}

      <ConfirmDialog
        open={revokeTarget !== null}
        title="Revoke Family Access"
        description={
          revokeTarget
            ? `Revoke ${revokeTarget.family_user_name}'s access to ${revokeTarget.patient_name}? Subsequent requests will be denied immediately.`
            : ""
        }
        confirmLabel="Revoke Access"
        destructive
        busy={revoking}
        onConfirm={() => void handleConfirmRevoke()}
        onCancel={() => setRevokeTarget(null)}
      />
    </div>
  );
}
