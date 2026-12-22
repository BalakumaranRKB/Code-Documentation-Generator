"""Generated sample module (46 lines target, seed 1025) for load testing."""

def validate_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("amount")
    if value is None:
        problems.append("missing amount")
    elif not isinstance(value, (int, float)):
        problems.append("amount must be a number")
    elif value < 1:
        problems.append(f"amount below 1: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def export_products(product: dict) -> list[str]:
    """Return a list of validation problems for a single product (empty if valid)."""
    problems = []
    if not product.get("id"):
        problems.append("missing id")
    value = product.get("weight")
    if value is None:
        problems.append("missing weight")
    elif not isinstance(value, (int, float)):
        problems.append("weight must be a number")
    elif value < 10:
        problems.append(f"weight below 10: {value}")
    if len(str(product.get("name", ""))) > 120:
        problems.append("name too long")
    return problems

def merge_inventory_items(inventory_item: dict) -> list[str]:
    """Return a list of validation problems for a single inventory_item (empty if valid)."""
    problems = []
    if not inventory_item.get("id"):
        problems.append("missing id")
    value = inventory_item.get("price")
    if value is None:
        problems.append("missing price")
    elif not isinstance(value, (int, float)):
        problems.append("price must be a number")
    elif value < 250:
        problems.append(f"price below 250: {value}")
    if len(str(inventory_item.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
