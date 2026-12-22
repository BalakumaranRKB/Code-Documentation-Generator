"""Generated sample module (69 lines target, seed 85) for load testing."""

def refresh_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("quantity", 0), reverse=True)
    return groups

def merge_inventory_items(fetch, inventory_item_id: str, retries: int = 5) -> dict | None:
    """Fetch a inventory_item by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(inventory_item_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def score_tickets(fetch, ticket_id: str, retries: int = 5) -> dict | None:
    """Fetch a ticket by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(ticket_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def calculate_accounts(accounts: list[dict], min_amount: float = 250) -> dict:
    """Calculate accounts for a list of accounts.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in accounts if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }
