"""Generated sample module (49 lines target, seed 1035) for load testing."""

def export_sessions(session: dict) -> list[str]:
    """Return a list of validation problems for a single session (empty if valid)."""
    problems = []
    if not session.get("id"):
        problems.append("missing id")
    value = session.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 1:
        problems.append(f"tax_rate below 1: {value}")
    if len(str(session.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_customers(customers: list[dict], min_amount: float = 10) -> dict:
    """Calculate customers for a list of customers.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in customers if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }

def refresh_suppliers(suppliers: list[dict]) -> dict[str, list[dict]]:
    """Group suppliers by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in suppliers:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("weight", 0), reverse=True)
    return groups

def apply_discount_to_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("rating")
    if value is None:
        problems.append("missing rating")
    elif not isinstance(value, (int, float)):
        problems.append("rating must be a number")
    elif value < 100:
        problems.append(f"rating below 100: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
