// api.ts
// Job of this file: the ONLY place that talks to the backend.
// Every call has a timeout and turns failures into a short, friendly
// message (ApiError.message) that can be shown to the shopkeeper as it is.

import type {
  ChatResponse,
  Customer,
  CustomerDetail,
  Decision,
  OverdueCustomer,
  ReminderRecord,
} from "./types";

// In production the website and the API come from the same server, so
// relative paths like /api/chat work. While developing, the website runs on
// port 3000 and the backend on port 8000, so we use NEXT_PUBLIC_API_URL.
const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

const DEFAULT_TIMEOUT_MS = 20_000;
// The AI can take a while (many model calls for reminders), so chat waits longer
const AI_TIMEOUT_MS = 90_000;

/** An error whose message is safe to show on screen. */
export class ApiError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Pulls the "detail" text out of a FastAPI error body, if there is one. */
async function readErrorDetail(response: Response): Promise<string | null> {
  try {
    const body = await response.json();
    return typeof body?.detail === "string" ? body.detail : null;
  } catch {
    return null;
  }
}

/** Sends a request, waits at most timeoutMs, and returns the JSON answer. */
async function request<T>(path: string, init: RequestInit = {}, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers },
      signal: controller.signal,
    });
    if (!response.ok) {
      const detail = await readErrorDetail(response);
      throw new ApiError(detail ?? "Kuch gadbad ho gayi. Thodi der baad dobara try kijiye.", response.status);
    }
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("Jawab aane mein bahut der lag gayi. Dobara try kijiye.");
    }
    throw new ApiError("Server se connect nahi ho paa raha. Internet check karke dobara try kijiye.");
  } finally {
    clearTimeout(timer);
  }
}

/** Sends one chat message. The reply may include reminders to approve. */
export function sendChat(message: string, threadId: string): Promise<ChatResponse> {
  return request<ChatResponse>(
    "/api/chat",
    { method: "POST", body: JSON.stringify({ message, thread_id: threadId }) },
    AI_TIMEOUT_MS,
  );
}

/** Sends the approve or reject choice for each drafted reminder. */
export function sendDecisions(threadId: string, decisions: Decision[]): Promise<ChatResponse> {
  return request<ChatResponse>(
    "/api/reminders/decision",
    { method: "POST", body: JSON.stringify({ thread_id: threadId, decisions }) },
    AI_TIMEOUT_MS,
  );
}

export function getCustomers(): Promise<Customer[]> {
  return request<Customer[]>("/api/customers");
}

export function getCustomer(name: string): Promise<CustomerDetail> {
  return request<CustomerDetail>(`/api/customers/${encodeURIComponent(name)}`);
}

export function getTopDues(limit = 5): Promise<Customer[]> {
  return request<Customer[]>(`/api/dues/top?limit=${limit}`);
}

export function getOverdue(): Promise<OverdueCustomer[]> {
  return request<OverdueCustomer[]>("/api/overdue");
}

export function getReminders(): Promise<ReminderRecord[]> {
  return request<ReminderRecord[]>("/api/reminders");
}

export function updatePhone(customerId: number, phone: string): Promise<{ id: number; phone: string }> {
  return request(`/api/customers/${customerId}/phone`, {
    method: "PUT",
    body: JSON.stringify({ phone }),
  });
}

/** Turns any caught error into text for the screen. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : "Kuch gadbad ho gayi. Dobara try kijiye.";
}
