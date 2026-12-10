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
import type {
  Appointment,
  FamilyGrantItem,
  FamilyMemberOption,
  GrantedPatientItem,
  Patient,
} from "../types/api";

export function FamilyCarePage() {
  const { user } = useAuth();
  const [grantedPatients, setGrantedPatients] = useState<GrantedPatientItem[]>([]);
  const [grants, setGrants] = useState<FamilyGrantItem[]>([]);
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [familyMembers, setFamilyMembers] = useState<FamilyMemberOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Add family member / create grant form (no hardcoded person defaults)
  const [targetPatientId, setTargetPatientId] = useState("");
  const [selectedExistingMemberId, setSelectedExistingMemberId] = useState<string>("new");
  const [familyName, setFamilyName] = useState("");
  const [familyEmail, setFamilyEmail] = useState("");
  const [familyPassword, setFamilyPassword] = useState("");
  const [relationshipLabel, setRelationshipLabel] = useState("");
  const [expiresAt, setExpiresAt] = useState("");
  const [allowManage, setAllowManage] = useState(true);
  const [creating, setCreating] = useState(false);

  // Optional Register Patient form (for reception/admin)
  const [showAddPatient, setShowAddPatient] = useState(false);
  const [newPatientRef, setNewPatientRef] = useState("");
  const [newPatientName, setNewPatientName] = useState("");
  const [newPatientContact, setNewPatientContact] = useState("");
  const [creatingPatient, setCreatingPatient] = useState(false);

  // Edit existing grant state
  const [editingGrant, setEditingGrant] = useState<FamilyGrantItem | null>(null);
  const [editFamilyName, setEditFamilyName] = useState("");
  const [editRelationship, setEditRelationship] = useState("");
  const [editAllowManage, setEditAllowManage] = useState(false);
  const [editExpiresAt, setEditExpiresAt] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  // Revoke confirmation
  const [revokeTarget, setRevokeTarget] = useState<FamilyGrantItem | null>(null);
  const [revoking, setRevoking] = useState(false);

  const canUsePage = user ? ["patient", "family", "reception", "admin"].includes(user.role) : false;
  const canGrantOrRevoke = user ? ["patient", "reception", "admin"].includes(user.role) : false;
  const canAddPatient = user ? ["reception", "admin"].includes(user.role) : false;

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
        const [patRes, membersRes] = await Promise.all([
          apiRequest<Patient[]>("/patients"),
          apiRequest<FamilyMemberOption[]>("/family/members"),
        ]);
        setPatients(patRes.data);
        setFamilyMembers(membersRes.data);
        if (patRes.data.length > 0) {
          setTargetPatientId((prev) => prev || patRes.data[0].id);
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load family care data.");
    } finally {
      setLoading(false);
    }
  }, [canUsePage, user]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!canUsePage) {
    return (
      <PermissionDeniedState message="Family care access grants are managed only by patients, family accounts, reception, and administrators." />
    );
  }

  const matchedExistingByEmail = familyMembers.find(
    (m) => m.email.toLowerCase() === familyEmail.trim().toLowerCase()
  );
  const usingExistingAccount = selectedExistingMemberId !== "new" || Boolean(matchedExistingByEmail);

  const handleSelectMemberMode = (value: string) => {
    setSelectedExistingMemberId(value);
    if (value === "new") {
      setFamilyName("");
      setFamilyEmail("");
      setFamilyPassword("");
    } else {
      const found = familyMembers.find((m) => m.id === value);
      if (found) {
        setFamilyName(found.display_name);
        setFamilyEmail(found.email);
        setFamilyPassword("");
      }
    }
  };

  const handleCreateGrant = async (e: FormEvent) => {
    e.preventDefault();
    const patId = targetPatientId || user?.patient_id;
    if (!patId) return;
    setCreating(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const permissions = allowManage
        ? ["view_appointments", "manage_appointments"]
        : ["view_appointments"];

      const payload: Record<string, unknown> = {
        patient_id: patId,
        permissions,
        relationship_label: relationshipLabel.trim() || null,
        expires_at: expiresAt ? new Date(expiresAt).toISOString() : null,
      };

      if (selectedExistingMemberId !== "new") {
        payload.family_user_id = selectedExistingMemberId;
      } else {
        payload.family_email = familyEmail.trim();
        if (!matchedExistingByEmail) {
          payload.family_name = familyName.trim();
          payload.family_password = familyPassword;
        }
      }

      await apiRequest<FamilyGrantItem>("/family/access-grants", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setSuccessMsg("Family member added and access grant saved.");
      setSelectedExistingMemberId("new");
      setFamilyName("");
      setFamilyEmail("");
      setFamilyPassword("");
      setRelationshipLabel("");
      setExpiresAt("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save family access grant.");
    } finally {
      setCreating(false);
    }
  };

  const handleCreatePatient = async (e: FormEvent) => {
    e.preventDefault();
    setCreatingPatient(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const created = await apiRequest<Patient>("/patients", {
        method: "POST",
        body: JSON.stringify({
          patient_reference: newPatientRef.trim(),
          display_name: newPatientName.trim(),
          contact_details: newPatientContact.trim() || null,
        }),
      });
      setSuccessMsg(`Patient ${created.data.display_name} added.`);
      setTargetPatientId(created.data.id);
      setNewPatientRef("");
      setNewPatientName("");
      setNewPatientContact("");
      setShowAddPatient(false);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not add patient.");
    } finally {
      setCreatingPatient(false);
    }
  };

  const startEditGrant = (grant: FamilyGrantItem) => {
    setEditingGrant(grant);
    setEditFamilyName(grant.family_user_name);
    setEditRelationship(grant.relationship_label ?? "");
    setEditAllowManage(grant.permissions.includes("manage_appointments"));
    setEditExpiresAt(grant.expires_at ? grant.expires_at.slice(0, 16) : "");
  };

  const handleSaveEdit = async (e: FormEvent) => {
    e.preventDefault();
    if (!editingGrant) return;
    setSavingEdit(true);
    setError(null);
    setSuccessMsg(null);
    try {
      const permissions = editAllowManage
        ? ["view_appointments", "manage_appointments"]
        : ["view_appointments"];
      await apiRequest<FamilyGrantItem>(`/family/access-grants/${editingGrant.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          family_name: editFamilyName.trim() || null,
          relationship_label: editRelationship.trim(),
          permissions,
          expires_at: editExpiresAt ? new Date(editExpiresAt).toISOString() : null,
          clear_expiry: !editExpiresAt,
        }),
      });
      setSuccessMsg(`Updated access grant for ${editFamilyName.trim() || editingGrant.family_user_name}.`);
      setEditingGrant(null);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update access grant.");
    } finally {
      setSavingEdit(false);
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
            Manually add, edit, or revoke family and caregiver access. Family relationship alone never grants access.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {canAddPatient && (
            <button
              type="button"
              onClick={() => setShowAddPatient((prev) => !prev)}
              className="rounded-lg border border-teal-700 bg-white px-3 py-1.5 text-xs font-semibold text-teal-800 hover:bg-teal-50"
            >
              {showAddPatient ? "Close Add Patient" : "+ Add Patient"}
            </button>
          )}
          <button
            type="button"
            onClick={() => void loadData()}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            Refresh
          </button>
        </div>
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadData()} />}

      {/* Optional Add Patient panel for Reception / Admin */}
      {canAddPatient && showAddPatient && (
        <section className="rounded-xl border border-teal-200 bg-teal-50/50 p-5 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">Register New Patient</h2>
          <form onSubmit={handleCreatePatient} className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="new-pat-ref" className="block text-xs font-semibold text-slate-700">
                Patient Reference *
              </label>
              <input
                id="new-pat-ref"
                type="text"
                required
                minLength={3}
                placeholder="e.g. PAT-2026-01"
                value={newPatientRef}
                onChange={(e) => setNewPatientRef(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-pat-name" className="block text-xs font-semibold text-slate-700">
                Full Name *
              </label>
              <input
                id="new-pat-name"
                type="text"
                required
                minLength={2}
                placeholder="Patient full name"
                value={newPatientName}
                onChange={(e) => setNewPatientName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="new-pat-contact" className="block text-xs font-semibold text-slate-700">
                Contact Details (optional)
              </label>
              <input
                id="new-pat-contact"
                type="text"
                placeholder="Phone or email"
                value={newPatientContact}
                onChange={(e) => setNewPatientContact(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              />
            </div>
            <div className="sm:col-span-3">
              <button
                type="submit"
                disabled={creatingPatient}
                className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
              >
                {creatingPatient ? "Adding Patient..." : "Save Patient"}
              </button>
            </div>
          </form>
        </section>
      )}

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
                              <p className="text-xs text-slate-600">
                                Ref: {gp.patient_reference}
                                {gp.relationship_label ? ` · Relationship: ${gp.relationship_label}` : ""}
                              </p>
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

          {/* Patient / Reception / Admin: Add Family Member & Grant Access Form */}
          {canGrantOrRevoke && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">Add Family Member / Grant Access</h2>
              <p className="text-xs text-slate-500">
                Select an existing family account or type new person details manually to register and grant scoped
                access.
              </p>

              <form onSubmit={handleCreateGrant} className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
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
                  <label htmlFor="grant-member-select" className="block text-xs font-semibold text-slate-700">
                    Family Account Mode
                  </label>
                  <select
                    id="grant-member-select"
                    value={selectedExistingMemberId}
                    onChange={(e) => handleSelectMemberMode(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="new">+ Add new person manually</option>
                    {familyMembers.map((m) => (
                      <option key={m.id} value={m.id}>
                        Existing: {m.display_name} ({m.email})
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="grant-relationship" className="block text-xs font-semibold text-slate-700">
                    Relationship / Label (optional)
                  </label>
                  <input
                    id="grant-relationship"
                    type="text"
                    placeholder="e.g. Father, Spouse, Caregiver"
                    value={relationshipLabel}
                    onChange={(e) => setRelationshipLabel(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="grant-email" className="block text-xs font-semibold text-slate-700">
                    Family Member Email *
                  </label>
                  <input
                    id="grant-email"
                    type="email"
                    required
                    disabled={selectedExistingMemberId !== "new"}
                    placeholder="person@example.com"
                    value={familyEmail}
                    onChange={(e) => setFamilyEmail(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm disabled:bg-slate-100"
                  />
                </div>

                {!usingExistingAccount && (
                  <>
                    <div>
                      <label htmlFor="grant-name" className="block text-xs font-semibold text-slate-700">
                        Full Name *
                      </label>
                      <input
                        id="grant-name"
                        type="text"
                        required
                        minLength={2}
                        placeholder="Enter person's full name"
                        value={familyName}
                        onChange={(e) => setFamilyName(e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                    </div>
                    <div>
                      <label htmlFor="grant-password" className="block text-xs font-semibold text-slate-700">
                        Account Password (min 8 chars) *
                      </label>
                      <input
                        id="grant-password"
                        type="password"
                        required
                        minLength={8}
                        placeholder="Set initial login password"
                        value={familyPassword}
                        onChange={(e) => setFamilyPassword(e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                      />
                    </div>
                  </>
                )}

                <div>
                  <label htmlFor="grant-expiry" className="block text-xs font-semibold text-slate-700">
                    Expires At (optional)
                  </label>
                  <input
                    id="grant-expiry"
                    type="datetime-local"
                    value={expiresAt}
                    onChange={(e) => setExpiresAt(e.target.value)}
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

                <div className="sm:col-span-2 lg:col-span-3">
                  <button
                    type="submit"
                    disabled={creating}
                    className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    {creating ? "Saving..." : "Add Family Member & Grant Access"}
                  </button>
                </div>
              </form>
            </section>
          )}

          {/* Edit Grant Panel */}
          {editingGrant && (
            <section className="rounded-xl border border-sky-300 bg-sky-50 p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">
                Edit Access Grant ({editingGrant.family_user_name} &rarr; {editingGrant.patient_name})
              </h2>
              <form onSubmit={handleSaveEdit} className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label htmlFor="edit-name" className="block text-xs font-semibold text-slate-700">
                    Family Member Name
                  </label>
                  <input
                    id="edit-name"
                    type="text"
                    required
                    minLength={2}
                    value={editFamilyName}
                    onChange={(e) => setEditFamilyName(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="edit-rel" className="block text-xs font-semibold text-slate-700">
                    Relationship / Label
                  </label>
                  <input
                    id="edit-rel"
                    type="text"
                    placeholder="e.g. Caregiver"
                    value={editRelationship}
                    onChange={(e) => setEditRelationship(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="edit-exp" className="block text-xs font-semibold text-slate-700">
                    Expires At (leave blank for none)
                  </label>
                  <input
                    id="edit-exp"
                    type="datetime-local"
                    value={editExpiresAt}
                    onChange={(e) => setEditExpiresAt(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                </div>

                <div className="sm:col-span-3">
                  <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
                    <input
                      type="checkbox"
                      checked={editAllowManage}
                      onChange={(e) => setEditAllowManage(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Allow creating &amp; cancelling appointments
                  </label>
                </div>

                <div className="flex gap-2 sm:col-span-3">
                  <button
                    type="submit"
                    disabled={savingEdit}
                    className="rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                  >
                    {savingEdit ? "Saving..." : "Save Changes"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingGrant(null)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700"
                  >
                    Cancel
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
                        <th className="py-2 pr-4">Relationship</th>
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
                          <td className="py-3 pr-4 text-xs text-slate-600">
                            {g.relationship_label || "—"}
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
                                <div className="flex justify-end gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => startEditGrant(g)}
                                    className="rounded-md border border-slate-300 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                                  >
                                    Edit
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => setRevokeTarget(g)}
                                    className="rounded-md border border-rose-300 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50"
                                  >
                                    Revoke
                                  </button>
                                </div>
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
