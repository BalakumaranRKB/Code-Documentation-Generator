"""Feature 3 (async: submit -> SQS -> worker -> Jobs table) tests. No AWS, no cost.

moto fakes DynamoDB and SQS (including the dead-letter redrive). Lambda's event source
mapping is played by the test: receive a message, hand it to worker.handler as a record.

Run:  uv run pytest tests/test_async.py -v
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic._base_client as sdk_base
import boto3
import httpx2
import pytest
from moto import mock_aws

import cache as cache_mod
import claude
import costs as costs_mod
import documents as documents_mod
import jobs
import jsonlog
import status
import submit
import worker
from doc_coverage import coverage, defined_names
from prompt import make_cache_key

REGION = "ap-south-1"
CODE = "def add(a, b):\n    return a + b\n\n\nclass Calc:\n    def mul(self, a, b):\n        return a * b\n"
DOCS = "# Documentation\n\n## add(a, b)\nReturns a + b.\n\n## Calc\n### mul\nMultiplies.\n"
SRC = Path(__file__).resolve().parent.parent / "src"


class FakeClaude:
    """Stands in for client.messages.create. `fail` = an exception to raise instead of answering."""

    def __init__(self):
        self.calls = []
        self.stop_reason = "end_turn"
        self.text = DOCS
        self.fail = None

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise self.fail
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.text)],
            usage=SimpleNamespace(input_tokens=553, output_tokens=2349),
            stop_reason=self.stop_reason,
        )


class FakeAPIError(Exception):
    def __init__(self, status_code):
        super().__init__(f"fake HTTP {status_code}")
        self.status_code = status_code


@pytest.fixture
def aws(monkeypatch):
    """Fake tables + queue (with DLQ, maxReceiveCount 3), fake Claude, captured logs."""
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name=REGION)

        def table(name, *keys):
            return ddb.create_table(
                TableName=name, BillingMode="PAY_PER_REQUEST",
                AttributeDefinitions=[{"AttributeName": k, "AttributeType": "S"} for k, _ in keys],
                KeySchema=[{"AttributeName": k, "KeyType": t} for k, t in keys])

        cache = table("DocCache", ("cache_key", "HASH"))
        costs = table("CodeDocCostTracking", ("request_id", "HASH"), ("timestamp", "RANGE"))
        job_table = table("Jobs", ("job_id", "HASH"))
        docs_table = table("Documents", ("doc_key", "HASH"), ("commit", "RANGE"))

        sqs = boto3.client("sqs", region_name=REGION)
        dlq_url = sqs.create_queue(QueueName="jobs-dlq")["QueueUrl"]
        dlq_arn = sqs.get_queue_attributes(QueueUrl=dlq_url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        queue_url = sqs.create_queue(QueueName="jobs", Attributes={
            "VisibilityTimeout": "3600",
            "MaximumMessageSize": "1048576",
            "RedrivePolicy": json.dumps({"deadLetterTargetArn": dlq_arn, "maxReceiveCount": "3"}),
        })["QueueUrl"]

        monkeypatch.setattr(cache_mod, "cache_table", cache)
        monkeypatch.setattr(costs_mod, "table", costs)
        monkeypatch.setattr(jobs, "jobs_table", job_table)
        monkeypatch.setattr(documents_mod, "documents_table", docs_table)
        monkeypatch.setattr(submit, "sqs", sqs)
        monkeypatch.setattr(worker, "sqs", sqs)
        monkeypatch.setattr(submit, "QUEUE_URL", queue_url)
        monkeypatch.setattr(worker, "QUEUE_URL", queue_url)
        # Retries become visible at once, so a test can receive them again without waiting.
        monkeypatch.setattr(worker, "RETRY_DELAY_SECONDS", 0)

        fake = FakeClaude()
        monkeypatch.setattr(claude.client.messages, "create", fake.create)
        logs = []
        monkeypatch.setattr(jsonlog, "capture", logs)

        yield SimpleNamespace(cache=cache, costs=costs, jobs=job_table, documents=docs_table,
                              sqs=sqs, queue_url=queue_url, dlq_url=dlq_url, claude=fake, logs=logs)


# --- helpers: play API Gateway and the event source mapping ---------------------

def post(code=CODE, raw_body=None):
    body = raw_body if raw_body is not None else json.dumps({"code": code})
    resp = submit.handler({"body": body}, None)
    return resp["statusCode"], json.loads(resp["body"])


def get(job_id):
    resp = status.handler({"pathParameters": {"job_id": job_id}}, None)
    return resp["statusCode"], json.loads(resp["body"])


def receive(env, queue_url=None):
    """Receive one message as a Lambda SQS record, or None if the queue looks empty."""
    out = env.sqs.receive_message(QueueUrl=queue_url or env.queue_url, MaxNumberOfMessages=1,
                                  AttributeNames=["All"])
    msgs = out.get("Messages", [])
    if not msgs:
        return None
    m = msgs[0]
    return {"messageId": m["MessageId"], "receiptHandle": m["ReceiptHandle"], "body": m["Body"],
            "attributes": m["Attributes"], "eventSource": "aws:sqs"}


def run_worker(env, record):
    """Like Lambda: call the handler; on success delete the message. Re-raises failures."""
    worker.handler({"Records": [record]}, None)
    env.sqs.delete_message(QueueUrl=env.queue_url, ReceiptHandle=record["receiptHandle"])


def process_next(env):
    record = receive(env)
    assert record is not None, "expected a message in the queue"
    run_worker(env, record)
    return record


def job(env, job_id):
    return env.jobs.get_item(Key={"job_id": job_id}).get("Item")


def events(env, name):
    return [l for l in env.logs if l["event"] == name]


def count(env, table):
    return table.scan(Select="COUNT")["Count"]


def queue_depth(env, url):
    attrs = env.sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages",
                                                                       "ApproximateNumberOfMessagesNotVisible"])
    a = attrs["Attributes"]
    return int(a["ApproximateNumberOfMessages"]) + int(a["ApproximateNumberOfMessagesNotVisible"])


# --- submit -----------------------------------------------------------------------

def test_submit_miss_creates_queued_job_and_message(aws):
    code, body = post()
    assert code == 202
    assert body["status"] == "QUEUED" and body["status_path"] == f"/jobs/{body['job_id']}"
    assert body["cache_key"] == make_cache_key(CODE)
    item = job(aws, body["job_id"])
    assert item["status"] == "QUEUED" and item["attempts"] == 0
    assert item["code_bytes"] == len(CODE.encode()) and int(item["expires_at"]) > 0
    assert "code" not in item, "the code travels in the message, not in the Jobs table"
    record = receive(aws)
    assert json.loads(record["body"]) == {"job_id": body["job_id"], "code": CODE}
    assert aws.claude.calls == [], "submit never calls Claude"
    sub = events(aws, "job_submitted")[0]
    assert sub["job_id"] == body["job_id"] and sub["message_bytes"] > sub["code_bytes"]


def test_submit_cache_hit_returns_docs_without_a_job(aws):
    code, first = post()
    process_next(aws)
    code, body = post()
    assert code == 200
    assert body["cached"] is True and body["status"] == "DONE"
    assert body["documentation"] == DOCS and body["cost_tracking"]["total_cost_usd"] == 0
    assert body["cached_from"]["output_tokens"] == 2349
    assert count(aws, aws.jobs) == 1, "a hit creates no job"
    assert queue_depth(aws, aws.queue_url) == 0, "a hit queues nothing"
    assert len(aws.claude.calls) == 1


@pytest.mark.parametrize("raw_body,expected", [
    (json.dumps({}), "Missing required field: code"),
    (json.dumps({"code": ""}), "Missing required field: code"),
    (json.dumps({"code": ["a"]}), "Field 'code' must be a string"),
    ("not json", "Request body must be a JSON object"),
    (json.dumps(["code"]), "Request body must be a JSON object"),
])
def test_submit_rejects_bad_requests(aws, raw_body, expected):
    code, body = post(raw_body=raw_body)
    assert code == 400 and body["error"] == expected
    assert count(aws, aws.jobs) == 0 and queue_depth(aws, aws.queue_url) == 0


def test_submit_rejects_code_over_the_limit_in_bytes(aws):
    code, body = post("x" * (submit.MAX_CODE_BYTES + 1))
    assert code == 413
    # 400,000 characters of 'é' = 800,000 bytes: fine. 500,001 = 1,000,002 bytes: too large.
    assert post("é" * 400_000)[0] == 202
    assert post("é" * 500_001)[0] == 413
    assert count(aws, aws.jobs) == 1


def test_a_15000_line_size_file_fits_in_one_message(aws):
    """~545 KB, like make_big_file.py --lines 15000: inline in the message, no S3."""
    big = ("def f_{i}(x):\n    return x + {i}\n\n" * 18_000)[:545_000]
    code, body = post(big)
    assert code == 202
    process_next(aws)
    assert job(aws, body["job_id"])["status"] == "DONE"
    assert aws.claude.calls[0]["messages"][0]["content"].count("def f_") > 1000


def test_send_message_failure_marks_the_job_failed(aws, monkeypatch):
    class BrokenSQS:
        def send_message(self, **kw):
            raise RuntimeError("SQS is down")

    monkeypatch.setattr(submit, "sqs", BrokenSQS())
    code, body = post()
    assert code == 500 and body["job_id"]
    item = job(aws, body["job_id"])
    assert item["status"] == "FAILED" and item["error_type"] == "EnqueueFailed"


# --- worker: the happy path ------------------------------------------------------

def test_worker_completes_the_job(aws):
    _, sub = post()
    process_next(aws)
    item = job(aws, sub["job_id"])
    assert item["status"] == "DONE" and item["documentation"] == DOCS
    assert item["cached"] is False and item["truncated"] is False and item["attempts"] == 1
    assert item["started_at"] <= item["finished_at"] and int(item["queue_wait_ms"]) >= 0
    assert float(item["cost_tracking"]["total_cost_usd"]) > 0
    # coverage: add, Calc, mul all appear in DOCS
    assert (item["total_names"], item["documented_names"], float(item["coverage"])) == (3, 3, 1.0)
    assert len(aws.claude.calls) == 1
    assert count(aws, aws.cache) == 1 and count(aws, aws.costs) == 1
    assert aws.costs.scan()["Items"][0]["request_id"] == sub["job_id"]
    names = [l["event"] for l in aws.logs if l.get("request_id") == sub["job_id"]]
    for expected in ["job_submitted", "job_started", "claude_call_start", "claude_call_end",
                     "cache_put", "job_done"]:
        assert expected in names
    assert queue_depth(aws, aws.queue_url) == 0


def test_status_shows_each_stage(aws):
    _, sub = post()
    code, body = get(sub["job_id"])
    assert code == 200 and body["status"] == "QUEUED" and "documentation" not in body
    process_next(aws)
    code, body = get(sub["job_id"])
    assert code == 200 and body["status"] == "DONE" and body["documentation"] == DOCS
    assert body["cost_tracking"]["output_tokens"] == 2349 and isinstance(body["attempts"], int)
    assert "expires_at" not in body


def test_status_bad_and_unknown_ids(aws):
    assert get("not-a-uuid")[0] == 400
    assert get("00000000-0000-0000-0000-000000000000")[0] == 404


def test_worker_uses_max_tokens_from_config(aws, monkeypatch):
    monkeypatch.setattr(claude, "MAX_TOKENS", 16000)
    post()
    process_next(aws)
    assert aws.claude.calls[0]["max_tokens"] == 16000


def test_truncated_answer_is_done_but_not_cached(aws):
    aws.claude.stop_reason = "max_tokens"
    _, sub = post()
    process_next(aws)
    item = job(aws, sub["job_id"])
    assert item["status"] == "DONE" and item["truncated"] is True and item["stop_reason"] == "max_tokens"
    assert count(aws, aws.cache) == 0
    assert events(aws, "job_done")[0]["level"] == "WARNING"


# --- worker: duplicates (SQS is at-least-once) -----------------------------------

def test_duplicate_delivery_after_done_does_not_call_claude(aws):
    _, sub = post()
    record = receive(aws)
    worker.handler({"Records": [record]}, None)
    worker.handler({"Records": [record]}, None)  # the same message delivered twice
    assert len(aws.claude.calls) == 1
    assert events(aws, "job_duplicate")[0]["status"] == "DONE"
    assert job(aws, sub["job_id"])["documentation"] == DOCS


def test_same_code_in_two_jobs_second_comes_from_cache(aws):
    _, a = post()
    _, b = post()  # both submitted before either ran: both are misses at submit
    assert a["job_id"] != b["job_id"]
    process_next(aws)
    process_next(aws)
    assert len(aws.claude.calls) == 1, "the worker checks the cache before calling Claude"
    first, second = job(aws, a["job_id"]), job(aws, b["job_id"])
    assert first["cached"] is False and second["cached"] is True
    assert second["documentation"] == first["documentation"]
    assert float(second["cost_tracking"]["total_cost_usd"]) == 0


def test_redelivery_of_a_running_job_finishes_it(aws):
    """A worker died mid-job (timeout): the job says RUNNING and the message comes back."""
    _, sub = post()
    jobs.mark_running(sub["job_id"], 1, 5)
    process_next(aws)
    assert job(aws, sub["job_id"])["status"] == "DONE"


def test_status_can_only_move_forward(aws):
    _, sub = post()
    jid = sub["job_id"]
    assert jobs.mark_running(jid, 1, 0) is True
    assert jobs.mark_done(jid, {"documentation": "x"}) is True
    assert jobs.mark_running(jid, 2, 0) is False
    assert jobs.mark_failed(jid, "late failure", "X") is False
    assert jobs.mark_done(jid, {"documentation": "y"}) is False
    assert job(aws, jid)["documentation"] == "x"
    assert jobs.mark_running("missing-job", 1, 0) is False
    assert job(aws, "missing-job") is None, "a conditional update must not create a job"


# --- worker: failures --------------------------------------------------------------

@pytest.mark.parametrize("status_code", [400, 401, 403, 404, 413, 422])
def test_permanent_error_fails_the_job_without_raising(aws, status_code):
    aws.claude.fail = FakeAPIError(status_code)
    _, sub = post()
    process_next(aws)  # would raise if the worker raised
    item = job(aws, sub["job_id"])
    assert item["status"] == "FAILED" and item["error_status_code"] == status_code
    assert len(aws.claude.calls) == 1
    assert queue_depth(aws, aws.queue_url) == 0 and queue_depth(aws, aws.dlq_url) == 0
    failed = events(aws, "job_failed")[0]
    assert failed["permanent"] is True and failed["final"] is True


@pytest.mark.parametrize("error", [FakeAPIError(429), FakeAPIError(529), FakeAPIError(500),
                                   RuntimeError("connection dropped")])
def test_transient_error_raises_and_shortens_the_wait(aws, monkeypatch, error):
    calls = []
    real = aws.sqs.change_message_visibility
    monkeypatch.setattr(worker.sqs, "change_message_visibility",
                        lambda **kw: (calls.append(kw), real(**kw))[1])
    monkeypatch.setattr(worker, "RETRY_DELAY_SECONDS", 60)
    aws.claude.fail = error
    _, sub = post()
    record = receive(aws)
    with pytest.raises(worker.TransientFailure):
        worker.handler({"Records": [record]}, None)
    assert job(aws, sub["job_id"])["status"] == "RUNNING"
    assert calls[0]["VisibilityTimeout"] == 60 and calls[0]["ReceiptHandle"] == record["receiptHandle"]
    retry = events(aws, "job_retry")[0]
    assert retry["final"] is False and retry["visible_in_s"] == 60 and retry["receive_count"] == 1


def test_retry_delay_grows_with_each_receive(aws, monkeypatch):
    monkeypatch.setattr(worker, "RETRY_DELAY_SECONDS", 60)
    seen = []
    monkeypatch.setattr(worker.sqs, "change_message_visibility", lambda **kw: seen.append(kw["VisibilityTimeout"]))
    record = {"receiptHandle": "r", "attributes": {}}
    assert [worker.delay_retry(record, n, "j") for n in (1, 2)] == [60, 120]
    assert worker.delay_retry(record, 3, "j", final=True) == 0  # last receive: to the DLQ now
    assert seen == [60, 120, 0]


def test_transient_failures_end_in_the_dlq_with_the_job_failed(aws):
    """The DLQ demo, locally: 3 receives, 3 failures, then the message is in the DLQ."""
    aws.claude.fail = FakeAPIError(529)
    _, sub = post()
    for attempt in (1, 2, 3):
        record = receive(aws)
        assert int(record["attributes"]["ApproximateReceiveCount"]) == attempt
        with pytest.raises(worker.TransientFailure):
            worker.handler({"Records": [record]}, None)
    assert receive(aws) is None, "after 3 receives SQS moves the message to the DLQ"
    dead = receive(aws, aws.dlq_url)
    assert json.loads(dead["body"])["job_id"] == sub["job_id"]
    item = job(aws, sub["job_id"])
    assert item["status"] == "FAILED" and item["attempts"] == 3
    assert "gave up after 3 receives" in item["error"]
    assert [e["final"] for e in events(aws, "job_retry") + events(aws, "job_failed")] == [False, False, True]
    assert len(aws.claude.calls) == 3


@pytest.mark.parametrize("body", ["not json", json.dumps({"hello": "world"}), json.dumps({"job_id": "x"})])
def test_bad_message_goes_to_the_dlq(aws, body):
    """What `aws sqs send-message` with a hand-written body will do in the AWS DLQ demo."""
    aws.sqs.send_message(QueueUrl=aws.queue_url, MessageBody=body)
    for _ in range(3):
        with pytest.raises(worker.BadMessage):
            worker.handler({"Records": [receive(aws)]}, None)
    assert receive(aws) is None and receive(aws, aws.dlq_url)["body"] == body
    assert aws.claude.calls == []


def test_message_for_an_unknown_job_is_a_bad_message(aws):
    aws.sqs.send_message(QueueUrl=aws.queue_url,
                         MessageBody=json.dumps({"job_id": "no-such-job", "code": CODE}))
    with pytest.raises(worker.BadMessage):
        worker.handler({"Records": [receive(aws)]}, None)
    assert aws.claude.calls == []


def test_real_sdk_errors_are_classified(aws, monkeypatch):
    """Same as above, but with the real SDK raising real exceptions (fake HTTP layer)."""
    monkeypatch.setattr(sdk_base.time, "sleep", lambda s: None)
    answers = iter([400, 429, 429, 429])

    def fake_api(request):
        status_code = next(answers)
        return httpx2.Response(status_code, json={"type": "error", "error": {"type": "x", "message": "fake"}})

    monkeypatch.setattr(claude, "client", claude.make_client(transport=httpx2.MockTransport(fake_api)))
    _, bad = post(CODE)
    process_next(aws)  # 400: permanent, no raise
    assert job(aws, bad["job_id"])["status"] == "FAILED"
    _, busy = post(CODE + "\n# other\n")
    with pytest.raises(worker.TransientFailure):
        process_next(aws)  # 429 three times (1 + 2 SDK retries): transient
    assert job(aws, busy["job_id"])["status"] == "RUNNING"


# --- cold start: submit and status must stay light ---------------------------------

def test_submit_and_status_do_not_import_anthropic():
    env = dict(os.environ, PYTHONPATH=str(SRC))
    out = subprocess.run(
        [sys.executable, "-c", "import sys, submit, status; print('anthropic' in sys.modules)"],
        capture_output=True, text=True, env=env, check=True)
    assert out.stdout.strip() == "False"


# --- coverage (evidence for the chunking decision) ------------------------------

def test_coverage_counts_names_mentioned_in_the_docs():
    assert defined_names(CODE) == ["add", "Calc", "mul"]
    assert coverage(CODE, "## add\nonly add") == {"total_names": 3, "documented_names": 1, "coverage": 0.333}
    # whole words only: "address" doesn't count as "add"
    assert coverage(CODE, "address, Calculator")["documented_names"] == 0
    assert coverage("def broken(:\n", "x") == {"total_names": None, "documented_names": None, "coverage": None}
    assert coverage("x = 1\n", "x")["coverage"] is None
