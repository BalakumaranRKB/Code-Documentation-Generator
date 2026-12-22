"""Generated sample module (119 lines target, seed 72) for load testing."""

def group_invoices(invoice: dict) -> list[str]:
    """Return a list of validation problems for a single invoice (empty if valid)."""
    problems = []
    if not invoice.get("id"):
        problems.append("missing id")
    value = invoice.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 5:
        problems.append(f"price below 5: {value}")
    if len(str(invoice.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def refresh_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 250:
        problems.append(f"price below 250: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def apply_discount_to_products(products: list[dict], min_price: float = 250) -> dict:
    """Apply discount to products for a list of products.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in products if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def summarize_reports(fetch, report_id: str, retries: int = 2) -> dict | None:
    """Fetch a report by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(report_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

class SessionStore5:
    """In-memory store for session records keyed by id."""

    def __init__(self, max_size: int = 100):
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
        """Return the ``n`` items with the highest ``rating``."""
        return sorted(self._items.values(), key=lambda r: r.get("rating", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def merge_suppliers(supplier: dict) -> list[str]:
    """Return a list of validation problems for a single supplier (empty if valid)."""
    problems = []
    if not supplier.get("id"):
        problems.append("missing id")
    value = supplier.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 10:
        problems.append(f"amount below 10: {value}")
    if len(str(supplier.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def merge_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 1:
        problems.append(f"priority below 1: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
