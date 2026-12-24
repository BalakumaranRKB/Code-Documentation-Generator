"""Feature 3: GET /jobs/{job_id}. One DynamoDB read; no anthropic import, short timeout."""
import time
import uuid
from decimal import Decimal

import jobs
from jsonlog import log, ms_since
from web import respond

# Fields a client may see. Everything else in the item (expires_at, ...) is internal.
PUBLIC_FIELDS = [
    'job_id', 'status', 'source', 'created_at', 'updated_at', 'started_at', 'finished_at',
    'attempts', 'queue_wait_ms', 'cache_key', 'cached', 'cached_from', 'model', 'stop_reason',
    'truncated', 'chunked', 'chunk_count', 'pieces_done', 'pieces_total', 'piece_cache_hits',
    'cost_tracking', 'total_names', 'documented_names', 'coverage',
    'error', 'error_type', 'error_status_code', 'documentation',
]


def plain(value):
    """DynamoDB returns numbers as Decimal; JSON wants int or float."""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def handle_status(event, request_id, meta):
    job_id = (event.get('pathParameters') or {}).get('job_id', '')
    try:
        uuid.UUID(job_id)
    except ValueError:
        return respond(400, {'error': 'job_id must be a UUID'})
    meta['job_id'] = job_id

    job = jobs.get_job(job_id)
    if job is None:
        return respond(404, {'error': f'No job {job_id}'})
    meta['job_status'] = job['status']
    body = {k: plain(job[k]) for k in PUBLIC_FIELDS if k in job and job[k] is not None}
    return respond(200, body, indent=2)


def handler(event, context):
    request_id = getattr(context, 'aws_request_id', None)
    t0 = time.perf_counter()
    meta = {}
    try:
        response = handle_status(event, request_id, meta)
    except Exception as e:
        log("error", level="ERROR", request_id=request_id, stage="handler",
            error_type=type(e).__name__, error=str(e))
        response = respond(500, {'error': f'Internal server error: {e}'})
    # One line per poll (no request_start): polls are frequent and tiny.
    log("request_end", request_id=request_id, function="status",
        status_code=response['statusCode'], duration_ms=ms_since(t0), **meta)
    return response
