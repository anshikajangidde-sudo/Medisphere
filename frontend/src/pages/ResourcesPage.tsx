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
import type {
  MedicineItem,
  ResourceItem,
  ResourceStatus,
  StaffAvailabilityItem,
} from "../types/api";

const RESOURCE_STATUSES: ResourceStatus[] = [
  "Available",
  "Occupied",
  "Reserved",
  "Cleaning",
  "Maintenance",
  "Out of Service",
];

function resourceTone(status: ResourceStatus) {
  switch (status) {
    case "Available":
      return "success";
    case "Occupied":
    case "Reserved":
      return "info";
    case "Cleaning":
      return "warning";
    default:
      return "danger";
  }
}

export function ResourcesPage() {
  const { user } = useAuth();
  const [resources, setResources] = useState<ResourceItem[]>([]);
  const [staff, setStaff] = useState<StaffAvailabilityItem[]>([]);
  const [inventory, setInventory] = useState<MedicineItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Stock adjustment form state
  const [adjBatchId, setAdjBatchId] = useState("");
  const [adjQty, setAdjQty] = useState("-10");
  const [adjReason, setAdjReason] = useState("");
  const [adjBusy, setAdjBusy] = useState(false);

  const canReadResources = user
    ? ["doctor", "nurse", "reception", "resource_manager", "admin"].includes(user.role)
    : false;
  const canUpdateResources = user
    ? ["nurse", "resource_manager", "admin"].includes(user.role)
    : false;
  const canReadInventory = user
    ? ["doctor", "nurse", "resource_manager", "admin"].includes(user.role)
    : false;
  const canAdjustInventory = user ? ["resource_manager", "admin"].includes(user.role) : false;

  const loadAll = useCallback(async () => {
    if (!canReadResources) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [resResp, staffResp] = await Promise.all([
        apiRequest<ResourceItem[]>("/resources"),
        apiRequest<StaffAvailabilityItem[]>("/staff/availability"),
      ]);
      setResources(resResp.data);
      setStaff(staffResp.data);

      if (canReadInventory) {
        const invResp = await apiRequest<MedicineItem[]>("/inventory/items");
        setInventory(invResp.data);
        const firstBatch = invResp.data.flatMap((i) => i.batches)[0];
        if (firstBatch && !adjBatchId) {
          setAdjBatchId(firstBatch.id);
        }
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to load hospital resources.");
    } finally {
      setLoading(false);
    }
  }, [adjBatchId, canReadInventory, canReadResources]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  if (!canReadResources) {
    return <PermissionDeniedState message="Resource management is restricted to authorised hospital staff." />;
  }

  const handleResourceStatus = async (resourceId: string, nextStatus: ResourceStatus) => {
    setError(null);
    try {
      await apiRequest<ResourceItem>(`/resources/${resourceId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      setSuccessMsg(`Resource status updated to ${nextStatus}.`);
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update resource status.");
    }
  };

  const handleAdjustStock = async (e: FormEvent) => {
    e.preventDefault();
    if (!adjBatchId) return;
    setAdjBusy(true);
    setError(null);
    try {
      const delta = Number.parseInt(adjQty, 10);
      await apiRequest("/inventory/transactions", {
        method: "POST",
        body: JSON.stringify({
          medicine_batch_id: adjBatchId,
          change_quantity: delta,
          reason: adjReason,
        }),
      });
      setSuccessMsg("Inventory transaction recorded and stock updated.");
      setAdjReason("");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Inventory adjustment failed.");
    } finally {
      setAdjBusy(false);
    }
  };

  const allBatches = inventory.flatMap((item) =>
    item.batches.map((b) => ({ ...b, itemName: item.item_name, unit: item.unit }))
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Hospital Resource Management</h1>
          <p className="text-sm text-slate-600">
            Operational visibility for rooms/beds, staff availability, and audited medicine stock.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void loadAll()}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
        >
          Refresh
        </button>
      </div>

      {successMsg && <SuccessBanner message={successMsg} />}
      {error && <ErrorState message={error} onRetry={() => void loadAll()} />}

      {loading ? (
        <LoadingState message="Loading hospital resources..." />
      ) : (
        <div className="space-y-6">
          {/* Rooms & Beds */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Rooms & Beds</h2>
            <div className="mt-4">
              {resources.length === 0 ? (
                <EmptyState title="No resources" description="No rooms or beds configured yet." />
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                      <tr>
                        <th className="py-2 pr-4">Code</th>
                        <th className="py-2 pr-4">Type</th>
                        <th className="py-2 pr-4">Department & Location</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4">Updated</th>
                        {canUpdateResources && <th className="py-2 text-right">Update Status</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {resources.map((r) => (
                        <tr key={r.id}>
                          <td className="py-3 pr-4 font-medium text-slate-900">{r.name_or_code}</td>
                          <td className="py-3 pr-4 capitalize text-slate-600">{r.resource_type}</td>
                          <td className="py-3 pr-4 text-xs text-slate-600">
                            {r.department_name} &middot; {r.location}
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge label={r.status} tone={resourceTone(r.status)} />
                          </td>
                          <td className="py-3 pr-4 text-xs text-slate-500">
                            {new Date(r.last_updated_at).toLocaleTimeString()}
                          </td>
                          {canUpdateResources && (
                            <td className="py-3 text-right">
                              <select
                                aria-label={`Status for ${r.name_or_code}`}
                                value={r.status}
                                onChange={(e) =>
                                  void handleResourceStatus(r.id, e.target.value as ResourceStatus)
                                }
                                className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
                              >
                                {RESOURCE_STATUSES.map((st) => (
                                  <option key={st} value={st}>
                                    {st}
                                  </option>
                                ))}
                              </select>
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

          {/* Staff Availability */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-semibold text-slate-900">Staff Availability</h2>
            <div className="mt-4">
              {staff.length === 0 ? (
                <EmptyState title="No staff shifts" description="No staff availability windows recorded." />
              ) : (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                  {staff.map((s) => (
                    <div key={s.id} className="rounded-lg border border-slate-200 p-3.5">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-semibold text-slate-900">{s.staff_name}</div>
                          <div className="text-xs capitalize text-slate-500">
                            {s.staff_role} &middot; {s.department_name}
                          </div>
                        </div>
                        <StatusBadge
                          label={s.availability_status}
                          tone={s.availability_status === "Available" ? "success" : "warning"}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>

          {/* Medicine Inventory */}
          {canReadInventory && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-base font-semibold text-slate-900">Medicine Inventory</h2>
              <p className="text-xs text-slate-500">
                Operational stock monitoring only — does not provide prescribing or dispensing decisions.
              </p>

              <div className="mt-4 space-y-4">
                {inventory.map((item) => (
                  <div key={item.id} className="rounded-lg border border-slate-200 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold text-slate-900">
                          {item.item_name} ({item.strength_or_form})
                        </h3>
                        <p className="text-xs text-slate-500">
                          Total: {item.total_quantity} {item.unit} &middot; Reorder threshold:{" "}
                          {item.reorder_threshold}
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {item.is_low_stock ? (
                          <StatusBadge label="Low Stock" tone="warning" />
                        ) : (
                          <StatusBadge label="Stock Adequate" tone="success" />
                        )}
                        {item.has_expired && <StatusBadge label="Expired Batch" tone="danger" />}
                        {item.has_expiring_soon && (
                          <StatusBadge label="Expiring Within 30 Days" tone="warning" />
                        )}
                      </div>
                    </div>

                    <div className="mt-3 overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-200 text-slate-500">
                          <tr>
                            <th className="py-1.5 pr-3">Batch</th>
                            <th className="py-1.5 pr-3">Qty</th>
                            <th className="py-1.5 pr-3">Expiry</th>
                            <th className="py-1.5 pr-3">Location</th>
                            <th className="py-1.5">Flags</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {item.batches.map((b) => (
                            <tr key={b.id}>
                              <td className="py-2 pr-3 font-medium text-slate-800">{b.batch_reference}</td>
                              <td className="py-2 pr-3">{b.quantity}</td>
                              <td className="py-2 pr-3">{b.expiry_date}</td>
                              <td className="py-2 pr-3">{b.storage_location}</td>
                              <td className="py-2">
                                {b.is_expired ? (
                                  <StatusBadge label="Expired" tone="danger" />
                                ) : b.is_expiring_soon ? (
                                  <StatusBadge label="Expiring Soon" tone="warning" />
                                ) : (
                                  <StatusBadge label="OK" tone="success" />
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))}
              </div>

              {canAdjustInventory && allBatches.length > 0 && (
                <form
                  onSubmit={handleAdjustStock}
                  className="mt-5 grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4 sm:grid-cols-4"
                >
                  <div>
                    <label htmlFor="adj-batch" className="block text-xs font-semibold text-slate-700">
                      Batch
                    </label>
                    <select
                      id="adj-batch"
                      value={adjBatchId}
                      onChange={(e) => setAdjBatchId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      {allBatches.map((b) => (
                        <option key={b.id} value={b.id}>
                          {b.itemName} — {b.batch_reference} ({b.quantity})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="adj-qty" className="block text-xs font-semibold text-slate-700">
                      Quantity Delta (+/-)
                    </label>
                    <input
                      id="adj-qty"
                      type="number"
                      required
                      value={adjQty}
                      onChange={(e) => setAdjQty(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label htmlFor="adj-reason" className="block text-xs font-semibold text-slate-700">
                      Audit Reason *
                    </label>
                    <input
                      id="adj-reason"
                      type="text"
                      required
                      minLength={3}
                      placeholder="e.g. Ward transfer"
                      value={adjReason}
                      onChange={(e) => setAdjReason(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div className="flex items-end">
                    <button
                      type="submit"
                      disabled={adjBusy}
                      className="w-full rounded-lg bg-teal-700 px-3 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                    >
                      {adjBusy ? "Saving..." : "Record Adjustment"}
                    </button>
                  </div>
                </form>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
