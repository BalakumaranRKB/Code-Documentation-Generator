# CloudWatch Logs Insights queries

> These are **Logs Insights** queries, not bash commands: paste them into the AWS console
> (CloudWatch → Logs Insights), not into Git Bash. For the CLI route, see the end of this file.

**Where:** AWS console → CloudWatch → Logs → **Logs Insights** → region `ap-south-1`
→ select log group `/aws/lambda/sam-app-CodeDocGeneratorFunctionWithDy...`
→ pick a time range (top right) → paste a query → **Run query**.

Our log lines are JSON, so Insights finds fields like `event`, `duration_ms`,
`cost_usd` automatically. Lambda's own `START` / `END` / `REPORT` lines are not
JSON; the `filter event = ...` line in each query skips them.

Tip: add `| filter request_id = "<id>"` to any query to look at a single request.

---

## 1. Latency: p50 / p95 duration

How long requests take inside Lambda, and how much of that is the Claude call.

```
filter event in ["request_end", "claude_call_end", "dynamodb_save"]
| stats count() as n,
        pct(duration_ms, 50) as p50_ms,
        pct(duration_ms, 95) as p95_ms,
        max(duration_ms) as max_ms
  by event
```

Over time (change `5m` to `1h` for longer ranges):

```
filter event = "request_end"
| stats count() as requests, pct(duration_ms, 50) as p50_ms, pct(duration_ms, 95) as p95_ms
  by bin(5m)
```

Compare `request_end` p95 with `measure.py`'s p95: the gap is time spent
outside your code (cold starts, API Gateway, network).

---

## 2. Errors by type

Every failure is logged as `event = "error"` (with `stage` and `error_type`);
every failed attempt of the Claude call as `event = "claude_attempt_error"` (Feature 2: the SDK retries,
we log each failed HTTP attempt with `attempt`, `status_code`, `retry_after`). Before Feature 2 the event
was `claude_retry` (own retry loop); old Phase 1 logs still use that name.

```
filter event in ["error", "claude_attempt_error", "claude_retry"]
| stats count() as n by event, stage, error_type, status_code
| sort n desc
```

Requests that reached Lambda, by HTTP status:

```
filter event = "request_end"
| stats count() as n by status_code
```

Note: failures that never reach Lambda (API Gateway 504 after 29 s, throttling)
do **not** appear here. `measure.py`'s CSV is where you see those.

---

## 3. Total cost and tokens

```
filter event = "claude_call_end"
| stats count() as calls,
        sum(cost_usd) as total_cost_usd,
        avg(cost_usd) as avg_cost_usd,
        sum(input_tokens) as input_tokens,
        sum(output_tokens) as output_tokens,
        avg(output_tokens) as avg_output_tokens,
        sum(retries) as total_retries
```

---

## Bonus queries

**Truncated outputs** (docs cut off because `max_tokens` was hit):

```
filter event = "claude_call_end" and stop_reason = "max_tokens"
| fields @timestamp, request_id, input_tokens, output_tokens, duration_ms
| sort @timestamp desc
```

**Cold starts** (uses Lambda's own `REPORT` lines, not our JSON):

```
filter @type = "REPORT"
| stats count() as invocations,
        count(@initDuration) as cold_starts,
        avg(@initDuration) as avg_init_ms,
        pct(@duration, 95) as p95_lambda_ms,
        max(@maxMemoryUsed / 1000 / 1000) as max_memory_mb
```

**Everything about one request** (join a `measure.py` CSV row to its logs):

```
filter request_id = "<paste request_id from the CSV>"
| fields @timestamp, event, duration_ms, input_tokens, output_tokens, cost_usd, stop_reason, retries, error_type
| sort @timestamp asc
```

---

## Phase 1 queries

**B1: one row per request (file size, tokens, Claude time, cost, stop reason).**
Column names must differ from field names, or Insights fails with "Cycle found":

```
filter event in ["claude_call_start", "claude_call_end"]
| stats max(code_chars) as chars, max(input_tokens) as in_tok, max(output_tokens) as out_tok,
        max(duration_ms) as claude_ms, max(cost_usd) as cost, latest(stop_reason) as stop
  by request_id
| sort chars asc
```

**B1: Lambda duration per request from the REPORT line.** `@requestId` on a REPORT
line is the same value we log as `aws_request_id` in `request_start`:

```
filter @type = "REPORT" or event = "request_start"
| fields @timestamp, @requestId, aws_request_id, request_id, @duration, @initDuration
| sort @timestamp asc
```

Lambda REPORT lines only (duration, billed duration, cold start):

```
filter @type = "REPORT"
| fields @timestamp, @requestId, @duration, @billedDuration, @initDuration, @maxMemoryUsed / 1000 / 1000 as mem_mb
| sort @timestamp asc
```

**B3: rate limiting and retries during the burst:**

```
filter event in ["claude_attempt_error", "error"]
| stats count() as n, max(attempt) as max_attempt by event, status_code, error_type
| sort n desc
```

(Phase 1 logs: use `claude_retry` and `retry_after_s` instead of `claude_attempt_error`.)
`retry_after` in `claude_attempt_error` is the raw header text; the SDK waits exactly that long (no cap).

Retries per finished Claude call (did retries rescue requests?):

```
filter event = "claude_call_end"
| stats count() as calls by retries
```

---

## Feature 1 queries (cache)

Cache events: `cache_lookup` (`hit` = 1 or 0), `cache_hit` (`saved_cost_usd` = what the
original call cost), `cache_put` (`item_bytes`), `cache_put_skipped` (`reason` =
`exists` / `truncated` / `not_end_turn` / `too_large`), and `error` with
`stage` = `cache_get` / `cache_put` (the request still succeeds: the cache fails open).
`request_end` and `claude_call_end` also carry `cached` and `cache_key`.

**Hit rate over time:**

```
filter event = "cache_lookup"
| stats count() as lookups, sum(hit) as hits, sum(hit) * 100 / count() as hit_pct by bin(5m)
```

**Everything the cache did (the Feature 1 checks):**

```
filter event in ["cache_lookup", "cache_put", "cache_put_skipped", "claude_call_end"]
| stats count() as n by event, hit, reason
```

**Money the cache saved vs money spent on Claude:**

```
filter event in ["cache_hit", "claude_call_end"]
| stats sum(saved_cost_usd) as saved_usd, sum(cost_usd) as spent_usd, count() as n by event
```

**Latency, hits vs misses** (`request_end` carries `cached`):

```
filter event = "request_end" and status_code = 200
| stats count() as n, pct(duration_ms, 50) as p50_ms, pct(duration_ms, 95) as p95_ms by cached
```

**Cache errors** (should be empty):

```
filter event = "error" and stage in ["cache_get", "cache_put"]
| fields @timestamp, request_id, stage, error_type, error
```

---

## Feature 3 queries (async: submit → SQS → worker)

Three functions, three log groups: `/aws/lambda/<stack>-SubmitFunction-…`,
`…-WorkerFunction-…`, `…-StatusFunction-…` (names in the stack outputs
`SubmitFunctionName`, `WorkerFunctionName`, `StatusFunctionName`). In Logs Insights select
**all three** in "Select up to 50 log groups" to see a job end to end.

`job_id` is also the `request_id` in every line of that job (submit, worker, Claude, cache),
so `| filter request_id = "<job_id>"` shows its whole story.

Events: `job_submitted` (submit: `code_bytes`, `message_bytes`, `send_ms`), `job_started`
(worker: `receive_count`, `queue_wait_ms`), `job_done` (`cached`, `stop_reason`, `truncated`,
`cost_usd`, `coverage`, `total_ms`), `job_failed` (`permanent`, `final`, `error_type`),
`job_retry` (transient failure, message comes back after `visible_in_s`), `job_duplicate`
(a second delivery of a finished job: skipped). `request_end` carries `function` =
`submit` / `status` and, for submit, `cached`.

**One job, end to end** (all three log groups selected):

```
filter request_id = "<job_id>"
| fields @timestamp, @log, event, status_code, receive_count, queue_wait_ms, duration_ms, cost_usd, error_type
| sort @timestamp asc
```

**What happened to every job** (worker log group):

```
filter event in ["job_started", "job_done", "job_failed", "job_retry", "job_duplicate"]
| stats count() as n by event, cached, final
```

**Queue wait vs work time** (worker; `ispresent(output_tokens)` keeps only jobs that called Claude): how long jobs sat in the queue before a worker took them,
and how long the worker then needed. A growing queue wait with flat `total_ms` = the
`MaxConcurrency` cap is doing its job.

```
filter event = "job_done" and ispresent(output_tokens)
| stats count() as jobs,
        pct(queue_wait_ms, 50) as wait_p50, max(queue_wait_ms) as wait_max,
        pct(total_ms, 50) as work_p50, max(total_ms) as work_max
```

**Workers running at once** (worker): should never exceed `MaxConcurrency`.

```
filter event = "job_started"
| stats count() as started by bin(30s)
```

(For the exact number, CloudWatch → Metrics → Lambda → By Function Name → `ConcurrentExecutions` for the worker.)

**Truncation and coverage** (worker, evidence for the chunking decision):

```
filter event = "job_done" and ispresent(output_tokens)
| fields @timestamp, request_id, output_tokens, stop_reason, total_names, documented_names, coverage
| sort output_tokens desc
```

**Did Anthropic push back?** (worker): 429/529 per attempt, and jobs that needed a retry.

```
filter event in ["claude_attempt_error", "job_retry", "job_failed"]
| stats count() as n by event, status_code, error_type
```

**Submit latency and cold starts** (submit log group): the submit Lambda doesn't import
`anthropic`, so its `@initDuration` should be far below the 4–5 s seen in Feature 1.

```
filter @type = "REPORT"
| stats count() as invocations, count(@initDuration) as cold_starts,
        avg(@initDuration) as avg_init_ms, pct(@duration, 50) as p50_ms, max(@duration) as max_ms
```

**Throttled submits** don't reach the Lambda (no log lines): CloudWatch → Metrics → Lambda →
`Throttles` for `SubmitFunction`, or the CSV's `submit_status` = 500.

---

## Running a query from Git Bash (AWS CLI)

```bash
export MSYS_NO_PATHCONV=1   # stop Git Bash rewriting "/aws/..." into a Windows path
LG="/aws/lambda/sam-app-CodeDocGeneratorFunctionWithDynamoDB-<suffix>"   # see: aws logs describe-log-groups --log-group-name-prefix /aws/lambda/sam-app
QID=$(aws logs start-query --region ap-south-1 --log-group-name "$LG" \
  --start-time $(date -d '3 hours ago' +%s) --end-time $(date +%s) \
  --query-string '<paste a query here on one line>' \
  --query queryId --output text)
sleep 8
aws logs get-query-results --region ap-south-1 --query-id "$QID" --query 'results[*][*].value' --output text
```
