"""Feature 1 (DocCache) tests: fake DynamoDB (moto) + fake Claude. No AWS, no cost.

Run:  uv run pytest tests/test_cache.py -v
"""
import json
from pathlib import Path
from types import SimpleNamespace

import boto3
import pytest
from moto import mock_aws

import app
import cache as cache_mod
import claude
import costs as costs_mod
import jsonlog
import prompt

CODE = "def add(a, b):\n    return a + b\n"
DOCS = "# Documentation\n\n## add(a, b)\nReturns a + b.\n"
SAMPLE_CODE = Path(__file__).resolve().parent.parent / "v0" / "examples" / "sample_code.py"


class FakeClaude:
    """Stands in for client.messages.create. Counts calls; stop_reason is settable."""

    def __init__(self):
        self.calls = 0
        self.stop_reason = "end_turn"
        self.text = DOCS

    def create(self, **kwargs):
        self.calls += 1
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=self.text)],
            usage=SimpleNamespace(input_tokens=553, output_tokens=2349),
            stop_reason=self.stop_reason,
        )


@pytest.fixture
def env(monkeypatch):
    """Fake DocCache + CodeDocCostTracking tables, fake Claude, captured log lines."""
    with mock_aws():
        ddb = boto3.resource("dynamodb", region_name="ap-south-1")
        cache = ddb.create_table(
            TableName="DocCache", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "cache_key", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "cache_key", "KeyType": "HASH"}],
        )
        costs = ddb.create_table(
            TableName="CodeDocCostTracking", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "request_id", "AttributeType": "S"},
                                  {"AttributeName": "timestamp", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "request_id", "KeyType": "HASH"},
                       {"AttributeName": "timestamp", "KeyType": "RANGE"}],
        )
        # Point the modules at the fake tables (their own clients were made at import time).
        monkeypatch.setattr(cache_mod, "cache_table", cache)
        monkeypatch.setattr(costs_mod, "table", costs)

        fake_claude = FakeClaude()
        monkeypatch.setattr(claude.client.messages, "create", fake_claude.create)

        logs = []
        monkeypatch.setattr(jsonlog, "capture", logs)

        yield SimpleNamespace(cache=cache, costs=costs, claude=fake_claude, logs=logs)


def call(code):
    """Invoke the Lambda the way API Gateway does. Returns (status, body dict)."""
    resp = app.lambda_handler({"body": json.dumps({"code": code})}, None)
    return resp["statusCode"], json.loads(resp["body"])


def events(env, name):
    return [l for l in env.logs if l["event"] == name]


def cache_count(env):
    return env.cache.scan(Select="COUNT")["Count"]


# --- 1 & 2: miss then hit ---------------------------------------------------

def test_first_call_is_a_miss_and_saves(env):
    status, body = call(CODE)
    assert status == 200
    assert body["cached"] is False
    assert body["documentation"] == DOCS
    assert body["cost_tracking"]["total_cost_usd"] > 0
    assert env.claude.calls == 1
    assert cache_count(env) == 1
    item = env.cache.get_item(Key={"cache_key": body["cache_key"]})["Item"]
    assert item["documentation"] == DOCS
    assert item["stop_reason"] == "end_turn"
    assert item["prompt_version"] == prompt.PROMPT_VERSION
    assert int(item["expires_at"]) > 0
    assert events(env, "cache_lookup")[0]["hit"] == 0
    assert len(events(env, "cache_put")) == 1
    end = events(env, "request_end")[0]
    assert end["cached"] is False and end["cache_key"] == body["cache_key"]
    assert events(env, "claude_call_end")[0]["cached"] is False


def test_second_identical_call_is_a_hit(env):
    _, first = call(CODE)
    status, body = call(CODE)
    assert status == 200
    assert body["cached"] is True
    assert env.claude.calls == 1, "Claude must not be called on a hit"
    assert body["documentation"] == first["documentation"]
    assert body["cost_tracking"]["total_cost_usd"] == 0
    assert body["cached_from"]["cost_usd"] == first["cost_tracking"]["total_cost_usd"]
    assert body["cached_from"]["output_tokens"] == 2349
    assert body["stop_reason"] == "end_turn"
    assert events(env, "cache_lookup")[-1]["hit"] == 1
    assert events(env, "cache_hit")[0]["saved_cost_usd"] == first["cost_tracking"]["total_cost_usd"]
    assert events(env, "request_end")[-1]["cached"] is True


def test_hit_writes_no_cost_row(env):
    call(CODE)
    call(CODE)
    call(CODE)
    assert env.costs.scan(Select="COUNT")["Count"] == 1  # only the paid miss


def test_b2_style_ten_requests_one_paid(env):
    bodies = [call(CODE)[1] for _ in range(10)]
    assert env.claude.calls == 1
    assert sum(b["cached"] for b in bodies) == 9
    assert sum(b["cost_tracking"]["total_cost_usd"] for b in bodies) == bodies[0]["cost_tracking"]["total_cost_usd"]
    assert len({b["documentation"] for b in bodies}) == 1  # everyone gets the same docs


# --- 3: line endings --------------------------------------------------------

def test_crlf_and_lf_share_a_key(env):
    assert prompt.make_cache_key(CODE) == prompt.make_cache_key(CODE.replace("\n", "\r\n"))
    call(CODE)
    _, body = call(CODE.replace("\n", "\r\n"))
    assert body["cached"] is True
    assert env.claude.calls == 1


def test_any_other_change_is_a_different_key():
    assert prompt.make_cache_key(CODE) != prompt.make_cache_key(CODE.replace("return a", "return  a"))
    assert prompt.make_cache_key(CODE) != prompt.make_cache_key(CODE + "\n")


def test_key_format():
    key = prompt.make_cache_key(CODE)
    digest, model, version = key.split(":")
    assert len(digest) == 64
    assert model == prompt.MODEL
    assert version == prompt.PROMPT_VERSION


@pytest.mark.skipif(not SAMPLE_CODE.exists(), reason="v0/examples/sample_code.py not present")
def test_key_matches_readme_hash_for_sample_code():
    # features/feature_1_Cache/README.md quotes this sha256 for the LF file.
    code = SAMPLE_CODE.read_bytes().decode("utf-8")
    assert prompt.make_cache_key(code).startswith(
        "5505574b109d99115ce7003f8ea225bcb875abb95ecdb4ab89f9334b06c558eb:")


# --- 4: truncated answers are not cached ------------------------------------

def test_truncated_answer_is_not_saved(env):
    env.claude.stop_reason = "max_tokens"
    status, body = call(CODE)
    assert status == 200 and body["cached"] is False
    assert cache_count(env) == 0
    assert events(env, "cache_put_skipped")[0]["reason"] == "truncated"
    call(CODE)
    assert env.claude.calls == 2, "a truncated answer must not be served from cache"


def test_too_large_answer_is_not_saved(env, monkeypatch):
    monkeypatch.setattr(cache_mod, "MAX_CACHE_ITEM_BYTES", 100)
    status, _ = call(CODE)
    assert status == 200
    assert cache_count(env) == 0
    skip = events(env, "cache_put_skipped")[0]
    assert skip["reason"] == "too_large" and skip["item_bytes"] > 100


# --- 5: first answer wins ---------------------------------------------------

def test_existing_key_is_not_overwritten(env):
    key = prompt.make_cache_key(CODE)
    result = {"documentation": "FIRST", "stop_reason": "end_turn",
              "cost_tracking": prompt.calculate_cost(10, 20)}
    assert cache_mod.cache_put(key, result, len(CODE), "req-a") is True
    result2 = dict(result, documentation="SECOND")
    assert cache_mod.cache_put(key, result2, len(CODE), "req-b") is False
    assert env.cache.get_item(Key={"cache_key": key})["Item"]["documentation"] == "FIRST"
    skip = events(env, "cache_put_skipped")[0]
    assert skip["reason"] == "exists" and skip["request_id"] == "req-b"


# --- 6: prompt version bump forces a miss -----------------------------------

def test_prompt_version_bump_forces_a_miss(env, monkeypatch):
    monkeypatch.setattr(prompt, "PROMPT_VERSION", "v1")
    _, v1 = call(CODE)
    monkeypatch.setattr(prompt, "PROMPT_VERSION", "v2")
    _, v2 = call(CODE)
    assert v2["cached"] is False
    assert env.claude.calls == 2
    assert v1["cache_key"].endswith(":v1") and v2["cache_key"].endswith(":v2")
    assert cache_count(env) == 2  # old entry still there, just unreachable


def test_model_change_forces_a_miss(env, monkeypatch):
    call(CODE)
    monkeypatch.setattr(prompt, "MODEL", "some-other-model")
    _, body = call(CODE)
    assert body["cached"] is False and env.claude.calls == 2


# --- 7: fail open -----------------------------------------------------------

class Boom:
    def get_item(self, **kw):
        raise RuntimeError("DynamoDB is down")

    def put_item(self, **kw):
        raise RuntimeError("DynamoDB is down")


def test_get_item_error_fails_open(env, monkeypatch):
    monkeypatch.setattr(cache_mod, "cache_table", Boom())
    status, body = call(CODE)
    assert status == 200
    assert body["documentation"] == DOCS and body["cached"] is False
    stages = [e["stage"] for e in events(env, "error")]
    assert "cache_get" in stages and "cache_put" in stages


def test_put_item_error_fails_open(env, monkeypatch):
    class PutBoom:
        get_item = env.cache.get_item

        def put_item(self, **kw):
            raise RuntimeError("throttled")

    monkeypatch.setattr(cache_mod, "cache_table", PutBoom())
    status, body = call(CODE)
    assert status == 200 and body["documentation"] == DOCS
    assert [e["stage"] for e in events(env, "error")] == ["cache_put"]


def test_cache_disabled_without_table(env, monkeypatch):
    monkeypatch.setattr(cache_mod, "cache_table", None)
    for _ in range(2):
        status, body = call(CODE)
        assert status == 200 and body["cached"] is False
    assert env.claude.calls == 2
    assert not events(env, "cache_lookup") and not events(env, "error")


# --- errors are not cached; validation --------------------------------------

def test_claude_error_is_not_cached(env, monkeypatch):
    def fail(**kw):
        raise RuntimeError("claude exploded")

    monkeypatch.setattr(claude.client.messages, "create", fail)
    status, _ = call(CODE)
    assert status == 500
    assert cache_count(env) == 0


def test_non_string_code_is_400(env):
    status, body = call(["not", "a", "string"])
    assert status == 400
    assert env.claude.calls == 0
