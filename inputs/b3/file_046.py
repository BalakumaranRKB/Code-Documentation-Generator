"""Generated sample module (46 lines target, seed 1046) for load testing."""

def group_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 0:
        problems.append(f"tax_rate below 0: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_payments(payments: list[dict]) -> dict[str, list[dict]]:
    """Group payments by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in payments:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

def filter_shipments(fetch, shipment_id: str, retries: int = 5) -> dict | None:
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
