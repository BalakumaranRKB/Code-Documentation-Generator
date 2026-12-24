"""Feature 3: POST /jobs. Takes the code, answers in milliseconds.

    cache hit  -> 200 + the docs (no job, nothing queued, $0)
    cache miss -> job QUEUED in the Jobs table + message on the queue -> 202 + job_id

Deliberately light: no `anthropic` import (most of the ~5 s cold start), short timeout.
The Claude call happens later, in the worker.
"""
import json
import os
import time
import uuid
from datetime import datetime

import boto3

import jobs
import prompt
from cache import cache_get, hit_response_body
from documents import put_document, validate_source
from jsonlog import log, ms_since
from prompt import make_cache_key
from web import parse_body, respond

# The code travels inside the SQS message (max 1 MiB = 1,048,576 bytes). The rest of the
# message (job_id, JSON quotes, and the \n escape for every line break) needs room too.
MAX_CODE_BYTES = 1_000_000
SQS_MAX_MESSAGE_BYTES = 1_048_576

QUEUE_URL = os.environ.get('JOBS_QUEUE_URL')
sqs = boto3.client('sqs')


def handle_submit(event, job_id, timestamp, meta):
    try:
        body = parse_body(event)
    except ValueError as e:
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="InvalidJson", error=str(e))
        return respond(400, {'error': 'Request body must be a JSON object'})

    code = body.get('code')
    if not code:
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="MissingCode", error="Missing required field: code")
        return respond(400, {'error': 'Missing required field: code'})
    if not isinstance(code, str):
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="InvalidCode", error="Field 'code' must be a string")
        return respond(400, {'error': "Field 'code' must be a string"})

    try:
        source = validate_source(body.get('source'))
    except ValueError as e:
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="InvalidSource", error=str(e))
        return respond(400, {'error': str(e)})
    if source:
        meta['repo'] = source['repo']
        meta['path'] = source['path']
        meta['commit'] = source['commit']

    # Bytes, not characters: 'é' is 2 bytes, '→' is 3.
    code_bytes = len(code.encode('utf-8'))
    meta['code_bytes'] = code_bytes
    if code_bytes > MAX_CODE_BYTES:
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="CodeTooLarge", code_bytes=code_bytes, max_bytes=MAX_CODE_BYTES)
        return respond(413, {'error': f'Code is {code_bytes:,} bytes; the limit is {MAX_CODE_BYTES:,}'})

    # Cache first: a hit needs no job at all.
    cache_key = make_cache_key(code)
    meta['cache_key'] = cache_key
    cached_item = cache_get(cache_key, job_id)
    if cached_item:
        meta['cached'] = True
        log("cache_hit", request_id=job_id, cache_key=cache_key,
            saved_cost_usd=float(cached_item.get('cost_usd', 0)))
        resp_body = hit_response_body(cached_item, job_id, timestamp, cache_key)
        resp_body['status'] = jobs.DONE
        if source:
            resp_body['source'] = source
            cov_info = {k: cached_item[k] for k in ('total_names', 'documented_names', 'coverage')
                        if k in cached_item}
            put_document(
                source,
                code=code,
                documentation=cached_item['documentation'],
                job_id=job_id,
                cache_key=cache_key,
                model=cached_item.get('model', prompt.MODEL),
                prompt_version=cached_item.get('prompt_version', prompt.PROMPT_VERSION),
                cost_tracking=resp_body['cost_tracking'],
                stop_reason=cached_item.get('stop_reason'),
                cached=True,
                coverage_info=cov_info or None,
                chunked=bool(cached_item.get('chunked', False)),
                chunk_count=cached_item.get('chunk_count'),
                request_id=job_id,
            )
        return respond(200, resp_body, indent=2)
    meta['cached'] = False

    # ensure_ascii=False: keep 'é' as 2 UTF-8 bytes instead of the 6-byte escape é.
    # Control characters (tab, form feed...) are still escaped, which SQS needs.
    message = json.dumps({'job_id': job_id, 'code': code}, ensure_ascii=False)
    message_bytes = len(message.encode('utf-8'))
    if message_bytes > SQS_MAX_MESSAGE_BYTES:
        # Only possible with very escape-heavy code just under MAX_CODE_BYTES.
        log("error", level="WARNING", request_id=job_id, stage="validate",
            error_type="MessageTooLarge", message_bytes=message_bytes)
        return respond(413, {'error': f'Code too large for the queue ({message_bytes:,} bytes as a message)'})

    # Job row first, then the message: the worker must always find the row.
    jobs.create_job(job_id, cache_key, code_bytes, source=source)
    t0 = time.perf_counter()
    try:
        sqs.send_message(QueueUrl=QUEUE_URL, MessageBody=message)
    except Exception as e:
        # No message = no worker will ever pick this job up. Say so instead of QUEUED forever.
        log("error", level="ERROR", request_id=job_id, stage="send_message",
            error_type=type(e).__name__, error=str(e), duration_ms=ms_since(t0))
        jobs.mark_failed(job_id, f'could not queue the job: {e}', 'EnqueueFailed')
        return respond(500, {'error': 'Could not queue the job', 'job_id': job_id})

    log("job_submitted", request_id=job_id, job_id=job_id, cache_key=cache_key,
        code_bytes=code_bytes, message_bytes=message_bytes, send_ms=ms_since(t0))
    accepted = {
        'job_id': job_id,
        'status': jobs.QUEUED,
        'cache_key': cache_key,
        'status_path': f'/jobs/{job_id}',
        'timestamp': timestamp,
    }
    if source:
        accepted['source'] = source
    return respond(202, accepted)


def handler(event, context):
    # job_id doubles as request_id in every log line, so all events of one job (submit,
    # worker, Claude, cache) can be found with one Logs Insights filter.
    job_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat()
    t0 = time.perf_counter()
    log("request_start", request_id=job_id, function="submit",
        aws_request_id=getattr(context, 'aws_request_id', None))

    meta = {}
    try:
        response = handle_submit(event, job_id, timestamp, meta)
    except Exception as e:
        log("error", level="ERROR", request_id=job_id, stage="handler",
            error_type=type(e).__name__, error=str(e))
        response = respond(500, {'error': f'Internal server error: {e}'})

    log("request_end", request_id=job_id, function="submit",
        status_code=response['statusCode'], duration_ms=ms_since(t0), **meta)
    return response
