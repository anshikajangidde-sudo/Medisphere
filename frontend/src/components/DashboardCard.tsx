import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";

export function DashboardCard({
  title,
  subtitle,
  badge,
  to,
  actionLabel = "Open",
  accentClass = "border-slate-200",
  children,
}: {
  title: string;
  subtitle: string;
  badge?: ReactNode;
  to: string;
  actionLabel?: string;
  accentClass?: string;
  children: ReactNode;
}) {
  return (
    <section
      className={`flex flex-col justify-between rounded-xl border bg-white p-5 shadow-xs transition hover:border-slate-300 ${accentClass}`}
    >
      <div>
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-slate-900">{title}</h2>
            <p className="text-xs text-slate-500">{subtitle}</p>
          </div>
          {badge}
        </div>
        <div className="mt-4 text-sm text-slate-700">{children}</div>
      </div>

      <div className="mt-5 border-t border-slate-100 pt-3">
        <Link
          to={to}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-900"
        >
          <span>{actionLabel}</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>
    </section>
  );
}
