// api.ts
// Job of this file: the ONLY place that talks to the backend.
// Every call has a timeout. A failure becomes an ApiError with a short
// `code`; the screen turns that code into a message in the chosen language.

import type { Key } from "./i18n";
import type {
  Bill,
  ChatResponse,
  Customer,
  CustomerDetail,
  DailyPoint,
  Decision,
  OverdueCustomer,
  ReminderRecord,
  VoiceResponse,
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

/** What went wrong, in a few words. */
export type ErrorCode =
  | "network"
  | "timeout"
  | "busy"
  | "server"
  | "notFound"
  | "conflict"
  | "noSpeech"
  | "tooShort"
  | "tooLarge"
  | "badAudio"
  | "voiceUnavailable";

/** An error that the screen can show in the shopkeeper's language. */
export class ApiError extends Error {
  code: ErrorCode;
  /** The text the backend sent (English). Only the invalid phone case uses it. */
  detail: string | null;

  constructor(code: ErrorCode, detail: string | null = null) {
    super(code);
    this.name = "ApiError";
    this.code = code;
    this.detail = detail;
  }
}

/** Picks the error code that fits an HTTP status. */
function codeForStatus(status: number): ErrorCode {
  if (status === 429) return "busy";
  if (status === 404) return "notFound";
  if (status === 409) return "conflict";
  return "server";
}

/** The error code for a failed voice upload (the backend uses these statuses for voice problems). */
function voiceCodeForStatus(status: number): ErrorCode {
  const codes: Record<number, ErrorCode> = {
    400: "tooShort",
    413: "tooLarge",
    415: "badAudio",
    422: "noSpeech",
    429: "busy",
    503: "voiceUnavailable",
  };
  return codes[status] ?? "server";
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
      throw new ApiError(codeForStatus(response.status), await readErrorDetail(response));
    }
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") throw new ApiError("timeout");
    throw new ApiError("network");
  } finally {
    clearTimeout(timer);
  }
}

/** Sends one chat message. The reply (in `language`) may include reminders to approve. */
export function sendChat(message: string, threadId: string, language: string): Promise<ChatResponse> {
  return request<ChatResponse>(
    "/api/chat",
    { method: "POST", body: JSON.stringify({ message, thread_id: threadId, language }) },
    AI_TIMEOUT_MS,
  );
}

/** Sends the approve or reject choice for each drafted reminder. */
export function sendDecisions(threadId: string, decisions: Decision[], language: string): Promise<ChatResponse> {
  return request<ChatResponse>(
    "/api/reminders/decision",
    { method: "POST", body: JSON.stringify({ thread_id: threadId, decisions, language }) },
    AI_TIMEOUT_MS,
  );
}

/**
 * Sends a recorded voice note. The backend answers with two lines as the work
 * finishes: first the transcript (so we can show it and switch from "listening" to
 * "understanding"), then the reply from the same graph that handles typed messages.
 * `onTranscript` is called as soon as the words are known.
 */
export async function sendVoice(
  audio: Blob,
  threadId: string,
  language: string,
  onTranscript: (transcript: string) => void,
): Promise<VoiceResponse> {
  const form = new FormData();
  // The file name only helps the server guess the type when the browser leaves it out
  form.append("audio", audio, "voice-note.webm");
  form.append("thread_id", threadId);
  form.append("language", language);

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), AI_TIMEOUT_MS);
  try {
    // No Content-Type header here: the browser must add the multipart boundary itself
    const response = await fetch(`${API_BASE}/api/voice`, { method: "POST", body: form, signal: controller.signal });
    if (!response.ok) throw new ApiError(voiceCodeForStatus(response.status));
    if (!response.body) throw new ApiError("server");

    // Read the answer line by line while it arrives
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffered = "";
    let transcript = "";
    for (;;) {
      const { done, value } = await reader.read();
      buffered += decoder.decode(value, { stream: !done });
      const lines = buffered.split("\n");
      buffered = done ? "" : (lines.pop() ?? "");
      for (const line of lines.filter((text) => text.trim() !== "")) {
        const event = JSON.parse(line);
        if (event.event === "transcript") {
          transcript = event.transcript;
          onTranscript(transcript);
        } else if (event.event === "result") {
          return event as VoiceResponse;
        } else if (event.event === "error") {
          // Only the step after the transcript failed, so the caller keeps the words
          throw new ApiError(event.code === "busy" ? "busy" : "server", transcript);
        }
      }
      if (done) throw new ApiError("server", transcript);
    }
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") throw new ApiError("timeout");
    throw new ApiError("network");
  } finally {
    clearTimeout(timer);
  }
}

/** A customer's bill. Dates are "YYYY-MM-DD"; leave both out for the full history. */
export function getBill(customerId: number, start?: string, end?: string): Promise<Bill> {
  const params = new URLSearchParams();
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  const query = params.toString();
  return request<Bill>(`/api/customers/${customerId}/bill${query ? `?${query}` : ""}`);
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

/** Udhaar given, payments received and total outstanding for each of the last `days` days. */
export async function getDailyStats(days: number): Promise<DailyPoint[]> {
  const body = await request<{ series: DailyPoint[] }>(`/api/stats/daily?days=${days}`);
  return body.series;
}

export function updatePhone(customerId: number, phone: string): Promise<{ id: number; phone: string }> {
  return request(`/api/customers/${customerId}/phone`, {
    method: "PUT",
    body: JSON.stringify({ phone }),
  });
}

export function updateAddress(customerId: number, address: string): Promise<{ id: number; address: string | null }> {
  return request(`/api/customers/${customerId}/address`, {
    method: "PUT",
    body: JSON.stringify({ address }),
  });
}

/** The translation key for the message that fits an error. */
export function errorKey(error: unknown): Key {
  if (error instanceof ApiError) return `error.${error.code}` as Key;
  return "error.server";
}
