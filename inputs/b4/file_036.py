"""Generated sample module (50 lines target, seed 78) for load testing."""

def summarize_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 5:
        problems.append(f"quantity below 5: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def apply_discount_to_reports(reports: list[dict]) -> dict[str, list[dict]]:
    """Group reports by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in reports:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def export_sessions(fetch, session_id: str, retries: int = 3) -> dict | None:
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
