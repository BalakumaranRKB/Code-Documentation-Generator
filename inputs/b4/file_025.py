"""Generated sample module (121 lines target, seed 67) for load testing."""

def calculate_invoices(fetch, invoice_id: str, retries: int = 3) -> dict | None:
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

def apply_discount_to_recipes(recipe: dict) -> list[str]:
    """Return a list of validation problems for a single recipe (empty if valid)."""
    problems = []
    if not recipe.get("id"):
        problems.append("missing id")
    value = recipe.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 100:
        problems.append(f"tax_rate below 100: {value}")
    if len(str(recipe.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def normalize_orders(orders: list[dict], min_tax_rate: float = 1) -> dict:
    """Normalize orders for a list of orders.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

class BookingStore5:
    """In-memory store for booking records keyed by id."""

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
        """Return the ``n`` items with the highest ``quantity``."""
        return sorted(self._items.values(), key=lambda r: r.get("quantity", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def summarize_shipments(shipments: list[dict], min_balance: float = 250) -> dict:
    """Summarize shipments for a list of shipments.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in shipments if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }

def export_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 1:
        problems.append(f"price below 1: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
