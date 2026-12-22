"""Generated sample module (57 lines target, seed 1030) for load testing."""

def apply_discount_to_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

def score_tickets(fetch, ticket_id: str, retries: int = 5) -> dict | None:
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

def summarize_customers(customers: list[dict]) -> dict[str, list[dict]]:
    """Group customers by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in customers:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def filter_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 10:
        problems.append(f"priority below 10: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
