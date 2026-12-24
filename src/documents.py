"""Git-versioned Documents table: stores (repo#path, commit) -> code + documentation.

Partition key: doc_key = "{repo}#{path}" (forward-slash relative path)
Sort key:      commit  = 7-40 lowercase hex Git SHA

Querying one doc_key in DynamoDB returns every documented commit for that file.
Written by worker.py (fresh runs + worker cache hits) and submit.py (front-door cache hits)
whenever the client includes `source = {repo, path, commit, dirty}`.

Fails open: any DynamoDB error is logged and never fails the user's request.
400 KB limit: if code + documentation exceeds MAX_DOC_ITEM_BYTES (350 KB), stores the
documentation and metadata without `code` and sets `code_stored = False`.
"""
import json
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal

import boto3

from jsonlog import log, ms_since

MAX_DOC_ITEM_BYTES = 350_000   # margin under DynamoDB's 400 KB item limit
MAX_REPO_CHARS = 200
MAX_PATH_CHARS = 500
COMMIT_RE = re.compile(r'^[0-9a-f]{7,40}$')

documents_table_name = os.environ.get('DOCUMENTS_TABLE')
documents_table = boto3.resource('dynamodb').Table(documents_table_name) if documents_table_name else None


def validate_source(source):
    """Validate and normalise optional `source` metadata.

    Returns None when `source` is None, or a normalised dict:
        {'repo': str, 'path': str, 'commit': str, 'dirty': bool}
    Raises ValueError with a client-safe message if invalid.
    """
    if source is None:
        return None
    if not isinstance(source, dict):
        raise ValueError("Field 'source' must be a JSON object")

    repo = source.get('repo')
    if not isinstance(repo, str) or not repo.strip():
        raise ValueError("source.repo must be a non-empty string")
    repo = repo.strip()
    if len(repo) > MAX_REPO_CHARS:
        raise ValueError(f"source.repo exceeds {MAX_REPO_CHARS} characters")
    if '#' in repo:
        raise ValueError("source.repo must not contain '#'")

    path = source.get('path')
    if not isinstance(path, str) or not path.strip():
        raise ValueError("source.path must be a non-empty string")
    # Normalise Windows backslashes so Windows and Linux clients share the exact same doc_key.
    path = path.strip().replace('\\', '/')
    while path.startswith('./'):
        path = path[2:]
    if not path or len(path) > MAX_PATH_CHARS:
        raise ValueError(f"source.path must be 1-{MAX_PATH_CHARS} characters")
    if path.startswith('/') or '..' in path.split('/'):
        raise ValueError("source.path must be a relative path inside the repository")

    commit = source.get('commit')
    if not isinstance(commit, str) or not COMMIT_RE.match(commit.strip().lower()):
        raise ValueError("source.commit must be 7-40 hexadecimal characters")
    commit = commit.strip().lower()

    dirty = source.get('dirty', False)
    if not isinstance(dirty, bool):
        raise ValueError("source.dirty must be a boolean")

    return {
        'repo': repo,
        'path': path,
        'commit': commit,
        'dirty': dirty,
    }


def make_doc_key(source):
    """Partition key for DocumentsTable: '{repo}#{path}'."""
    return f"{source['repo']}#{source['path']}"


def _to_decimal_or_int(val):
    if val is None or isinstance(val, (int, bool, str, Decimal)):
        return val
    if isinstance(val, float):
        return Decimal(str(val))
    return val


def put_document(
    source,
    *,
    code,
    documentation,
    job_id,
    cache_key,
    model,
    prompt_version,
    cost_tracking,
    stop_reason,
    cached,
    coverage_info=None,
    chunked=False,
    chunk_count=None,
    request_id=None,
):
    """Save one (repo#path, commit) item to DocumentsTable. Returns True if saved.

    Fails open: errors and oversize items are logged, never raised.
    """
    if not source or not documents_table:
        return False

    rid = request_id or job_id
    doc_key = make_doc_key(source)
    cost = cost_tracking or {}
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')

    base_item = {
        'doc_key': doc_key,
        'commit': source['commit'],
        'repo': source['repo'],
        'path': source['path'],
        'dirty': bool(source.get('dirty', False)),
        'code_bytes': len(code.encode('utf-8')) if isinstance(code, str) else 0,
        'documentation': documentation,
        'job_id': job_id,
        'cache_key': cache_key,
        'model': model,
        'prompt_version': prompt_version,
        'input_tokens': int(cost.get('input_tokens', 0)),
        'output_tokens': int(cost.get('output_tokens', 0)),
        'cost_usd': Decimal(str(cost.get('total_cost_usd', 0))),
        'stop_reason': stop_reason,
        'cached': bool(cached),
        'chunked': bool(chunked),
        'created_at': now,
    }
    if chunk_count is not None:
        base_item['chunk_count'] = int(chunk_count)

    if coverage_info:
        for field in ('total_names', 'documented_names', 'coverage'):
            val = coverage_info.get(field)
            if val is not None:
                base_item[field] = _to_decimal_or_int(val)

    # Try storing code inline first; drop code if code + documentation exceeds 350 KB.
    if isinstance(code, str):
        candidate = dict(base_item, code=code, code_stored=True)
        item_bytes = len(json.dumps(candidate, default=str).encode('utf-8'))
        if item_bytes > MAX_DOC_ITEM_BYTES:
            candidate = dict(base_item, code_stored=False)
            item_bytes = len(json.dumps(candidate, default=str).encode('utf-8'))
    else:
        candidate = dict(base_item, code_stored=False)
        item_bytes = len(json.dumps(candidate, default=str).encode('utf-8'))

    if item_bytes > MAX_DOC_ITEM_BYTES:
        log("documents_put_skipped", level="WARNING", request_id=rid, doc_key=doc_key,
            commit=source['commit'], reason="too_large", item_bytes=item_bytes)
        return False

    t0 = time.perf_counter()
    try:
        documents_table.put_item(Item=candidate)
        log("document_saved", request_id=rid, doc_key=doc_key, commit=source['commit'],
            dirty=candidate['dirty'], code_stored=candidate['code_stored'],
            cached=candidate['cached'], chunked=candidate['chunked'],
            item_bytes=item_bytes, duration_ms=ms_since(t0))
        return True
    except Exception as e:
        log("error", level="ERROR", request_id=rid, stage="documents_put",
            doc_key=doc_key, commit=source['commit'],
            error_type=type(e).__name__, error=str(e), duration_ms=ms_since(t0))
        return False
