"""Feature 1: the DocCache table (exact-match result cache).

Used by the sync function (app.py), the submit Lambda (lookup only) and the worker.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

import prompt
from jsonlog import log, ms_since

CACHE_TTL_DAYS = 30               # housekeeping only; correctness comes from the key
MAX_CACHE_ITEM_BYTES = 350_000    # margin under DynamoDB's 400 KB item limit

# None = cache disabled (e.g. local runs without the env var).
cache_table_name = os.environ.get('DOC_CACHE_TABLE')
cache_table = boto3.resource('dynamodb').Table(cache_table_name) if cache_table_name else None


def cache_get(cache_key, request_id):
    """GetItem from DocCache. Returns the item dict on a hit, else None.

    Fails open: any error is logged and treated as a miss.
    """
    if not cache_table:
        return None
    t0 = time.perf_counter()
    try:
        item = cache_table.get_item(Key={'cache_key': cache_key}).get('Item')
        if item is not None and not item.get('documentation'):
            item = None  # malformed entry: treat as a miss
        # hit is 1/0 (not true/false) so Logs Insights can sum(hit)
        log("cache_lookup", request_id=request_id, cache_key=cache_key,
            hit=1 if item else 0, duration_ms=ms_since(t0))
        return item
    except Exception as e:
        log("error", level="ERROR", request_id=request_id, stage="cache_get",
            cache_key=cache_key, error_type=type(e).__name__, error=str(e),
            duration_ms=ms_since(t0))
        return None


def cache_put(cache_key, result, code_chars, request_id):
    """Save a fresh answer to DocCache. Returns True if saved.

    Saves only complete answers (stop_reason == "end_turn") that fit in one item.
    Conditional write: the first answer for a key wins and is never overwritten.
    Fails open: errors are logged, the request still succeeds.
    """
    if not cache_table:
        return False

    def skipped(reason, **fields):
        log("cache_put_skipped", request_id=request_id, cache_key=cache_key,
            reason=reason, **fields)
        return False

    if result.get('stop_reason') != 'end_turn':
        return skipped('truncated' if result.get('stop_reason') == 'max_tokens' else 'not_end_turn',
                       stop_reason=result.get('stop_reason'))

    now = datetime.now(timezone.utc)
    cost = result['cost_tracking']
    item = {
        'cache_key': cache_key,
        'documentation': result['documentation'],
        'input_tokens': cost['input_tokens'],
        'output_tokens': cost['output_tokens'],
        'cost_usd': Decimal(str(cost['total_cost_usd'])),
        'stop_reason': result['stop_reason'],
        'model': result.get('model', prompt.MODEL),
        'prompt_version': prompt.PROMPT_VERSION,
        'code_chars': code_chars,
        'created_at': now.isoformat(timespec='seconds'),
        'expires_at': int((now + timedelta(days=CACHE_TTL_DAYS)).timestamp()),
    }
    if 'chunked' in result:
        item['chunked'] = bool(result['chunked'])
    if result.get('chunk_count') is not None:
        item['chunk_count'] = int(result['chunk_count'])
    for cov_field in ('total_names', 'documented_names', 'coverage'):
        if result.get(cov_field) is not None:
            val = result[cov_field]
            item[cov_field] = Decimal(str(val)) if isinstance(val, float) else int(val)
    # Close enough to DynamoDB's own size rule (names + UTF-8 values); docs dominate.
    item_bytes = len(json.dumps(item, default=str).encode('utf-8'))
    if item_bytes > MAX_CACHE_ITEM_BYTES:
        return skipped('too_large', item_bytes=item_bytes)

    t0 = time.perf_counter()
    try:
        cache_table.put_item(Item=item,
                             ConditionExpression='attribute_not_exists(cache_key)')
        log("cache_put", request_id=request_id, cache_key=cache_key,
            item_bytes=item_bytes, duration_ms=ms_since(t0))
        return True
    except ClientError as e:
        if e.response.get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
            # Another request saved this key first (race / stampede). Keep theirs.
            return skipped('exists', duration_ms=ms_since(t0))
        log("error", level="ERROR", request_id=request_id, stage="cache_put",
            cache_key=cache_key, error_type=type(e).__name__, error=str(e),
            duration_ms=ms_since(t0))
        return False
    except Exception as e:
        log("error", level="ERROR", request_id=request_id, stage="cache_put",
            cache_key=cache_key, error_type=type(e).__name__, error=str(e),
            duration_ms=ms_since(t0))
        return False


def cached_from(cached_item):
    """What the original (paid) call cost, for the response body."""
    return {
        'created_at': cached_item.get('created_at'),
        'prompt_version': cached_item.get('prompt_version'),
        'input_tokens': int(cached_item.get('input_tokens', 0)),
        'output_tokens': int(cached_item.get('output_tokens', 0)),
        'cost_usd': float(cached_item.get('cost_usd', 0)),
    }


def hit_response_body(cached_item, request_id, timestamp, cache_key):
    """Response body for a cache hit. Same shape in the sync and the submit function."""
    body = {
        'request_id': request_id,
        'documentation': cached_item['documentation'],
        # What THIS request cost: nothing.
        'cost_tracking': prompt.calculate_cost(0, 0),
        'stop_reason': cached_item.get('stop_reason'),
        'model': cached_item.get('model', prompt.MODEL),
        'timestamp': timestamp,
        'cached': True,
        'cache_key': cache_key,
        'cached_from': cached_from(cached_item),
    }
    if 'chunked' in cached_item:
        body['chunked'] = bool(cached_item['chunked'])
    if cached_item.get('chunk_count') is not None:
        body['chunk_count'] = int(cached_item['chunk_count'])
    if cached_item.get('total_names') is not None:
        body['total_names'] = int(cached_item['total_names'])
    if cached_item.get('documented_names') is not None:
        body['documented_names'] = int(cached_item['documented_names'])
    if cached_item.get('coverage') is not None:
        body['coverage'] = float(cached_item['coverage'])
    return body
