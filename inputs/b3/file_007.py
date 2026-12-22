"""Generated sample module (45 lines target, seed 1007) for load testing."""

def validate_tickets(tickets: list[dict]) -> dict[str, list[dict]]:
    """Group tickets by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in tickets:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

def validate_suppliers(suppliers: list[dict], min_weight: float = 100) -> dict:
    """Validate suppliers for a list of suppliers.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in suppliers if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }

def group_inventory_items(inventory_items: list[dict], min_rating: float = 250) -> dict:
    """Group inventory items for a list of inventory_items.

    Skips records whose rating is missing or below ``min_rating`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in inventory_items if r.get("rating") is not None and r["rating"] >= min_rating]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["rating"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["rating"] for r in kept),
    }
