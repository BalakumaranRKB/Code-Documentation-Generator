"""Generated sample module (45 lines target, seed 1034) for load testing."""

def validate_tickets(tickets: list[dict], min_quantity: float = 0) -> dict:
    """Validate tickets for a list of tickets.

    Skips records whose quantity is missing or below ``min_quantity`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("quantity") is not None and r["quantity"] >= min_quantity]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["quantity"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["quantity"] for r in kept),
    }

def calculate_accounts(accounts: list[dict]) -> dict[str, list[dict]]:
    """Group accounts by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in accounts:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("weight", 0), reverse=True)
    return groups

def merge_payments(payments: list[dict], min_amount: float = 1) -> dict:
    """Merge payments for a list of payments.

    Skips records whose amount is missing or below ``min_amount`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in payments if r.get("amount") is not None and r["amount"] >= min_amount]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["amount"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["amount"] for r in kept),
    }
