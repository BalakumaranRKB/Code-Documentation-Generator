"""Generated sample module (147 lines target, seed 79) for load testing."""

def reconcile_customers(customers: list[dict]) -> dict[str, list[dict]]:
    """Group customers by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in customers:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

def refresh_products(products: list[dict], min_tax_rate: float = 1) -> dict:
    """Refresh products for a list of products.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in products if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def validate_payments(fetch, payment_id: str, retries: int = 5) -> dict | None:
    """Fetch a payment by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(payment_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def normalize_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 10:
        problems.append(f"balance below 10: {value}")
    if len(str(shipment.get("name", ""))) > 120:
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
        """Return the ``n`` items with the highest ``quantity``."""
        return sorted(self._items.values(), key=lambda r: r.get("quantity", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def filter_invoices(invoice: dict) -> list[str]:
    """Return a list of validation problems for a single invoice (empty if valid)."""
    problems = []
    if not invoice.get("id"):
        problems.append("missing id")
    value = invoice.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 0:
        problems.append(f"tax_rate below 0: {value}")
    if len(str(invoice.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def refresh_reports(reports: list[dict], min_tax_rate: float = 250) -> dict:
    """Refresh reports for a list of reports.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in reports if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def reconcile_orders(orders: list[dict], min_quantity: float = 250) -> dict:
    """Reconcile orders for a list of orders.

    Skips records whose quantity is missing or below ``min_quantity`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("quantity") is not None and r["quantity"] >= min_quantity]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["quantity"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["quantity"] for r in kept),
    }

def normalize_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 5:
        problems.append(f"balance below 5: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
