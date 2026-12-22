"""Generated sample module (51 lines target, seed 1013) for load testing."""

def filter_inventory_items(inventory_items: list[dict], min_price: float = 100) -> dict:
    """Filter inventory items for a list of inventory_items.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in inventory_items if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def validate_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 1:
        problems.append(f"balance below 1: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_orders(fetch, order_id: str, retries: int = 5) -> dict | None:
    """Fetch a order by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(order_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None
