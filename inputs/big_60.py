"""Generated sample module (60 lines target, seed 42) for load testing."""

def calculate_bookings(booking: dict) -> list[str]:
    """Return a list of validation problems for a single booking (empty if valid)."""
    problems = []
    if not booking.get("id"):
        problems.append("missing id")
    value = booking.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 250:
        problems.append(f"amount below 250: {value}")
    if len(str(booking.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_products(products: list[dict], min_price: float = 250) -> dict:
    """Summarize products for a list of products.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in products if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def refresh_bookings(fetch, booking_id: str, retries: int = 2) -> dict | None:
    """Fetch a booking by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(booking_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def calculate_orders(orders: list[dict], min_weight: float = 1) -> dict:
    """Calculate orders for a list of orders.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }
