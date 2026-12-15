export type FieldKind = "text" | "int" | "money" | "date";

export interface ColumnDef {
  key: string;
  label: string;
  kind: FieldKind;
  required: boolean;
}

export const COLUMNS: ColumnDef[] = [
  { key: "order_no", label: "OrderID", kind: "text", required: false },
  { key: "order_qty", label: "OrderQty", kind: "int", required: false },
  { key: "website_name", label: "WebSiteName", kind: "text", required: false },
  { key: "purchase_date", label: "PurchaseDate", kind: "date", required: false },
  { key: "currency", label: "Currency", kind: "text", required: false },
  { key: "buyer_name", label: "BuyerName", kind: "text", required: false },
  { key: "buyer_email", label: "BuyerEmailID", kind: "text", required: false },
  { key: "buyer_phone", label: "BuyerPhoneNo", kind: "text", required: false },
  { key: "buyer_address1", label: "BuyerAddress1", kind: "text", required: false },
  { key: "buyer_address2", label: "BuyerAddress2", kind: "text", required: false },
  { key: "buyer_address3", label: "BuyerAddress3", kind: "text", required: false },
  { key: "buyer_city", label: "BuyerCity", kind: "text", required: false },
  { key: "buyer_state", label: "BuyerState", kind: "text", required: false },
  { key: "pin_code", label: "BuyerPostalCode", kind: "text", required: false },
  { key: "buyer_country", label: "BuyerCountry", kind: "text", required: false },
  { key: "recipient_name", label: "RecipientName", kind: "text", required: false },
  { key: "recipient_address1", label: "RecipientAddress1", kind: "text", required: false },
  { key: "recipient_address2", label: "RecipientAddress2", kind: "text", required: false },
  { key: "recipient_address3", label: "RecipientAddress3", kind: "text", required: false },
  { key: "recipient_email", label: "RecipientEmailID", kind: "text", required: false },
  { key: "recipient_pin_code", label: "RecipientPinCode", kind: "text", required: false },
  { key: "recipient_phone", label: "RecipientPhoneNo", kind: "text", required: false },
  { key: "recipient_country", label: "RecipientCountry", kind: "text", required: false },
  { key: "recipient_state", label: "RecipientState", kind: "text", required: false },
  { key: "recipient_city", label: "RecipientCity", kind: "text", required: false },
  { key: "item_code", label: "ItemCode", kind: "text", required: false },
  { key: "order_item_id", label: "OrderItemID", kind: "text", required: false },
  { key: "isbn", label: "ISBNNo", kind: "text", required: false },
  { key: "item_price", label: "ItemPrice", kind: "money", required: false },
  { key: "author", label: "Author", kind: "text", required: false },
  { key: "title", label: "Title", kind: "text", required: false },
  { key: "shipping_price", label: "ShippingPrice", kind: "money", required: false },
  { key: "customer_remarks", label: "CustomerRemarks", kind: "text", required: false },
  { key: "field1", label: "Field1", kind: "text", required: false },
  { key: "field2", label: "Field2", kind: "text", required: false },
  { key: "field3", label: "Field3", kind: "text", required: false },
  { key: "field4", label: "Field4", kind: "text", required: false },
  { key: "vat_type", label: "VatType", kind: "text", required: false },
  { key: "vat_no", label: "VatNo", kind: "text", required: false },
  { key: "ship_date", label: "ShipDate", kind: "date", required: false },
  { key: "delivery_date", label: "DeliveryDate", kind: "date", required: false },
];
