import { ArrowDown, ArrowUp, Download, Eye, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { approveExtraction, download, getExtractions, updateExtraction } from "../api";
import { COLUMNS, type ColumnDef } from "../columns";
import { PdfDrawer } from "../components/PdfDrawer";
import { StatusBadge } from "../components/StatusBadge";
import { formatDate, formatMoney } from "../format";
import type { ExtractionRow } from "../types";

function display(column: ColumnDef, value: unknown) {
  if (value === null || value === undefined || value === "") return "";
  if (column.kind === "date") return formatDate(String(value));
  if (column.kind === "money") return formatMoney(Number(value));
  return String(value);
}

function Editor({
  column,
  value,
  onSave,
}: {
  column: ColumnDef;
  value: unknown;
  onSave: (next: string | number | null) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const shown = display(column, value);

  async function commit() {
    const trimmed = draft.trim();
    let next: string | number | null = trimmed;
    if (!trimmed) next = column.kind === "text" ? "" : null;
    else if (column.kind === "int" || column.kind === "money") {
      const numeric = Number(trimmed);
      if (Number.isNaN(numeric)) return;
      next = numeric;
    }
    setSaving(true);
    try {
      await onSave(next);
      setEditing(false);
    } catch {
      /* The page surfaces the message. */
    } finally {
      setSaving(false);
    }
  }

  if (!editing) {
    return (
      <button
        type="button"
        className="block min-h-8 w-full truncate rounded px-1 text-left hover:bg-white"
        onClick={() => {
          setDraft(value === null || value === undefined ? "" : column.kind === "date" ? String(value).slice(0, 10) : String(value));
          setEditing(true);
        }}
      >
        {shown || <span className="text-stone-300">—</span>}
      </button>
    );
  }

  return (
    <input
      autoFocus
      disabled={saving}
      type={column.kind === "date" ? "date" : column.kind === "int" ? "number" : "text"}
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      onBlur={() => void commit()}
      onKeyDown={(event) => {
        if (event.key === "Enter") void commit();
        if (event.key === "Escape") setEditing(false);
      }}
      className="w-full rounded border border-moss bg-white px-1 py-1"
    />
  );
}

export function ReviewPage() {
  const [params, setParams] = useSearchParams();
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [rows, setRows] = useState<ExtractionRow[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(Number(params.get("page") || 1));
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<{ id: number; filename: string; pageNumber: number } | null>(null);
  const status = params.get("status") ?? "";
  const sort = params.get("sort") ?? "upload_date";
  const direction = params.get("direction") ?? "desc";
  const batch = params.get("batch") ?? "";
  const invoice = params.get("invoice") ?? "";

  useEffect(() => {
    const handle = window.setTimeout(() => {
      const next = new URLSearchParams(params);
      if (query) next.set("q", query);
      else next.delete("q");
      if (next.toString() !== params.toString()) setParams(next, { replace: true });
    }, 300);
    return () => window.clearTimeout(handle);
  }, [query]);

  function load() {
    getExtractions({
      q: params.get("q") ?? "",
      status,
      batch_id: batch,
      invoice_id: invoice,
      sort,
      direction,
      page,
      page_size: 25,
    })
      .then((result) => {
        setRows(result.items);
        setTotal(result.total);
      })
      .catch((reason: Error) => setError(reason.message));
  }

  useEffect(() => {
    load();
  }, [params, page, status, sort, direction, batch, invoice]);

  function setParam(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setPage(1);
    setParams(next);
  }

  function toggleSort(key: string) {
    const next = new URLSearchParams(params);
    if (sort === key) next.set("direction", direction === "asc" ? "desc" : "asc");
    else {
      next.set("sort", key);
      next.set("direction", "asc");
    }
    setParams(next);
  }

  async function save(row: ExtractionRow, key: string, value: string | number | null) {
    try {
      await updateExtraction(row.id, { [key]: value });
      load();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save that value.");
      throw reason;
    }
  }

  const pages = Math.max(1, Math.ceil(total / 25));
  const exportQuery = new URLSearchParams();
  if (params.get("q")) exportQuery.set("q", params.get("q") || "");
  if (status) exportQuery.set("status", status);
  if (batch) exportQuery.set("batch_id", batch);
  if (invoice) exportQuery.set("invoice_id", invoice);

  return (
    <div className="px-8 py-7">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Review</p>
          <h1 className="mt-1 font-serif text-4xl">Extracted invoices</h1>
          <p className="mt-2 max-w-3xl text-sm text-stone-600">
            One row is one product. Order and buyer details repeat on each product from the same invoice. Purchase price is the order total, so it also repeats and should not be summed across rows.
          </p>
        </div>
        <button
          type="button"
          onClick={() => download(`/api/export/excel?${exportQuery.toString()}`, "invoice-extract.xlsx").catch((reason: Error) => setError(reason.message))}
          className="inline-flex items-center gap-2 rounded-xl bg-pine px-4 py-2.5 font-semibold text-white"
        >
          <Download size={16} /> Export to Excel
        </button>
      </div>

      <div className="mt-5 flex flex-wrap gap-2 text-xs">
        <span className="rounded-full bg-amber-50 px-2 py-1 text-amber-900 ring-1 ring-amber-200">Amber cell: missing required value or uncertain extraction</span>
        <span className="rounded-full bg-white px-2 py-1 text-stone-500 ring-1 ring-line">Click any value to correct it</span>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-3">
        <label className="relative min-w-64 flex-1">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-stone-400" />
          <input value={query} onChange={(event) => { setPage(1); setQuery(event.target.value); }} placeholder="Search order, buyer, ISBN, item code, file" className="w-full rounded-xl border border-line bg-card py-2.5 pl-9 pr-3" />
        </label>
        <select value={status} onChange={(event) => setParam("status", event.target.value)} className="rounded-xl border border-line bg-card px-3 py-2.5">
          <option value="">All statuses</option>
          <option value="success">Success</option>
          <option value="needs_review">Needs review</option>
          <option value="failed">Failed</option>
        </select>
      </div>
      {error && <p className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}

      <div className="mt-4 overflow-auto rounded-2xl border border-line bg-card">
        <table className="min-w-[2400px] border-separate border-spacing-0 text-left text-sm">
          <thead className="sticky top-0 z-10 bg-stone-50 text-xs uppercase tracking-wide text-stone-500">
            <tr>
              <th className="sticky left-0 z-20 bg-stone-50 px-3 py-3 font-semibold">File</th>
              <th className="px-3 py-3 font-semibold">
                <button type="button" className="inline-flex items-center gap-1" onClick={() => toggleSort("status")}>
                  Status {sort === "status" ? direction === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} /> : null}
                </button>
              </th>
              {COLUMNS.map((column) => (
                <th key={column.key} className="px-3 py-3 font-semibold">
                  <button type="button" className="inline-flex items-center gap-1" onClick={() => toggleSort(column.key)}>
                    {column.label}
                    {sort === column.key ? direction === "asc" ? <ArrowUp size={12} /> : <ArrowDown size={12} /> : null}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 && (
              <tr>
                <td colSpan={COLUMNS.length + 2} className="px-4 py-12 text-center text-stone-500">No extracted rows match these filters.</td>
              </tr>
            )}
            {rows.map((row) => (
              <tr key={row.id} className="border-t border-line align-top">
                <td className="sticky left-0 bg-card px-3 py-2">
                  <button type="button" className="inline-flex max-w-52 items-center gap-2 text-left font-medium text-pine" onClick={() => setPreview({ id: row.invoice_id, filename: row.filename, pageNumber: row.page_number })}>
                    <Eye size={14} />
                    <span className="min-w-0">
                      <span className="block truncate">{row.filename}</span>
                      <span className="block text-xs font-normal text-stone-500">Page {row.page_number}{row.page_count > 1 ? ` of ${row.page_count}` : ""}</span>
                    </span>
                  </button>
                  {row.warnings.length > 0 && <p className="mt-1 max-w-52 text-xs text-amber-800">{row.warnings[0]}</p>}
                  {row.extraction_status === "needs_review" && (
                    <button
                      type="button"
                      className="mt-2 text-xs font-semibold text-moss"
                      onClick={() => approveExtraction(row.id).then(load).catch((reason: Error) => setError(reason.message))}
                    >
                      Approve row
                    </button>
                  )}
                </td>
                <td className="px-3 py-2"><StatusBadge status={row.extraction_status} /></td>
                {COLUMNS.map((column) => {
                  const value = row[column.key as keyof ExtractionRow];
                  const empty = value === null || value === undefined || value === "";
                  const uncertain = row.uncertain_fields.includes(column.key);
                  const highlight = uncertain || (empty && column.required);
                  const source = row.sources[column.key];
                  return (
                    <td
                      key={column.key}
                      title={source ? `Source: ${source}` : empty ? "Not found on the invoice" : undefined}
                      className={`min-w-36 px-2 py-2 ${highlight ? "bg-amber-50" : ""}`}
                    >
                      <Editor column={column} value={value} onSave={(next) => save(row, column.key, next)} />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex items-center justify-between text-sm text-stone-500">
        <span>{total} rows</span>
        <div className="flex gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage((current) => current - 1)} className="rounded-lg border border-line bg-card px-3 py-1.5 disabled:opacity-40">Previous</button>
          <span className="px-2 py-1.5">Page {page} of {pages}</span>
          <button type="button" disabled={page >= pages} onClick={() => setPage((current) => current + 1)} className="rounded-lg border border-line bg-card px-3 py-1.5 disabled:opacity-40">Next</button>
        </div>
      </div>
      {preview && <PdfDrawer invoiceId={preview.id} filename={preview.filename} pageNumber={preview.pageNumber} onClose={() => setPreview(null)} />}
    </div>
  );
}
