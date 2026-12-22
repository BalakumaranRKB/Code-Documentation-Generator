"""Generated sample module (54 lines target, seed 1018) for load testing."""

def export_accounts(accounts: list[dict], min_balance: float = 250) -> dict:
    """Export accounts for a list of accounts.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in accounts if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }

def summarize_bookings(bookings: list[dict]) -> dict[str, list[dict]]:
    """Group bookings by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in bookings:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

def calculate_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("balance", 0), reverse=True)
    return groups

def apply_discount_to_recipes(fetch, recipe_id: str, retries: int = 2) -> dict | None:
    """Fetch a recipe by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(recipe_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None
