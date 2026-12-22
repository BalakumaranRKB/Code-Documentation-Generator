"""Generated sample module (70 lines target, seed 80) for load testing."""

def apply_discount_to_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 5:
        problems.append(f"balance below 5: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def apply_discount_to_suppliers(fetch, supplier_id: str, retries: int = 2) -> dict | None:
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

def validate_recipes(recipes: list[dict]) -> dict[str, list[dict]]:
    """Group recipes by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in recipes:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("balance", 0), reverse=True)
    return groups

def reconcile_customers(customers: list[dict]) -> dict[str, list[dict]]:
    """Group customers by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in customers:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

class PaymentStore5:
    """In-memory store for payment records keyed by id."""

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
        """Return the ``n`` items with the highest ``price``."""
        return sorted(self._items.values(), key=lambda r: r.get("price", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
