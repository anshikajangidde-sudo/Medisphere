import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  XCircle,
} from "lucide-react";

type BadgeTone = "success" | "warning" | "danger" | "info" | "neutral";

const TONE_STYLES: Record<BadgeTone, string> = {
  success: "bg-emerald-50 text-emerald-800 border-emerald-200",
  warning: "bg-amber-50 text-amber-900 border-amber-200",
  danger: "bg-rose-50 text-rose-800 border-rose-200",
  info: "bg-sky-50 text-sky-800 border-sky-200",
  neutral: "bg-slate-100 text-slate-800 border-slate-200",
};

function renderToneIcon(tone: BadgeTone) {
  const cls = "h-3.5 w-3.5 shrink-0";
  switch (tone) {
    case "success":
      return <CheckCircle2 className={cls} aria-hidden="true" />;
    case "warning":
      return <Clock className={cls} aria-hidden="true" />;
    case "danger":
      return <AlertTriangle className={cls} aria-hidden="true" />;
    case "info":
      return <Info className={cls} aria-hidden="true" />;
    default:
      return <XCircle className={cls} aria-hidden="true" />;
  }
}

export function StatusBadge({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: BadgeTone;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONE_STYLES[tone]}`}
    >
      {renderToneIcon(tone)}
      <span>{label}</span>
    </span>
  );
}
