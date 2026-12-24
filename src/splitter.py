"""AST-boundary code splitter and Markdown assembler for large Python files.

Why this exists (ADR-005):
  A single Claude call settles around ~2,000-5,000 output tokens regardless of max_tokens,
  giving 100% function coverage up to ~165 lines but ~10% coverage at 5,000 lines.

How it splits:
  - Files <= threshold_lines (default 200) or with SyntaxError -> returns None (single call).
  - Extracts shared file header context (module docstring, imports, top-level constants).
  - Extracts a compact AST skeleton (all signatures + 1-line docstrings, no bodies) for 1
    overview call.
  - Packs consecutive top-level functions and small classes into pieces <= max_chunk_lines
    (default 150), preserving @decorators and contiguous leading # comments.
  - Splits oversized classes (> max_chunk_lines) along method boundaries, attaching the
    class header + docstring + attributes + __init__ as read-only context for later pieces.
"""
import ast
import re
from dataclasses import dataclass

MAX_HEADER_LINES = 80
MAX_INIT_CONTEXT_LINES = 45


@dataclass
class CodeChunk:
    index: int
    kind: str                  # "top_level" or "class_methods"
    code: str                  # target Python code slice to document
    names: list[str]           # target definition names in this chunk
    line_count: int
    class_name: str | None = None
    class_header: str = ""     # read-only class header + __init__ context for split classes
    is_first_of_class: bool = False


@dataclass
class SplitPlan:
    total_lines: int
    header_context: str
    skeleton: str
    chunks: list[CodeChunk]


def _node_first_line(node):
    """1-based line where `node` begins, including any @decorators."""
    decorators = getattr(node, "decorator_list", None) or []
    return min([node.lineno] + [d.lineno for d in decorators])


def _span_with_leading_comments(node, lines, floor_0):
    """Return (start_0, end_0, text) for `node`, capturing contiguous same-indent # comments."""
    start_0 = max(floor_0, _node_first_line(node) - 1)
    end_0 = getattr(node, "end_lineno", node.lineno)
    if start_0 < len(lines):
        base_indent = len(lines[start_0]) - len(lines[start_0].lstrip())
        i = start_0 - 1
        while i >= floor_0:
            stripped = lines[i].strip()
            indent = len(lines[i]) - len(lines[i].lstrip())
            if stripped.startswith("#") and indent == base_indent:
                start_0 = i
                i -= 1
            else:
                break
    return start_0, end_0, "\n".join(lines[start_0:end_0])


def _is_module_docstring(stmt, index):
    return (
        index == 0
        and isinstance(stmt, ast.Expr)
        and isinstance(stmt.value, ast.Constant)
        and isinstance(stmt.value.value, str)
    )


def _is_header_constant(stmt, lines):
    """Short top-level constant or type-alias assignments safe to share as file context."""
    if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
        return False
    span_lines = getattr(stmt, "end_lineno", stmt.lineno) - stmt.lineno + 1
    if span_lines > 10:
        return False
    targets = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
    names = [t.id for t in targets if isinstance(t, ast.Name)]
    if not names:
        return False
    # Treat ALL_CAPS constants and PascalCase / TypeAlias bindings as shared header context.
    return all(n.isupper() or (n[0].isupper() and "_" not in n) for n in names)


def _signature_header(node, lines):
    """Exact decorator + def/class signature lines up to the first body statement."""
    start_0 = _node_first_line(node) - 1
    first_body = node.body[0]
    body_start_0 = _node_first_line(first_body) - 1
    if body_start_0 <= start_0:
        # Single-line definition such as `def f(x): return x`
        line = lines[start_0]
        colon = line.find(":")
        return line[: colon + 1] if colon != -1 else line
    return "\n".join(lines[start_0:body_start_0]).rstrip()


def _one_line_doc(node):
    doc = ast.get_docstring(node)
    if not doc:
        return None
    first = doc.strip().splitlines()[0].strip()
    return first[:140]


def _build_skeleton(tree, lines):
    """Compact Python outline of the whole file (signatures + 1-line docstrings, no bodies)."""
    parts = []
    mod_doc = ast.get_docstring(tree)
    if mod_doc:
        summary = "\n".join(mod_doc.strip().splitlines()[:6])
        parts.append(f'"""{summary}"""')

    for idx, stmt in enumerate(tree.body):
        if _is_module_docstring(stmt, idx):
            continue
        if isinstance(stmt, (ast.Import, ast.ImportFrom)) or _is_header_constant(stmt, lines):
            s0 = _node_first_line(stmt) - 1
            e0 = getattr(stmt, "end_lineno", stmt.lineno)
            parts.append("\n".join(lines[s0:e0]))
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            sig = _signature_header(stmt, lines)
            doc = _one_line_doc(stmt)
            body = f'    """{doc}"""' if doc else "    ..."
            parts.append(f"{sig}\n{body}")
        elif isinstance(stmt, ast.ClassDef):
            cls_lines = [_signature_header(stmt, lines)]
            doc = _one_line_doc(stmt)
            if doc:
                cls_lines.append(f'    """{doc}"""')
            methods = [m for m in stmt.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            for child in stmt.body:
                if isinstance(child, (ast.Assign, ast.AnnAssign)):
                    cs0 = _node_first_line(child) - 1
                    ce0 = getattr(child, "end_lineno", child.lineno)
                    if ce0 - cs0 <= 3:
                        cls_lines.extend(lines[cs0:ce0])
                elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    msig = _signature_header(child, lines)
                    mdoc = _one_line_doc(child)
                    mbody = f'        """{mdoc}"""' if mdoc else "        ..."
                    cls_lines.append(f"{msig}\n{mbody}")
            if not methods and not doc:
                cls_lines.append("    ...")
            parts.append("\n".join(cls_lines))
        else:
            s0 = _node_first_line(stmt) - 1
            first_line = lines[s0].strip() if s0 < len(lines) else ""
            if first_line:
                parts.append(f"# Top-level block: {first_line[:100]}")

    return "\n\n".join(parts)


def _split_large_class(cls_node, cls_start_0, lines, max_chunk_lines):
    """Split an oversized ClassDef along method boundaries into <= max_chunk_lines pieces."""
    methods = [m for m in cls_node.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if not methods:
        cls_end_0 = getattr(cls_node, "end_lineno", cls_node.lineno)
        text = "\n".join(lines[cls_start_0:cls_end_0])
        return [CodeChunk(
            index=0, kind="top_level", code=text,
            names=[cls_node.name], line_count=cls_end_0 - cls_start_0,
        )]

    first_method_0 = _node_first_line(methods[0]) - 1
    # Everything from @decorators / `class Name:` up to the first method (docstring + class attrs).
    class_prefix = "\n".join(lines[cls_start_0:first_method_0]).rstrip()

    # Capture __init__ (or its signature if huge) so continuation chunks understand `self` attrs.
    init_context = ""
    for m in methods:
        if m.name == "__init__":
            is0 = _node_first_line(m) - 1
            ie0 = getattr(m, "end_lineno", m.lineno)
            if ie0 - is0 <= MAX_INIT_CONTEXT_LINES:
                init_context = "\n".join(lines[is0:ie0])
            else:
                init_context = _signature_header(m, lines) + "\n        ..."
            break

    continuation_header = class_prefix
    if init_context:
        continuation_header = f"{class_prefix}\n\n{init_context}"

    # Extract each method (and any interleaved class attributes after the first method).
    items = []
    floor_0 = first_method_0
    for child in cls_node.body:
        c_first_0 = _node_first_line(child) - 1
        if c_first_0 < first_method_0:
            continue
        s0, e0, text = _span_with_leading_comments(child, lines, floor_0)
        floor_0 = e0
        m_names = ([f"{cls_node.name}.{child.name}"]
                   if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else [])
        items.append((text, m_names, max(1, e0 - s0)))

    chunks = []
    buf_texts, buf_names, buf_lines = [], [], 0
    prefix_lines = class_prefix.count("\n") + 1

    def flush():
        nonlocal buf_texts, buf_names, buf_lines
        if not buf_texts:
            return
        is_first = len(chunks) == 0
        if is_first:
            code = f"{class_prefix}\n\n" + "\n\n".join(buf_texts)
            names = [cls_node.name] + buf_names
            header = ""
            total_l = prefix_lines + buf_lines
        else:
            code = "\n\n".join(buf_texts)
            names = list(buf_names) or [cls_node.name]
            header = continuation_header
            total_l = buf_lines
        chunks.append(CodeChunk(
            index=0,
            kind="class_methods",
            code=code,
            names=names,
            line_count=total_l,
            class_name=cls_node.name,
            class_header=header,
            is_first_of_class=is_first,
        ))
        buf_texts, buf_names, buf_lines = [], [], 0

    for text, m_names, lcount in items:
        effective_cap = max(1, max_chunk_lines - (prefix_lines if not chunks else 0))
        if buf_texts and (buf_lines + lcount > effective_cap):
            flush()
        buf_texts.append(text)
        buf_names.extend(m_names)
        buf_lines += lcount

    flush()
    return chunks


def split_python_code(python_code, threshold_lines=200, max_chunk_lines=150):
    """Return a SplitPlan when `python_code` should be chunked, or None for single-call mode."""
    normalised = python_code.replace("\r\n", "\n")
    lines = normalised.splitlines()
    total_lines = len(lines)
    if total_lines <= threshold_lines:
        return None

    try:
        tree = ast.parse(normalised)
    except (SyntaxError, ValueError):
        return None

    if not tree.body:
        return None

    header_parts = []
    header_line_budget = MAX_HEADER_LINES
    chunks = []
    buf_texts, buf_names, buf_lines = [], [], 0
    floor_0 = 0

    def flush_top():
        nonlocal buf_texts, buf_names, buf_lines
        if not buf_texts:
            return
        chunks.append(CodeChunk(
            index=0,
            kind="top_level",
            code="\n\n".join(buf_texts),
            names=list(buf_names),
            line_count=buf_lines,
        ))
        buf_texts, buf_names, buf_lines = [], [], 0

    for idx, stmt in enumerate(tree.body):
        s0, e0, text = _span_with_leading_comments(stmt, lines, floor_0)
        floor_0 = e0
        stmt_lines = max(1, e0 - s0)

        if _is_module_docstring(stmt, idx) or isinstance(stmt, (ast.Import, ast.ImportFrom)) or _is_header_constant(stmt, lines):
            if stmt_lines <= header_line_budget:
                header_parts.append(text)
                header_line_budget -= stmt_lines
            continue

        if isinstance(stmt, ast.ClassDef) and stmt_lines > max_chunk_lines:
            flush_top()
            chunks.extend(_split_large_class(stmt, s0, lines, max_chunk_lines))
            continue

        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            stmt_names = [stmt.name]
        elif isinstance(stmt, ast.ClassDef):
            stmt_names = [stmt.name] + [
                f"{stmt.name}.{m.name}"
                for m in stmt.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
        else:
            stmt_names = ["module entry block"]

        if buf_texts and (buf_lines + stmt_lines > max_chunk_lines):
            flush_top()

        buf_texts.append(text)
        buf_names.extend(stmt_names)
        buf_lines += stmt_lines

    flush_top()

    # If the file boiled down to <= 1 chunk anyway, a single call is simpler and cheaper.
    if len(chunks) <= 1:
        return None

    for i, ch in enumerate(chunks):
        ch.index = i

    return SplitPlan(
        total_lines=total_lines,
        header_context="\n".join(header_parts).strip(),
        skeleton=_build_skeleton(tree, lines),
        chunks=chunks,
    )


_TAIL_HEADING_RE = re.compile(
    r"^##\s+(?:\d+\.\s*)?(?:Code Quality|Architecture|Dependencies)",
    re.IGNORECASE | re.MULTILINE,
)


def _strip_duplicate_class_heading(md_text, class_name):
    """Remove a repeated top-level class heading on continuation chunks of a split class."""
    lines = md_text.strip().splitlines()
    if not lines:
        return ""
    first = lines[0].strip()
    if first.startswith("#") and class_name in first and "." not in first:
        # Keep stripping only if the rest still has content (the method entries).
        rest = "\n".join(lines[1:]).strip()
        if rest:
            return rest
    return md_text.strip()


def assemble_chunked_docs(overview_md, chunks, chunk_mds):
    """Deterministically stitch Overview + ordered Chunk Reference sections + Quality/Dependencies."""
    ov = (overview_md or "").strip()
    match = _TAIL_HEADING_RE.search(ov)
    if match:
        intro = ov[: match.start()].strip()
        tail = ov[match.start() :].strip()
    else:
        intro = ov
        tail = ""

    ref_blocks = ["## Functions & Classes Reference"]
    for chunk, raw_md in zip(chunks, chunk_mds):
        body = (raw_md or "").strip()
        if not body:
            continue
        if chunk.kind == "class_methods" and chunk.class_name:
            if chunk.is_first_of_class:
                first_line = body.splitlines()[0] if body.splitlines() else ""
                if chunk.class_name not in first_line:
                    body = f"### Class `{chunk.class_name}`\n\n{body}"
            else:
                body = _strip_duplicate_class_heading(body, chunk.class_name)
        ref_blocks.append(body)

    sections = [s for s in (intro, "\n\n".join(ref_blocks), tail) if s]
    return "\n\n---\n\n".join(sections) + "\n"
