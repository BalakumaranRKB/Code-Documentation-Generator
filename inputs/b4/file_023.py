"""Generated sample module (127 lines target, seed 65) for load testing."""

def filter_accounts(accounts: list[dict]) -> dict[str, list[dict]]:
    """Group accounts by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in accounts:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("rating", 0), reverse=True)
    return groups

def score_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 100:
        problems.append(f"tax_rate below 100: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_tickets(tickets: list[dict], min_balance: float = 1) -> dict:
    """Export tickets for a list of tickets.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }

def reconcile_suppliers(fetch, supplier_id: str, retries: int = 5) -> dict | None:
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

class ReportStore5:
    """In-memory store for report records keyed by id."""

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
        """Return the ``n`` items with the highest ``amount``."""
        return sorted(self._items.values(), key=lambda r: r.get("amount", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def normalize_invoices(invoices: list[dict], min_price: float = 250) -> dict:
    """Normalize invoices for a list of invoices.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def refresh_customers(customer: dict) -> list[str]:
    """Return a list of validation problems for a single customer (empty if valid)."""
    problems = []
    if not customer.get("id"):
        problems.append("missing id")
    value = customer.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 5:
        problems.append(f"priority below 5: {value}")
    if len(str(customer.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
