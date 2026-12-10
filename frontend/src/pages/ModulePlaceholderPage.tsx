import { Link } from "react-router-dom";
import { StatusBadge } from "../components/StatusBadge";

export function ModulePlaceholderPage({
  title,
  phaseLabel,
  description,
}: {
  title: string;
  phaseLabel: string;
  description: string;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold text-slate-900">{title}</h1>
        <StatusBadge label={phaseLabel} tone="info" />
      </div>
      <p className="mt-3 text-sm text-slate-600">{description}</p>
      <div className="mt-5">
        <Link to="/" className="text-xs font-semibold text-teal-700 hover:underline">
          &larr; Back to Dashboard
        </Link>
      </div>
    </div>
  );
}
