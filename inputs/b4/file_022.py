"""Generated sample module (114 lines target, seed 64) for load testing."""

def calculate_inventory_items(inventory_items: list[dict], min_balance: float = 100) -> dict:
    """Calculate inventory items for a list of inventory_items.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in inventory_items if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }

def filter_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("weight", 0), reverse=True)
    return groups

def apply_discount_to_tickets(tickets: list[dict], min_tax_rate: float = 1) -> dict:
    """Apply discount to tickets for a list of tickets.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def apply_discount_to_invoices(invoices: list[dict]) -> dict[str, list[dict]]:
    """Group invoices by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in invoices:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

class RecipeStore5:
    """In-memory store for recipe records keyed by id."""

    def __init__(self, max_size: int = 1000):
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

def summarize_shipments(shipments: list[dict], min_weight: float = 0) -> dict:
    """Summarize shipments for a list of shipments.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in shipments if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }

def reconcile_sessions(session: dict) -> list[str]:
    """Return a list of validation problems for a single session (empty if valid)."""
    problems = []
    if not session.get("id"):
        problems.append("missing id")
    value = session.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 1:
        problems.append(f"balance below 1: {value}")
    if len(str(session.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
