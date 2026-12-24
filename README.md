# Code documentation generator: break it, fix it, measure it

A small serverless service on AWS: send it a Python file, and Claude (Haiku 4.5) writes Markdown documentation for it.

The point of this project was **not** to build the service; a working version already existed. The point was to find out
**what breaks when it's put under load**, by measuring rather than guessing, then add the smallest fix for each problem and
measure again. Every number below comes from a CSV produced by the test clients in `tools/` or from a CloudWatch Logs Insights
query, and every design decision was recorded with the alternatives that were rejected (summarised in §5).

**Result in one line:** the original design failed 94% of a 50-request burst and half of a 50-file batch; the final design
finished all of them, 6.7× faster for the batch, with no rate-limit errors. Total spend: ~$4.34 of a $5 budget.

---

## 1. Where we started: v0

```
client ──POST /generate-docs──► API Gateway ──► Lambda ──messages.create──► Claude
   ◄──────────── docs (or an error) in the same HTTP request ◄─────────────┘
```

One request did everything, and the client waited the whole time. v0 worked fine for a single small file. Phase 0 added
structured JSON logs (`src/jsonlog.py`) so every request's timing, tokens and cost could be queried in CloudWatch.

## 2. What we tested, and why (Phase 1)

Four experiments, each aimed at a different way a real user could stress the service.

| Test | What it simulates | Why it matters | What we expected | What actually happened |
|---|---|---|---|---|
| **B1** big files (100–5,000 lines), one at a time | A user documenting a large module | Does one long request survive? | A 504 timeout at ~5,000 lines | **504 from ~100 lines up.** API Gateway ends every request at 29 s; Claude needed 31–61 s. The Lambda kept running and Claude finished: **91% of the spend paid for docs nobody received** |
| **B2** the same file 10× | Users re-sending unchanged code | Does repetition cost money? | 10× the cost of one | **≈10× ($0.124).** Every repeat paid full price, and no two answers were identical (0 of 36 pairs) |
| **B3** 50 requests at once | A burst: a team or CI pipeline | Do simultaneous requests fail? | Some 429s from Anthropic | **3 of 50 succeeded.** AWS refused 40 first: the account allowed only 10 Lambdas at once (reported as HTTP 500, not 429). 7 of the other 10 hit the 29 s wall. Anthropic never saw enough load to push back |
| **B4** 50 different files, one after another | A batch: documenting a whole repo | Is it just slow, or does it fail? | Slow, but nothing fails | **22.8 minutes and 52% failed** (504). The bigger the file, the likelier the failure (88% above ~125 lines) |

**Four problems came out of it:**
1. **The 29-second wall:** API Gateway cuts off any request whose docs take longer, and that's most files over ~100 lines.
2. **Paying for nothing:** after a 504, Claude still finishes and bills; the answer is thrown away.
3. **No load control:** every request runs at once, so a burst is either refused by AWS or would overload Claude.
4. **Repeats pay full price** and give a different answer each time.

## 3. What we added, and what each feature fixed

| Feature | Problem it targets | What was built | Measured effect | What it didn't fix |
|---|---|---|---|---|
| **1. Cache** | Repeats pay full price (B2); answers vary | DynamoDB table keyed on `sha256(code) + model + prompt version`; first answer wins | B2: **$0.124 → $0.012** for 10 requests, hits in ~5 ms inside Lambda, all 10 answers identical. A 504'd answer is saved, so a retry gets it free | First requests still hit the 29 s wall; simultaneous first requests all pay |
| **2. Retries** | Transient errors (429, 529, 5xx) | Replaced a hand-written retry loop with the Anthropic SDK's retries, a per-attempt timeout, and one log line per failed attempt | Less code, same behaviour, retries now visible in logs. **No rate-limit error was ever observed** (Phase 1, and 0 in the 101 Feature 3 jobs checked in the logs), so the retries never actually fired | Bursts: B3 showed the problem was concurrency, not errors |
| **3. Async queue** | The 29 s wall, paying for nothing, no load control, slow batches | `POST /jobs` returns a ticket (`202 + job_id`) in 1–4 s; an SQS queue feeds a worker Lambda capped at **N at once** (`MaximumConcurrency`); results go to a Jobs table; `GET /jobs/{id}` fetches them; a dead-letter queue catches messages that fail 3 times | **B1:** 5,000 lines done in 40 s, 15,000 lines in 47 s, no 504. **B3:** 50 of 50. **B4:** 3.4 min, 0 failures. **0** rate-limit errors at 10 workers. Every paid answer delivered | Big-file docs were overviews (~10% coverage) |
| **4. Versioned storage** | No durable history of docs per file and Git commit | DynamoDB `Documents` table (`PK = repo#path`, `SK = commit`); optional `source = {repo, path, commit, dirty}` on `POST /jobs` (populated automatically by `--repo-dir`); written on worker completion and `$0` cache hits; drops `code` (`code_stored: false`) above 350 KB | Querying one `doc_key` lists every documented commit of that file (code + Markdown + cost + coverage), including `$0` repeat commits | Files whose docs alone exceed ~350 KB still need S3 |
| **5. AST chunking** | Single Claude calls summarise big files (~10% of functions covered at 5,000 lines) | Worker splits files `> 200` lines along `ast` function/class boundaries into `≤ 150`-line pieces (splitting oversized classes by method with class header + `__init__` context) + 1 AST-skeleton overview call (`PROMPT_VERSION = v2`); each piece cached in `DocCache`; Lambda time guard pauses and resumes from cache | **100% function coverage** in end-to-end tests (`big_1000.py` → 7 balanced pieces of 129–148 lines); editing 1 function re-documents only its piece + $0 cached siblings; Day-2 whole-file repeats still hit at `submit` (`200`, `$0`) | Assembled docs capped at ~350 KB (~2,500–3,000 lines) and `MaxChunks` (60) until S3 + queue fan-out |

Feature 3 also needed the **AWS Lambda concurrency quota raised from 10 to 1,000** (a support request). The queue protects Claude
from a burst, but the submit Lambda in front of it still counts against the account's limit.

## 4. Before and after

Same files and scripts as Phase 1. v1 = cache + retries + async queue (the code in this repo). Measured with
`tools/measure.py` (sync) and `tools/submit_and_poll.py` (async), one CSV per run, plus the Logs Insights queries in
`tools/queries.md`.

| Scenario | v0 (sync, no cache) | v1 (cache + retry + queue) | Change |
|---|---|---|---|
| B1: 5,000-line file | **504** at 29.5 s; Claude finished in 44 s, $0.079 paid, nothing delivered | **Done**: ticket in 1.6 s, docs ready after 44 s, $0.076 | Works |
| B1: 15,000-line file | not tried (would 504) | **Done**: ticket in 1.5 s, docs ready after 47 s, $0.187 (545 KB sent in one queue message) | Works |
| B2: same file 10× | ≈ $0.124; 9 of 10 OK; 17–26 s each | **$0.012**; 10 of 10; repeats 0.7–2.2 s (measured on the sync path; the queue uses the same cache) | ~10× cheaper |
| B3: 50-request burst, success | **6%** (3 of 50) | **100%** (50 of 50), 2 workers | +94 points |
| B3: total time | ~31 s, mostly failures | 11.9 min with 2 workers (jobs wait their turn) | Slower, but nothing lost |
| B4: 50-file batch | **22.8 min, 52% failed** | **3.4 min, 0 failed**, 10 workers | 6.7× faster |
| Paid answers never delivered | 91% of B1's spend; every 504 billed | none | Fixed |
| Rate-limit errors (429/529) | never reached (AWS throttled first) | 0 in 101 jobs checked, at up to 10 workers | Under control |
| Big-file completeness | 5,000 lines: incomplete (by inspection) | v1 single call: 10–11% at 5K–15K lines; **v2 AST chunking**: 100% coverage on chunked modules up to the ~350 KB DynamoDB doc ceiling (~2,500–3,000 lines) | Fixed up to ~3K lines (S3 needed beyond) |
| Lines of application code¹ | 147 | 1,508 (sync path kept + storage + AST chunker) + 97 tests | ~10× |
| AWS resources in the stack | 11 | 25 | +14 |
| Idle cost per month | ~$0 | ~$0 (everything is pay-per-use) | Same |

¹ Non-blank lines that aren't comments or docstrings, excluding the unchanged `get_costs.py`.

## 5. Final architecture

```mermaid
flowchart LR
    C[Client] -->|POST /jobs| AG[API Gateway]
    C -->|GET /jobs/id| AG
    AG --> S[Submit Lambda]
    AG --> ST[Status Lambda]
    S -->|1. cache check: hit = 200 + docs| DC[(DocCache)]
    S -.->|hit + source| DT[(Documents table)]
    S -->|2. job QUEUED| J[(Jobs table)]
    S -->|3. SendMessage, then 202 + job_id| Q[[SQS queue]]
    Q -->|at most N workers at once| W[Worker Lambda]
    Q -.->|after 3 failed deliveries| DLQ[[Dead-letter queue]]
    W -->|single call or AST chunks + SDK retries| A[Claude API]
    W -->|DONE + stitched docs| J
    W -->|piece + whole-file entries| DC
    W -.->|repo#path + commit| DT
    W --> CT[(Cost table)]
    ST --> J
```

The original sync route `POST /generate-docs` is still deployed next to it, for comparisons.

### Key design decisions

| Decision | Why (measured) | Rejected alternative, and why | Trade-off |
|---|---|---|---|
| **Cache in DynamoDB**, key = `sha256(code) + model + prompt version`, first answer wins, only complete answers | Repeats cost 10× and gave different answers (B2) | **Redis**: needs a VPC and a NAT gateway, a fixed monthly cost for a mostly idle service. **Similarity cache**: a one-character code change can change behaviour | Locks in the first answer, mistakes included |
| **The Anthropic SDK's own retries**, every failed attempt logged | A hand-written retry loop duplicated the SDK | **Custom loop / retry library**: same logic, more code. **More retries in the sync path**: each retry waits inside the 29 s | Behaviour depends on the SDK version (pinned `<3`) |
| **Async: `202 + job_id`, SQS queue, capped worker**, Jobs table, dead-letter queue | 29 s timeout (B1, B4); bursts refused (B3); paid answers lost | **Raising the Lambda or API Gateway timeout**: fixes one long request, but no load control, and answers are lost if the client drops | 11 → 24 AWS resources; results must be polled |
| **Cap workers with the queue's `MaximumConcurrency`** | Control how hard Claude is hit | **Reserved concurrency**: throttled invocations count as failed deliveries and can push healthy jobs to the dead-letter queue | Throughput ≈ 0.7 × the cap (workers ~70% busy) |
| **Code travels inside the queue message**, no S3 | The largest input (545 KB) fits SQS's 1 MiB limit | **S3 upload + download**: a bucket, permissions and clean-up for nothing | Inputs limited to ~1 MB |
| **Short retry delays** (60 s, 120 s, then to the dead-letter queue at once) | A failed message otherwise waits the full visibility timeout (1 h) before each retry | **Default behaviour**: hour-long retries; a bad message would take hours to reach the DLQ | Worker needs permission to change message visibility |
| **Workers on Lambda** | Jobs take 14–47 s; traffic is bursty and mostly idle | **ECS/Fargate**: hourly cost while idle, plus images, networking and autoscaling | 15-minute limit per job; ~4–5 s cold starts |
| **Clients poll** `GET /jobs/{id}` | Clients are scripts and `curl` | **WebSockets / webhooks**: connection tables or a public client endpoint | Results arrive 2–25 s after they're ready |
| **Git-versioned `Documents` table** (`PK = repo#path`, `SK = commit`) | Keep a queryable per-commit history of code + docs (`--repo-dir` reads Git automatically), including `$0` cache hits | **Storing history in `Jobs`**: `Jobs` is keyed by random `job_id` with a 7-day TTL and never holds code. **Always storing code**: hits 400 KB on huge files (we drop `code` and flag `code_stored: false` above 350 KB) | Deleted with the stack (`sam delete`); rows limited to ~350 KB |
| **AST-boundary chunking inside the worker** (`> 200` lines → `≤ 150`-line pieces + 1 skeleton overview, `PROMPT_VERSION = v2`) | Single calls stopped at ~4,500 output tokens (`end_turn`, 10–11% coverage on big files), while `≤ 165`-line files hit 100% coverage in B4 | **Paragraph/line splitting**: cuts functions mid-body and shifts all cache keys. **1 call per method**: ~198 sequential calls on a 2,000-line file risks Lambda's 15-min timeout. **Parallel threads in worker**: multiplies `MaxConcurrency` and defeats rate-limit control | Per-piece keys in `DocCache` let 1 edited method re-run 1 chunk and let timeouts resume; capped at `MaxChunks` (60) and ~350 KB assembled docs |

## 6. What's still open (what breaks next)

1. **Ultra-large files (> ~2,500–3,000 lines) hit DynamoDB's 400 KB item ceiling.** AST chunking produces complete reference docs
   for multi-hundred to ~2,500-line modules, but complete docs for a 15,000-line file (~800 functions) exceed `MAX_JOB_DOC_BYTES`
   (350 KB) and `MaxChunks` (60). Next step for massive files: store assembled docs in **S3** and fan chunks out through SQS.
2. **No authentication.** Anyone with the URL can spend credits, and with the quota at 1,000 the sync route has no cap at all.
   Guard for now: the Anthropic spend limit and `sam delete` after every session.
3. **Where Anthropic's rate limit actually is** is unmeasured above 10 workers (budget).
4. **One worker type for every job size:** a 15,000-line file and a 50-line one compete for the same slots.
5. **Simultaneous first requests for the same file both pay** if two workers run them at the same moment (no in-flight marker).
6. **Polling is chatty at scale:** 50 jobs polled every 5 s ≈ 10 requests per second.
7. **Cold starts (~4–5 s)** remain in the worker, hidden inside queue wait.

## 7. What we got wrong at first

| We assumed | We measured |
|---|---|
| Timeouts start at ~5,000 lines | They start at **~100 lines**: the limit is API Gateway's 29 s, not Lambda's 300 s |
| Bursts hit Anthropic's rate limits | **AWS's own Lambda limit (10)** refused them first, and reported it as HTTP 500 |
| Retries would matter for bursts | They never fired: no 429 in any run. Bursts were a concurrency problem, fixed by a queue |
| A sequential batch is slow but safe | **Half of it failed** |
| A higher `max_tokens` would complete big-file docs | Claude stopped at ~4,500 tokens anyway, with `stop_reason: end_turn`. Only a coverage check caught it |
| S3 needed for big inputs | SQS messages are now 1 MiB: a 545 KB file went inline |
| 10 workers = 5× the work of 2 | Roughly, yes, but workers are busy only ~70% of the time in both cases |

## 8. Repository map

| Path | What |
|---|---|
| `src/` | The Lambda code. `submit.py`, `worker.py`, `status.py` (async path); `app.py` (original sync route, kept for comparisons); `get_costs.py` (`/costs`); shared modules: `prompt.py`, `cache.py`, `claude.py`, `jobs.py`, `documents.py`, `splitter.py`, `costs.py`, `doc_coverage.py`, `web.py`, `jsonlog.py` |
| `template.yaml` | Everything deployed (SAM): API, 5 functions, 4 tables (`CostTracking`, `DocCache`, `Jobs`, `Documents`), queue + dead-letter queue, roles, parameters |
| `tests/` | 97 unit & integration tests (moto fakes DynamoDB and SQS; Claude is faked); no AWS account or API key needed |
| `tools/` | `submit_and_poll.py` (async client with `--repo-dir` Git metadata auto-detection), `measure.py` (sync client), `make_big_file.py` (deterministic test inputs), `queries.md` (CloudWatch Logs Insights queries) |
| `inputs/` | The test files: `b1/` (5,000 and 15,000 lines), `b3/`, `b4/` (50 files each), `big_*.py` |
| `v0/` | The original baseline, unchanged |
| `.github/workflows/tests.yml` | CI: runs the tests and lints the template on every push |

## 9. Running it

**Tests** (no AWS, no cost). Needs [uv](https://docs.astral.sh/uv/); it installs Python 3.13 itself:

```bash
uv sync
uv run pytest -v
```

**Deploy** (costs money per request; needs AWS SAM CLI, AWS credentials and an Anthropic API key):

```bash
read -s ANTHROPIC_API_KEY; export ANTHROPIC_API_KEY       # keeps the key out of shell history and files
sam build
sam deploy --stack-name code-doc-generator --region ap-south-1 --resolve-s3 --capabilities CAPABILITY_IAM \
  --parameter-overrides AnthropicApiKey="$ANTHROPIC_API_KEY"   # add MaxConcurrency=10 to raise the worker cap

# 1. Single small file + automatic Git commit metadata -> writes to DocumentsTable (repo#path, commit)
uv run tools/submit_and_poll.py --url <JobsApiUrl output> --repo-dir . --file src/web.py --label git-storage-demo

# 2. Large 1,000-line file -> AST-chunked in the worker (7 pieces + overview, ~100% coverage); repeat run = 200 cache hit ($0)
uv run tools/submit_and_poll.py --url <JobsApiUrl output> --file inputs/big_1000.py --label chunking-demo

sam delete --stack-name code-doc-generator --region ap-south-1   # always, at the end: the API has no auth
```

To inspect versioned history in the AWS Console before `sam delete`: open **DynamoDB → Tables → `<DocumentsTableName output>` → Explore table items**, and query partition key `doc_key` (e.g. `Code_Document_Generation#src/web.py`) to see every documented commit.

**Generate test inputs** (free, no AWS). `tools/make_big_file.py` writes realistic Python files (functions and classes with
real bodies, type hints and docstrings). Output is deterministic: the same `--seed` always gives the same file.

```bash
# one file of about N lines -> inputs/big_<N>.py
uv run tools/make_big_file.py --lines 50                     # inputs/big_50.py
uv run tools/make_big_file.py --lines 100                    # inputs/big_100.py
uv run tools/make_big_file.py --lines 15000 --out inputs/big_15000.py   # the B1 big file

# many files of random size into a folder (file i uses seed + i)
uv run tools/make_big_file.py --count 50 --min-lines 50 --max-lines 150 --out-dir inputs/b4                # B4 (seed 42)
uv run tools/make_big_file.py --count 50 --min-lines 40 --max-lines 60 --seed 1000 --out-dir inputs/b3     # B3
```

| Option | Default | Meaning |
|---|---|---|
| `--lines N` | — | Approximate line count for a single file |
| `--seed S` | 42 | Same seed = same file |
| `--out PATH` | `inputs/big_<N>.py` | Where the single file goes |
| `--count K` | — | Generate K files instead of one |
| `--min-lines`, `--max-lines` | 50, 150 | Size range for `--count` |
| `--out-dir DIR` | `inputs/batch` | Folder for `--count` |

**Use a new `--seed` for every load test.** A file the service has seen before is answered from the cache in milliseconds,
so re-sending the same files tests the cache, not the queue.

The API key is passed as a `NoEcho` template parameter at deploy time and never stored in the repo (`.env`, `env.json` and
`samconfig.toml` are git-ignored). Any region works; `ap-south-1` is where the experiments ran.

## 10. Cost

| Phase | Spend |
|---|---|
| Phase 0–1 (instrument + break) | ≈ $2.30 |
| Feature 1 (cache) | $0.10 |
| Feature 2 (retries) | $0 (unit tests only) |
| Feature 3 (async: smoke, B3, B4, B1) | $1.94 |
| **Total** | **≈ $4.34 of $5** |
