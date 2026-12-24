"""What we ask Claude, how we name the answer, and what it costs.

Shared by every function. Imports nothing heavy (no anthropic, no boto3), so the
submit and status Lambdas can use it without a slow cold start.
"""
import hashlib

# Claude Haiku 4.5 model and pricing (per million tokens)
MODEL = "claude-haiku-4-5"
INPUT_TOKEN_PRICE = 1.00   # $1 per million input tokens
OUTPUT_TOKEN_PRICE = 5.00  # $5 per million output tokens

# PROMPT_VERSION is part of the cache key. RULE: any edit to prompts or chunking -> bump it
# ("v1" -> "v2"), so old partial big-file entries miss once and get complete chunked docs.
PROMPT_VERSION = "v2"


def build_prompt(python_code):
    return f"""You are an expert Python documentation generator. Analyze the following Python code and generate comprehensive documentation.

The documentation should include:
1. Module/Script Overview: Brief description of what the code does
2. Functions/Classes: Detailed documentation for each function and class including:
   - Purpose and functionality
   - Parameters with types and descriptions
   - Return values with types and descriptions
   - Exceptions raised (if any)
   - Usage examples
3. Code Quality Notes: Any observations about code structure, best practices, or potential improvements
4. Dependencies: List any external libraries used

Python Code:
```python
{python_code}
```

Please provide clear, well-structured documentation in markdown format."""


def build_overview_prompt(skeleton_code):
    """Prompt for the 1 high-level overview call on a chunked Python module.

    Intentionally excludes raw line counts so internal body edits that don't alter signatures,
    imports, or docstrings reuse the cached overview for $0.
    """
    return f"""You are an expert Python documentation generator. Below is the complete structural outline (imports, constants, and all class/function signatures) of a large Python module whose detailed function/class reference is generated separately.

Write ONLY the high-level module sections in clean Markdown using these exact headings:
# Module Overview
Explain what this module does, its main responsibilities, and how its classes/functions fit together.

## Code Quality Notes
Observations on code structure, typing, patterns, and potential improvements.

## Dependencies
List external and standard-library modules imported and how they are used.

IMPORTANT: Do NOT write per-function or per-method parameter/return reference entries here—those are generated separately and inserted under `## Functions & Classes Reference`.

Module Skeleton:
```python
{skeleton_code}
```"""


def build_chunk_prompt(target_code, target_names, header_context="", class_context=""):
    """Prompt for documenting one AST-bounded chunk of functions/classes/methods."""
    names_bullet = ", ".join(f"`{n}`" for n in target_names) if target_names else "all definitions in TARGET CODE"
    ctx_blocks = []
    if header_context:
        ctx_blocks.append(f"Module Imports & Constants (read-only context, do NOT document):\n```python\n{header_context}\n```")
    if class_context:
        ctx_blocks.append(f"Enclosing Class Context (read-only context for `self`, do NOT re-document `__init__`):\n```python\n{class_context}\n```")
    context_section = ("\n\n".join(ctx_blocks) + "\n\n") if ctx_blocks else ""

    heading_rule = (
        "Use `#### \\`method_name\\`` headings for each target method."
        if class_context
        else "Use `### \\`Name\\`` headings for each top-level function or class (and `#### \\`method_name\\`` for methods inside a class)."
    )

    return f"""You are an expert Python documentation generator documenting one section of a larger Python module.

Document EVERY definition listed here: {names_bullet}

For each target function, class, or method include:
- Purpose and functionality
- Parameters with types and descriptions
- Return value with type and description
- Exceptions raised (if any)
- A concise usage example

{heading_rule}
IMPORTANT: Output ONLY the reference documentation for the target code below. Do NOT write a module overview, code quality summary, or dependencies section.

{context_section}TARGET CODE TO DOCUMENT:
```python
{target_code}
```"""


def make_cache_key(python_code):
    """Whole-file key: sha256(code with CRLF -> LF) + ":" + MODEL + ":" + PROMPT_VERSION."""
    normalised = python_code.replace('\r\n', '\n')
    digest = hashlib.sha256(normalised.encode('utf-8')).hexdigest()
    return f"{digest}:{MODEL}:{PROMPT_VERSION}"


def make_piece_cache_key(prompt_text, kind="piece"):
    """Per-piece key in DocCache: `<sha256>:<MODEL>:<PROMPT_VERSION>-<kind>`.

    Uses a distinct `-piece` / `-overview` suffix so piece rows can never collide with
    whole-file keys looked up by submit.py.
    """
    normalised = prompt_text.replace('\r\n', '\n')
    digest = hashlib.sha256(normalised.encode('utf-8')).hexdigest()
    return f"{digest}:{MODEL}:{PROMPT_VERSION}-{kind}"


def calculate_cost(input_tokens, output_tokens):
    """Calculate the cost of API usage based on token counts"""
    input_cost = (input_tokens / 1_000_000) * INPUT_TOKEN_PRICE
    output_cost = (output_tokens / 1_000_000) * OUTPUT_TOKEN_PRICE
    total_cost = input_cost + output_cost

    return {
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'input_cost_usd': round(input_cost, 6),
        'output_cost_usd': round(output_cost, 6),
        'total_cost_usd': round(total_cost, 6)
    }
