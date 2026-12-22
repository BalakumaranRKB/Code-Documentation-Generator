"""What we ask Claude, how we name the answer, and what it costs.

Shared by every function. Imports nothing heavy (no anthropic, no boto3), so the
submit and status Lambdas can use it without a slow cold start.
"""
import hashlib

# Claude Haiku 4.5 model and pricing (per million tokens)
MODEL = "claude-haiku-4-5"
INPUT_TOKEN_PRICE = 1.00  # $1 per million input tokens
OUTPUT_TOKEN_PRICE = 5.00  # $5 per million output tokens

# PROMPT_VERSION is part of the cache key. RULE: any edit to build_prompt() -> bump it
# ("v1" -> "v2"), so every request misses once and gets docs from the new prompt.
PROMPT_VERSION = "v1"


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


def make_cache_key(python_code):
    """sha256(code with CRLF -> LF) + ":" + MODEL + ":" + PROMPT_VERSION.

    Line endings are normalised so a Windows (CRLF) copy of a file gets the same key.
    Nothing else is stripped: in Python, whitespace is meaning.
    """
    normalised = python_code.replace('\r\n', '\n')
    digest = hashlib.sha256(normalised.encode('utf-8')).hexdigest()
    return f"{digest}:{MODEL}:{PROMPT_VERSION}"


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
