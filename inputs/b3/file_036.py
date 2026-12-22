"""Generated sample module (42 lines target, seed 1036) for load testing."""

def refresh_accounts(accounts: list[dict], min_quantity: float = 250) -> dict:
    """Refresh accounts for a list of accounts.

    Skips records whose quantity is missing or below ``min_quantity`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in accounts if r.get("quantity") is not None and r["quantity"] >= min_quantity]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["quantity"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["quantity"] for r in kept),
    }

def calculate_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``status`` field.

    Records without a ``status`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("status", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("priority", 0), reverse=True)
    return groups

def merge_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("quantity")
    if value is None:
        problems.append("missing quantity")
    elif not isinstance(value, (int, float)):
        problems.append("quantity must be a number")
    elif value < 100:
        problems.append(f"quantity below 100: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
