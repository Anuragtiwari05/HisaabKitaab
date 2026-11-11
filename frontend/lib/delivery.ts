// delivery.ts
// Job of this file: the free delivery rule. An order of `threshold` rupees or more
// gets free delivery. The threshold is ONE number that comes from the backend
// (FREE_DELIVERY_ABOVE in .env, sent with the shop catalogue), so the banner, the
// cart and the checkout never have it typed in. A threshold of 0 means no offer.
// The backend has the same rule (app/delivery.py).

export interface DeliveryStatus {
  /** False when there is no free delivery offer. */
  enabled: boolean;
  /** True once the total has reached the threshold. */
  free: boolean;
  /** Rupees still missing for free delivery (0 once free). */
  remaining: number;
  /** 0 to 1, for a progress bar. */
  progress: number;
}

/** The free delivery state of a cart total (whole rupees). */
export function deliveryStatus(total: number, threshold: number): DeliveryStatus {
  if (threshold <= 0) return { enabled: false, free: false, remaining: 0, progress: 0 };
  const safeTotal = Math.max(total, 0);
  const remaining = Math.max(0, threshold - safeTotal);
  return { enabled: true, free: remaining === 0, remaining, progress: Math.min(1, safeTotal / threshold) };
}
