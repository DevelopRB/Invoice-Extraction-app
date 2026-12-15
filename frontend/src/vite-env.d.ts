/// <reference types="vite/client" />

interface InvoiceDesk {
  getInfo: () => Promise<{ version: string; packaged: boolean; logDirectory: string }>;
  checkForUpdates: () => Promise<{ status: string; version: string; message: string }>;
  openLogs: () => Promise<{ ok: boolean; message: string }>;
  reportError: (details: { message: string; stack?: string; source?: string }) => void;
}

interface Window {
  invoiceDesk?: InvoiceDesk;
}
