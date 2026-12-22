"""Generated sample module (147 lines target, seed 87) for load testing."""

def refresh_customers(customers: list[dict], min_weight: float = 100) -> dict:
    """Refresh customers for a list of customers.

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

def merge_shipments(shipments: list[dict], min_priority: float = 250) -> dict:
    """Merge shipments for a list of shipments.

    Skips records whose priority is missing or below ``min_priority`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in shipments if r.get("priority") is not None and r["priority"] >= min_priority]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["priority"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["priority"] for r in kept),
    }

def validate_payments(payments: list[dict], min_rating: float = 10) -> dict:
    """Validate payments for a list of payments.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in payments if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }

def reconcile_tickets(tickets: list[dict]) -> dict[str, list[dict]]:
    """Group tickets by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in tickets:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("quantity", 0), reverse=True)
    return groups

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
        """Return the ``n`` items with the highest ``quantity``."""
        return sorted(self._items.values(), key=lambda r: r.get("quantity", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def refresh_orders(fetch, order_id: str, retries: int = 3) -> dict | None:
    """Fetch a order by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(order_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def refresh_bookings(booking: dict) -> list[str]:
    """Return a list of validation problems for a single booking (empty if valid)."""
    problems = []
    if not booking.get("id"):
        problems.append("missing id")
    value = booking.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 1:
        problems.append(f"tax_rate below 1: {value}")
    if len(str(booking.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 100:
        problems.append(f"tax_rate below 100: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def filter_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 5:
        problems.append(f"quantity below 5: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
