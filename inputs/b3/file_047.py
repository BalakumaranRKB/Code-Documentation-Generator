"""Generated sample module (49 lines target, seed 1047) for load testing."""

def filter_invoices(fetch, invoice_id: str, retries: int = 3) -> dict | None:
    """Fetch a invoice by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(invoice_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def normalize_inventory_items(inventory_items: list[dict]) -> dict[str, list[dict]]:
    """Group inventory_items by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in inventory_items:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

def calculate_tickets(tickets: list[dict], min_quantity: float = 0) -> dict:
    """Calculate tickets for a list of tickets.

    Skips records whose quantity is missing or below ``min_quantity`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("quantity") is not None and r["quantity"] >= min_quantity]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["quantity"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["quantity"] for r in kept),
    }
