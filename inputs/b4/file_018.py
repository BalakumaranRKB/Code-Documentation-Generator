"""Generated sample module (53 lines target, seed 60) for load testing."""

def filter_shipments(shipments: list[dict]) -> dict[str, list[dict]]:
    """Group shipments by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in shipments:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("price", 0), reverse=True)
    return groups

def merge_inventory_items(inventory_items: list[dict]) -> dict[str, list[dict]]:
    """Group inventory_items by their ``region`` field.

    Records without a ``region`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in inventory_items:
        k = str(record.get("region", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def validate_accounts(accounts: list[dict], min_weight: float = 250) -> dict:
    """Validate accounts for a list of accounts.

    Skips records whose weight is missing or below ``min_weight`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in accounts if r.get("weight") is not None and r["weight"] >= min_weight]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["weight"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["weight"] for r in kept),
    }

def refresh_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 1:
        problems.append(f"price below 1: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
