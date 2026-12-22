"""Generated sample module (47 lines target, seed 1050) for load testing."""

def group_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 10:
        problems.append(f"balance below 10: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_tickets(fetch, ticket_id: str, retries: int = 2) -> dict | None:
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

def apply_discount_to_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 100:
        problems.append(f"balance below 100: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
