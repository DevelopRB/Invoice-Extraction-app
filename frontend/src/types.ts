export interface Health {
  status: string;
  database: string;
  ocr: "available" | "unavailable";
  auth_required: boolean;
  version: string;
}

export interface InvoiceBrief {
  id: number;
  filename: string;
  size: number;
  duplicate: boolean;
  message: string;
  processing_status: string;
  extraction_status: string;
  batch_id: number | null;
}

export interface UploadResult {
  batch_id: number | null;
  invoices: InvoiceBrief[];
  rejected: { filename: string; reason: string }[];
  status?: string;
}

export interface PageRecord {
  id: number;
  invoice_id: number;
  filename: string;
  page_number: number;
  page_count: number;
  processing_status: string;
  extraction_status: string;
  error_message: string | null;
  order_no: string;
  buyer_name?: string;
  total_items: number;
  is_duplicate: boolean;
  missing_fields?: string[];
}

export interface InvoiceRecord {
  id: number;
  batch_id: number | null;
  filename: string;
  file_size: number;
  upload_date: string;
  processed_at: string | null;
  processing_status: string;
  extraction_status: string;
  total_items: number;
  error_message: string | null;
  text_source: string;
  page_count: number;
  is_duplicate: boolean;
  duplicate_of_id: number | null;
  order_no: string;
  buyer_name: string;
  warnings: string[];
  pages: PageRecord[];
}

export interface BatchSummary {
  id: number;
  created_at: string;
  status: string;
  file_count: number;
  page_count: number;
  pages_done: number;
  success_count: number;
  failed_count: number;
  review_count: number;
  pending_count: number;
  pages?: PageRecord[];
  invoices?: {
    id: number;
    filename: string;
    processing_status: string;
    extraction_status: string;
    error_message: string | null;
    total_items: number;
  }[];
}

export interface ExtractionRow {
  id: number;
  invoice_id: number;
  order_id: number;
  batch_id: number | null;
  filename: string;
  page_number: number;
  page_count: number;
  page_id: number;
  extraction_status: string;
  processing_status: string;
  is_duplicate: boolean;
  duplicate_of_id: number | null;
  error_message: string | null;
  warnings: string[];
  uncertain_fields: string[];
  missing_fields: string[];
  sources: Record<string, string>;
  manually_edited: boolean;
  order_no: string;
  order_qty: number | null;
  website_name: string;
  purchase_date: string | null;
  buyer_name: string;
  buyer_country: string;
  buyer_state: string;
  buyer_city: string;
  buyer_address: string;
  pin_code: string;
  currency: string;
  order_item_id: string;
  item_code: string;
  isbn: string;
  qty: number | null;
  item_price: number | null;
  shipping_price: number | null;
  ship_date: string | null;
  delivery_date: string | null;
  purchase_price: number | null;
  purchase_currency: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface Stats {
  total_processed: number;
  successful: number;
  failed: number;
  needs_review: number;
  pending: number;
  success_rate: number;
  average_items: number;
  sources: Record<string, number>;
  recent: {
    id: number;
    filename: string;
    page_number?: number;
    page_count?: number;
    extraction_status: string;
    processing_status: string;
    total_items: number;
    upload_date: string;
    processed_at: string | null;
    order_no: string;
  }[];
  batches: BatchSummary[];
}

export interface AppSettings {
  day_first: boolean;
  ocr_enabled: boolean;
  extra_order_total_labels: string[];
  extra_ship_date_labels: string[];
  extra_purchase_date_labels: string[];
  extra_website_labels: string[];
  auth_required: boolean;
  max_upload_mb: number;
  max_files: number;
  ocr_available: boolean;
}

export interface ExportRecord {
  id: number;
  filename: string;
  created_at: string;
  row_count: number;
  batch_id: number | null;
}
