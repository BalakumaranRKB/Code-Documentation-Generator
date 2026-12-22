"""Generated sample module (53 lines target, seed 1024) for load testing."""

def validate_sessions(session: dict) -> list[str]:
    """Return a list of validation problems for a single session (empty if valid)."""
    problems = []
    if not session.get("id"):
        problems.append("missing id")
    value = session.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 10:
        problems.append(f"tax_rate below 10: {value}")
    if len(str(session.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_tickets(ticket: dict) -> list[str]:
    """Return a list of validation problems for a single ticket (empty if valid)."""
    problems = []
    if not ticket.get("id"):
        problems.append("missing id")
    value = ticket.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 10:
        problems.append(f"quantity below 10: {value}")
    if len(str(ticket.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def refresh_sessions(sessions: list[dict], min_priority: float = 10) -> dict:
    """Refresh sessions for a list of sessions.

    Skips records whose priority is missing or below ``min_priority`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in sessions if r.get("priority") is not None and r["priority"] >= min_priority]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["priority"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["priority"] for r in kept),
    }

def refresh_reports(reports: list[dict], min_price: float = 10) -> dict:
    """Refresh reports for a list of reports.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in reports if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }
