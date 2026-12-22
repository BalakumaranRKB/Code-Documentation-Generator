"""Generated sample module (46 lines target, seed 1015) for load testing."""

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

def group_accounts(accounts: list[dict], min_rating: float = 10) -> dict:
    """Group accounts for a list of accounts.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in accounts if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }

def refresh_recipes(fetch, recipe_id: str, retries: int = 3) -> dict | None:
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
