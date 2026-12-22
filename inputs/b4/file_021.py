"""Generated sample module (79 lines target, seed 63) for load testing."""

def reconcile_inventory_items(fetch, inventory_item_id: str, retries: int = 5) -> dict | None:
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

def apply_discount_to_invoices(invoices: list[dict]) -> dict[str, list[dict]]:
    """Group invoices by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in invoices:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("quantity", 0), reverse=True)
    return groups

def export_invoices(invoices: list[dict], min_rating: float = 250) -> dict:
    """Export invoices for a list of invoices.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }

def export_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

class RecipeStore5:
    """In-memory store for recipe records keyed by id."""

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
        """Return the ``n`` items with the highest ``amount``."""
        return sorted(self._items.values(), key=lambda r: r.get("amount", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
