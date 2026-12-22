"""Feature 2 (SDK retries) tests: a fake Anthropic API at the HTTP layer. No network, no cost.

The fake server answers each attempt from a script, e.g. [429, 429, 200]. The SDK's sleeps
between attempts are recorded instead of slept, so backoff can be checked without waiting.

Run:  uv run pytest tests/test_retry.py -v
"""
import json
from types import SimpleNamespace

import anthropic
import anthropic._base_client as sdk_base
import httpx2
import pytest

import app
import cache
import claude
import costs
import jsonlog

OK_BODY = {
    "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-haiku-4-5",
    "content": [{"type": "text", "text": "# Docs\n\nfine"}],
    "stop_reason": "end_turn", "stop_sequence": None,
    "usage": {"input_tokens": 100, "output_tokens": 200},
}
ERROR_TYPES = {400: "invalid_request_error", 401: "authentication_error", 429: "rate_limit_error",
               500: "api_error", 529: "overloaded_error"}


class FakeAnthropic:
    """Answers attempt i with script[i] (the last entry repeats).

    An entry is a status code, (status, retry_after) or "drop" (connection error).
    """

    def __init__(self, script):
        self.script = list(script)
        self.attempts = 0

    def __call__(self, request):
        step = self.script[min(self.attempts, len(self.script) - 1)]
        self.attempts += 1
        if step == "drop":
            raise httpx2.ConnectError("connection reset", request=request)
        status, retry_after = step if isinstance(step, tuple) else (step, None)
        if status == 200:
            return httpx2.Response(200, json=OK_BODY)
        headers = {"retry-after": str(retry_after)} if retry_after is not None else {}
        return httpx2.Response(status, headers=headers, json={
            "type": "error", "error": {"type": ERROR_TYPES.get(status, "api_error"), "message": "fake"}})


@pytest.fixture
def env(monkeypatch):
    """No DynamoDB, captured logs, recorded sleeps, and a helper to install a fake API."""
    monkeypatch.setattr(cache, "cache_table", None)
    monkeypatch.setattr(costs, "table", None)
    logs, sleeps = [], []
    monkeypatch.setattr(jsonlog, "capture", logs)
    monkeypatch.setattr(sdk_base.time, "sleep", lambda s: sleeps.append(s))

    def install(script, max_retries=2):
        fake = FakeAnthropic(script)
        monkeypatch.setattr(claude, "MAX_RETRIES", max_retries)
        monkeypatch.setattr(claude, "client", claude.make_client(transport=httpx2.MockTransport(fake)))
        return fake

    yield SimpleNamespace(logs=logs, sleeps=sleeps, install=install)


def call(code="def add(a, b):\n    return a + b\n"):
    resp = app.lambda_handler({"body": json.dumps({"code": code})}, None)
    return resp["statusCode"], json.loads(resp["body"])


def events(env, name):
    return [l for l in env.logs if l["event"] == name]


# --- success paths -----------------------------------------------------------

def test_first_attempt_succeeds(env):
    fake = env.install([200])
    status, body = call()
    assert status == 200 and body["documentation"].startswith("# Docs")
    assert fake.attempts == 1
    assert events(env, "claude_call_end")[0]["retries"] == 0
    assert not events(env, "claude_attempt_error") and env.sleeps == []


def test_429s_then_success_are_retried_and_counted(env):
    fake = env.install([(429, 1), (429, 1), 200], max_retries=2)
    status, _ = call()
    assert status == 200
    assert fake.attempts == 3
    assert events(env, "claude_call_end")[0]["retries"] == 2
    errs = events(env, "claude_attempt_error")
    assert [(e["attempt"], e["status_code"], e["retry_after"]) for e in errs] == [(1, 429, "1"), (2, 429, "1")]
    assert all(e["request_id"] == events(env, "claude_call_end")[0]["request_id"] for e in errs)


@pytest.mark.parametrize("status_code", [529, 500, 408, 409])
def test_overloaded_and_server_errors_are_retried(env, status_code):
    fake = env.install([status_code, 200])
    status, _ = call()
    assert status == 200 and fake.attempts == 2
    assert events(env, "claude_call_end")[0]["retries"] == 1


def test_connection_drop_is_retried(env):
    fake = env.install(["drop", 200])
    status, _ = call()
    assert status == 200 and fake.attempts == 2
    assert events(env, "claude_call_end")[0]["retries"] == 1


# --- giving up ---------------------------------------------------------------

@pytest.mark.parametrize("max_retries", [0, 2, 5])
def test_persistent_429_gives_up_after_max_retries(env, max_retries):
    fake = env.install([(429, 1)], max_retries=max_retries)
    status, body = call()
    assert status == 500 and "error" in body
    assert fake.attempts == max_retries + 1
    err = events(env, "error")[0]
    assert err["stage"] == "claude_call" and err["status_code"] == 429
    assert err["error_type"] == "RateLimitError" and err["retries"] == max_retries
    assert len(events(env, "claude_attempt_error")) == max_retries + 1
    assert len(env.sleeps) == max_retries


@pytest.mark.parametrize("status_code,error_type", [(400, "BadRequestError"), (401, "AuthenticationError")])
def test_client_errors_fail_fast(env, status_code, error_type):
    fake = env.install([status_code, 200])
    status, _ = call()
    assert status == 500
    assert fake.attempts == 1, "a bad request or bad key must not be retried"
    err = events(env, "error")[0]
    assert err["error_type"] == error_type and err["retries"] == 0
    assert env.sleeps == []


def test_connection_drops_exhaust_retries(env):
    fake = env.install(["drop"], max_retries=2)
    status, _ = call()
    assert status == 500 and fake.attempts == 3
    err = events(env, "error")[0]
    assert err["error_type"] == "APIConnectionError" and err["retries"] == 2


def test_failed_call_is_not_cached_or_costed(env, monkeypatch):
    saved = []
    monkeypatch.setattr(app, "cache_put", lambda *a, **k: saved.append("cache"))
    monkeypatch.setattr(app, "save_cost_to_dynamodb", lambda *a, **k: saved.append("cost"))
    env.install([(429, 1)], max_retries=1)
    status, _ = call()
    assert status == 500 and saved == []


# --- waiting between attempts --------------------------------------------------

def test_retry_after_is_honoured(env):
    env.install([(429, 3), 200])
    call()
    assert env.sleeps == [3.0]


def test_long_retry_after_is_not_capped(env):
    """The SDK waits as long as the server asks. In the sync path that alone exceeds API Gateway's 29 s."""
    env.install([(429, 45), 200])
    status, _ = call()
    assert status == 200
    assert env.sleeps == [45.0]


def test_exponential_backoff_without_retry_after(env):
    env.install([529] * 5 + [200], max_retries=5)
    status, _ = call()
    assert status == 200 and len(env.sleeps) == 5
    # 0.5, 1, 2, 4, 8 s, each times a jitter of 0.75-1.0
    for got, base in zip(env.sleeps, [0.5, 1, 2, 4, 8]):
        assert 0.75 * base <= got <= base
    assert sum(env.sleeps) <= 15.5


# --- configuration -------------------------------------------------------------

def test_client_uses_configured_retries_and_timeout(monkeypatch):
    monkeypatch.setattr(claude, "MAX_RETRIES", 4)
    monkeypatch.setattr(claude, "CLAUDE_TIMEOUT", 90.0)
    c = claude.make_client()
    assert c.max_retries == 4
    assert c.timeout == 90.0


def test_defaults():
    # conftest sets no MAX_RETRIES / CLAUDE_TIMEOUT, so these are the code defaults
    assert claude.MAX_RETRIES == 2
    assert claude.CLAUDE_TIMEOUT == 120.0
    assert claude.MAX_TOKENS == 8192
    assert claude.client.max_retries == 2


def test_attempt_counter_resets_between_calls(env):
    env.install([(429, 1), 200])
    call()
    env.install([200])
    call()
    assert [e["retries"] for e in events(env, "claude_call_end")] == [1, 0]
