"""Feature 3: the Jobs table. One item per async job; GET /jobs/{job_id} reads it.

Status only moves forward:  QUEUED -> RUNNING -> DONE
                                   \\-> FAILED   (from QUEUED or RUNNING)
Every change is a conditional update, so a duplicate SQS delivery (SQS is at-least-once)
can never turn a DONE job back into RUNNING or overwrite its result.

The code itself is NOT stored here: it travels in the SQS message. A DynamoDB item is at
most 400 KB, and inputs can be ~545 KB (15,000 lines).
"""
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import ClientError

QUEUED, RUNNING, DONE, FAILED = 'QUEUED', 'RUNNING', 'DONE', 'FAILED'

JOB_TTL_DAYS = 7                 # DynamoDB deletes old jobs by itself (TTL on expires_at)
MAX_JOB_DOC_BYTES = 350_000      # margin under DynamoDB's 400 KB item limit (same as DocCache)

jobs_table_name = os.environ.get('JOBS_TABLE')
jobs_table = boto3.resource('dynamodb').Table(jobs_table_name) if jobs_table_name else None


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def to_dynamo(value):
    """DynamoDB refuses Python floats: turn every float (also inside dicts) into a Decimal."""
    return json.loads(json.dumps(value, default=str), parse_float=Decimal)


def create_job(job_id, cache_key, code_bytes, source=None):
    """Put a new job with status QUEUED. Fails if the job_id already exists."""
    now = datetime.now(timezone.utc)
    item = {
        'job_id': job_id,
        'status': QUEUED,
        'cache_key': cache_key,
        'code_bytes': code_bytes,
        'attempts': 0,
        'created_at': now.isoformat(timespec='milliseconds'),
        'updated_at': now.isoformat(timespec='milliseconds'),
        'expires_at': int((now + timedelta(days=JOB_TTL_DAYS)).timestamp()),
    }
    if source is not None:
        item['source'] = source
    jobs_table.put_item(Item=item, ConditionExpression='attribute_not_exists(job_id)')
    return item


def get_job(job_id):
    """The job item, or None. Strongly consistent: right after a write we must see it."""
    return jobs_table.get_item(Key={'job_id': job_id}, ConsistentRead=True).get('Item')


def _update(job_id, new_status, allowed_from, fields):
    """Set status + fields, but only if the job exists and its status is in allowed_from.

    Returns True if updated, False if the condition failed (job missing, or already moved on).
    """
    fields = dict(fields, status=new_status, updated_at=now_iso())
    names, values, sets = {}, {}, []
    for i, (name, value) in enumerate(fields.items()):
        names[f'#f{i}'] = name
        values[f':v{i}'] = to_dynamo(value)
        sets.append(f'#f{i} = :v{i}')
    names['#status'] = 'status'
    allowed = []
    for i, status in enumerate(allowed_from):
        values[f':from{i}'] = status
        allowed.append(f':from{i}')
    try:
        jobs_table.update_item(
            Key={'job_id': job_id},
            UpdateExpression='SET ' + ', '.join(sets),
            # A missing item has no status, so this also stops update_item creating one.
            ConditionExpression=f"#status IN ({', '.join(allowed)})",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
        )
        return True
    except ClientError as e:
        if e.response.get('Error', {}).get('Code') == 'ConditionalCheckFailedException':
            return False
        raise


def mark_running(job_id, attempts, queue_wait_ms):
    """QUEUED/RUNNING -> RUNNING. RUNNING is allowed too: a redelivery after a crashed worker."""
    return _update(job_id, RUNNING, (QUEUED, RUNNING),
                   {'attempts': attempts, 'started_at': now_iso(), 'queue_wait_ms': queue_wait_ms})


def mark_done(job_id, fields):
    """QUEUED/RUNNING -> DONE with the result. False if the job is already DONE or FAILED."""
    return _update(job_id, DONE, (QUEUED, RUNNING), dict(fields, finished_at=now_iso()))


def mark_failed(job_id, error, error_type, status_code=None, attempts=None):
    """QUEUED/RUNNING -> FAILED. False if the job is already DONE or FAILED."""
    fields = {'error': str(error)[:1000], 'error_type': error_type,
              'error_status_code': status_code, 'finished_at': now_iso()}
    if attempts is not None:
        fields['attempts'] = attempts
    return _update(job_id, FAILED, (QUEUED, RUNNING), fields)


def update_progress(job_id, pieces_done, pieces_total):
    """Update chunk progress while RUNNING. Fails open so progress updates never abort a job."""
    if not jobs_table:
        return False
    try:
        return _update(job_id, RUNNING, (RUNNING,), {
            'chunked': True,
            'pieces_done': int(pieces_done),
            'pieces_total': int(pieces_total),
        })
    except Exception:
        return False
