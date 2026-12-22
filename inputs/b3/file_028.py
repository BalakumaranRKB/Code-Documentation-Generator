"""Generated sample module (54 lines target, seed 1028) for load testing."""

def group_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 250:
        problems.append(f"balance below 250: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_sessions(fetch, session_id: str, retries: int = 2) -> dict | None:
    """Fetch a session by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(session_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def validate_orders(orders: list[dict], min_quantity: float = 250) -> dict:
    """Validate orders for a list of orders.

    Skips records whose quantity is missing or below ``min_quantity`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("quantity") is not None and r["quantity"] >= min_quantity]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["quantity"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["quantity"] for r in kept),
    }
