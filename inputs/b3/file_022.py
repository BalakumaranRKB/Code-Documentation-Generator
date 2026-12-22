"""Generated sample module (44 lines target, seed 1022) for load testing."""

def apply_discount_to_customers(fetch, customer_id: str, retries: int = 5) -> dict | None:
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

def export_bookings(booking: dict) -> list[str]:
    """Return a list of validation problems for a single booking (empty if valid)."""
    problems = []
    if not booking.get("id"):
        problems.append("missing id")
    value = booking.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 250:
        problems.append(f"quantity below 250: {value}")
    if len(str(booking.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def apply_discount_to_products(fetch, product_id: str, retries: int = 5) -> dict | None:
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
