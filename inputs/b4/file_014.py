"""Generated sample module (61 lines target, seed 56) for load testing."""

def score_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 10:
        problems.append(f"amount below 10: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_sessions(sessions: list[dict]) -> dict[str, list[dict]]:
    """Group sessions by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in sessions:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("balance", 0), reverse=True)
    return groups

def group_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 5:
        problems.append(f"quantity below 5: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_recipes(recipes: list[dict]) -> dict[str, list[dict]]:
    """Group recipes by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in recipes:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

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
        """Return the ``n`` items with the highest ``price``."""
        return sorted(self._items.values(), key=lambda r: r.get("price", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
