"""Generated sample module (40 lines target, seed 1026) for load testing."""

def reconcile_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("rating")
    if value is None:
        problems.append("missing rating")
    elif not isinstance(value, (int, float)):
        problems.append("rating must be a number")
    elif value < 10:
        problems.append(f"rating below 10: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def group_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 10:
        problems.append(f"balance below 10: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_sessions(fetch, session_id: str, retries: int = 5) -> dict | None:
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
