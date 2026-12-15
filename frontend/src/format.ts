export function formatBytes(size: number) {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatWhen(value: string | null | undefined) {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDate(value: string | null | undefined) {
  if (!value) return "";
  const [year, month, day] = value.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function formatMoney(value: number | null | undefined) {
  if (value === null || value === undefined) return "";
  return value.toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

export function statusLabel(status: string) {
  if (status === "needs_review") return "Completed with warnings";
  if (status === "completed_with_warnings") return "Completed with warnings";
  if (status === "success") return "Success";
  if (status === "failed") return "Failed";
  if (status === "no_invoice") return "No invoice";
  if (status === "processing") return "Processing";
  if (status === "pending") return "Pending";
  if (status === "partial") return "Partial";
  if (status === "completed" || status === "done") return "Completed";
  return status;
}
