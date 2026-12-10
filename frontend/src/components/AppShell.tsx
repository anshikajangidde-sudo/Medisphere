import { useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  Boxes,
  CalendarClock,
  Clock,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import type { UserRole } from "../types/api";
import { getDefaultRouteForRole, isStaffRole, STAFF_ROLES } from "../utils/roleRouting";
import { StatusBadge } from "./StatusBadge";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  roles: UserRole[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, roles: STAFF_ROLES },
  {
    to: "/emergency",
    label: "Emergency",
    icon: AlertTriangle,
    roles: ["doctor", "nurse", "reception", "admin"],
  },
  { to: "/queue", label: "Queue", icon: Clock, roles: STAFF_ROLES },
  {
    to: "/family",
    label: "Family Care",
    icon: HeartHandshake,
    roles: ["patient", "family", "reception", "admin"],
  },
  {
    to: "/bookings",
    label: "Bookings",
    icon: CalendarClock,
    roles: ["patient", "family", ...STAFF_ROLES],
  },
  {
    to: "/resources",
    label: "Resources",
    icon: Boxes,
    roles: STAFF_ROLES,
  },
];

const ROLE_LABELS: Record<UserRole, string> = {
  patient: "Patient",
  family: "Family / Caregiver",
  doctor: "Doctor",
  nurse: "Nurse / Clinical",
  reception: "Reception Desk",
  resource_manager: "Resource Manager",
  admin: "Administrator",
};

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (!user) return null;

  const homeRoute = getDefaultRouteForRole(user.role);
  const permittedNav = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <div className="border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-center text-xs text-amber-950">
        <strong>Prototype & Safety Notice:</strong> Medisphere uses synthetic demo data only. Not an emergency
        service—always follow hospital emergency procedures or contact local emergency services.
      </div>

      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 md:hidden"
              aria-label="Toggle navigation"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <Link to={homeRoute} className="flex items-center gap-2 font-semibold text-slate-900">
              <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-teal-700 text-sm font-bold text-white">
                M
              </span>
              <span>Medisphere</span>
            </Link>
          </div>

          <nav aria-label="Primary" className="hidden items-center gap-1 md:flex">
            {permittedNav.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      isActive
                        ? "bg-teal-50 text-teal-800"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`
                  }
                >
                  <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-xs font-semibold text-slate-900">{user.display_name}</div>
              <div className="text-[11px] text-slate-500">{user.email}</div>
            </div>
            <StatusBadge label={ROLE_LABELS[user.role]} tone="info" />
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>

        {mobileOpen && (
          <nav aria-label="Mobile navigation" className="border-t border-slate-200 bg-white px-4 py-2 md:hidden">
            <div className="flex flex-col gap-1">
              {permittedNav.map((item) => {
                const Icon = item.icon;
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.to === "/"}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      `inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${
                        isActive ? "bg-teal-50 text-teal-800" : "text-slate-700 hover:bg-slate-100"
                      }`
                    }
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    <span>{item.label}</span>
                  </NavLink>
                );
              })}
            </div>
          </nav>
        )}
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {isStaffRole(user.role) && location.pathname !== "/" && (
          <div className="mb-4 text-xs text-slate-500">
            <Link to="/" className="font-medium text-teal-700 hover:underline">
              Dashboard
            </Link>{" "}
            / <span className="capitalize text-slate-700">{location.pathname.replace("/", "")}</span>
          </div>
        )}
        {children}
      </main>
    </div>
  );
}
