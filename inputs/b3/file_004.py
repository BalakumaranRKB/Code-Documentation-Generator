"""Generated sample module (51 lines target, seed 1004) for load testing."""

def calculate_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("weight")
    if value is None:
        problems.append("missing weight")
    elif not isinstance(value, (int, float)):
        problems.append("weight must be a number")
    elif value < 1:
        problems.append(f"weight below 1: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def validate_bookings(booking: dict) -> list[str]:
    """Return a list of validation problems for a single booking (empty if valid)."""
    problems = []
    if not booking.get("id"):
        problems.append("missing id")
    value = booking.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 100:
        problems.append(f"price below 100: {value}")
    if len(str(booking.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_invoices(invoices: list[dict], min_weight: float = 250) -> dict:
    """Score invoices for a list of invoices.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }

def refresh_customers(customers: list[dict]) -> dict[str, list[dict]]:
    """Group customers by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in customers:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups
