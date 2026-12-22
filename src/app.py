"""The synchronous function: POST /generate-docs (the Phase 1 / Feature 1-2 path).

Kept during Feature 3 as the "before" for comparisons. Its behaviour is unchanged; only
the shared parts moved into modules (prompt, cache, costs, claude, web) so the new submit,
worker and status functions can use them too.
"""
import json
import time
import uuid
from datetime import datetime

from cache import cache_get, cache_put, hit_response_body
from claude import generate_documentation
from costs import save_cost_to_dynamodb
from jsonlog import log, ms_since
from prompt import make_cache_key
from web import respond


def handle_request(event, request_id, timestamp, meta=None):
    """The original handler logic. Returns the API Gateway response dict.

    meta (optional dict) is filled with fields for the request_end log line
    (cached, cache_key).
    """
    meta = {} if meta is None else meta
    try:
        # Parse request body
        if isinstance(event.get('body'), str):
            body = json.loads(event['body'])
        else:
            body = event.get('body', {})

        python_code = body.get('code')

        if not python_code:
            log("error", level="WARNING", request_id=request_id, stage="validate",
                error_type="MissingCode", error="Missing required field: code")
            return respond(400, {'error': 'Missing required field: code'})

        if not isinstance(python_code, str):
            log("error", level="WARNING", request_id=request_id, stage="validate",
                error_type="InvalidCode", error="Field 'code' must be a string")
            return respond(400, {'error': "Field 'code' must be a string"})

        # Feature 1: look in the cache before calling Claude
        cache_key = make_cache_key(python_code)
        meta['cache_key'] = cache_key
        cached_item = cache_get(cache_key, request_id)
        if cached_item:
            meta['cached'] = True
            # A hit spends nothing on Claude, so no row in CodeDocCostTracking.
            log("cache_hit", request_id=request_id, cache_key=cache_key,
                saved_cost_usd=float(cached_item.get('cost_usd', 0)))
            return respond(200, hit_response_body(cached_item, request_id, timestamp, cache_key),
                           indent=2)
        meta['cached'] = False

        # Generate documentation
        result = generate_documentation(python_code, request_id, cache_key)

        if not result['success']:
            return respond(500, {'error': result['error']})

        # Save cost tracking to DynamoDB
        save_cost_to_dynamodb(request_id, timestamp, result['cost_tracking'], len(python_code))

        # Feature 1: save the answer (only if complete and small enough; first answer wins)
        cache_put(cache_key, result, len(python_code), request_id)

        # Prepare response
        response_body = {
            'request_id': request_id,
            'documentation': result['documentation'],
            'cost_tracking': result['cost_tracking'],
            'stop_reason': result['stop_reason'],
            'model': result['model'],
            'timestamp': timestamp,
            'cached': False,
            'cache_key': cache_key
        }
        return respond(200, response_body, indent=2)

    except Exception as e:
        log("error", level="ERROR", request_id=request_id, stage="handler",
            error_type=type(e).__name__, error=str(e))
        return respond(500, {'error': f'Internal server error: {str(e)}'})


def lambda_handler(event, context):
    """AWS Lambda handler function"""
    # request_id is returned in the response body AND written in every log
    # line, so a CSV row from measure.py can be joined to its log lines.
    request_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat()
    t0 = time.perf_counter()

    log("request_start", request_id=request_id,
        aws_request_id=getattr(context, 'aws_request_id', None))

    meta = {}
    response = handle_request(event, request_id, timestamp, meta)

    log("request_end", request_id=request_id,
        status_code=response['statusCode'], duration_ms=ms_since(t0), **meta)
    return response
