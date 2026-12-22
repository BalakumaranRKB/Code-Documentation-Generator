"""Generated sample module (45 lines target, seed 1031) for load testing."""

def group_reports(report: dict) -> list[str]:
    """Return a list of validation problems for a single report (empty if valid)."""
    problems = []
    if not report.get("id"):
        problems.append("missing id")
    value = report.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 0:
        problems.append(f"amount below 0: {value}")
    if len(str(report.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def validate_payments(payment: dict) -> list[str]:
    """Return a list of validation problems for a single payment (empty if valid)."""
    problems = []
    if not payment.get("id"):
        problems.append("missing id")
    value = payment.get("priority")
    if value is None:
        problems.append("missing priority")
    elif not isinstance(value, (int, float)):
        problems.append("priority must be a number")
    elif value < 250:
        problems.append(f"priority below 250: {value}")
    if len(str(payment.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def apply_discount_to_inventory_items(inventory_items: list[dict], min_tax_rate: float = 5) -> dict:
    """Apply discount to inventory items for a list of inventory_items.

    Skips records whose tax_rate is missing or below ``min_tax_rate`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in inventory_items if r.get("tax_rate") is not None and r["tax_rate"] >= min_tax_rate]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["tax_rate"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["tax_rate"] for r in kept),
    }
