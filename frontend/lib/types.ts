// types.ts
// Job of this file: describe the shape of the data the backend sends,
// so TypeScript can warn us if we use a field that does not exist.

export type ReminderStatus = "drafted" | "approved" | "rejected" | "sent" | "failed";

/** One customer with the balance calculated by the backend. */
export interface Customer {
  id: number;
  name: string;
  phone: string | null;
  /** Rupees owed. Positive means the customer owes money, negative means advance. */
  balance: number;
  last_payment: string | null;
  first_credit: string | null;
}

/** A customer who has not paid for a long time. */
export interface OverdueCustomer extends Customer {
  days_overdue: number | null;
}

/** One line of a customer's history. */
export interface Transaction {
  type: "credit" | "payment";
  amount: number;
  items: string | null;
  created_at: string;
}

export interface CustomerDetail {
  summary: Customer;
  history: Transaction[];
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
