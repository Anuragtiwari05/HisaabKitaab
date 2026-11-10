// format.ts
// Job of this file: show money and dates the Indian way.

const rupeeNumber = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** 124500 becomes "Rs. 1,24,500" (Indian digit grouping). */
export function formatRupees(amount: number): string {
  const sign = amount < 0 ? "-" : "";
  return `${sign}Rs. ${rupeeNumber.format(Math.abs(amount))}`;
}

const dateFormat = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});

const dateTimeFormat = new Intl.DateTimeFormat("en-IN", {
  day: "2-digit",
  month: "short",
  hour: "numeric",
  minute: "2-digit",
  hour12: true,
  timeZone: "Asia/Kolkata",
});

/** "05 Nov 2026", or the fallback text when there is no date. */
export function formatDate(value: string | null, fallback = "Kabhi nahi"): string {
  return value ? dateFormat.format(new Date(value)) : fallback;
}

/** "05 Nov, 4:30 pm" */
export function formatDateTime(value: string): string {
  return dateTimeFormat.format(new Date(value));
}

/** First letter of a name, for the round avatar. */
export function initial(name: string): string {
  return name.trim().charAt(0).toUpperCase() || "?";
}
