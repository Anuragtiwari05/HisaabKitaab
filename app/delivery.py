# delivery.py
# Job of this file: the free delivery rule, in one place.
# An order of FREE_DELIVERY_ABOVE rupees or more gets free delivery.
# The shop banner, the cart and the checkout all use this rule (the website gets the
# number from the catalogue and applies the same rule), so the amount is never typed
# in two places. A threshold of 0 switches the offer off.
# Plain Python: no database and no web code.


def delivery_status(total: int, threshold: int) -> dict:
    """
    Works out the free delivery state of a cart total (whole rupees).
    Returns:
      enabled    False when there is no offer (threshold 0 or less)
      free       True when the total has reached the threshold
      remaining  rupees still missing for free delivery (0 once free)
      progress   a number from 0 to 1 for a progress bar
    """
    if threshold <= 0:
        return {"enabled": False, "free": False, "remaining": 0, "progress": 0.0}
    remaining = max(0, threshold - max(total, 0))
    return {
        "enabled": True,
        "free": remaining == 0,
        "remaining": remaining,
        "progress": min(1.0, max(total, 0) / threshold),
    }
