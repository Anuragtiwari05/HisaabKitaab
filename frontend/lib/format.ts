// format.ts
// Job of this file: show money and dates the Indian way.

const rupeeNumber = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
// Short form for chart axes: 10K, 1.2L (L means lakh)
const compactNumber = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });

/** 124500 becomes "Rs. 1,24,500" (Indian digit grouping). */
export function formatRupees(amount: number): string {
  const sign = amount < 0 ? "-" : "";
  return `${sign}Rs. ${rupeeNumber.format(Math.abs(amount))}`;
}

/** 124500 becomes "1.2L". Used on chart axes where space is small. */
export function formatCompact(amount: number): string {
  return compactNumber.format(amount);
}

/** Only the digits, with Indian grouping: 124500 becomes "1,24,500". */
export function formatNumber(amount: number): string {
  return rupeeNumber.format(amount);
}

/** Indian English writes "Sept"; we write "Sep" like the other months (3 letters). */
function threeLetterMonth(text: string): string {
  return text.replace("Sept", "Sep");
}

/** "05 Nov 2026", or the fallback text when there is no date. */
export function formatDate(value: string | null, locale: string, fallback: string): string {
  if (!value) return fallback;
  return threeLetterMonth(
    new Intl.DateTimeFormat(locale, { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).format(new Date(value)),
  );
}

/** "05 Nov 2026" for a plain day like "2026-11-05" (used on bills). */
export function formatDayFull(isoDay: string, locale: string): string {
  return threeLetterMonth(
    new Intl.DateTimeFormat(locale, { day: "2-digit", month: "short", year: "numeric", timeZone: "Asia/Kolkata" }).format(
      new Date(`${isoDay}T12:00:00+05:30`),
    ),
  );
}

/** "5 Nov" for a plain day like "2026-11-05" (used on chart axes). */
export function formatDay(isoDay: string, locale: string): string {
  // Noon avoids the date sliding to the next or previous day in some time zones
  return threeLetterMonth(
    new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", timeZone: "Asia/Kolkata" }).format(
      new Date(`${isoDay}T12:00:00+05:30`),
    ),
  );
}

/** "Wed, 5 Nov" for a plain day like "2026-11-05" (used in chart tooltips). */
export function formatDayLong(isoDay: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(`${isoDay}T12:00:00+05:30`));
}

/** "05 Nov, 4:30 pm" */
export function formatDateTime(value: string, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    day: "2-digit",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

/** "4:30 pm", the time of a chat message. */
export function formatTime(value: number, locale: string): string {
  return new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit", hour12: true, timeZone: "Asia/Kolkata" }).format(
    new Date(value),
  );
}
