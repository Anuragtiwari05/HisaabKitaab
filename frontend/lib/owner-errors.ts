// owner-errors.ts
// Job of this file: turns an error from the owner calls (sign up, login, forgot password,
// settings) into the translation key of a message. The server sends a short code in
// ApiError.detail ("wrong_credentials", "taken", "whatsapp_invalid"...), and for a wrong form
// box also the box name in ApiError.field. Anything not known here falls back to the general
// messages (network, timeout, server...).

import { ApiError, errorKey } from "./api";
import type { Key } from "./i18n";

// The short codes the owner routes send, and the message of each
const DETAIL_KEYS: Record<string, Key> = {
  name_short: "owner.err.name_short",
  owner_short: "owner.err.owner_short",
  whatsapp_invalid: "owner.err.whatsapp_invalid",
  phone_invalid: "owner.err.phone_invalid",
  password_short: "owner.err.password_short",
  password_long: "owner.err.password_long",
  amount_invalid: "owner.err.amount_invalid",
  days_invalid: "owner.err.days_invalid",
  wrong_credentials: "owner.err.wrong_credentials",
  wrong_recovery: "owner.err.wrong_recovery",
  wrong_password: "owner.err.wrong_password",
  too_many_tries: "owner.err.busy",
  taken: "owner.id.taken",
  too_short: "owner.id.too_short",
  too_long: "owner.id.too_long",
  invalid: "owner.id.invalid",
  reserved: "owner.id.reserved",
};

/** The message for an error of an owner call. */
export function ownerErrorKey(error: unknown): Key {
  if (error instanceof ApiError) {
    if (error.code === "busy") return "owner.err.busy";
    const known = error.detail ? DETAIL_KEYS[error.detail] : undefined;
    if (known) return known;
  }
  return errorKey(error);
}

/** The form box an error is about (the server's field name), or null when it is not about one box. */
export function ownerErrorField(error: unknown): string | null {
  return error instanceof ApiError ? error.field : null;
}

/** The translation key of a Shop ID availability reason such as "taken". */
export function shopIdReasonKey(reason: string | null): Key {
  return (reason && DETAIL_KEYS[reason]) || "owner.id.invalid";
}
