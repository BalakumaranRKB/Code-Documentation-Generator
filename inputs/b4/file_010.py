"""Generated sample module (63 lines target, seed 52) for load testing."""

def validate_shipments(fetch, shipment_id: str, retries: int = 2) -> dict | None:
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

def normalize_customers(customer: dict) -> list[str]:
    """Return a list of validation problems for a single customer (empty if valid)."""
    problems = []
    if not customer.get("id"):
        problems.append("missing id")
    value = customer.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 1:
        problems.append(f"balance below 1: {value}")
    if len(str(customer.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_inventory_items(fetch, inventory_item_id: str, retries: int = 3) -> dict | None:
    """Fetch a inventory_item by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch(inventory_item_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None

def summarize_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("quantity", 0), reverse=True)
    return groups
