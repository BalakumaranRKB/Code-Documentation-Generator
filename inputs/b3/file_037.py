"""Generated sample module (40 lines target, seed 1037) for load testing."""

def reconcile_invoices(invoices: list[dict], min_tax_rate: float = 250) -> dict:
    """Reconcile invoices for a list of invoices.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in invoices if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }

def validate_orders(order: dict) -> list[str]:
    """Return a list of validation problems for a single order (empty if valid)."""
    problems = []
    if not order.get("id"):
        problems.append("missing id")
    value = order.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 250:
        problems.append(f"priority below 250: {value}")
    if len(str(order.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def summarize_recipes(recipes: list[dict], min_price: float = 100) -> dict:
    """Summarize recipes for a list of recipes.

    Skips records whose price is missing or below ``min_price`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in recipes if r.get("price") is not None and r["price"] >= min_price]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["price"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["price"] for r in kept),
    }
