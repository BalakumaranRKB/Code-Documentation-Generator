"""Generated sample module (67 lines target, seed 50) for load testing."""

def filter_inventory_items(inventory_items: list[dict]) -> dict[str, list[dict]]:
    """Group inventory_items by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in inventory_items:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

def merge_sessions(session: dict) -> list[str]:
    """Return a list of validation problems for a single session (empty if valid)."""
    problems = []
    if not session.get("id"):
        problems.append("missing id")
    value = session.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 100:
        problems.append(f"quantity below 100: {value}")
    if len(str(session.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 1:
        problems.append(f"quantity below 1: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_tickets(tickets: list[dict]) -> dict[str, list[dict]]:
    """Group tickets by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in tickets:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

class InvoiceStore5:
    """In-memory store for invoice records keyed by id."""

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
        """Return the ``n`` items with the highest ``priority``."""
        return sorted(self._items.values(), key=lambda r: r.get("priority", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
