import { statusLabel } from "../format";

const tones: Record<string, string> = {
  success: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  needs_review: "bg-amber-50 text-amber-900 ring-amber-200",
  completed_with_warnings: "bg-amber-50 text-amber-900 ring-amber-200",
  failed: "bg-rose-50 text-rose-800 ring-rose-200",
  no_invoice: "bg-stone-100 text-stone-700 ring-stone-200",
  processing: "bg-sky-50 text-sky-800 ring-sky-200",
  pending: "bg-stone-100 text-stone-700 ring-stone-200",
  partial: "bg-amber-50 text-amber-900 ring-amber-200",
  completed: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  done: "bg-emerald-50 text-emerald-800 ring-emerald-200",
};

export function StatusBadge({ status }: { status: string }) {
  const tone = tones[status] ?? "bg-stone-100 text-stone-700 ring-stone-200";
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold ring-1 ${tone}`}>
      {statusLabel(status)}
    </span>
  );
}
