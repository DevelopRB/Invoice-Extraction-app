import type {
  AppSettings,
  BatchSummary,
  ExportRecord,
  ExtractionRow,
  Health,
  InvoiceRecord,
  Page,
  Stats,
  UploadResult,
} from "./types";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function apiKey(): string {
  return localStorage.getItem("ide.apiKey") ?? "";
}

export function setApiKey(value: string) {
  if (value.trim()) localStorage.setItem("ide.apiKey", value.trim());
  else localStorage.removeItem("ide.apiKey");
}

function authHeaders(headers: Headers) {
  const key = apiKey();
  if (key) headers.set("X-API-Key", key);
}

async function parseError(response: Response): Promise<string> {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    return "Request failed.";
  } catch {
    return response.statusText || "Request failed.";
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  authHeaders(headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) throw new ApiError(await parseError(response), response.status);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const getHealth = () => request<Health>("/api/health");
export const getStats = () => request<Stats>("/api/stats");
export const getSettings = () => request<AppSettings>("/api/settings");
export const saveSettings = (body: Partial<AppSettings>) =>
  request<AppSettings>("/api/settings", { method: "PUT", body: JSON.stringify(body) });

export function uploadFiles(files: File[], onProgress: (percent: number) => void) {
  return new Promise<UploadResult>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/invoices/upload");
    const key = apiKey();
    if (key) xhr.setRequestHeader("X-API-Key", key);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onload = () => {
      let data: { detail?: string } = {};
      try {
        data = JSON.parse(xhr.responseText || "{}");
      } catch {
        data = {};
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(data as UploadResult);
      else reject(new ApiError(data.detail || "Upload failed.", xhr.status));
    };
    xhr.onerror = () => reject(new ApiError("Upload failed.", 0));
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    xhr.send(body);
  });
}

export const processInvoices = (body: { invoice_ids?: number[]; batch_id?: number }) =>
  request<{ queued: number[]; status: string }>("/api/invoices/process", {
    method: "POST",
    body: JSON.stringify(body),
  });

export const loadSample = () => request<UploadResult>("/api/samples/load", { method: "POST" });

export const getBatch = (id: number) => request<BatchSummary>(`/api/batches/${id}`);

export const getInvoices = (params: Record<string, string | number | undefined>) => {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return request<Page<InvoiceRecord>>(`/api/invoices?${query.toString()}`);
};

export const reprocessInvoice = (id: number) =>
  request<{ queued: number[]; status: string }>(`/api/invoices/${id}/reprocess`, { method: "POST" });

export const deleteInvoice = (id: number) =>
  request<{ deleted: number }>(`/api/invoices/${id}`, { method: "DELETE" });

export const getExtractions = (params: Record<string, string | number | undefined>) => {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  return request<Page<ExtractionRow>>(`/api/extractions?${query.toString()}`);
};

export const updateExtraction = (id: number, body: Record<string, string | number | null>) =>
  request<ExtractionRow>(`/api/extractions/${id}`, { method: "PUT", body: JSON.stringify(body) });

export const approveExtraction = (id: number) =>
  request<ExtractionRow>(`/api/extractions/${id}/approve`, { method: "POST" });

export const getExports = () => request<{ items: ExportRecord[] }>("/api/exports");

export async function download(path: string, fallbackName: string) {
  const headers = new Headers();
  authHeaders(headers);
  const response = await fetch(path, { headers });
  if (!response.ok) throw new ApiError(await parseError(response), response.status);
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="([^"]+)"/);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = match?.[1] || fallbackName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function fetchPdfUrl(invoiceId: number, pageNumber?: number) {
  const headers = new Headers();
  authHeaders(headers);
  const query = pageNumber ? `?page=${pageNumber}` : "";
  const response = await fetch(`/api/invoices/${invoiceId}/file${query}`, { headers });
  if (!response.ok) throw new ApiError(await parseError(response), response.status);
  return URL.createObjectURL(await response.blob());
}
