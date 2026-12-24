"""Feature 3+: the worker. SQS message -> Claude (single or chunked) -> Jobs + DocCache + Documents + Costs.

Started by the queue's event source mapping (BatchSize 1, MaximumConcurrency N): never more
than N copies run at once, whatever the queue holds.

What happens to the message depends on how the handler ends:
    returns normally -> Lambda deletes the message (done, or failed for good)
    raises           -> the message stays and is delivered again later; after
                        MAX_RECEIVE_COUNT receives SQS moves it to the dead-letter queue

Chunking (files > CHUNK_THRESHOLD_LINES with valid Python AST):
    - Splits along AST function/class/method boundaries into pieces <= CHUNK_MAX_LINES.
    - Runs 1 lightweight AST-skeleton overview call + K piece reference calls sequentially.
    - Each piece is cached in DocCache under its own `-overview` / `-piece` key, so editing
      one function re-documents only its piece, and a retried job resumes from the cache for $0.
    - Time guard: before calling Claude on a piece miss, checks Lambda remaining time; if too
      little time remains for one Claude attempt + margin, raises TransientFailure to resume cleanly.
"""
import json
import os
import time
from datetime import datetime

import boto3

import claude
import jobs
import prompt
from cache import cache_get, cache_put, cached_from
from claude import generate_documentation
from costs import save_cost_to_dynamodb
from doc_coverage import coverage
from documents import put_document
from jsonlog import log, ms_since
from prompt import (
    build_chunk_prompt,
    build_overview_prompt,
    calculate_cost,
    make_cache_key,
    make_piece_cache_key,
)
from splitter import assemble_chunked_docs, split_python_code

# Must match the queue's RedrivePolicy maxReceiveCount (template parameter MaxReceiveCount).
MAX_RECEIVE_COUNT = int(os.environ.get('MAX_RECEIVE_COUNT', '3'))
RETRY_DELAY_SECONDS = int(os.environ.get('RETRY_DELAY_SECONDS', '60'))
CHUNK_THRESHOLD_LINES = int(os.environ.get('CHUNK_THRESHOLD_LINES', '200'))
CHUNK_MAX_LINES = int(os.environ.get('CHUNK_MAX_LINES', '150'))
MAX_CHUNKS = int(os.environ.get('MAX_CHUNKS', '60'))
TIME_GUARD_MARGIN_SECONDS = int(os.environ.get('TIME_GUARD_MARGIN_SECONDS', '30'))
QUEUE_URL = os.environ.get('JOBS_QUEUE_URL')
PERMANENT_STATUS_CODES = {400, 401, 403, 404, 413, 422}

sqs = boto3.client('sqs')


class BadMessage(Exception):
    """The message can't be processed as a job (not ours, malformed, or its job row is gone)."""


class TransientFailure(Exception):
    """Claude failed (or Lambda time ran low) in a way that should retry and resume later."""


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
    """Make the message visible again soon. Returns the delay in seconds (None if that failed)."""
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


def _remaining_ms(context):
    if context is None or not hasattr(context, 'get_remaining_time_in_millis'):
        return None
    return context.get_remaining_time_in_millis()


def _run_chunked_job(job_id, code, cache_key, source, plan, receive_count, queue_wait_ms, t0, context):
    """Execute 1 overview call + K chunk calls with per-piece DocCache lookup/save and time guard."""
    chunk_count = len(plan.chunks)
    if chunk_count > MAX_CHUNKS:
        msg = f'code split into {chunk_count} chunks; limit is {MAX_CHUNKS}'
        jobs.mark_failed(job_id, msg, 'TooManyChunks', None, receive_count)
        log("job_failed", level="ERROR", request_id=job_id, job_id=job_id,
            permanent=True, final=True, error_type="TooManyChunks",
            chunk_count=chunk_count, max_chunks=MAX_CHUNKS,
            receive_count=receive_count, total_ms=ms_since(t0))
        return

    pieces_total = 1 + chunk_count
    jobs.update_progress(job_id, 0, pieces_total)

    work_items = []
    ov_prompt = build_overview_prompt(plan.skeleton)
    work_items.append((
        "overview",
        ov_prompt,
        make_piece_cache_key(ov_prompt, "overview"),
        plan.skeleton,
    ))
    for ch in plan.chunks:
        ch_prompt = build_chunk_prompt(
            ch.code, ch.names,
            header_context=plan.header_context,
            class_context=ch.class_header,
        )
        work_items.append((
            f"chunk_{ch.index + 1}",
            ch_prompt,
            make_piece_cache_key(ch_prompt, "piece"),
            ch.code,
        ))

    piece_docs = []
    pieces_done = 0
    piece_cache_hits = 0
    paid_calls = 0
    paid_in_tokens = 0
    paid_out_tokens = 0
    full_in_tokens = 0
    full_out_tokens = 0
    any_truncated = False

    for label, p_prompt, p_key, p_code_ref in work_items:
        cached_piece = cache_get(p_key, job_id)
        if cached_piece:
            piece_docs.append(cached_piece['documentation'])
            full_in_tokens += int(cached_piece.get('input_tokens', 0))
            full_out_tokens += int(cached_piece.get('output_tokens', 0))
            piece_cache_hits += 1
        else:
            rem_ms = _remaining_ms(context)
            needed_ms = int((claude.CLAUDE_TIMEOUT + TIME_GUARD_MARGIN_SECONDS) * 1000)
            if rem_ms is not None and rem_ms < needed_ms:
                jobs.update_progress(job_id, pieces_done, pieces_total)
                if paid_calls > 0:
                    save_cost_to_dynamodb(
                        job_id, datetime.utcnow().isoformat(),
                        calculate_cost(paid_in_tokens, paid_out_tokens), len(code),
                    )
                log("worker_time_guard", level="WARNING", request_id=job_id, job_id=job_id,
                    piece=label, pieces_done=pieces_done, pieces_total=pieces_total,
                    remaining_ms=rem_ms, needed_ms=needed_ms)
                raise TransientFailure(
                    f"time guard before {label} ({pieces_done}/{pieces_total} done, "
                    f"{rem_ms} ms left < {needed_ms} ms needed)"
                )

            res = generate_documentation(p_code_ref, job_id, p_key, prompt_text=p_prompt)
            if not res['success']:
                if paid_calls > 0:
                    save_cost_to_dynamodb(
                        job_id, datetime.utcnow().isoformat(),
                        calculate_cost(paid_in_tokens, paid_out_tokens), len(code),
                    )
                if res['status_code'] in PERMANENT_STATUS_CODES:
                    jobs.mark_failed(job_id, res['error'], res['error_type'],
                                     res['status_code'], receive_count)
                    log("job_failed", level="ERROR", request_id=job_id, job_id=job_id,
                        permanent=True, final=True, piece=label,
                        pieces_done=pieces_done, pieces_total=pieces_total,
                        error_type=res['error_type'], status_code=res['status_code'],
                        receive_count=receive_count, total_ms=ms_since(t0))
                    return
                jobs.update_progress(job_id, pieces_done, pieces_total)
                raise TransientFailure(
                    f"{res['error_type']} on {label} (status {res['status_code']}): {res['error']}"
                )

            piece_docs.append(res['documentation'])
            p_cost = res['cost_tracking']
            paid_in_tokens += p_cost['input_tokens']
            paid_out_tokens += p_cost['output_tokens']
            full_in_tokens += p_cost['input_tokens']
            full_out_tokens += p_cost['output_tokens']
            paid_calls += 1
            if res['stop_reason'] != 'end_turn':
                any_truncated = True
            cache_put(p_key, res, len(p_code_ref), job_id)

        pieces_done += 1
        jobs.update_progress(job_id, pieces_done, pieces_total)

    documentation = assemble_chunked_docs(piece_docs[0], plan.chunks, piece_docs[1:])
    paid_cost = calculate_cost(paid_in_tokens, paid_out_tokens)
    full_cost = calculate_cost(full_in_tokens, full_out_tokens)

    if paid_calls > 0:
        save_cost_to_dynamodb(job_id, datetime.utcnow().isoformat(), paid_cost, len(code))

    cov = coverage(code, documentation)
    stop_reason = 'max_tokens' if any_truncated else 'end_turn'

    # Save whole-file DocCache row only if all pieces ended end_turn (cache_put enforces end_turn).
    cache_put(cache_key, {
        'documentation': documentation,
        'cost_tracking': full_cost,
        'stop_reason': stop_reason,
        'model': prompt.MODEL,
        'chunked': True,
        'chunk_count': chunk_count,
        **cov,
    }, len(code), job_id)

    doc_bytes = len(documentation.encode('utf-8'))
    if doc_bytes > jobs.MAX_JOB_DOC_BYTES:
        jobs.mark_failed(job_id, f'documentation is {doc_bytes:,} bytes, too large to store',
                         'ResultTooLarge', None, receive_count)
        log("job_failed", level="ERROR", request_id=job_id, job_id=job_id, permanent=True,
            final=True, error_type="ResultTooLarge", doc_bytes=doc_bytes,
            cost_usd=paid_cost['total_cost_usd'], total_ms=ms_since(t0))
        return

    all_cached = (paid_calls == 0)
    if source:
        put_document(
            source,
            code=code,
            documentation=documentation,
            job_id=job_id,
            cache_key=cache_key,
            model=prompt.MODEL,
            prompt_version=prompt.PROMPT_VERSION,
            cost_tracking=paid_cost,
            stop_reason=stop_reason,
            cached=all_cached,
            coverage_info=cov,
            chunked=True,
            chunk_count=chunk_count,
            request_id=job_id,
        )

    stored = jobs.mark_done(job_id, {
        'documentation': documentation,
        'stop_reason': stop_reason,
        'truncated': any_truncated,
        'cached': all_cached,
        'chunked': True,
        'chunk_count': chunk_count,
        'pieces_done': pieces_total,
        'pieces_total': pieces_total,
        'piece_cache_hits': piece_cache_hits,
        'cost_tracking': paid_cost,
        'model': prompt.MODEL,
        'cache_key': cache_key,
        **cov,
    })
    log("job_done", level="WARNING" if any_truncated else "INFO", request_id=job_id, job_id=job_id,
        cache_key=cache_key, cached=all_cached, chunked=True, chunk_count=chunk_count,
        pieces_total=pieces_total, piece_cache_hits=piece_cache_hits, paid_calls=paid_calls,
        stop_reason=stop_reason, truncated=any_truncated,
        cost_usd=paid_cost['total_cost_usd'],
        input_tokens=paid_cost['input_tokens'], output_tokens=paid_cost['output_tokens'],
        receive_count=receive_count, queue_wait_ms=queue_wait_ms, doc_bytes=doc_bytes,
        stored=stored, total_ms=ms_since(t0), **cov)


def run_job(job_id, code, receive_count, queue_wait_ms, t0, context=None):
    """Process one job. Returns normally when the job is finished (DONE, FAILED or skipped)."""
    job = jobs.get_job(job_id)
    if job is None:
        raise BadMessage(f'no job {job_id} in the Jobs table')
    if job['status'] in (jobs.DONE, jobs.FAILED):
        log("job_duplicate", request_id=job_id, job_id=job_id, status=job['status'],
            receive_count=receive_count)
        return

    source = job.get('source')
    cache_key = make_cache_key(code)
    cached_item = cache_get(cache_key, job_id)
    if cached_item:
        # Another job (or an earlier delivery of this one) already paid for these docs.
        zero_cost = calculate_cost(0, 0)
        cov = coverage(code, cached_item['documentation'])
        is_chunked = bool(cached_item.get('chunked', False))
        c_count = int(cached_item['chunk_count']) if cached_item.get('chunk_count') is not None else None
        done_fields = {
            'documentation': cached_item['documentation'],
            'stop_reason': cached_item.get('stop_reason'),
            'truncated': False,
            'cached': True,
            'cached_from': cached_from(cached_item),
            'cost_tracking': zero_cost,
            'model': cached_item.get('model', prompt.MODEL),
            'cache_key': cache_key,
            'queue_wait_ms': queue_wait_ms,
            **cov,
        }
        if is_chunked:
            done_fields['chunked'] = True
            if c_count is not None:
                done_fields['chunk_count'] = c_count
        if source:
            put_document(
                source,
                code=code,
                documentation=cached_item['documentation'],
                job_id=job_id,
                cache_key=cache_key,
                model=cached_item.get('model', prompt.MODEL),
                prompt_version=cached_item.get('prompt_version', prompt.PROMPT_VERSION),
                cost_tracking=zero_cost,
                stop_reason=cached_item.get('stop_reason'),
                cached=True,
                coverage_info=cov,
                chunked=is_chunked,
                chunk_count=c_count,
                request_id=job_id,
            )
        stored = jobs.mark_done(job_id, done_fields)
        log("job_done", request_id=job_id, job_id=job_id, cache_key=cache_key, cached=True,
            cost_usd=0, receive_count=receive_count, queue_wait_ms=queue_wait_ms,
            stored=stored, total_ms=ms_since(t0))
        return

    if not jobs.mark_running(job_id, receive_count, queue_wait_ms):
        log("job_duplicate", request_id=job_id, job_id=job_id, status="changed",
            receive_count=receive_count)
        return

    plan = split_python_code(code, CHUNK_THRESHOLD_LINES, CHUNK_MAX_LINES)
    log("job_started", request_id=job_id, job_id=job_id, cache_key=cache_key,
        receive_count=receive_count, queue_wait_ms=queue_wait_ms, code_chars=len(code),
        chunked=plan is not None, chunk_count=len(plan.chunks) if plan else 0)

    if plan is not None:
        _run_chunked_job(job_id, code, cache_key, source, plan,
                         receive_count, queue_wait_ms, t0, context)
        return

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
    cov = coverage(code, documentation)
    save_cost_to_dynamodb(job_id, datetime.utcnow().isoformat(), cost, len(code))
    cache_put(cache_key, dict(result, chunked=False, **cov), len(code), job_id)

    doc_bytes = len(documentation.encode('utf-8'))
    if doc_bytes > jobs.MAX_JOB_DOC_BYTES:
        jobs.mark_failed(job_id, f'documentation is {doc_bytes:,} bytes, too large to store',
                         'ResultTooLarge', None, receive_count)
        log("job_failed", level="ERROR", request_id=job_id, job_id=job_id, permanent=True,
            final=True, error_type="ResultTooLarge", doc_bytes=doc_bytes,
            cost_usd=cost['total_cost_usd'], total_ms=ms_since(t0))
        return

    truncated = result['stop_reason'] == 'max_tokens'
    if source:
        put_document(
            source,
            code=code,
            documentation=documentation,
            job_id=job_id,
            cache_key=cache_key,
            model=result['model'],
            prompt_version=prompt.PROMPT_VERSION,
            cost_tracking=cost,
            stop_reason=result['stop_reason'],
            cached=False,
            coverage_info=cov,
            chunked=False,
            request_id=job_id,
        )

    stored = jobs.mark_done(job_id, {
        'documentation': documentation,
        'stop_reason': result['stop_reason'],
        'truncated': truncated,
        'cached': False,
        'chunked': False,
        'cost_tracking': cost,
        'model': result['model'],
        'cache_key': cache_key,
        **cov,
    })
    log("job_done", level="WARNING" if truncated else "INFO", request_id=job_id, job_id=job_id,
        cache_key=cache_key, cached=False, chunked=False, stop_reason=result['stop_reason'],
        truncated=truncated, cost_usd=cost['total_cost_usd'],
        input_tokens=cost['input_tokens'], output_tokens=cost['output_tokens'],
        receive_count=receive_count, queue_wait_ms=queue_wait_ms, doc_bytes=doc_bytes,
        stored=stored, total_ms=ms_since(t0), **cov)


def process_record(record, context=None):
    t0 = time.perf_counter()
    attrs = record.get('attributes') or {}
    receive_count = int(attrs.get('ApproximateReceiveCount', 1))
    # Time from SendMessage to now. On a redelivery this includes the earlier attempts.
    sent_ms = int(attrs.get('SentTimestamp', 0))
    queue_wait_ms = int(time.time() * 1000) - sent_ms if sent_ms else None

    job_id = None
    try:
        job_id, code = parse_message(record.get('body'))
        run_job(job_id, code, receive_count, queue_wait_ms, t0, context=context)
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
        process_record(record, context=context)
