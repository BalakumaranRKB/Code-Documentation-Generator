"""Client for the async API (Feature 3): submit files to POST /jobs, poll GET /jobs/{id} until done.

Two phases:
  1. Submit every request, C at a time (-c). Each answer is 202 + job_id, or 200 + docs (cache hit).
  2. Poll all unfinished jobs every --poll-interval seconds until each is DONE or FAILED
     (or --timeout passes). Polls go out P at a time (--poll-concurrency, default 2): every poll
     is a Lambda call too, and the account's 10 concurrent Lambdas are shared with the workers.

One CSV row per request, same style as measure.py. Timing columns:
  submit_ms        client: POST sent -> answer received
  queue_wait_ms    server: SendMessage -> worker started (from the job)
  run_ms           server: worker started -> finished (from the job)
  server_total_ms  server: job created -> finished (exact)
  total_ms         client: POST sent -> the poll that saw DONE/FAILED (up to one poll interval late)

Usage:
    uv run tools/submit_and_poll.py --url https://XXXX.execute-api.ap-south-1.amazonaws.com/prod/jobs \\
        --file inputs/big_5000.py --label F3-B1-5000

    # a folder: each file once; 3 submits in flight at once
    uv run tools/submit_and_poll.py --url ... --file inputs/b4/ -c 3 --label F3-B4

    # B3-style burst: all at once (needs the Lambda quota increase), keep the docs
    uv run tools/submit_and_poll.py --url ... --file inputs/b3/ -c 50 --save-bodies results/feature3/b3_docs
"""
import argparse
import csv
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

FIELDS = [
    "label", "seq", "file", "submitted_at", "job_id", "submit_status", "submit_attempts", "submit_ms",
    "status", "cached", "attempts", "queue_wait_ms", "run_ms", "server_total_ms", "total_ms", "polls",
    "input_tokens", "output_tokens", "cost_usd", "stop_reason", "coverage", "total_names",
    "documented_names", "code_chars", "error",
]
FINAL = ("DONE", "FAILED")


def ms_between(start_iso, end_iso):
    try:
        a = datetime.fromisoformat(start_iso)
        b = datetime.fromisoformat(end_iso)
    except (TypeError, ValueError):
        return ""
    return round((b - a).total_seconds() * 1000, 1)


def fill_from_job(row, job):
    """Copy the interesting fields of a finished job (or a 200 cache-hit answer) into the row."""
    cost = job.get("cost_tracking") or {}
    row.update(
        status=job.get("status", ""),
        cached=job.get("cached", ""),
        attempts=job.get("attempts", ""),
        queue_wait_ms=job.get("queue_wait_ms", ""),
        run_ms=ms_between(job.get("started_at"), job.get("finished_at")),
        server_total_ms=ms_between(job.get("created_at"), job.get("finished_at")),
        input_tokens=cost.get("input_tokens", ""),
        output_tokens=cost.get("output_tokens", ""),
        cost_usd=cost.get("total_cost_usd", ""),
        stop_reason=job.get("stop_reason", ""),
        coverage=job.get("coverage", ""),
        total_names=job.get("total_names", ""),
        documented_names=job.get("documented_names", ""),
    )
    if job.get("error"):
        row["error"] = str(job["error"])[:300]


def submit_one(seq, url, path, code, timeout, label, retries):
    """POST one file. Returns (row, t0, documentation-or-None). Never raises."""
    row = {k: "" for k in FIELDS}
    row.update(label=label, seq=seq, file=str(path), code_chars=len(code), polls=0,
               submitted_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds"))
    t0 = time.perf_counter()
    for attempt in range(retries + 1):
        row["submit_attempts"] = attempt + 1
        t_attempt = time.perf_counter()
        try:
            resp = requests.post(url, json={"code": code}, timeout=timeout)
            row["submit_ms"] = round((time.perf_counter() - t_attempt) * 1000, 1)
            row["submit_status"] = resp.status_code
            try:
                body = resp.json()
            except ValueError:
                body = {"error": f"non-JSON body: {resp.text[:200]}"}
        except requests.RequestException as e:
            row["submit_ms"] = round((time.perf_counter() - t_attempt) * 1000, 1)
            row["submit_status"] = 0  # no HTTP response
            body = {"error": f"{type(e).__name__}: {e}"}

        if row["submit_status"] == 202:
            row.update(job_id=body.get("job_id", ""), status=body.get("status", "QUEUED"), error="")
            return row, t0, None
        if row["submit_status"] == 200:  # cache hit: the docs are already here
            fill_from_job(row, body)
            row.update(job_id="", status="DONE", cached=True, error="",
                       total_ms=round((time.perf_counter() - t0) * 1000, 1))
            return row, t0, body.get("documentation")
        # API Gateway errors use "message"; our Lambdas use "error"
        row["error"] = str(body.get("error") or body.get("message") or "")[:300]
        # Retry only what may pass later: throttles (500 from API Gateway), 429, no response.
        if attempt < retries and row["submit_status"] in (0, 429, 500, 502, 503):
            time.sleep(2 ** attempt)
            continue
        break
    row["status"] = "SUBMIT_FAILED"
    row["total_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return row, t0, None


def poll_one(status_url, timeout):
    """GET one job. Returns (job dict or None, error string)."""
    try:
        resp = requests.get(status_url, timeout=timeout)
        if resp.status_code == 200:
            return resp.json(), ""
        return None, f"poll HTTP {resp.status_code}: {resp.text[:200]}"
    except (requests.RequestException, ValueError) as e:
        return None, f"poll {type(e).__name__}: {e}"


def pct(values, p):
    """p-th percentile (nearest-rank). values must be non-empty."""
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(p / 100 * len(s) + 0.5) - 1))
    return s[k]


def numbers(rows, field):
    return [float(r[field]) for r in rows if r[field] not in ("", None)]


def summarize(rows, wall_s):
    by_status = {}
    for r in rows:
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    done = [r for r in rows if r["status"] == "DONE"]
    print(f"\nRequests: {len(rows)}  done: {len(done)}  wall time: {wall_s:.1f}s")
    print("Final status:", ", ".join(f"{k}: {v}" for k, v in sorted(by_status.items())))
    codes = {}
    for r in rows:
        codes[r["submit_status"]] = codes.get(r["submit_status"], 0) + 1
    print("Submit HTTP:", ", ".join(f"{k}: {v}" for k, v in sorted(codes.items(), key=lambda kv: str(kv[0]))))
    for field, name in (("submit_ms", "submit ms"), ("queue_wait_ms", "queue wait ms"),
                        ("run_ms", "worker run ms"), ("server_total_ms", "server total ms"),
                        ("total_ms", "client total ms")):
        vals = numbers(done if field != "submit_ms" else rows, field)
        if vals:
            print(f"{name:17} p50: {pct(vals, 50):.0f}  p95: {pct(vals, 95):.0f}  max: {max(vals):.0f}")
    costs = numbers(done, "cost_usd")
    if costs:
        print(f"Cost USD          total: {sum(costs):.6f}  per done job: {statistics.mean(costs):.6f}")
    hits = sum(1 for r in done if r["cached"] is True)
    if done:
        print(f"Cached            {hits} of {len(done)} done jobs")
    retried = [r for r in done if r["attempts"] not in ("", None) and int(r["attempts"]) > 1]
    if retried:
        print(f"Redelivered       {len(retried)} job(s) needed more than one receive")
    truncated = sum(1 for r in done if r["stop_reason"] == "max_tokens")
    if truncated:
        print(f"WARNING: {truncated} job(s) truncated (stop_reason=max_tokens)")
    cov = numbers(done, "coverage")
    if cov:
        print(f"Coverage          min: {min(cov):.2f}  mean: {statistics.mean(cov):.2f}  (names in docs / names in code)")
    for r in [r for r in rows if r["status"] != "DONE"][:5]:
        print(f"  seq {r['seq']}: {r['status']} (submit {r['submit_status']}) - {r['error']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="full POST /jobs URL (stack output JobsApiUrl)")
    ap.add_argument("--file", required=True, help="Python file sent as 'code', or a folder of .py files")
    ap.add_argument("-n", "--requests", type=int,
                    help="total requests (default: 1 for a file, the number of files for a folder)")
    ap.add_argument("-c", "--concurrency", type=int, default=1, help="submits in flight at once (default 1)")
    ap.add_argument("--poll-interval", type=float, default=5, help="seconds between polling rounds (default 5)")
    ap.add_argument("--poll-concurrency", type=int, default=2, help="polls in flight at once (default 2)")
    ap.add_argument("--timeout", type=float, default=1800,
                    help="give up polling a job after this many seconds (default 1800)")
    ap.add_argument("--http-timeout", type=float, default=30, help="per HTTP request, seconds (default 30)")
    ap.add_argument("--submit-retries", type=int, default=0,
                    help="retry a throttled/failed submit this many times, backoff 1, 2, 4 s (default 0)")
    ap.add_argument("--label", default="", help="free-text tag written to every row")
    ap.add_argument("--out", help="CSV path (default results/jobs_<timestamp>.csv)")
    ap.add_argument("--save-bodies", metavar="DIR", help="save each job's documentation as DIR/seqNNN_<job_id>.md")
    args = ap.parse_args()

    src = Path(args.file)
    paths = sorted(src.glob("*.py")) if src.is_dir() else [src]
    if not paths:
        sys.exit(f"No .py files in {src}")
    codes = {p: p.read_text(encoding="utf-8") for p in paths}
    n = args.requests or len(paths)
    url = args.url.rstrip("/")
    out = Path(args.out or f"results/jobs_{datetime.now():%Y%m%d_%H%M%S}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    save_dir = Path(args.save_bodies) if args.save_bodies else None
    if save_dir:
        save_dir.mkdir(parents=True, exist_ok=True)

    def save(row, documentation):
        if save_dir and documentation:
            (save_dir / f"seq{row['seq']:03d}_{row['job_id'] or 'cached'}.md").write_text(
                documentation, encoding="utf-8")

    print(f"Submitting {n} job(s), {args.concurrency} at a time, {len(paths)} file(s) from {src}")
    t_start = time.perf_counter()
    rows, started = [], {}
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        futures = [pool.submit(submit_one, i + 1, url, paths[i % len(paths)], codes[paths[i % len(paths)]],
                               args.http_timeout, args.label, args.submit_retries) for i in range(n)]
        for fut in as_completed(futures):
            row, t0, documentation = fut.result()
            rows.append(row)
            started[row["seq"]] = t0
            save(row, documentation)
            print(f"  submit [{len(rows)}/{n}] seq {row['seq']}: {row['submit_status']} "
                  f"{row['submit_ms']} ms  {row['job_id'] or row['status']}  {row['error'][:60]}")
    print(f"All submitted in {time.perf_counter() - t_start:.1f}s. Polling...")

    pending = [r for r in rows if r["status"] not in FINAL and r["job_id"]]
    try:
        poll_until_done(pending, url, args, started, save)
    except KeyboardInterrupt:
        print("\nInterrupted: unfinished jobs are written with their last known status.")
    finally:
        rows.sort(key=lambda r: r["seq"])
        with out.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nCSV written: {out}")
    summarize(rows, time.perf_counter() - t_start)
    return 0 if all(r["status"] == "DONE" for r in rows) else 1


def poll_until_done(pending, url, args, started, save):
    """Poll every unfinished job each round until all are DONE/FAILED or timed out. Updates rows in place."""
    with ThreadPoolExecutor(max_workers=args.poll_concurrency) as pool:
        while pending:
            time.sleep(args.poll_interval)
            results = list(pool.map(lambda r: poll_one(f"{url}/{r['job_id']}", args.http_timeout), pending))
            still = []
            for row, (job, err) in zip(pending, results):
                row["polls"] += 1
                elapsed = time.perf_counter() - started[row["seq"]]
                if job and job.get("status") in FINAL:
                    fill_from_job(row, job)
                    row["total_ms"] = round(elapsed * 1000, 1)
                    save(row, job.get("documentation"))
                    print(f"  {row['status']:6} seq {row['seq']} after {elapsed:.0f}s  "
                          f"(queue {row['queue_wait_ms']} ms, run {row['run_ms']} ms, ${row['cost_usd']})")
                elif elapsed > args.timeout:
                    row.update(status="TIMEOUT", error=err or f"still {job and job.get('status')}",
                               total_ms=round(elapsed * 1000, 1))
                else:
                    if job:
                        row["status"] = job.get("status", row["status"])
                    elif err:
                        row["error"] = err
                    still.append(row)
            pending = still
            if pending:
                counts = {}
                for r in pending:
                    counts[r["status"]] = counts.get(r["status"], 0) + 1
                print(f"  ... {len(pending)} unfinished: "
                      + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))


if __name__ == "__main__":
    sys.exit(main())
