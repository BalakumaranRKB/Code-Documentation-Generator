"""Generated sample module (60 lines target, seed 1040) for load testing."""

def normalize_shipments(shipment: dict) -> list[str]:
    """Return a list of validation problems for a single shipment (empty if valid)."""
    problems = []
    if not shipment.get("id"):
        problems.append("missing id")
    value = shipment.get("weight")
    if value is None:
        problems.append("missing weight")
    elif not isinstance(value, (int, float)):
        problems.append("weight must be a number")
    elif value < 250:
        problems.append(f"weight below 250: {value}")
    if len(str(shipment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def filter_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 5:
        problems.append(f"amount below 5: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def group_shipments(fetch, shipment_id: str, retries: int = 5) -> dict | None:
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

def summarize_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 0:
        problems.append(f"priority below 0: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
