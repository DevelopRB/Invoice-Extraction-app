export type FieldKind = "text" | "int" | "money" | "date";

export interface ColumnDef {
  key: string;
  label: string;
  kind: FieldKind;
  required: boolean;
}

export const COLUMNS: ColumnDef[] = [
  { key: "order_no", label: "Order no.", kind: "text", required: true },
  { key: "order_qty", label: "Order qty.", kind: "int", required: true },
  { key: "website_name", label: "Website name", kind: "text", required: true },
  { key: "purchase_date", label: "Purchase date", kind: "date", required: true },
  { key: "buyer_name", label: "Buyer name", kind: "text", required: true },
  { key: "buyer_country", label: "Buyer country", kind: "text", required: true },
  { key: "buyer_state", label: "Buyer state", kind: "text", required: false },
  { key: "buyer_city", label: "Buyer city", kind: "text", required: true },
  { key: "buyer_address", label: "Buyer address", kind: "text", required: true },
  { key: "pin_code", label: "Pin code", kind: "text", required: true },
  { key: "currency", label: "Currency", kind: "text", required: true },
  { key: "order_item_id", label: "Order item id", kind: "text", required: false },
  { key: "item_code", label: "Item code", kind: "text", required: true },
  { key: "isbn", label: "ISBN no", kind: "text", required: false },
  { key: "qty", label: "Qty", kind: "int", required: true },
  { key: "item_price", label: "Item price", kind: "money", required: true },
  { key: "shipping_price", label: "Shipping price", kind: "money", required: false },
  { key: "ship_date", label: "Ship date", kind: "date", required: false },
  { key: "delivery_date", label: "Delivery date", kind: "date", required: false },
  { key: "purchase_price", label: "Purchase price", kind: "money", required: true },
  { key: "purchase_currency", label: "Purchase currency", kind: "text", required: true },
];
