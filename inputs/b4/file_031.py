"""Generated sample module (103 lines target, seed 73) for load testing."""

def calculate_shipments(shipments: list[dict]) -> dict[str, list[dict]]:
    """Group shipments by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in shipments:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("tax_rate", 0), reverse=True)
    return groups

def group_shipments(fetch, shipment_id: str, retries: int = 5) -> dict | None:
    """Fetch a shipment by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(shipment_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def summarize_suppliers(suppliers: list[dict], min_tax_rate: float = 0) -> dict:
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

def apply_discount_to_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 10:
        problems.append(f"amount below 10: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

class SupplierStore5:
    """In-memory store for supplier records keyed by id."""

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
        """Return the ``n`` items with the highest ``balance``."""
        return sorted(self._items.values(), key=lambda r: r.get("balance", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def apply_discount_to_suppliers(supplier: dict) -> list[str]:
    """Return a list of validation problems for a single supplier (empty if valid)."""
    problems = []
    if not supplier.get("id"):
        problems.append("missing id")
    value = supplier.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 0:
        problems.append(f"price below 0: {value}")
    if len(str(supplier.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
