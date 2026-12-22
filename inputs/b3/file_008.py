"""Generated sample module (57 lines target, seed 1008) for load testing."""

def reconcile_suppliers(suppliers: list[dict], min_priority: float = 0) -> dict:
    """Reconcile suppliers for a list of suppliers.

    Skips records whose priority is missing or below ``min_priority`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in suppliers if r.get("priority") is not None and r["priority"] >= min_priority]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["priority"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["priority"] for r in kept),
    }

def export_orders(orders: list[dict], min_price: float = 250) -> dict:
    """Export orders for a list of orders.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in orders if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }

def merge_recipes(recipe: dict) -> list[str]:
    """Return a list of validation problems for a single recipe (empty if valid)."""
    problems = []
    if not recipe.get("id"):
        problems.append("missing id")
    value = recipe.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 100:
        problems.append(f"amount below 100: {value}")
    if len(str(recipe.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_shipments(shipments: list[dict], min_tax_rate: float = 1) -> dict:
    """Summarize shipments for a list of shipments.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in shipments if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }
