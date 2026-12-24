"""The Claude call: SDK client with retries (Feature 2) + one function that returns docs.

Only the sync function (app.py) and the worker import this module. It imports `anthropic`,
which is most of the ~5 s cold start; the submit and status Lambdas must not import it.
"""
import os
import time

import anthropic
from anthropic import Anthropic

import prompt
from jsonlog import log, ms_since

# Feature 2: retries are done by the SDK (see make_client).
# MAX_RETRIES: extra attempts after the first (SDK default 2).
# CLAUDE_TIMEOUT: seconds per attempt (SDK default 600). Sync function: 120 = ~2x the longest
# call seen in Phase 1 (61 s). Worker: 180, because MAX_TOKENS 16K takes up to ~145 s.
# MAX_TOKENS: output cap. Sync function: 8192 (the Phase 1 value). Worker: 16000 (Feature 3).
# Keep CLAUDE_TIMEOUT above the time MAX_TOKENS takes to generate (~110-160 tokens/s measured).
MAX_RETRIES = int(os.environ.get('MAX_RETRIES', '2'))
CLAUDE_TIMEOUT = float(os.environ.get('CLAUDE_TIMEOUT', '120'))
MAX_TOKENS = int(os.environ.get('MAX_TOKENS', '8192'))

# Attempts made by the current Claude call, counted at the HTTP layer so we also know the
# count when the SDK gives up (the exception doesn't carry it). One Lambda instance handles
# one request at a time, so a module-level counter is safe here.
_attempt = {'n': 0, 'request_id': None}


def _on_claude_request(request):
    _attempt['n'] += 1


def _on_claude_response(response):
    """One log line per failed attempt (the SDK retries silently otherwise)."""
    if response.status_code >= 400:
        log("claude_attempt_error", level="WARNING", request_id=_attempt['request_id'],
            attempt=_attempt['n'], status_code=response.status_code,
            retry_after=response.headers.get('retry-after'))


def make_client(**http_kwargs):
    """Anthropic client with SDK retries + attempt counting. http_kwargs: tests pass a fake transport."""
    return Anthropic(
        api_key=os.environ.get('ANTHROPIC_API_KEY'),
        max_retries=MAX_RETRIES,
        timeout=CLAUDE_TIMEOUT,
        http_client=anthropic.DefaultHttpxClient(
            event_hooks={'request': [_on_claude_request], 'response': [_on_claude_response]},
            **http_kwargs),
    )


client = make_client()


def call_claude(prompt_text, request_id):
    """Call Claude; the SDK retries 408/409/429/5xx and connection errors, honouring retry-after.

    Returns (message, retries). On failure the exception gets .retries.
    """
    _attempt['n'] = 0
    _attempt['request_id'] = request_id
    try:
        message = client.messages.create(
            model=prompt.MODEL,
            max_tokens=MAX_TOKENS,
            messages=[{"role": "user", "content": prompt_text}]
        )
        return message, max(_attempt['n'] - 1, 0)
    except Exception as e:
        e.retries = max(_attempt['n'] - 1, 0)
        raise


def generate_documentation(python_code, request_id, cache_key=None, prompt_text=None):
    """Generate documentation for Python code using Claude API.

    Never raises. Returns {'success': True, documentation, cost_tracking, stop_reason, model}
    or {'success': False, error, error_type, status_code, retries}. status_code is None when
    there was no HTTP answer (timeout, dropped connection): the worker uses it to decide
    whether a failure is worth retrying.
    """
    if prompt_text is None:
        prompt_text = prompt.build_prompt(python_code)

    log("claude_call_start", request_id=request_id, model=prompt.MODEL,
        code_chars=len(python_code), max_tokens=MAX_TOKENS, max_retries=MAX_RETRIES,
        timeout_s=CLAUDE_TIMEOUT)
    t0 = time.perf_counter()

    try:
        message, retries = call_claude(prompt_text, request_id)

        # Keep only text blocks (skips any thinking or other block types)
        documentation = "".join(
            block.text for block in message.content if block.type == "text"
        )
        usage = message.usage
        input_tokens = usage.input_tokens
        output_tokens = usage.output_tokens
        cost_info = prompt.calculate_cost(input_tokens, output_tokens)

        # stop_reason == "max_tokens" means the docs were cut off mid-way.
        truncated = message.stop_reason == "max_tokens"
        log("claude_call_end", level="WARNING" if truncated else "INFO",
            request_id=request_id, model=prompt.MODEL,
            duration_ms=ms_since(t0),
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cache_read_input_tokens=getattr(usage, 'cache_read_input_tokens', 0) or 0,
            cache_creation_input_tokens=getattr(usage, 'cache_creation_input_tokens', 0) or 0,
            cost_usd=cost_info['total_cost_usd'],
            stop_reason=message.stop_reason,
            truncated=truncated,
            retries=retries,
            cached=False,
            cache_key=cache_key)

        return {
            'success': True,
            'documentation': documentation,
            'cost_tracking': cost_info,
            'stop_reason': message.stop_reason,
            'model': prompt.MODEL
        }

    except Exception as e:
        status_code = getattr(e, 'status_code', None)
        retries = getattr(e, 'retries', 0)
        log("error", level="ERROR", request_id=request_id, stage="claude_call",
            error_type=type(e).__name__, error=str(e),
            status_code=status_code, retries=retries,
            duration_ms=ms_since(t0))
        return {
            'success': False,
            'error': str(e),
            'error_type': type(e).__name__,
            'status_code': status_code,
            'retries': retries,
        }
