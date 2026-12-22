"""Generated sample module (57 lines target, seed 1044) for load testing."""

def summarize_sessions(fetch, session_id: str, retries: int = 5) -> dict | None:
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

def validate_recipes(recipes: list[dict]) -> dict[str, list[dict]]:
    """Group recipes by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in recipes:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("weight", 0), reverse=True)
    return groups

def summarize_suppliers(suppliers: list[dict], min_tax_rate: float = 100) -> dict:
    """Summarize suppliers for a list of suppliers.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in suppliers if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def merge_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups
