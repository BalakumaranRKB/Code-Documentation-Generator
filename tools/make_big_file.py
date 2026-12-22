"""Generate a large, realistic Python file to use as load-test input.

Produces functions and classes with real bodies, type hints and docstrings
(not `pass` one-liners), so the model has real work to do per line.
Output is deterministic for a given --seed, so runs are comparable.

Usage:
    uv run tools/make_big_file.py --lines 500                  # -> inputs/big_500.py
    uv run tools/make_big_file.py --lines 2000 --out inputs/huge.py --seed 7

    # many files of random size (Phase 1 B4): 100 files of 50-150 lines -> inputs/b4/
    uv run tools/make_big_file.py --count 100 --min-lines 50 --max-lines 150 --out-dir inputs/b4
"""
import argparse
import ast
import random
from pathlib import Path

NOUNS = ["order", "invoice", "customer", "product", "shipment", "payment", "account",
         "inventory_item", "supplier", "recipe", "booking", "report", "session", "ticket"]
VERBS = ["validate", "calculate", "normalize", "summarize", "filter", "merge",
         "apply_discount_to", "reconcile", "score", "group", "export", "refresh"]
FIELDS = ["amount", "quantity", "price", "weight", "rating", "priority", "balance", "tax_rate"]


def camel(s):
    return "".join(p.capitalize() for p in s.split("_"))


def make_function(rng, name, noun):
    field = rng.choice(FIELDS)
    threshold = rng.choice([0, 1, 5, 10, 100, 250])
    kind = rng.randrange(4)
    if kind == 0:  # filter + aggregate
        return f'''
def {name}({noun}s: list[dict], min_{field}: float = {threshold}) -> dict:
    """{name.replace("_", " ").capitalize()} for a list of {noun}s.

    Skips records whose {field} is missing or below ``min_{field}`` and
    returns simple statistics about the rest.
    """
    kept = [r for r in {noun}s if r.get("{field}") is not None and r["{field}"] >= min_{field}]
    if not kept:
        return {{"count": 0, "total": 0.0, "average": 0.0}}
    total = sum(r["{field}"] for r in kept)
    return {{
        "count": len(kept),
        "total": round(total, 2),
        "average": round(total / len(kept), 2),
        "max": max(r["{field}"] for r in kept),
    }}
'''
    if kind == 1:  # grouping
        key = rng.choice(["status", "region", "category", "owner"])
        return f'''
def {name}({noun}s: list[dict]) -> dict[str, list[dict]]:
    """Group {noun}s by their ``{key}`` field.

    Records without a ``{key}`` are placed under ``"unknown"``.
    """
    groups: dict[str, list[dict]] = {{}}
    for record in {noun}s:
        k = str(record.get("{key}", "unknown")).lower()
        groups.setdefault(k, []).append(record)
    for k in groups:
        groups[k].sort(key=lambda r: r.get("{field}", 0), reverse=True)
    return groups
'''
    if kind == 2:  # validation with errors
        return f'''
def {name}({noun}: dict) -> list[str]:
    """Return a list of validation problems for a single {noun} (empty if valid)."""
    problems = []
    if not {noun}.get("id"):
        problems.append("missing id")
    value = {noun}.get("{field}")
    if value is None:
        problems.append("missing {field}")
    elif not isinstance(value, (int, float)):
        problems.append("{field} must be a number")
    elif value < {threshold}:
        problems.append(f"{field} below {threshold}: {{value}}")
    if len(str({noun}.get("name", ""))) > 120:
        problems.append("name too long")
    return problems
'''
    # kind == 3: retry/IO-ish helper
    return f'''
def {name}(fetch, {noun}_id: str, retries: int = {rng.choice([2, 3, 5])}) -> dict | None:
    """Fetch a {noun} by id, retrying on ``TimeoutError``.

    ``fetch`` is any callable taking an id and returning a dict.
    Returns ``None`` if every attempt times out.
    """
    import time

    delay = 0.1
    for attempt in range(retries + 1):
        try:
            result = fetch({noun}_id)
            result["fetched_on_attempt"] = attempt + 1
            return result
        except TimeoutError:
            if attempt == retries:
                return None
            time.sleep(delay)
            delay *= 2
    return None
'''


def make_class(rng, idx):
    noun = rng.choice(NOUNS)
    field = rng.choice(FIELDS)
    cls = f"{camel(noun)}Store{idx}"
    return f'''
class {cls}:
    """In-memory store for {noun} records keyed by id."""

    def __init__(self, max_size: int = {rng.choice([100, 500, 1000])}):
        self.max_size = max_size
        self._items: dict[str, dict] = {{}}

    def add(self, item: dict) -> None:
        """Add or replace an item. Raises ``ValueError`` if the store is full."""
        if "id" not in item:
            raise ValueError("item needs an 'id'")
        if item["id"] not in self._items and len(self._items) >= self.max_size:
            raise ValueError(f"store full ({{self.max_size}} items)")
        self._items[item["id"]] = item

    def get(self, item_id: str) -> dict | None:
        """Return the item with ``item_id``, or ``None``."""
        return self._items.get(item_id)

    def top(self, n: int = 5) -> list[dict]:
        """Return the ``n`` items with the highest ``{field}``."""
        return sorted(self._items.values(), key=lambda r: r.get("{field}", 0), reverse=True)[:n]

    def __len__(self) -> int:
        return len(self._items)
'''


def generate(target_lines, seed):
    rng = random.Random(seed)
    parts = [f'"""Generated sample module ({target_lines} lines target, seed {seed}) for load testing."""\n']
    used = set()
    i = 0
    while sum(p.count("\n") for p in parts) < target_lines:
        i += 1
        if i % 5 == 0:
            parts.append(make_class(rng, i))
        else:
            noun = rng.choice(NOUNS)
            name = f"{rng.choice(VERBS)}_{noun}s"
            while name in used:
                name = f"{name}_{i}"
            used.add(name)
            parts.append(make_function(rng, name, noun))
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lines", type=int, help="approximate number of lines to generate (single file)")
    ap.add_argument("--seed", type=int, default=42, help="random seed (same seed = same file)")
    ap.add_argument("--out", help="output path (default inputs/big_<lines>.py)")
    ap.add_argument("--count", type=int, help="generate this many files instead of one")
    ap.add_argument("--min-lines", type=int, default=50, help="with --count: smallest file (default 50)")
    ap.add_argument("--max-lines", type=int, default=150, help="with --count: largest file (default 150)")
    ap.add_argument("--out-dir", default="inputs/batch", help="with --count: folder (default inputs/batch)")
    args = ap.parse_args()

    if args.count:
        rng = random.Random(args.seed)
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        total = 0
        for i in range(1, args.count + 1):
            lines = rng.randint(args.min_lines, args.max_lines)
            code = generate(lines, args.seed + i)
            ast.parse(code)
            (out_dir / f"file_{i:03d}.py").write_text(code, encoding="utf-8")
            total += code.count("\n")
        print(f"Wrote {args.count} files to {out_dir}: {total} lines total, "
              f"~{total // args.count} lines each")
        return

    if not args.lines:
        ap.error("give --lines N (one file) or --count K (many files)")
    code = generate(args.lines, args.seed)
    ast.parse(code)  # guarantee the output is valid Python
    out = Path(args.out or f"inputs/big_{args.lines}.py")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(code, encoding="utf-8")
    print(f"Wrote {out}: {code.count(chr(10))} lines, {len(code)} chars")


if __name__ == "__main__":
    main()
