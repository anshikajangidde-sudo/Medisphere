import type { UserRole } from "../types/api";

export const STAFF_ROLES: UserRole[] = [
  "doctor",
  "nurse",
  "reception",
  "resource_manager",
  "admin",
];

export function isStaffRole(role: UserRole): boolean {
  return STAFF_ROLES.includes(role);
}

export function getDefaultRouteForRole(role: UserRole): string {
  if (role === "patient") return "/bookings";
  if (role === "family") return "/family";
  return "/";
}
