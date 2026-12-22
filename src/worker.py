"""Feature 3: the worker. SQS message -> Claude -> Jobs table (+ DocCache, cost row).

Started by the queue's event source mapping (BatchSize 1, MaximumConcurrency N): never more
than N copies run at once, whatever the queue holds.

What happens to the message depends on how the handler ends:
    returns normally -> Lambda deletes the message (done, or failed for good)
    raises           -> the message stays and is delivered again later; after
                        MAX_RECEIVE_COUNT receives SQS moves it to the dead-letter queue

Failure rules (handover §3.4):
    permanent (Claude answered 400/401/403/404/413/422): retrying can't help.
        Job FAILED, return normally.
    transient (429, 5xx, 529, timeout, dropped connection, or any other exception): raise.
        Before raising, shorten the message's visibility timeout. A failed message is
        otherwise hidden for the queue's full visibility timeout (3,600 s) before it is
        delivered again, or before SQS moves it to the DLQ.
        - not the last receive: visible again after RETRY_DELAY_SECONDS x receive count.
        - last allowed receive: mark the job FAILED (nothing reads the DLQ, so without
          this the job would say RUNNING forever) and make the message visible at once,
          so SQS moves it to the DLQ now instead of in an hour.

Duplicates (SQS is at-least-once): a job that is already DONE/FAILED is skipped, and the
cache is checked before Claude, so a second delivery normally costs nothing.
"""
import json
import os
import time
from datetime import datetime

import boto3

import jobs
from cache import cache_get, cache_put, cached_from
from claude import generate_documentation
from costs import save_cost_to_dynamodb
from doc_coverage import coverage
from jsonlog import log, ms_since
from prompt import MODEL, calculate_cost, make_cache_key

# Must match the queue's RedrivePolicy maxReceiveCount (template parameter MaxReceiveCount).
MAX_RECEIVE_COUNT = int(os.environ.get('MAX_RECEIVE_COUNT', '3'))
RETRY_DELAY_SECONDS = int(os.environ.get('RETRY_DELAY_SECONDS', '60'))
QUEUE_URL = os.environ.get('JOBS_QUEUE_URL')
PERMANENT_STATUS_CODES = {400, 401, 403, 404, 413, 422}

sqs = boto3.client('sqs')


class BadMessage(Exception):
    """The message can't be processed as a job (not ours, malformed, or its job row is gone)."""


class TransientFailure(Exception):
    """Claude failed in a way that may work later (the SDK already retried)."""


def parse_message(body):
    """Returns (job_id, code) or raises BadMessage."""
    try:
        msg = json.loads(body)
    except (TypeError, ValueError) as e:
        raise BadMessage(f'not JSON: {e}') from None
    if not isinstance(msg, dict):
        raise BadMessage('not a JSON object')
    job_id, code = msg.get('job_id'), msg.get('code')
    if not isinstance(job_id, str) or not job_id:
        raise BadMessage('missing job_id')
    if not isinstance(code, str) or not code:
        raise BadMessage('missing code')
    return job_id, code


def delay_retry(record, receive_count, job_id, final=False):
    """Make the message visible again soon. Returns the delay in seconds (None if that failed).

    Not final: after RETRY_DELAY_SECONDS x receive_count. Final: at once (0 s), so SQS sees
    the receive count is used up and moves the message to the DLQ.
    """
    delay = 0 if final else min(RETRY_DELAY_SECONDS * receive_count, 43_200)  # SQS max: 12 h
    try:
        sqs.change_message_visibility(QueueUrl=QUEUE_URL, ReceiptHandle=record['receiptHandle'],
                                      VisibilityTimeout=delay)
        return delay
    except Exception as e:
        # Not fatal: the message then reappears after the queue's own visibility timeout.
        log("error", level="ERROR", request_id=job_id, stage="change_visibility",
            error_type=type(e).__name__, error=str(e))
        return None


def run_job(job_id, code, receive_count, queue_wait_ms, t0):
    """Process one job. Returns normally when the job is finished (DONE, FAILED or skipped)."""
    job = jobs.get_job(job_id)
    if job is None:
        raise BadMessage(f'no job {job_id} in the Jobs table')
    if job['status'] in (jobs.DONE, jobs.FAILED):
        log("job_duplicate", request_id=job_id, job_id=job_id, status=job['status'],
            receive_count=receive_count)
        return

    cache_key = make_cache_key(code)
    cached_item = cache_get(cache_key, job_id)
    if cached_item:
        # Another job (or an earlier delivery of this one) already paid for these docs.
        stored = jobs.mark_done(job_id, {
            'documentation': cached_item['documentation'],
            'stop_reason': cached_item.get('stop_reason'),
            'truncated': False,
            'cached': True,
            'cached_from': cached_from(cached_item),
            'cost_tracking': calculate_cost(0, 0),
            'model': cached_item.get('model', MODEL),
            'cache_key': cache_key,
            'queue_wait_ms': queue_wait_ms,
        })
        log("job_done", request_id=job_id, job_id=job_id, cache_key=cache_key, cached=True,
            cost_usd=0, receive_count=receive_count, queue_wait_ms=queue_wait_ms,
            stored=stored, total_ms=ms_since(t0))
        return

    if not jobs.mark_running(job_id, receive_count, queue_wait_ms):
        log("job_duplicate", request_id=job_id, job_id=job_id, status="changed",
            receive_count=receive_count)
        return
    log("job_started", request_id=job_id, job_id=job_id, cache_key=cache_key,
        receive_count=receive_count, queue_wait_ms=queue_wait_ms, code_chars=len(code))

    result = generate_documentation(code, job_id, cache_key)

    if not result['success']:
        if result['status_code'] in PERMANENT_STATUS_CODES:
            jobs.mark_failed(job_id, result['error'], result['error_type'],
                             result['status_code'], receive_count)
            log("job_failed", level="ERROR", request_id=job_id, job_id=job_id,
                permanent=True, final=True, error_type=result['error_type'],
                status_code=result['status_code'], receive_count=receive_count,
                total_ms=ms_since(t0))
            return
        raise TransientFailure(f"{result['error_type']} (status {result['status_code']}): "
                               f"{result['error']}")

    documentation = result['documentation']
    cost = result['cost_tracking']
    save_cost_to_dynamodb(job_id, datetime.utcnow().isoformat(), cost, len(code))
    cache_put(cache_key, result, len(code), job_id)
    cov = coverage(code, documentation)

    doc_bytes = len(documentation.encode('utf-8'))
    if doc_bytes > jobs.MAX_JOB_DOC_BYTES:
        jobs.mark_failed(job_id, f'documentation is {doc_bytes:,} bytes, too large to store',
                         'ResultTooLarge', None, receive_count)
        log("job_failed", level="ERROR", request_id=job_id, job_id=job_id, permanent=True,
            final=True, error_type="ResultTooLarge", doc_bytes=doc_bytes,
            cost_usd=cost['total_cost_usd'], total_ms=ms_since(t0))
        return

    truncated = result['stop_reason'] == 'max_tokens'
    stored = jobs.mark_done(job_id, {
        'documentation': documentation,
        'stop_reason': result['stop_reason'],
        'truncated': truncated,
        'cached': False,
        'cost_tracking': cost,
        'model': result['model'],
        'cache_key': cache_key,
        **cov,
    })
    log("job_done", level="WARNING" if truncated else "INFO", request_id=job_id, job_id=job_id,
        cache_key=cache_key, cached=False, stop_reason=result['stop_reason'],
        truncated=truncated, cost_usd=cost['total_cost_usd'],
        input_tokens=cost['input_tokens'], output_tokens=cost['output_tokens'],
        receive_count=receive_count, queue_wait_ms=queue_wait_ms, doc_bytes=doc_bytes,
        stored=stored, total_ms=ms_since(t0), **cov)


def process_record(record):
    t0 = time.perf_counter()
    attrs = record.get('attributes') or {}
    receive_count = int(attrs.get('ApproximateReceiveCount', 1))
    # Time from SendMessage to now. On a redelivery this includes the earlier attempts.
    sent_ms = int(attrs.get('SentTimestamp', 0))
    queue_wait_ms = int(time.time() * 1000) - sent_ms if sent_ms else None

    job_id = None
    try:
        job_id, code = parse_message(record.get('body'))
        run_job(job_id, code, receive_count, queue_wait_ms, t0)
    except Exception as e:
        final = receive_count >= MAX_RECEIVE_COUNT
        if final and job_id:
            try:
                jobs.mark_failed(job_id, f'gave up after {receive_count} receives: {e}',
                                 type(e).__name__, None, receive_count)
            except Exception as mark_error:
                log("error", level="ERROR", request_id=job_id, stage="mark_failed",
                    error_type=type(mark_error).__name__, error=str(mark_error))
        visible_in_s = delay_retry(record, receive_count, job_id, final=final)
        log("job_failed" if final else "job_retry", level="ERROR" if final else "WARNING",
            request_id=job_id, job_id=job_id, message_id=record.get('messageId'),
            permanent=False, final=final, error_type=type(e).__name__, error=str(e)[:500],
            receive_count=receive_count, max_receive_count=MAX_RECEIVE_COUNT,
            visible_in_s=visible_in_s, total_ms=ms_since(t0))
        raise  # the message stays in the queue; after MAX_RECEIVE_COUNT receives -> DLQ


def handler(event, context):
    # BatchSize is 1, so this loop runs once. If it were larger, one failure would make the
    # whole batch come back (ReportBatchItemFailures would be needed then).
    for record in event.get('Records', []):
        process_record(record)
