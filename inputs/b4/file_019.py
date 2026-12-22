"""Generated sample module (61 lines target, seed 61) for load testing."""

def normalize_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("weight")
    if value is None:
        problems.append("missing weight")
    elif not isinstance(value, (int, float)):
        problems.append("weight must be a number")
    elif value < 5:
        problems.append(f"weight below 5: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def refresh_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 10:
        problems.append(f"amount below 10: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_payments(payment: dict) -> list[str]:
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

def merge_customers(customers: list[dict], min_amount: float = 100) -> dict:
    """Merge customers for a list of customers.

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
