"""Client-side load/latency measurement for the /generate-docs endpoint.

Sends N requests (with C in flight at once) containing the code from FILE,
and writes one CSV row per request. Each row has the server's request_id,
so it can be joined to that request's JSON log lines in CloudWatch.

Usage:
    uv run tools/measure.py --url https://XXXX.execute-api.ap-south-1.amazonaws.com/prod/generate-docs \
        --file v0/examples/sample_code.py -n 5 -c 1

    # optional: --out results/run1.csv  --timeout 120  --label baseline

    # a FOLDER of .py files: each file is sent once, in name order (-n defaults to the file count)
    uv run tools/measure.py --url ... --file inputs/b4/ -c 1 --label B4

    # save each response's documentation (to compare outputs of identical requests)
    uv run tools/measure.py --url ... --file inputs/big_300.py -n 10 --save-bodies results/phase1/b2_docs
"""
import argparse
import csv
import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

FIELDS = [
    "label", "seq", "file", "started_at", "request_id", "http_status", "latency_ms",
    "input_tokens", "output_tokens", "cost_usd", "stop_reason", "cached",
    "code_chars", "response_bytes", "error",
]


def send_one(seq, url, path, code, timeout, label, save_dir):
    """Send one request; always return a row dict (never raises)."""
    row = {k: "" for k in FIELDS}
    row.update(label=label, seq=seq, file=str(path), code_chars=len(code),
               started_at=datetime.now(timezone.utc).isoformat(timespec="milliseconds"))
    t0 = time.perf_counter()
    try:
        resp = requests.post(url, json={"code": code}, timeout=timeout)
        row["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        row["http_status"] = resp.status_code
        row["response_bytes"] = len(resp.content)
        try:
            body = resp.json()
        except ValueError:
            body = {}
            row["error"] = f"non-JSON body: {resp.text[:200]}"
        if resp.ok:
            cost = body.get("cost_tracking", {})
            row.update(
                request_id=body.get("request_id", ""),
                input_tokens=cost.get("input_tokens", ""),
                output_tokens=cost.get("output_tokens", ""),
                cost_usd=cost.get("total_cost_usd", ""),
                stop_reason=body.get("stop_reason", ""),
                # Feature 1: True = served from DocCache (cost 0). "" = server has no cache.
                cached=body.get("cached", ""),
            )
            if save_dir:
                (save_dir / f"seq{seq:03d}_{row['request_id']}.md").write_text(
                    body.get("documentation", ""), encoding="utf-8")
        elif not row["error"]:
            # API Gateway errors use "message"; our Lambda uses "error"
            row["error"] = str(body.get("error") or body.get("message") or "")[:300]
    except requests.RequestException as e:
        row["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
        row["http_status"] = 0  # 0 = no HTTP response (timeout, connection error)
        row["error"] = f"{type(e).__name__}: {e}"[:300]
    return row


def pct(values, p):
    """p-th percentile (nearest-rank). values must be non-empty."""
    s = sorted(values)
    k = max(0, min(len(s) - 1, round(p / 100 * len(s) + 0.5) - 1))
    return s[k]


def summarize(rows, wall_s):
    ok = [r for r in rows if r["http_status"] == 200]
    statuses = {}
    for r in rows:
        statuses[r["http_status"]] = statuses.get(r["http_status"], 0) + 1
    print(f"\nRequests: {len(rows)}  ok: {len(ok)}  wall time: {wall_s:.1f}s")
    print("Status counts:", ", ".join(f"{k}: {v}" for k, v in sorted(statuses.items(), key=lambda kv: str(kv[0]))))
    if ok:
        lat = [r["latency_ms"] for r in ok]
        print(f"Latency ms (ok)  p50: {pct(lat, 50):.0f}  p95: {pct(lat, 95):.0f}  "
              f"max: {max(lat):.0f}  mean: {statistics.mean(lat):.0f}")
        costs = [float(r["cost_usd"]) for r in ok if r["cost_usd"] != ""]
        if costs:
            print(f"Cost USD (ok)    total: {sum(costs):.6f}  per request: {statistics.mean(costs):.6f}")
        hits = [r for r in ok if r["cached"] is True]
        misses = [r for r in ok if r["cached"] is False]
        if hits or misses:
            print(f"Cache            hits: {len(hits)}  misses: {len(misses)}  "
                  f"hit rate: {len(hits) / len(ok):.0%}")
            for name, group in (("hits", hits), ("misses", misses)):
                if group:
                    g = [r["latency_ms"] for r in group]
                    print(f"  latency ms ({name:6}) p50: {pct(g, 50):.0f}  max: {max(g):.0f}")
        truncated = sum(1 for r in ok if r["stop_reason"] == "max_tokens")
        if truncated:
            print(f"WARNING: {truncated} response(s) truncated (stop_reason=max_tokens)")
    errors = [r for r in rows if r["http_status"] != 200]
    for r in errors[:5]:
        print(f"  seq {r['seq']}: status {r['http_status']} after {r['latency_ms']} ms - {r['error']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="full /generate-docs URL")
    ap.add_argument("--file", required=True,
                    help="Python file whose contents are sent as 'code', or a folder of .py files")
    ap.add_argument("-n", "--requests", type=int,
                    help="total requests (default: 1 for a file, the number of files for a folder)")
    ap.add_argument("-c", "--concurrency", type=int, default=1, help="requests in flight at once (default 1)")
    ap.add_argument("--timeout", type=float, default=120, help="per-request timeout in seconds (default 120)")
    ap.add_argument("--label", default="", help="free-text tag written to every row, e.g. 'phase0-baseline'")
    ap.add_argument("--out", help="CSV path (default results/measure_<timestamp>.csv)")
    ap.add_argument("--save-bodies", metavar="DIR",
                    help="save each successful response's documentation as DIR/seqNNN_<request_id>.md")
    args = ap.parse_args()

    src = Path(args.file)
    paths = sorted(src.glob("*.py")) if src.is_dir() else [src]
    if not paths:
        sys.exit(f"No .py files in {src}")
    codes = {p: p.read_text(encoding="utf-8") for p in paths}
    if args.requests is None:
        args.requests = len(paths)
    out = Path(args.out or f"results/measure_{datetime.now():%Y%m%d_%H%M%S}.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    save_dir = Path(args.save_bodies) if args.save_bodies else None
    if save_dir:
        save_dir.mkdir(parents=True, exist_ok=True)

    sizes = sorted(len(c) for c in codes.values())
    what = (f"{sizes[0]} chars from {src}" if len(paths) == 1
            else f"{len(paths)} files from {src} ({sizes[0]}-{sizes[-1]} chars)")
    print(f"Sending {args.requests} request(s), concurrency {args.concurrency}, {what}")
    rows = []
    t0 = time.perf_counter()
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = []
            for i in range(args.requests):
                path = paths[i % len(paths)]  # folder: each file in turn
                futures.append(pool.submit(send_one, i + 1, args.url, path, codes[path],
                                           args.timeout, args.label, save_dir))
            for fut in as_completed(futures):
                row = fut.result()
                rows.append(row)
                writer.writerow(row)
                f.flush()  # keep rows even if you Ctrl+C mid-run
                print(f"  [{len(rows)}/{args.requests}] seq {row['seq']}: {row['http_status']} "
                      f"{row['latency_ms']} ms  {row['request_id'] or row['error'][:60]}")
    summarize(rows, time.perf_counter() - t0)
    print(f"\nCSV written: {out}")
    return 0 if all(r["http_status"] == 200 for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
