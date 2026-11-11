// api.ts
// Job of this file: the ONLY place that talks to the backend.
// Every call has a timeout. A failure becomes an ApiError with a short
// `code`; the screen turns that code into a message in the chosen language.

import type { Key } from "./i18n";
import type {
  AdminCategory,
  AdminProduct,
  Bill,
  CartChange,
  ChatResponse,
  CheckoutDetails,
  Customer,
  CustomerDetail,
  DailyPoint,
  Decision,
  KhataResult,
  FreePhoto,
  LoginStatus,
  OwnerShop,
  ShopInfo,
  OrderCounts,
  OrderDetail,
  OrderLineRequest,
  OrderRow,
  OrderStatus,
  OrdersStats,
  OverdueCustomer,
  PlaceOrderResult,
  PlacedOrder,
  ReminderRecord,
  ShopCatalogue,
  VoiceResponse,
} from "./types";

// In production the website and the API come from the same server, so
// relative paths like /api/chat work. While developing, the website runs on
// port 3000 and the backend on port 8000, so we use NEXT_PUBLIC_API_URL.
const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ??
  (process.env.NODE_ENV === "development" ? "http://localhost:8000" : "");

const DEFAULT_TIMEOUT_MS = 20_000;

/** The address of a product or category photo (served by the backend with long cache headers). */
export function imageUrl(imageId: number): string {
  return `${API_BASE}/api/images/${imageId}`;
}
// The AI can take a while (many model calls for reminders), so chat waits longer
const AI_TIMEOUT_MS = 90_000;

/** What went wrong, in a few words. */
export type ErrorCode =
  | "unauthorized"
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
  /** The text the backend sent: an English sentence, or a short code such as "taken" or "wrong_credentials". */
  detail: string | null;
  /** The form box the problem is about (owner forms send it with a 422), or null. */
  field: string | null;

  constructor(code: ErrorCode, detail: string | null = null, field: string | null = null) {
    super(code);
    this.name = "ApiError";
    this.code = code;
    this.detail = detail;
    this.field = field;
  }
}

/** Picks the error code that fits an HTTP status. */
function codeForStatus(status: number): ErrorCode {
  if (status === 401) return "unauthorized";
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

/** Pulls the "detail" text (and the form "field", if any) out of a FastAPI error body. */
async function readErrorBody(response: Response): Promise<{ detail: string | null; field: string | null }> {
  try {
    const body = await response.json();
    return {
      detail: typeof body?.detail === "string" ? body.detail : null,
      field: typeof body?.field === "string" ? body.field : null,
    };
  } catch {
    return { detail: null, field: null };
  }
}

// What to do when the server says "not logged in". The admin frame (AdminShell)
// sets this to its router, which sends the shop owner to the owner login page.
let onUnauthorized: (() => void) | null = null;

/** Registers the function that opens the login page. Pass null to remove it. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

function goToLogin(): void {
  onUnauthorized?.();
}

/**
 * Sends a request, waits at most timeoutMs, and returns the JSON answer.
 * The browser sends the login cookie with it (credentials: "include"). A 401 on
 * any shopkeeper call (except the login itself) sends the person to the login page.
 */
export async function request<T>(path: string, init: RequestInit = {}, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      // A file upload sets its own Content-Type (with the multipart boundary), everything else is JSON
      headers: init.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...init.headers },
      credentials: "include",
      signal: controller.signal,
    });
    if (!response.ok) {
      // A 401 from the owner forms (login, recover, change password) only means "wrong details", not "logged out"
      const isOwnerForm = path.startsWith("/api/owner/") || path === "/api/admin/password" || path === "/api/admin/recovery-codes";
      if (response.status === 401 && !isOwnerForm) goToLogin();
      const body = await readErrorBody(response);
      throw new ApiError(codeForStatus(response.status), body.detail, body.field);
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
    const response = await fetch(`${API_BASE}/api/voice`, {
      method: "POST",
      body: form,
      credentials: "include",
      signal: controller.signal,
    });
    if (response.status === 401) {
      goToLogin();
      throw new ApiError("unauthorized");
    }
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

/**
 * A customer's bill. Dates are "YYYY-MM-DD"; leave both out for the full history.
 * `language` is the language of the ready-made WhatsApp text inside the answer.
 */
export function getBill(customerId: number, start?: string, end?: string, language = "en"): Promise<Bill> {
  const params = new URLSearchParams({ language });
  if (start) params.set("start", start);
  if (end) params.set("end", end);
  return request<Bill>(`/api/customers/${customerId}/bill?${params.toString()}`);
}

/** The read only bill behind a "View full bill" link. No login needed. */
export function getPublicBill(token: string): Promise<Bill> {
  return request<Bill>(`/api/public/bill?token=${encodeURIComponent(token)}`);
}

/** Orders per day (how many and their value) for the dashboard graph. */
export function getOrderStats(days: number): Promise<OrdersStats> {
  return request<OrdersStats>(`/api/admin/stats/orders?days=${days}`);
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

// ======================================================================
// Shop owners: sign up, login, forgot password, settings
// ======================================================================
/** The live check next to the Shop ID box. `reason` is "taken", "too_short", "too_long", "invalid" or "reserved". */
export function checkShopId(shopId: string): Promise<{ available: boolean; reason: string | null }> {
  return request(`/api/owner/check-id?shop_id=${encodeURIComponent(shopId)}`);
}

/** What the sign up form sends. */
export interface SignupDetails {
  shop_id: string;
  shop_name: string;
  owner_name: string;
  whatsapp_number: string;
  password: string;
  address?: string;
  phone?: string;
}

/**
 * Creates the shop and logs the owner in (the browser keeps the cookie). The 8 recovery codes in
 * the answer are shown ONCE. A wrong form box fails with ApiError code "server" and detail/field
 * (422: a short reason code and the box), a taken Shop ID with code "conflict" (detail "taken").
 */
export function signup(details: SignupDetails): Promise<{ shop: OwnerShop; recovery_codes: string[] }> {
  return request("/api/owner/signup", { method: "POST", body: JSON.stringify(details) });
}

/** Shop ID and password. Wrong details: ApiError "unauthorized" (detail "wrong_credentials"). Too many tries: "busy". */
export function login(shopId: string, password: string): Promise<{ shop: { slug: string; name: string } }> {
  return request("/api/owner/login", { method: "POST", body: JSON.stringify({ shop_id: shopId, password }) });
}

export function logout(): Promise<{ ok: boolean }> {
  return request("/api/owner/logout", { method: "POST" });
}

/** Forgot password: an unused recovery code sets a new password and logs the owner in. Wrong code: "unauthorized". */
export function recoverPassword(shopId: string, recoveryCode: string, newPassword: string): Promise<{ ok: boolean; codes_left: number }> {
  return request("/api/owner/recover", {
    method: "POST",
    body: JSON.stringify({ shop_id: shopId, recovery_code: recoveryCode, new_password: newPassword }),
  });
}

/** Asks (without an error when not logged in) whether this browser is logged in, and as which shop. */
export function getLoginStatus(): Promise<LoginStatus> {
  return request("/api/admin/status");
}

/** Succeeds when the owner is logged in. Otherwise the person is sent to the login page. */
export function checkSession(): Promise<{ ok: boolean; shop: { slug: string; name: string } }> {
  return request("/api/admin/session");
}

/** The shop's settings and how many recovery codes are left. */
export function getShopSettings(): Promise<OwnerShop> {
  return request("/api/admin/shop");
}

/** Saves the settings boxes that are given. The Shop ID cannot be changed. */
export function saveShopSettings(changes: {
  name?: string;
  owner_name?: string;
  whatsapp_number?: string;
  address?: string;
  phone?: string;
  free_delivery_above?: number;
  overdue_days?: number;
}): Promise<OwnerShop> {
  return request("/api/admin/shop", { method: "PATCH", body: JSON.stringify(changes) });
}

/** Wrong current password: ApiError "unauthorized". */
export function changePassword(currentPassword: string, newPassword: string): Promise<{ ok: boolean }> {
  return request("/api/admin/password", {
    method: "POST",
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
}

/** Makes 8 new recovery codes (the old ones stop working). The password is asked again. */
export function newRecoveryCodes(password: string): Promise<{ recovery_codes: string[] }> {
  return request("/api/admin/recovery-codes", { method: "POST", body: JSON.stringify({ password }) });
}

// ======================================================================
// The customer shop (public)
// ======================================================================
/** A shop's public details. A Shop ID that does not exist fails with ApiError "notFound". */
export function getShopInfo(slug: string): Promise<ShopInfo> {
  return request<ShopInfo>(`/api/shops/${encodeURIComponent(slug)}`);
}

/** The catalogue of the shop with this Shop ID. A Shop ID that does not exist fails with ApiError "notFound". */
export function getShopCatalogue(slug: string): Promise<ShopCatalogue> {
  return request<ShopCatalogue>(`/api/shops/${encodeURIComponent(slug)}/catalogue`);
}

/**
 * Sends the cart and the checkout form. The server works out the prices and the
 * total itself. Every expected answer comes back as a result (not an exception):
 * ok, changed (an item is gone or its price changed), invalid (a wrong field) or
 * limited (too many orders). Only network problems and server errors throw.
 */
export async function placeOrder(slug: string, items: OrderLineRequest[], details: CheckoutDetails): Promise<PlaceOrderResult> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);
  try {
    const response = await fetch(`${API_BASE}/api/shops/${encodeURIComponent(slug)}/orders`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ items, ...details }),
      signal: controller.signal,
    });
    const body = await response.json().catch(() => null);
    if (response.ok) return { kind: "ok", order: body as PlacedOrder };
    if (response.status === 409 && body?.detail === "cart_changed") {
      return { kind: "changed", changes: body.changes as CartChange[] };
    }
    if (response.status === 429) return { kind: "limited" };
    if (response.status === 422) {
      return {
        kind: "invalid",
        field: typeof body?.field === "string" ? body.field : null,
        message: typeof body?.detail === "string" ? body.detail : "Please check the details and try again.",
      };
    }
    throw new ApiError("server");
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") throw new ApiError("timeout");
    throw new ApiError("network");
  } finally {
    clearTimeout(timer);
  }
}

// ======================================================================
// Shopkeeper: products, categories and orders
// ======================================================================
export function getAdminCatalogue(): Promise<AdminCategory[]> {
  return request<AdminCategory[]>("/api/admin/catalogue");
}

export function addCategory(name: string, emoji: string): Promise<{ id: number }> {
  return request("/api/admin/categories", { method: "POST", body: JSON.stringify({ name, emoji }) });
}

export function updateCategory(id: number, changes: { name?: string; name_hi?: string; name_mr?: string }): Promise<{ id: number }> {
  return request(`/api/admin/categories/${id}`, { method: "PATCH", body: JSON.stringify(changes) });
}

export function moveCategory(id: number, direction: "up" | "down"): Promise<{ ok: boolean }> {
  return request(`/api/admin/categories/${id}/move`, { method: "POST", body: JSON.stringify({ direction }) });
}

/** Fails with ApiError "conflict" when the category still has products. */
export function deleteCategory(id: number): Promise<{ ok: boolean }> {
  return request(`/api/admin/categories/${id}`, { method: "DELETE" });
}

export function addProduct(product: {
  category_id: number;
  name: string;
  price: number;
  unit: string;
  stock_quantity?: number | null;
}): Promise<AdminProduct> {
  return request("/api/admin/products", { method: "POST", body: JSON.stringify(product) });
}

export function updateProduct(
  id: number,
  changes: {
    name?: string;
    name_hi?: string;
    name_mr?: string;
    price?: number;
    unit?: string;
    is_available?: boolean;
    category_id?: number;
    /** A number sets the stock; null stops counting the stock of this product. */
    stock_quantity?: number | null;
  },
): Promise<AdminProduct> {
  return request(`/api/admin/products/${id}`, { method: "PATCH", body: JSON.stringify(changes) });
}

export function moveProduct(id: number, direction: "up" | "down"): Promise<{ ok: boolean }> {
  return request(`/api/admin/products/${id}/move`, { method: "POST", body: JSON.stringify({ direction }) });
}

export function deleteProduct(id: number): Promise<{ ok: boolean }> {
  return request(`/api/admin/products/${id}`, { method: "DELETE" });
}

// ----- Product and category photos -----
/** "product" or "category": the two things that can have a photo. */
export type PhotoKind = "product" | "category";

const photoPath = (kind: PhotoKind, id: number) => `/api/admin/${kind === "product" ? "products" : "categories"}/${id}/image`;

/** Uploads the shopkeeper's own photo (JPEG, PNG or WebP, up to 5 MB). The server resizes it. */
export function uploadPhoto(kind: PhotoKind, id: number, file: File): Promise<{ image_id: number }> {
  const form = new FormData();
  form.append("file", file);
  return request(photoPath(kind, id), { method: "POST", body: form }, 60_000);
}

/** Looks for free photos on Pexels. Fails with detail "pexels_not_configured" when no key is set. */
export async function searchFreePhotos(query: string): Promise<FreePhoto[]> {
  const body = await request<{ photos: FreePhoto[] }>(`/api/admin/photos/search?q=${encodeURIComponent(query)}`);
  return body.photos;
}

/** Uses a Pexels photo (by its Pexels id) for a product or category. */
export function choosePexelsPhoto(kind: PhotoKind, id: number, photoId: number): Promise<{ image_id: number }> {
  return request(`${photoPath(kind, id)}/pexels`, { method: "POST", body: JSON.stringify({ photo_id: photoId }) }, 60_000);
}

/**
 * "Generate with AI": the server draws a picture with the Gemini image model. It can take up
 * to a minute. Fails with detail "ai_no_quota" (free Gemini plan), "ai_rate_limited" or "ai_no_image".
 */
export function generateAiPhoto(kind: PhotoKind, id: number): Promise<{ image_id: number }> {
  return request(`${photoPath(kind, id)}/ai`, { method: "POST" }, 150_000);
}

export function removePhoto(kind: PhotoKind, id: number): Promise<{ ok: boolean }> {
  return request(photoPath(kind, id), { method: "DELETE" });
}

/** Orders newest first. Leave status out for all of them. */
export function getOrders(status?: OrderStatus): Promise<OrderRow[]> {
  return request<OrderRow[]>(`/api/admin/orders${status ? `?status=${status}` : ""}`);
}

export function getOrder(id: number): Promise<OrderDetail> {
  return request<OrderDetail>(`/api/admin/orders/${id}`);
}

/** How many orders are in each status. "new" is shown as a badge in the menu. */
export function getOrderCounts(): Promise<OrderCounts> {
  return request<OrderCounts>("/api/admin/orders-summary");
}

export function setOrderStatus(id: number, status: OrderStatus): Promise<{ id: number; status: OrderStatus }> {
  return request(`/api/admin/orders/${id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
}

/** Adds the order to the khata as one udhaar entry. Fails with ApiError "conflict" if it is already there. */
export function addOrderToKhata(id: number): Promise<KhataResult> {
  return request(`/api/admin/orders/${id}/khata`, { method: "POST" });
}

/** The translation key for the message that fits an error. */
export function errorKey(error: unknown): Key {
  if (error instanceof ApiError) return `error.${error.code}` as Key;
  return "error.server";
}
