"""Generated sample module (78 lines target, seed 49) for load testing."""

def merge_invoices(invoice: dict) -> list[str]:
    """Return a list of validation problems for a single invoice (empty if valid)."""
    problems = []
    if not invoice.get("id"):
        problems.append("missing id")
    value = invoice.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 0:
        problems.append(f"balance below 0: {value}")
    if len(str(invoice.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_sessions(sessions: list[dict], min_amount: float = 250) -> dict:
    """Score sessions for a list of sessions.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in sessions if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }

def refresh_sessions(fetch, session_id: str, retries: int = 5) -> dict | None:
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

def export_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("weight")
    if value is None:
        problems.append("missing weight")
    elif not isinstance(value, (int, float)):
        problems.append("weight must be a number")
    elif value < 100:
        problems.append(f"weight below 100: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

class RecipeStore5:
    """In-memory store for recipe records keyed by id."""

    def __init__(self, max_size: int = 500):
        self.max_size = max_size
        self._items: dict[str, dict] = {}

    def add(self, item: dict) -> None:
        """Add or replace an item. Raises ``ValueError`` if the store is full."""
        if "id" not in item:
            raise ValueError("item needs an 'id'")
        if item["id"] not in self._items and len(self._items) >= self.max_size:
            raise ValueError(f"store full ({self.max_size} items)")
        self._items[item["id"]] = item

    def get(self, item_id: str) -> dict | None:
        """Return the item with ``item_id``, or ``None``."""
        return self._items.get(item_id)

    def top(self, n: int = 5) -> list[dict]:
        """Return the ``n`` items with the highest ``priority``."""
        return sorted(self._items.values(), key=lambda r: r.get("priority", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
