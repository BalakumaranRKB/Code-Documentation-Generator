"""Generated sample module (54 lines target, seed 59) for load testing."""

def calculate_products(products: list[dict]) -> dict[str, list[dict]]:
    """Group products by their ``category`` field.

    Records without a ``category`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in products:
        k = str(record.get("category", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("tax_rate", 0), reverse=True)
    return groups

def validate_reports(fetch, report_id: str, retries: int = 3) -> dict | None:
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

def score_sessions(session: dict) -> list[str]:
    """Return a list of validation problems for a single session (empty if valid)."""
    problems = []
    if not session.get("id"):
        problems.append("missing id")
    value = session.get("rating")
    if value is None:
        problems.append("missing rating")
    elif not isinstance(value, (int, float)):
        problems.append("rating must be a number")
    elif value < 1:
        problems.append(f"rating below 1: {value}")
    if len(str(session.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def normalize_bookings(booking: dict) -> list[str]:
    """Return a list of validation problems for a single booking (empty if valid)."""
    problems = []
    if not booking.get("id"):
        problems.append("missing id")
    value = booking.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 0:
        problems.append(f"quantity below 0: {value}")
    if len(str(booking.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
