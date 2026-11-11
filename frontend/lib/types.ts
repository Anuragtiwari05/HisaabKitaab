// types.ts
// Job of this file: describe the shape of the data the backend sends,
// so TypeScript can warn us if we use a field that does not exist.

export type ReminderStatus = "drafted" | "approved" | "rejected" | "sent" | "failed";

/** One customer with the balance calculated by the backend. */
export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  address: string | null;
  /** Rupees owed. Positive means the customer owes money, negative means advance. */
  balance: number;
  last_payment: string | null;
  first_credit: string | null;
}

/** A customer who has not paid for a long time. */
export interface OverdueCustomer extends Customer {
  days_overdue: number | null;
}

/** One line of a customer's history, with the balance right after it. */
export interface Transaction {
  type: "credit" | "payment";
  amount: number;
  items: string | null;
  created_at: string;
  balance_after: number;
}

export interface CustomerTotals {
  total_credit: number;
  total_payment: number;
  balance: number;
  entries: number;
  first_entry: string | null;
  last_entry: string | null;
}

/** One day of a customer's udhaar and payments (only days that had entries). */
export interface CustomerDay {
  date: string;
  credit: number;
  payment: number;
  balance: number;
}

export interface CustomerDetail {
  summary: Customer;
  totals: CustomerTotals;
  daily: CustomerDay[];
  history: Transaction[];
}

/** One day of the shop's udhaar for the dashboard charts. */
export interface DailyPoint {
  date: string;
  credit: number;
  payment: number;
  /** Total udhaar outstanding at the end of that day. */
  outstanding: number;
}

/** A saved reminder (history page). */
export interface ReminderRecord {
  id: number;
  customer_id: number;
  customer_name: string;
  message: string;
  status: ReminderStatus;
  created_at: string;
  sent_at: string | null;
}

/** A drafted reminder waiting for the shopkeeper's approval. */
export interface ApprovalReminder {
  reminder_id: number;
  customer_name: string;
  amount: number;
  days_overdue: number | null;
  message: string;
}

export interface Approval {
  type: "approval";
  reminders: ApprovalReminder[];
}

/** What happened to one reminder after the shopkeeper decided. */
export interface SendResult {
  reminder_id: number;
  customer_name: string;
  status: "sent" | "failed" | "approved" | "rejected";
  detail: string;
  /** A wa.me link the shopkeeper can tap to send by hand. */
  link: string | null;
}

/** Answer of POST /api/chat and POST /api/reminders/decision. */
export interface ChatResponse {
  reply: string;
  approval: Approval | null;
  sent_results: SendResult[];
}

export interface Decision {
  reminder_id: number;
  approved: boolean;
}

/** One row of a bill: everything bought on one day. */
export interface BillPurchase {
  date: string;
  /** Items bought that day, comma separated (empty if only amounts were written). */
  items: string;
  total: number;
}

export interface BillPayment {
  date: string;
  amount: number;
}

/** A customer's bill, calculated by the backend from the transactions. */
export interface Bill {
  shop: { name: string; address: string | null; phone: string | null };
  customer: { id: number; name: string; phone: string | null; address: string | null };
  bill_number: string;
  bill_date: string;
  range: { start: string; end: string; all_time: boolean };
  previous_balance: number;
  purchases: BillPurchase[];
  payments: BillPayment[];
  summary: {
    previous_balance: number;
    total_purchases: number;
    total_paid: number;
    balance_due: number;
  };
}

/** The answer to a voice note: the usual chat answer plus what was heard. */
export interface VoiceResponse extends ChatResponse {
  transcript: string;
  /** Which service wrote the text: "sarvam" or "gemini". */
  provider: string;
}

// ======================================================================
// The online shop
// ======================================================================

/** One product as the customer shop sees it. */
export interface ShopProduct {
  id: number;
  name: string;
  /** For example "1 kg" or "1 pack". */
  unit: string;
  /** Whole rupees for ONE unit. */
  price: number;
  is_available: boolean;
  /** Extra Hinglish search words, for example "chawal chaval" for rice. */
  keywords: string;
}

export interface ShopCategory {
  id: number;
  name: string;
  emoji: string;
  products: ShopProduct[];
}

/** Answer of GET /api/shop/catalogue. */
export interface ShopCatalogue {
  shop: { name: string };
  categories: ShopCategory[];
}

/** What the customer typed in the checkout form. */
export interface CheckoutDetails {
  name: string;
  phone: string;
  address: string;
  landmark: string;
  note: string;
}

/** One line of the order request. expected_price is what the customer saw. */
export interface OrderLineRequest {
  product_id: number;
  quantity: number;
  expected_price: number;
}

/** What changed in the cart since the customer added it. */
export interface CartChange {
  product_id: number;
  name: string;
  reason: "removed" | "unavailable" | "price_changed";
  old_price: number | null;
  new_price: number | null;
}

export interface PlacedOrderItem {
  product_id: number;
  product_name: string;
  unit: string;
  price: number;
  quantity: number;
  line_total: number;
}

/** A saved order, as returned by POST /api/orders. */
export interface PlacedOrder {
  order_id: number;
  total: number;
  items: PlacedOrderItem[];
  whatsapp_url: string;
}

/** The possible answers of placing an order (none of them is thrown as an error). */
export type PlaceOrderResult =
  | { kind: "ok"; order: PlacedOrder }
  | { kind: "changed"; changes: CartChange[] }
  | { kind: "invalid"; field: string | null; message: string }
  | { kind: "limited" };

// ----- shopkeeper side -----

export interface AdminProduct {
  id: number;
  category_id: number;
  name: string;
  price: number;
  unit: string;
  is_available: boolean;
  keywords: string;
}

export interface AdminCategory {
  id: number;
  name: string;
  emoji: string;
  sort_order: number;
  products: AdminProduct[];
}

export type OrderStatus = "new" | "confirmed" | "delivered" | "cancelled";

/** One row of the orders list. */
export interface OrderRow {
  id: number;
  customer_name: string;
  /** Stored as 91XXXXXXXXXX. */
  customer_phone: string;
  address: string;
  landmark: string | null;
  note: string | null;
  total: number;
  status: OrderStatus;
  created_at: string;
  /** Set when the order was added to the khata. */
  khata_added_at: string | null;
  khata_transaction_id: number | null;
  /** Total quantity of all items. */
  item_count: number;
}

export interface OrderItemRow {
  product_id: number | null;
  product_name: string;
  unit: string;
  price: number;
  quantity: number;
  line_total: number;
}

export type OrderDetail = Omit<OrderRow, "item_count"> & { items: OrderItemRow[] };

export type OrderCounts = Record<OrderStatus, number>;

export interface KhataResult {
  customer_id: number;
  customer_name: string;
  transaction_id: number;
  amount: number;
  new_customer: boolean;
}
