"""Generated sample module (55 lines target, seed 1021) for load testing."""

def score_suppliers(suppliers: list[dict]) -> dict[str, list[dict]]:
    """Group suppliers by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in suppliers:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

def apply_discount_to_suppliers(fetch, supplier_id: str, retries: int = 3) -> dict | None:
    """Fetch a supplier by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(supplier_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def calculate_invoices(invoices: list[dict]) -> dict[str, list[dict]]:
    """Group invoices by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in invoices:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("tax_rate", 0), reverse=True)
    return groups

def refresh_tickets(tickets: list[dict], min_amount: float = 5) -> dict:
    """Refresh tickets for a list of tickets.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }
