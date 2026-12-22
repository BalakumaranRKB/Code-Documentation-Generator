"""Generated sample module (133 lines target, seed 70) for load testing."""

def filter_invoices(invoices: list[dict]) -> dict[str, list[dict]]:
    """Group invoices by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in invoices:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("tax_rate", 0), reverse=True)
    return groups

def normalize_invoices(fetch, invoice_id: str, retries: int = 3) -> dict | None:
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

def apply_discount_to_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 100:
        problems.append(f"quantity below 100: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def filter_sessions(sessions: list[dict], min_balance: float = 10) -> dict:
    """Filter sessions for a list of sessions.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in sessions if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }

class InvoiceStore5:
    """In-memory store for invoice records keyed by id."""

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

def filter_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 0:
        problems.append(f"price below 0: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_inventory_items(inventory_items: list[dict], min_tax_rate: float = 250) -> dict:
    """Calculate inventory items for a list of inventory_items.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in inventory_items if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def merge_customers(customers: list[dict], min_weight: float = 100) -> dict:
    """Merge customers for a list of customers.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in customers if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }
