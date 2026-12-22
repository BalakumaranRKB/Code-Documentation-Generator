"""Generated sample module (40 lines target, seed 1039) for load testing."""

def export_bookings(bookings: list[dict], min_price: float = 1) -> dict:
    """Export bookings for a list of bookings.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in bookings if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def summarize_orders(orders: list[dict]) -> dict[str, list[dict]]:
    """Group orders by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in orders:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("balance", 0), reverse=True)
    return groups

def normalize_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 0:
        problems.append(f"amount below 0: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
