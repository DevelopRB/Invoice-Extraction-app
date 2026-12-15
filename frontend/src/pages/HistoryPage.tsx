import { Download, Eye, RefreshCw, Search, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { deleteInvoice, download, getExports, getInvoices, reprocessInvoice } from "../api";
import { PdfDrawer } from "../components/PdfDrawer";
import { StatusBadge } from "../components/StatusBadge";
import { formatBytes, formatWhen } from "../format";
import type { ExportRecord, InvoiceRecord } from "../types";

export function HistoryPage() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const [query, setQuery] = useState(params.get("q") ?? "");
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<InvoiceRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [exportsList, setExportsList] = useState<ExportRecord[]>([]);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<{ id: number; filename: string; pageNumber: number } | null>(null);
  const [pendingDelete, setPendingDelete] = useState<number | null>(null);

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
    getInvoices({ q: params.get("q") ?? "", status, page, page_size: 20 })
      .then((result) => {
        setRows(result.items);
        setTotal(result.total);
      })
      .catch((reason: Error) => setError(reason.message));
    getExports()
      .then((result) => setExportsList(result.items))
      .catch(() => setExportsList([]));
  }

  useEffect(() => {
    load();
  }, [params, page, status]);

  const pages = Math.max(1, Math.ceil(total / 20));

  return (
    <div className="px-8 py-7">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Records</p>
      <h1 className="mt-1 font-serif text-4xl">Extraction history</h1>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <label className="relative min-w-64 flex-1">
          <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-stone-400" />
          <input
            value={query}
            onChange={(event) => {
              setPage(1);
              setQuery(event.target.value);
            }}
            placeholder="Search filename, order number, buyer, website"
            className="w-full rounded-xl border border-line bg-card py-2.5 pl-9 pr-3"
          />
        </label>
        <select
          value={status}
          onChange={(event) => {
            const next = new URLSearchParams(params);
            if (event.target.value) next.set("status", event.target.value);
            else next.delete("status");
            setPage(1);
            setParams(next);
          }}
          className="rounded-xl border border-line bg-card px-3 py-2.5"
        >
          <option value="">All statuses</option>
          <option value="success">Success</option>
          <option value="completed_with_warnings">Completed with warnings</option>
          <option value="failed">Failed</option>
          <option value="no_invoice">No invoice</option>
          <option value="pending">Pending</option>
        </select>
      </div>
      {error && <p className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}
      <div className="mt-4 overflow-hidden rounded-2xl border border-line bg-card">
        <table className="w-full text-left text-sm">
          <thead className="bg-stone-50 text-xs uppercase tracking-wide text-stone-500">
            <tr>
              <th className="px-4 py-3 font-semibold">File</th>
              <th className="px-4 py-3 font-semibold">Pages</th>
              <th className="px-4 py-3 font-semibold">Uploaded</th>
              <th className="px-4 py-3 font-semibold">Status</th>
              <th className="px-4 py-3 font-semibold">Items</th>
              <th className="px-4 py-3 font-semibold">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-10 text-center text-stone-500">No invoices match this search.</td>
              </tr>
            )}
            {rows.map((invoice) => (
              <tr key={invoice.id}>
                <td className="px-4 py-3">
                  <p className="font-medium">{invoice.filename}</p>
                  <p className="text-stone-500">{formatBytes(invoice.file_size)} · {invoice.page_count || invoice.pages?.length || 0} page{(invoice.page_count || invoice.pages?.length) === 1 ? "" : "s"}</p>
                </td>
                <td className="px-4 py-3">
                  {(invoice.pages ?? []).length === 0 && <p className="text-stone-500">Pages not read yet</p>}
                  <ul className="space-y-2">
                    {(invoice.pages ?? []).map((page) => (
                      <li key={page.id} className="flex flex-wrap items-center gap-2">
                        <span>Page {page.page_number}</span>
                        <span className="text-stone-500">{page.order_no || "No order number"}</span>
                        <StatusBadge status={page.processing_status === "processing" || page.processing_status === "pending" ? page.processing_status : page.extraction_status} />
                        {page.is_duplicate && <span className="text-xs text-amber-800">Possible duplicate</span>}
                        <button type="button" className="rounded-lg p-1 text-stone-500 hover:bg-stone-100" aria-label={`Preview page ${page.page_number}`} onClick={() => setPreview({ id: invoice.id, filename: invoice.filename, pageNumber: page.page_number })}>
                          <Eye size={14} />
                        </button>
                        {page.error_message && <p className="w-full text-xs text-rose-700">{page.error_message}</p>}
                      </li>
                    ))}
                  </ul>
                </td>
                <td className="px-4 py-3 text-stone-600">{formatWhen(invoice.upload_date)}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={invoice.processing_status === "processing" || invoice.processing_status === "pending" ? invoice.processing_status : invoice.extraction_status} />
                </td>
                <td className="tabular px-4 py-3">{invoice.total_items}</td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    <Link to={`/review?invoice=${invoice.id}`} className="rounded-lg px-2 py-1 text-moss hover:bg-stone-100">Review</Link>
                    <button type="button" className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100" aria-label="Preview PDF" onClick={() => setPreview({ id: invoice.id, filename: invoice.filename, pageNumber: invoice.pages?.[0]?.page_number || 1 })}>
                      <Eye size={16} />
                    </button>
                    <button
                      type="button"
                      className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100"
                      aria-label="Reprocess"
                      onClick={() => {
                        reprocessInvoice(invoice.id).then(load).catch((reason: Error) => setError(reason.message));
                      }}
                    >
                      <RefreshCw size={16} />
                    </button>
                    {pendingDelete === invoice.id ? (
                      <button
                        type="button"
                        className="rounded-lg px-2 py-1 text-rose-700 hover:bg-rose-50"
                        onClick={() => {
                          deleteInvoice(invoice.id).then(() => {
                            setPendingDelete(null);
                            load();
                          }).catch((reason: Error) => setError(reason.message));
                        }}
                      >
                        Confirm delete
                      </button>
                    ) : (
                      <button type="button" className="rounded-lg p-1.5 text-stone-500 hover:bg-stone-100" aria-label="Delete" onClick={() => setPendingDelete(invoice.id)}>
                        <Trash2 size={16} />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-3 flex items-center justify-between text-sm text-stone-500">
        <span>{total} invoices</span>
        <div className="flex gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage((current) => current - 1)} className="rounded-lg border border-line bg-card px-3 py-1.5 disabled:opacity-40">Previous</button>
          <span className="px-2 py-1.5">Page {page} of {pages}</span>
          <button type="button" disabled={page >= pages} onClick={() => setPage((current) => current + 1)} className="rounded-lg border border-line bg-card px-3 py-1.5 disabled:opacity-40">Next</button>
        </div>
      </div>

      <section className="mt-8">
        <h2 className="text-lg font-semibold">Previous Excel files</h2>
        <div className="mt-3 divide-y divide-line rounded-2xl border border-line bg-card">
          {exportsList.length === 0 && <p className="px-4 py-6 text-sm text-stone-500">No Excel files have been generated yet.</p>}
          {exportsList.map((item) => (
            <div key={item.id} className="flex items-center justify-between px-4 py-3">
              <div>
                <p className="font-medium">{item.filename}</p>
                <p className="text-sm text-stone-500">{item.row_count} rows · {formatWhen(item.created_at)}</p>
              </div>
              <button type="button" className="inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-moss hover:bg-stone-100" onClick={() => download(`/api/exports/${item.id}`, item.filename).catch((reason: Error) => setError(reason.message))}>
                <Download size={16} /> Download
              </button>
            </div>
          ))}
        </div>
      </section>
      {preview && <PdfDrawer invoiceId={preview.id} filename={preview.filename} pageNumber={preview.pageNumber} onClose={() => setPreview(null)} />}
    </div>
  );
}
