import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { fetchPdfUrl } from "../api";

export function PdfDrawer({
  invoiceId,
  filename,
  pageNumber,
  onClose,
}: {
  invoiceId: number;
  filename: string;
  pageNumber?: number;
  onClose: () => void;
}) {
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let objectUrl = "";
    fetchPdfUrl(invoiceId, pageNumber)
      .then((next) => {
        objectUrl = next;
        if (active) setUrl(next);
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message);
      });
    return () => {
      active = false;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [invoiceId, pageNumber]);

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-ink/40">
      <button className="h-full flex-1 cursor-default" aria-label="Close preview" onClick={onClose} />
      <aside className="flex h-full w-full max-w-3xl flex-col bg-card shadow-xl">
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-stone-500">Original invoice</p>
            <h2 className="mt-1 text-lg font-semibold">{filename}</h2>
            {pageNumber ? <p className="text-sm text-stone-500">Page {pageNumber}</p> : null}
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-2 text-stone-500 hover:bg-stone-100" aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="min-h-0 flex-1 bg-stone-100">
          {error && <p className="p-6 text-sm text-rose-700">{error}</p>}
          {!error && !url && <p className="p-6 text-sm text-stone-500">Opening PDF…</p>}
          {url && <iframe title={filename} src={url} className="h-full w-full border-0" />}
        </div>
      </aside>
    </div>
  );
}
