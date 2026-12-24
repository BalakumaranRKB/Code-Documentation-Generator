"""Tests for Git-versioned DocumentsTable storage and AST-boundary chunking.

Covers:
  1. DocumentsTable rows from worker, worker cache hit, and submit front-door cache hit
  2. Querying commit history for one `doc_key = repo#path`
  3. `source` validation + Windows backslash normalisation + no `source` -> no row
  4. Oversize 400 KB fallback (drops `code`, sets `code_stored=False`) & fail-open resilience
  5. Real temporary Git repository driven end-to-end via `tools/submit_and_poll.py --repo-dir`
  6. AST splitter unit tests (threshold, syntax error fallback, @decorators, # comments,
     oversized class split by method with `__init__` context, clean assembly)
  7. End-to-end chunked worker job -> 100% coverage -> Day-2 instant 200 cache hit ->
     Day-3 editing 1 method reuses unchanged piece caches -> Lambda time-guard pause & resume ->
     `MaxChunks` fail-fast guard.
"""
import csv
import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from boto3.dynamodb.conditions import Key

import claude
import documents as documents_mod
import prompt
import status
import submit
import worker
from doc_coverage import coverage, defined_names
from splitter import assemble_chunked_docs, split_python_code
from test_async import CODE, DOCS, aws, count, events, get, job, post, process_next, receive  # noqa: F401
from test_client import api, run_client  # noqa: F401

TOOLS_DIR = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS_DIR))
import make_big_file  # noqa: E402


def post_with_source(code=CODE, source=None):
    payload = {"code": code}
    if source is not None:
        payload["source"] = source
    resp = submit.handler({"body": json.dumps(payload)}, None)
    return resp["statusCode"], json.loads(resp["body"])


# ==============================================================================
# PART 1: DocumentsTable & Git `source` metadata
# ==============================================================================

def test_worker_saves_documents_row_and_queries_commit_history(aws):
    src1 = {"repo": "Code-Documentation-Generator", "path": "src\\calc.py",
            "commit": "1525B7A4C9", "dirty": False}
    status_code, sub1 = post_with_source(CODE, src1)
    assert status_code == 202
    # Windows backslash normalised to forward slash
    assert sub1["source"]["path"] == "src/calc.py"
    assert sub1["source"]["commit"] == "1525b7a4c9"

    process_next(aws)

    _, st = get(sub1["job_id"])
    assert st["status"] == "DONE" and st["source"]["path"] == "src/calc.py"

    # Second commit of the same file with updated code
    code_v2 = CODE + "\ndef sub(a, b):\n    return a - b\n"
    aws.claude.text = DOCS + "\n## sub(a, b)\nSubtracts.\n"
    src2 = {"repo": "Code-Documentation-Generator", "path": "src/calc.py",
            "commit": "abcdef1234", "dirty": True}
    _, sub2 = post_with_source(code_v2, src2)
    process_next(aws)

    # Query one doc_key -> returns both commits!
    doc_key = "Code-Documentation-Generator#src/calc.py"
    items = aws.documents.query(KeyConditionExpression=Key("doc_key").eq(doc_key))["Items"]
    assert [i["commit"] for i in items] == ["1525b7a4c9", "abcdef1234"]

    first, second = items
    assert first["code"] == CODE and first["code_stored"] is True
    assert first["documentation"] == DOCS and first["cached"] is False
    assert first["dirty"] is False and float(first["coverage"]) == 1.0
    assert second["dirty"] is True and second["code"] == code_v2


def test_submit_cache_hit_writes_documents_row_for_new_commit(aws):
    src1 = {"repo": "demo", "path": "app.py", "commit": "1111111", "dirty": False}
    post_with_source(CODE, src1)
    process_next(aws)

    # Same file unchanged on a newer commit -> front-door 200 cache hit ($0) still records commit!
    src2 = {"repo": "demo", "path": "app.py", "commit": "2222222", "dirty": False}
    status_code, body = post_with_source(CODE, src2)
    assert status_code == 200 and body["cached"] is True
    assert len(aws.claude.calls) == 1

    item = aws.documents.get_item(Key={"doc_key": "demo#app.py", "commit": "2222222"})["Item"]
    assert item["cached"] is True and float(item["cost_usd"]) == 0.0
    assert item["documentation"] == DOCS and item["code_stored"] is True


def test_worker_cache_hit_writes_documents_row(aws):
    # Two simultaneous submits before either worker runs -> 2nd hits cache inside worker.py
    _, j1 = post_with_source(CODE, {"repo": "demo", "path": "a.py", "commit": "aaaaaaa"})
    _, j2 = post_with_source(CODE, {"repo": "demo", "path": "a.py", "commit": "bbbbbbb"})
    assert j1["job_id"] != j2["job_id"]
    process_next(aws)
    process_next(aws)

    assert len(aws.claude.calls) == 1
    second = aws.documents.get_item(Key={"doc_key": "demo#a.py", "commit": "bbbbbbb"})["Item"]
    assert second["cached"] is True and float(second["cost_usd"]) == 0.0
    assert second["documentation"] == DOCS


def test_no_source_writes_no_documents_row(aws):
    post(CODE)
    process_next(aws)
    assert count(aws, aws.documents) == 0


@pytest.mark.parametrize("bad_source", [
    "not-a-dict",
    {"repo": "", "path": "a.py", "commit": "1234567"},
    {"repo": "bad#repo", "path": "a.py", "commit": "1234567"},
    {"repo": "demo", "path": "/abs/a.py", "commit": "1234567"},
    {"repo": "demo", "path": "../escape.py", "commit": "1234567"},
    {"repo": "demo", "path": "a.py", "commit": "short"},
    {"repo": "demo", "path": "a.py", "commit": "zzzzzzz"},
    {"repo": "demo", "path": "a.py", "commit": "1234567", "dirty": "yes"},
])
def test_invalid_source_rejected_with_400(aws, bad_source):
    status_code, body = post_with_source(CODE, bad_source)
    assert status_code == 400 and "error" in body
    assert count(aws, aws.jobs) == 0 and count(aws, aws.documents) == 0


def test_oversize_document_drops_code_and_broken_table_fails_open(aws, monkeypatch):
    # Tighten MAX_DOC_ITEM_BYTES (~800 B) so docs + metadata (~680 B) fit,
    # while adding ~500 B of code (~1,180 B total) exceeds it and triggers code_stored=False.
    big_code = "# padding\n" * 45 + CODE
    monkeypatch.setattr(documents_mod, "MAX_DOC_ITEM_BYTES", 800)
    src = {"repo": "demo", "path": "big.py", "commit": "abcdef1"}
    _, sub = post_with_source(big_code, src)
    process_next(aws)

    item = aws.documents.get_item(Key={"doc_key": "demo#big.py", "commit": "abcdef1"})["Item"]
    assert item["code_stored"] is False and "code" not in item
    assert item["documentation"] == DOCS and int(item["code_bytes"]) == len(big_code.encode())

    # Broken DocumentsTable must fail open without failing the job
    class BrokenTable:
        def put_item(self, **kw):
            raise RuntimeError("Documents table throttled")

    monkeypatch.setattr(documents_mod, "documents_table", BrokenTable())
    _, sub2 = post_with_source(CODE + "\n# other\n", {"repo": "demo", "path": "x.py", "commit": "1234567"})
    process_next(aws)
    assert job(aws, sub2["job_id"])["status"] == "DONE"
    assert any(e.get("stage") == "documents_put" for e in events(aws, "error"))


def test_temp_git_repo_through_client_end_to_end(api, tmp_path):
    url, env = api
    repo = tmp_path / "my_sample_repo"
    (repo / "pkg").mkdir(parents=True)
    f1 = repo / "main.py"
    f2 = repo / "pkg" / "helper.py"
    f1.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    f2.write_text("class Calc:\n    def mul(self, a, b):\n        return a * b\n", encoding="utf-8")

    def git(*args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True)

    git("init")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Tester")
    git("add", ".")
    git("commit", "-m", "Initial commit")
    head_sha = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip().lower()

    out_clean = tmp_path / "clean.csv"
    proc = run_client(url, "--repo-dir", str(repo), "--recursive", "-c", "2", "--out", str(out_clean))
    assert proc.returncode == 0, proc.stdout + proc.stderr

    rows = list(csv.DictReader(out_clean.open(encoding="utf-8")))
    assert len(rows) == 2
    assert {r["path"] for r in rows} == {"main.py", "pkg/helper.py"}
    assert all(r["repo"] == "my_sample_repo" and r["commit"] == head_sha and r["dirty"] == "False"
               for r in rows)
    assert count(env, env.documents) == 2

    # Edit main.py without committing -> dirty=True
    f1.write_text("def add(a, b):\n    return a + b + 0\n", encoding="utf-8")
    out_dirty = tmp_path / "dirty.csv"
    proc2 = run_client(url, "--repo-dir", str(repo), "--file", str(f1), "--out", str(out_dirty))
    assert proc2.returncode == 0, proc2.stdout + proc2.stderr
    dirty_row = next(csv.DictReader(out_dirty.open(encoding="utf-8")))
    assert dirty_row["dirty"] == "True" and dirty_row["commit"] == head_sha
    saved = env.documents.get_item(Key={"doc_key": "my_sample_repo#main.py", "commit": head_sha})["Item"]
    assert saved["dirty"] is True


# ==============================================================================
# PART 2: AST Splitter & Chunked Worker Execution
# ==============================================================================

def test_splitter_skips_small_and_syntax_error_files():
    assert split_python_code("def f():\n    return 1\n", threshold_lines=200) is None
    bad_syntax = "def broken(:\n    pass\n" * 150
    assert len(bad_syntax.splitlines()) > 200
    assert split_python_code(bad_syntax, threshold_lines=200) is None


def test_splitter_preserves_decorators_comments_and_splits_big_classes():
    methods = "\n".join(
        f"    # Method note {i}\n"
        f"    @property\n"
        f"    def prop_{i}(self) -> int:\n"
        f"        \"\"\"Return value {i}.\"\"\"\n"
        f"        val = self.base + {i}\n"
        f"        return val\n"
        for i in range(1, 16)
    )
    source = (
        '"""Sample billing module."""\n'
        "import os\n"
        "from decimal import Decimal\n\n"
        "TAX_RATE = Decimal('0.18')\n\n"
        "# Important helper comment\n"
        "@staticmethod\n"
        "def top_helper(x: int) -> int:\n"
        "    return x * 2\n\n"
        "class GiantService:\n"
        '    """Processes giant batches."""\n'
        "    DEFAULT_LIMIT = 100\n\n"
        "    def __init__(self, base: int = 1):\n"
        "        self.base = base\n\n"
        f"{methods}\n"
    )
    plan = split_python_code(source, threshold_lines=40, max_chunk_lines=35)
    assert plan is not None
    assert "import os" in plan.header_context and "TAX_RATE" in plan.header_context
    assert "class GiantService:" in plan.skeleton and "def top_helper" in plan.skeleton

    # Chunk 0 has top_helper with its leading comment and @staticmethod decorator intact
    assert "# Important helper comment" in plan.chunks[0].code
    assert "@staticmethod" in plan.chunks[0].code

    # GiantService was split across multiple class_methods chunks
    cls_chunks = [c for c in plan.chunks if c.kind == "class_methods"]
    assert len(cls_chunks) >= 3
    assert cls_chunks[0].is_first_of_class is True
    assert "class GiantService:" in cls_chunks[0].code
    assert all(not c.is_first_of_class and "def __init__" in c.class_header for c in cls_chunks[1:])

    # Assembly merges continuation chunks under a single GiantService heading
    fake_ov = "# Module Overview\nOverview text.\n\n## Code Quality Notes\nClean.\n\n## Dependencies\n- decimal"
    fake_chunk_mds = ["### `top_helper`\nHelper docs."] + [
        "### Class `GiantService`\n" + "\n".join(f"#### `{n.split('.')[-1]}`\nDoc." for n in c.names if "." in n)
        for c in cls_chunks
    ]
    assembled = assemble_chunked_docs(fake_ov, plan.chunks, fake_chunk_mds)
    assert assembled.count("### Class `GiantService`") == 1
    assert assembled.index("# Module Overview") < assembled.index("## Functions & Classes Reference")
    assert assembled.index("## Functions & Classes Reference") < assembled.index("## Code Quality Notes")
    assert coverage(source, assembled)["coverage"] == 1.0


def _install_smart_chunk_claude(aws):
    """Fake Claude that inspects each prompt and documents every backticked target name."""
    calls = []

    def create(**kwargs):
        prompt_str = kwargs["messages"][0]["content"]
        calls.append(prompt_str)
        if "Module Skeleton:" in prompt_str:
            text = (
                "# Module Overview\nHigh-level summary.\n\n"
                "## Code Quality Notes\nWell typed.\n\n"
                "## Dependencies\nStandard library."
            )
        else:
            first_line = next(l for l in prompt_str.splitlines() if l.startswith("Document EVERY definition"))
            raw_names = re.findall(r"`([^`]+)`", first_line)
            sections = []
            for name in raw_names:
                short = name.split(".")[-1]
                sections.append(f"### `{short}`\nFull reference for `{name}`.")
            text = "\n\n".join(sections)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=400, output_tokens=900),
            stop_reason="end_turn",
        )

    aws.claude.create = create
    claude.client.messages.create = create
    return calls


def test_chunked_job_day1_day2_whole_hit_and_day3_single_method_edit(aws):
    calls = _install_smart_chunk_claude(aws)
    big_code = make_big_file.generate(460, seed=42)
    total_defs = len(defined_names(big_code))
    assert len(big_code.splitlines()) > 450 and total_defs >= 20

    plan = split_python_code(big_code, worker.CHUNK_THRESHOLD_LINES, worker.CHUNK_MAX_LINES)
    assert plan is not None
    k = len(plan.chunks)
    assert k >= 3

    # --- DAY 1: Fresh chunked run ---
    src_d1 = {"repo": "billing-svc", "path": "service.py", "commit": "1111111"}
    status_code, sub1 = post_with_source(big_code, src_d1)
    assert status_code == 202
    process_next(aws)

    item1 = job(aws, sub1["job_id"])
    assert item1["status"] == "DONE" and item1["chunked"] is True
    assert int(item1["chunk_count"]) == k
    assert int(item1["pieces_done"]) == k + 1 and int(item1["pieces_total"]) == k + 1
    assert float(item1["coverage"]) == 1.0 and int(item1["documented_names"]) == total_defs
    assert len(calls) == 1 + k  # 1 overview + K chunk calls
    # DocCache has (1 + K) piece rows + 1 whole-file row!
    assert count(aws, aws.cache) == (1 + k) + 1

    doc_row1 = aws.documents.get_item(Key={"doc_key": "billing-svc#service.py", "commit": "1111111"})["Item"]
    assert doc_row1["chunked"] is True and int(doc_row1["chunk_count"]) == k
    assert float(doc_row1["coverage"]) == 1.0

    # --- DAY 2: Exact same 460-line file sent again -> instant 200 OK at submit.py ($0) ---
    src_d2 = {"repo": "billing-svc", "path": "service.py", "commit": "2222222"}
    status_code2, body2 = post_with_source(big_code, src_d2)
    assert status_code2 == 200 and body2["cached"] is True
    assert body2["chunked"] is True and body2["chunk_count"] == k
    assert body2["coverage"] == 1.0
    assert body2["cost_tracking"]["total_cost_usd"] == 0.0
    assert body2["documentation"] == item1["documentation"]
    assert len(calls) == 1 + k, "Day-2 repeat must make 0 new Claude calls"

    # --- DAY 3: Edit 1 function body in the middle (adds 3 lines, shifting downstream lines!) ---
    middle_func = plan.chunks[1].names[0].split(".")[0]
    target_needle = f"def {middle_func}("
    pos = big_code.index(target_needle)
    ret_pos = big_code.index("    return ", pos)
    edited_code = (
        big_code[:ret_pos]
        + "    # Day 3 internal tweak\n    _audit_flag = True\n    assert _audit_flag\n"
        + big_code[ret_pos:]
    )
    assert len(edited_code.splitlines()) == len(big_code.splitlines()) + 3

    calls_before_day3 = len(calls)
    src_d3 = {"repo": "billing-svc", "path": "service.py", "commit": "3333333"}
    status_code3, sub3 = post_with_source(edited_code, src_d3)
    assert status_code3 == 202
    process_next(aws)

    item3 = job(aws, sub3["job_id"])
    assert item3["status"] == "DONE" and float(item3["coverage"]) == 1.0
    day3_new_calls = len(calls) - calls_before_day3
    # Only the 1 edited chunk missed cache! (Overview skeleton + all other K-1 chunks hit DocCache!)
    assert day3_new_calls == 1
    assert int(item3["piece_cache_hits"]) == k  # 1 overview hit + (K - 1) chunk hits = K hits!
    assert float(item3["cost_tracking"]["total_cost_usd"]) < float(item1["cost_tracking"]["total_cost_usd"])


def test_worker_time_guard_pauses_and_resumes_from_piece_cache(aws, monkeypatch):
    calls = _install_smart_chunk_claude(aws)
    big_code = make_big_file.generate(460, seed=99)
    plan = split_python_code(big_code, worker.CHUNK_THRESHOLD_LINES, worker.CHUNK_MAX_LINES)
    total_pieces = 1 + len(plan.chunks)
    assert total_pieces >= 4

    # First Lambda run has enough remaining time for 2 calls, then drops below CLAUDE_TIMEOUT + 30s.
    remaining_clock = iter([500_000, 400_000, 50_000])
    short_ctx = SimpleNamespace(get_remaining_time_in_millis=lambda: next(remaining_clock))

    _, sub = post(big_code)
    rec1 = receive(aws)
    with pytest.raises(worker.TransientFailure, match="time guard"):
        worker.handler({"Records": [rec1]}, short_ctx)

    mid_job = job(aws, sub["job_id"])
    assert mid_job["status"] == "RUNNING"
    assert int(mid_job["pieces_done"]) == 2 and int(mid_job["pieces_total"]) == total_pieces
    assert len(calls) == 2

    # SQS redelivers to a fresh Worker with plenty of time -> first 2 pieces hit cache, rest finish!
    fresh_ctx = SimpleNamespace(get_remaining_time_in_millis=lambda: 600_000)
    rec2 = receive(aws)
    worker.handler({"Records": [rec2]}, fresh_ctx)
    aws.sqs.delete_message(QueueUrl=aws.queue_url, ReceiptHandle=rec2["receiptHandle"])

    done_job = job(aws, sub["job_id"])
    assert done_job["status"] == "DONE"
    assert int(done_job["piece_cache_hits"]) == 2
    assert len(calls) == total_pieces, "completed pieces from attempt 1 must not call Claude again"


def test_max_chunks_guard_fails_fast_without_calling_claude(aws, monkeypatch):
    calls = _install_smart_chunk_claude(aws)
    monkeypatch.setattr(worker, "MAX_CHUNKS", 2)
    big_code = make_big_file.generate(460, seed=7)

    _, sub = post(big_code)
    process_next(aws)

    item = job(aws, sub["job_id"])
    assert item["status"] == "FAILED" and item["error_type"] == "TooManyChunks"
    assert calls == [], "MaxChunks guard must fail before making any paid Claude calls"
