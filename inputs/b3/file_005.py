"""Generated sample module (42 lines target, seed 1005) for load testing."""

def apply_discount_to_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("balance")
    if value is None:
        problems.append("missing balance")
    elif not isinstance(value, (int, float)):
        problems.append("balance must be a number")
    elif value < 100:
        problems.append(f"balance below 100: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def score_payments(payments: list[dict], min_price: float = 10) -> dict:
    """Score payments for a list of payments.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in payments if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def merge_recipes(recipes: list[dict], min_priority: float = 1) -> dict:
    """Merge recipes for a list of recipes.

    Skips records whose priority is missing or below ``min_priority`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in recipes if r.get("priority") is not None and r["priority"] >= min_priority]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["priority"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["priority"] for r in kept),
    }
