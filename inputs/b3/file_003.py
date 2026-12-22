"""Generated sample module (52 lines target, seed 1003) for load testing."""

def score_inventory_items(fetch, inventory_item_id: str, retries: int = 3) -> dict | None:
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

def reconcile_suppliers(supplier: dict) -> list[str]:
    """Return a list of validation problems for a single supplier (empty if valid)."""
    problems = []
    if not supplier.get("id"):
        problems.append("missing id")
    value = supplier.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 0:
        problems.append(f"balance below 0: {value}")
    if len(str(supplier.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def reconcile_invoices(invoices: list[dict], min_tax_rate: float = 100) -> dict:
    """Reconcile invoices for a list of invoices.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }
