import { Download, FileText, Loader2, Trash2, UploadCloud } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ApiError, download, getBatch, loadSample, processInvoices, uploadFiles } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { formatBytes } from "../format";
import type { BatchSummary, PageRecord } from "../types";

function MissingNotice({ pages }: { pages: PageRecord[] }) {
  const gaps = pages.filter((page) => (page.missing_fields?.length ?? 0) > 0 && page.extraction_status !== "failed");
  if (!gaps.length) return null;
  return (
    <div className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-4 text-sm text-amber-950">
      <p className="font-medium">Extraction completed successfully. Some values were not found in the uploaded invoices.</p>
      <p className="mt-1 text-amber-900">You can download the Excel file now. Nothing else is required.</p>
      <table className="mt-3 w-full text-left">
        <thead>
          <tr className="text-xs uppercase tracking-wide text-amber-800">
            <th className="py-1 pr-3 font-semibold">Invoice</th>
            <th className="py-1 pr-3 font-semibold">Page</th>
            <th className="py-1 font-semibold">Missing fields</th>
          </tr>
        </thead>
        <tbody>
          {gaps.map((page) => (
            <tr key={page.id} className="border-t border-amber-200">
              <td className="py-2 pr-3">{page.filename}</td>
              <td className="py-2 pr-3">{page.page_number}</td>
              <td className="py-2">{page.missing_fields?.join(", ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

interface LocalFile {
  id: string;
  file: File;
}

export function UploadPage() {
  const [files, setFiles] = useState<LocalFile[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [batch, setBatch] = useState<BatchSummary | null>(null);

  const totalSize = useMemo(() => files.reduce((sum, item) => sum + item.file.size, 0), [files]);

  useEffect(() => {
    if (!batch || batch.status !== "processing") return;
    const timer = window.setInterval(() => {
      getBatch(batch.id)
        .then(setBatch)
        .catch((reason: Error) => setError(reason.message));
    }, 1500);
    return () => window.clearInterval(timer);
  }, [batch]);

  function addFiles(list: FileList | File[]) {
    const next: LocalFile[] = [];
    Array.from(list).forEach((file) => {
      const pdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
      if (!pdf) {
        setError(`${file.name} was skipped. Only PDF files are accepted.`);
        return;
      }
      next.push({ id: `${file.name}-${file.size}-${file.lastModified}`, file });
    });
    setFiles((current) => {
      const seen = new Set(current.map((item) => item.id));
      return [...current, ...next.filter((item) => !seen.has(item.id))];
    });
  }

  async function processSelected() {
    if (!files.length) return;
    setBusy(true);
    setError("");
    setMessage("");
    setProgress(0);
    try {
      const uploaded = await uploadFiles(files.map((item) => item.file), setProgress);
      const fresh = uploaded.invoices.filter((item) => !item.duplicate);
      const duplicateCount = uploaded.invoices.length - fresh.length;
      if (uploaded.rejected.length) {
        setError(uploaded.rejected.map((item) => `${item.filename}: ${item.reason}`).join(" "));
      }
      if (!fresh.length) {
        setMessage(duplicateCount ? "Every selected file was already uploaded, so nothing new was processed." : "Nothing was uploaded.");
        setBatch(null);
        return;
      }
      if (!uploaded.batch_id) return;
      await processInvoices({ batch_id: uploaded.batch_id });
      const snapshot = await getBatch(uploaded.batch_id);
      setBatch(snapshot);
      setFiles([]);
      setMessage(
        duplicateCount
          ? `Processing ${fresh.length} new file${fresh.length === 1 ? "" : "s"}. ${duplicateCount} duplicate${duplicateCount === 1 ? " was" : "s were"} skipped.`
          : `Processing ${fresh.length} file${fresh.length === 1 ? "" : "s"}.`,
      );
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Upload failed.");
    } finally {
      setBusy(false);
      setProgress(null);
    }
  }

  async function useSample() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await loadSample();
      if (result.batch_id) {
        setBatch(await getBatch(result.batch_id));
        setMessage("Sample invoice queued.");
      } else {
        setMessage(result.invoices[0]?.message || "The sample invoice is already in history.");
      }
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Could not load the sample.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="px-8 py-7">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Intake</p>
      <h1 className="mt-1 font-serif text-4xl">Upload invoices</h1>
      <p className="mt-2 max-w-2xl text-sm text-stone-600">
        Add one or many PDFs. Each page is extracted as its own invoice, and a bad page does not stop the rest of the file.
      </p>

      <div
        className={`mt-6 rounded-3xl border-2 border-dashed px-6 py-12 text-center ${dragOver ? "border-moss bg-emerald-50/60" : "border-line bg-card"}`}
        onDragOver={(event) => {
          event.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragOver(false);
          addFiles(event.dataTransfer.files);
        }}
      >
        <UploadCloud className="mx-auto text-pine" size={32} />
        <p className="mt-3 text-lg font-semibold">Drop PDF invoices here</p>
        <p className="mt-1 text-sm text-stone-500">or choose files from this computer</p>
        <label className="mt-5 inline-flex cursor-pointer rounded-xl bg-pine px-4 py-2.5 text-sm font-semibold text-white">
          Select PDFs
          <input
            type="file"
            accept="application/pdf,.pdf"
            multiple
            className="hidden"
            onChange={(event) => {
              if (event.target.files) addFiles(event.target.files);
              event.target.value = "";
            }}
          />
        </label>
      </div>

      {files.length > 0 && (
        <div className="mt-5 rounded-2xl border border-line bg-card">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <p className="text-sm font-medium">{files.length} selected · {formatBytes(totalSize)}</p>
            <button type="button" onClick={() => setFiles([])} className="text-sm text-stone-500">Clear all</button>
          </div>
          <ul className="divide-y divide-line">
            {files.map((item) => (
              <li key={item.id} className="flex items-center gap-3 px-4 py-3">
                <FileText size={18} className="text-pine" />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{item.file.name}</p>
                  <p className="text-sm text-stone-500">{formatBytes(item.file.size)}</p>
                </div>
                <button
                  type="button"
                  aria-label={`Remove ${item.file.name}`}
                  onClick={() => setFiles((current) => current.filter((entry) => entry.id !== item.id))}
                  className="rounded-lg p-2 text-stone-500 hover:bg-stone-100"
                >
                  <Trash2 size={16} />
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      {progress !== null && (
        <div className="mt-4">
          <div className="mb-1 flex justify-between text-sm text-stone-500">
            <span>Uploading</span>
            <span className="tabular">{progress}%</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-stone-200">
            <div className="h-full bg-moss" style={{ width: `${progress}%` }} />
          </div>
        </div>
      )}

      {batch && batch.status !== "processing" && <MissingNotice pages={batch.pages ?? []} />}
      {message && <p className="mt-4 rounded-xl bg-emerald-50 px-4 py-3 text-sm text-emerald-900">{message}</p>}
      {error && <p className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-800">{error}</p>}

      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="button"
          disabled={!files.length || busy}
          onClick={processSelected}
          className="inline-flex items-center gap-2 rounded-xl bg-pine px-4 py-2.5 font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? <Loader2 size={16} className="animate-spin" /> : null}
          Process invoices
        </button>
        <button type="button" disabled={busy} onClick={useSample} className="rounded-xl border border-line bg-card px-4 py-2.5 font-semibold disabled:opacity-50">
          Use sample invoice
        </button>
        {batch && batch.status !== "processing" && (
          <>
            <Link to={`/review?batch=${batch.id}`} className="rounded-xl border border-line bg-card px-4 py-2.5 font-semibold">
              Review extracted data
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                download(`/api/export/excel?batch_id=${batch.id}`, "invoice-extract.xlsx").catch((reason: Error) =>
                  setError(reason.message),
                )
              }
              className="inline-flex items-center gap-2 rounded-xl bg-pine px-4 py-2.5 font-semibold text-white disabled:opacity-50"
            >
              <Download size={16} />
              Download Excel
            </button>
          </>
        )}
      </div>

      {batch && (
        <div className="mt-6 rounded-2xl border border-line bg-card p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-semibold">Batch {batch.id}</h2>
              <p className="text-sm text-stone-500">
                {batch.pages_done} of {batch.page_count} pages processed
                {batch.file_count ? ` · ${batch.file_count} file${batch.file_count === 1 ? "" : "s"}` : ""}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {batch.status !== "processing" && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    download(`/api/export/excel?batch_id=${batch.id}`, "invoice-extract.xlsx").catch((reason: Error) =>
                      setError(reason.message),
                    )
                  }
                  className="inline-flex items-center gap-2 rounded-xl bg-pine px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                >
                  <Download size={15} />
                  Download Excel
                </button>
              )}
              <StatusBadge status={batch.status} />
            </div>
          </div>
          <div className="mt-3 h-2 overflow-hidden rounded-full bg-stone-200">
            <div
              className="h-full bg-moss transition-all"
              style={{ width: `${batch.page_count ? Math.round((batch.pages_done / batch.page_count) * 100) : 0}%` }}
            />
          </div>
          <ul className="mt-4 divide-y divide-line">
            {(batch.pages ?? []).map((page) => (
              <li key={page.id} className="flex items-center justify-between gap-3 py-3">
                <div>
                  <p className="font-medium">{page.filename}</p>
                  <p className="text-sm text-stone-500">
                    Page {page.page_number} of {page.page_count}
                    {page.order_no ? ` · ${page.order_no}` : ""}
                    {page.error_message ? ` · ${page.error_message}` : page.total_items ? ` · ${page.total_items} item${page.total_items === 1 ? "" : "s"}` : ""}
                  </p>
                </div>
                <StatusBadge status={page.processing_status === "processing" || page.processing_status === "pending" ? page.processing_status : page.extraction_status} />
              </li>
            ))}
            {(batch.pages ?? []).length === 0 &&
              (batch.invoices ?? []).map((invoice) => (
                <li key={invoice.id} className="flex items-center justify-between gap-3 py-3">
                  <div>
                    <p className="font-medium">{invoice.filename}</p>
                    <p className="text-sm text-stone-500">{invoice.error_message || "Waiting to read pages"}</p>
                  </div>
                  <StatusBadge status={invoice.processing_status} />
                </li>
              ))}
          </ul>
        </div>
      )}
    </div>
  );
}
