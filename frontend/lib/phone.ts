// phone.ts
// Job of this file: check Indian mobile numbers in the browser.
// The backend checks again, this is only to give quick feedback while typing.

/** Message shown when the number is not valid. */
export const PHONE_HELP = "10 digit ka number likhiye jo 6, 7, 8 ya 9 se shuru ho.";

/**
 * Returns the 10 digit number if the text is a valid Indian mobile number,
 * otherwise null. Spaces, dashes, +91 and a leading 0 are allowed.
 */
export function cleanPhone(text: string): string | null {
  let digits = text.replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("91")) digits = digits.slice(2);
  else if (digits.length === 11 && digits.startsWith("0")) digits = digits.slice(1);
  return /^[6-9]\d{9}$/.test(digits) ? digits : null;
}

/** Turns a stored number (919876543210) into what we show: 98765 43210. */
export function showPhone(stored: string | null): string {
  if (!stored) return "";
  const digits = stored.startsWith("91") && stored.length === 12 ? stored.slice(2) : stored;
  return `${digits.slice(0, 5)} ${digits.slice(5)}`.trim();
}
