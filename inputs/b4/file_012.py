"""Generated sample module (144 lines target, seed 54) for load testing."""

def reconcile_customers(fetch, customer_id: str, retries: int = 3) -> dict | None:
    """Fetch a customer by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(customer_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def reconcile_products(fetch, product_id: str, retries: int = 2) -> dict | None:
    """Fetch a product by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(product_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def summarize_reports(fetch, report_id: str, retries: int = 5) -> dict | None:
    """Fetch a report by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(report_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def score_invoices(invoice: dict) -> list[str]:
    """Return a list of validation problems for a single invoice (empty if valid)."""
    problems = []
    if not invoice.get("id"):
        problems.append("missing id")
    value = invoice.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 100:
        problems.append(f"priority below 100: {value}")
    if len(str(invoice.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

class AccountStore5:
    """In-memory store for account records keyed by id."""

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
        """Return the ``n`` items with the highest ``rating``."""
        return sorted(self._items.values(), key=lambda r: r.get("rating", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)

def calculate_customers(fetch, customer_id: str, retries: int = 5) -> dict | None:
    """Fetch a customer by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(customer_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def apply_discount_to_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 5:
        problems.append(f"amount below 5: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups
