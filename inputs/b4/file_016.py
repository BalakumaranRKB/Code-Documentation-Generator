"""Generated sample module (104 lines target, seed 58) for load testing."""

def summarize_recipes(recipes: list[dict]) -> dict[str, list[dict]]:
    """Group recipes by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in recipes:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("weight", 0), reverse=True)
    return groups

def reconcile_products(product: dict) -> list[str]:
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

def filter_sessions(fetch, session_id: str, retries: int = 3) -> dict | None:
    """Fetch a session by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(session_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def group_tickets(fetch, ticket_id: str, retries: int = 2) -> dict | None:
    """Fetch a ticket by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(ticket_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

class InventoryItemStore5:
    """In-memory store for inventory_item records keyed by id."""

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

def export_suppliers(supplier: dict) -> list[str]:
    """Return a list of validation problems for a single supplier (empty if valid)."""
    problems = []
    if not supplier.get("id"):
        problems.append("missing id")
    value = supplier.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 250:
        problems.append(f"balance below 250: {value}")
    if len(str(supplier.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
