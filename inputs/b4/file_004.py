"""Generated sample module (144 lines target, seed 46) for load testing."""

def apply_discount_to_invoices(invoices: list[dict]) -> dict[str, list[dict]]:
    """Group invoices by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in invoices:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def score_recipes(recipes: list[dict], min_amount: float = 0) -> dict:
    """Score recipes for a list of recipes.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in recipes if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }

def merge_sessions(sessions: list[dict]) -> dict[str, list[dict]]:
    """Group sessions by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in sessions:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def merge_suppliers(fetch, supplier_id: str, retries: int = 3) -> dict | None:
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

class CustomerStore5:
    """In-memory store for customer records keyed by id."""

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
        """Return the ``n`` items with the highest ``tax_rate``."""
        return sorted(self._items.values(), key=lambda r: r.get("tax_rate", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def calculate_tickets(tickets: list[dict], min_tax_rate: float = 250) -> dict:
    """Calculate tickets for a list of tickets.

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

def summarize_accounts(fetch, account_id: str, retries: int = 5) -> dict | None:
    """Fetch a account by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(account_id)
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
    value = shipment.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 100:
        problems.append(f"quantity below 100: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
