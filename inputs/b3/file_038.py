"""Generated sample module (50 lines target, seed 1038) for load testing."""

def calculate_invoices(invoices: list[dict], min_rating: float = 1) -> dict:
    """Calculate invoices for a list of invoices.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }

def reconcile_payments(fetch, payment_id: str, retries: int = 2) -> dict | None:
    """Fetch a payment by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(payment_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def validate_orders(orders: list[dict], min_rating: float = 5) -> dict:
    """Validate orders for a list of orders.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }
