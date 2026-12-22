"""Generated sample module (54 lines target, seed 1006) for load testing."""

def validate_payments(payments: list[dict], min_weight: float = 10) -> dict:
    """Validate payments for a list of payments.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in payments if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }

def group_products(products: list[dict], min_priority: float = 250) -> dict:
    """Group products for a list of products.

    Skips records whose priority is missing or below ``min_priority`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in products if r.get("priority") is not None and r["priority"] >= min_priority]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["priority"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["priority"] for r in kept),
    }

def summarize_sessions(sessions: list[dict]) -> dict[str, list[dict]]:
    """Group sessions by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in sessions:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("rating", 0), reverse=True)
    return groups

def validate_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("rating")
    if value is None:
        problems.append("missing rating")
    elif not isinstance(value, (int, float)):
        problems.append("rating must be a number")
    elif value < 0:
        problems.append(f"rating below 0: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
