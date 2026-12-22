"""How much of a file did the docs cover? Evidence for the chunking decision (README §6).

B1's 5,000-line file ended with stop_reason "end_turn" but documented only part of ~250
functions/classes, so stop_reason alone can't tell complete docs from a summary.

Signal used here: of the function/class names defined in the code (found with `ast`), how
many appear at least once in the documentation as a whole word. It is a rough lower bar:
a name in a list counts as "documented", and repeated names (every __init__) count once.
"""
import ast
import re


def defined_names(python_code):
    """Unique function, method and class names, in order of appearance. None if it doesn't parse."""
    try:
        tree = ast.parse(python_code)
    except (SyntaxError, ValueError):
        return None
    names = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name not in names:
                names.append(node.name)
    return names


def coverage(python_code, documentation):
    """{"total_names", "documented_names", "coverage"} (coverage is 0-1, or None)."""
    names = defined_names(python_code)
    if names is None:
        return {'total_names': None, 'documented_names': None, 'coverage': None}
    documented = [n for n in names
                  if re.search(rf'(?<![A-Za-z0-9_]){re.escape(n)}(?![A-Za-z0-9_])', documentation)]
    total = len(names)
    return {
        'total_names': total,
        'documented_names': len(documented),
        'coverage': round(len(documented) / total, 3) if total else None,
    }
