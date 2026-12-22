"""Generated sample module (47 lines target, seed 1011) for load testing."""

def filter_payments(payments: list[dict]) -> dict[str, list[dict]]:
    """Group payments by their ``owner`` field.

    Records without a ``owner`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {}
    for record in payments:
        k = str(record.get("owner", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("amount", 0), reverse=True)
    return groups

def export_accounts(account: dict) -> list[str]:
    """Return a list of validation problems for a single account (empty if valid)."""
    problems = []
    if not account.get("id"):
        problems.append("missing id")
    value = account.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 100:
        problems.append(f"tax_rate below 100: {value}")
    if len(str(account.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def calculate_customers(customer: dict) -> list[str]:
    """Return a list of validation problems for a single customer (empty if valid)."""
    problems = []
    if not customer.get("id"):
        problems.append("missing id")
    value = customer.get("tax_rate")
    if value is None:
        problems.append("missing tax_rate")
    elif not isinstance(value, (int, float)):
        problems.append("tax_rate must be a number")
    elif value < 250:
        problems.append(f"tax_rate below 250: {value}")
    if len(str(customer.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def refresh_tickets(tickets: list[dict], min_balance: float = 100) -> dict:
    """Refresh tickets for a list of tickets.

    Skips records whose balance is missing or below ``min_balance`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in tickets if r.get("balance") is not None and r["balance"] >= min_balance]
    if not kept:
        return {"count": 0, "total": 0.0, "average": 0.0}
    total = sum(r["balance"] for r in kept)
    return {
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["balance"] for r in kept),
    }
