"""tools/submit_and_poll.py end to end, without AWS: a local HTTP server runs the real submit and
status handlers, a background thread plays the worker's event source mapping, moto fakes
DynamoDB + SQS, and Claude is faked. The client runs as-is in a subprocess.

Run:  uv run pytest tests/test_client.py -v
"""
import csv
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

import status
import submit
import worker
from test_async import aws, receive  # noqa: F401  (aws is a fixture)

CLIENT = Path(__file__).resolve().parent.parent / "tools" / "submit_and_poll.py"


class FakeApiGateway(BaseHTTPRequestHandler):
    def _send(self, resp):
        body = resp["body"].encode()
        self.send_response(resp["statusCode"])
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/prod/jobs":
            return self._send({"statusCode": 404, "body": json.dumps({"message": "Not Found"})})
        body = self.rfile.read(int(self.headers["Content-Length"])).decode()
        self._send(submit.handler({"body": body}, None))

    def do_GET(self):
        job_id = self.path.rsplit("/", 1)[-1]
        self._send(status.handler({"pathParameters": {"job_id": job_id}}, None))

    def log_message(self, *args):
        pass


@pytest.fixture
def api(aws):  # noqa: F811
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeApiGateway)
    stop = threading.Event()

    def worker_loop():  # the event source mapping, with MaximumConcurrency 1
        while not stop.is_set():
            record = receive(aws)
            if record is None:
                stop.wait(0.05)
                continue
            try:
                worker.handler({"Records": [record]}, None)
                aws.sqs.delete_message(QueueUrl=aws.queue_url, ReceiptHandle=record["receiptHandle"])
            except Exception:
                pass  # left in the queue, like Lambda does

    threads = [threading.Thread(target=server.serve_forever, daemon=True),
               threading.Thread(target=worker_loop, daemon=True)]
    for t in threads:
        t.start()
    yield f"http://127.0.0.1:{server.server_port}/prod/jobs", aws
    stop.set()
    server.shutdown()


def run_client(url, *args):
    return subprocess.run([sys.executable, str(CLIENT), "--url", url, "--poll-interval", "0.2", *args],
                          capture_output=True, text=True, timeout=120)


def test_client_submits_polls_and_writes_csv(api, tmp_path):
    url, env = api
    folder = tmp_path / "files"
    folder.mkdir()
    (folder / "a.py").write_text("def alpha():\n    return 1\n")
    (folder / "b.py").write_text("def beta():\n    return 2\n")
    out, docs = tmp_path / "jobs.csv", tmp_path / "docs"

    proc = run_client(url, "--file", str(folder), "-c", "2", "--label", "t",
                      "--out", str(out), "--save-bodies", str(docs))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["status"] for r in rows] == ["DONE", "DONE"]
    assert all(r["submit_status"] == "202" and r["job_id"] for r in rows)
    assert all(float(r["cost_usd"]) > 0 and r["cached"] == "False" for r in rows)
    assert all(r["queue_wait_ms"] and r["run_ms"] and r["server_total_ms"] for r in rows)
    assert len(list(docs.glob("*.md"))) == 2
    assert len(env.claude.calls) == 2

    # Same files again: both are cache hits answered by submit (200), no new jobs, no Claude.
    out2 = tmp_path / "again.csv"
    proc = run_client(url, "--file", str(folder), "-c", "2", "--out", str(out2))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    rows = list(csv.DictReader(out2.open(encoding="utf-8")))
    assert all(r["submit_status"] == "200" and r["status"] == "DONE" and r["cached"] == "True" for r in rows)
    assert len(env.claude.calls) == 2


def test_client_reports_failed_jobs(api, tmp_path):
    url, env = api
    from test_async import FakeAPIError
    env.claude.fail = FakeAPIError(400)  # permanent: FAILED at once
    f = tmp_path / "x.py"
    f.write_text("def x():\n    pass\n")
    out = tmp_path / "fail.csv"
    proc = run_client(url, "--file", str(f), "--out", str(out))
    assert proc.returncode == 1
    row = next(csv.DictReader(out.open(encoding="utf-8")))
    assert row["status"] == "FAILED" and "400" in row["error"]
