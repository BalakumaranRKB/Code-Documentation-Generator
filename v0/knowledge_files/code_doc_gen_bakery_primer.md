# code_doc_gen Primer: The Bakery

**Every piece of the serverless stack, explained as a bakery, and why each piece is there**

| | |
|---|---|
| **Status** | Reference / refresher. Read before your next deploy; check it against what you see. |
| **Applies to** | `E:\AI_in_Production_FoAIs\28th_December_2025\code_doc_gen`: API Gateway → Lambda → Anthropic API (Claude Haiku 4.5), cost records in DynamoDB, built and deployed with AWS SAM, region `ap-south-1`. |
| **Source material** | The project's own files (`template.yaml`, `src/app.py`, `src/get_costs.py`, `tests/`, `scripts/`, `env.json`, `build.toml`), the local runs and AWS deploy of 22 Nov 2026, and the notes in `code_doc_gen/knowledge_files/`. |
| **Companion** | The 27 Dec primers cover the *container* way of deploying (Docker → ECR → ECS Fargate). This one covers the *serverless* way. §7 compares the two. |

---

## 0. How to read this

The 27 December primers used an airport and an office IT department as analogies. This primer uses **one bakery all the way through**. Every AWS piece gets a bakery role, and the role stays the same in every section, so the picture builds up instead of resetting.

Each component section has the same four parts:

- **In the bakery**: the analogy.
- **In the code**: what it actually is, with the real names from your project.
- **Its job here**: what it does in `code_doc_gen` specifically.
- **Why not the alternatives**: what else could have done the job, and why it wasn't chosen.

The goal is the same as the earlier primers: to describe the system the way a senior engineer would.

> **How a junior describes it:** "It's a Lambda that calls Claude."
>
> **How a senior describes it:** "A REST API Gateway stage `prod` invokes a Python 3.13 Lambda synchronously. The Lambda calls Claude Haiku 4.5 through the Anthropic SDK, prices the call from token usage at $1 / $5 per million, and writes a cost record to an on-demand DynamoDB table using a role that can only `PutItem` and `UpdateItem`. A second Lambda with a read-only role serves `/costs`. The binding constraint is API Gateway's 29-second integration timeout, not Lambda's 300 seconds, and the API has no authentication, so the stack gets deleted after every session."

By the end, you should be able to say the second version and defend every clause in it.

---

## 1. The bakery at a glance

```mermaid
flowchart LR
    CU["Customer<br/>(curl)"] -->|"order slip<br/>POST /generate-docs"| CO["Front counter<br/>(API Gateway, stage prod)"]
    CO -->|"rings the kitchen bell<br/>(Lambda::Permission)"| BA["Baker<br/>(Lambda: app.py)"]
    BA -->|"phones the order in<br/>(HTTPS + API key)"| MD["Master decorator across town<br/>(Anthropic API, Claude Haiku 4.5)"]
    MD -->|"finished decoration<br/>(documentation + token count)"| BA
    BA -->|"writes the cost<br/>(PutItem, baker's badge)"| LE[("Ledger book<br/>(DynamoDB CodeDocCostTracking)")]
    BK["Bookkeeper<br/>(Lambda: get_costs.py)"] -->|"reads the ledger<br/>(Scan, bookkeeper's badge)"| LE
    CO -->|"GET /costs"| BK
    BA -.->|"notes every shift"| LOG["Kitchen logbook<br/>(CloudWatch Logs)"]
    BK -.-> LOG
```

### The full cast

| In the bakery | In the code | Section |
|---|---|---|
| The customer at the counter | `curl`, or any HTTP client | §4 |
| The order slip | The HTTP request body `{"code": "..."}`, which becomes the Lambda `event` | §4 |
| The front counter, open under the sign "prod" | API Gateway REST API `CodeDocApi`, stage `prod` | §3.4 |
| The counter's 29-second rule | API Gateway's integration timeout | §3.4 |
| Permission for the counter to ring the kitchen bell | `AWS::Lambda::Permission` | §3.5 |
| The baker | A Lambda execution environment running your function | §3.6 |
| The recipe card | `src/app.py`, function `lambda_handler` | §3.6 |
| The shift ticket (order number, time left on shift) | The `context` object | §3.6 |
| Preheating the oven | A cold start (module-level code runs once) | §3.6 |
| Extra bakers called in for a rush | Lambda scaling: one execution environment per concurrent request | §3.6 |
| The master decorator in another shop, paid by the gram | The Anthropic API, Claude Haiku 4.5, billed per token | §3.7 |
| The supplier account number pinned on the kitchen wall | The `ANTHROPIC_API_KEY` environment variable | §3.7 |
| The ledger book | DynamoDB table `CodeDocCostTracking` | §3.8 |
| The bookkeeper | `GetCostsFunction` (`src/get_costs.py`) | §3.8 |
| Staff badges | IAM roles | §3.9 |
| The kitchen logbook | CloudWatch Logs | §3.10 |
| The shop's blueprint | `template.yaml` | §3.1 |
| The building contractor | AWS CloudFormation | §3.3 |
| The contractor's quote | The changeset | §3.3 |
| The finished shop | The stack `sam-app` | §3.3 |
| Prep boxes packed for the commercial oven | `sam build` output in `.aws-sam/build/` | §3.2 |
| The loading dock and storeroom | The SAM-managed S3 bucket | §3.3 |
| Baking the recipe on your own stove at home | `uv run tests/test_local.py`, `scripts/doc_local.py` | §6 |
| A garage test kitchen copied from the real one | `sam local start-api` running in Docker | §6 |
| Closing the shop and returning the keys | `sam delete` | §3.3 |
| The town the shop is in | Region `ap-south-1` (Mumbai) | §3.3 |
| A food truck that brings its own kitchen | A Docker container on ECS Fargate (the 27 Dec project) | §7 |
| A station rented in a shared commercial kitchen | Lambda with a zip package (this project) | §7 |
| A counter open to anyone, with every order on your tab | No authentication on the API | §8 |

---

## 2. Opening the shop: the whole lifecycle

```mermaid
flowchart LR
    A["Write the recipe<br/>src/app.py"] --> B["Draw the blueprint<br/>template.yaml"]
    B --> C["Pack prep boxes<br/>sam build"]
    C --> D["Drop boxes at the dock<br/>S3 bucket"]
    D --> E["Contractor's quote<br/>changeset"]
    E -->|"you say y"| F["Contractor builds<br/>CloudFormation"]
    F --> G["Shop open<br/>stack sam-app + URL"]
    G -->|"customers order"| H["Baking<br/>curl → Lambda → Claude"]
    G -->|"end of day"| I["Close the shop<br/>sam delete"]
```

| Step | Bakery | Command | What actually happens |
|---|---|---|---|
| 1 | Write the recipe card | edit `src/app.py` | Plain Python, with `lambda_handler(event, context)` as the entry point |
| 2 | Draw the blueprint | edit `template.yaml` | Declares 6 resources: table, 2 roles, 2 functions, API |
| 3 | Pack the prep boxes | `sam build` | Installs `requirements.txt` as **Linux** packages next to the code in `.aws-sam/build/<Function>/` |
| 4 | Drop them at the dock | `sam deploy` (first half) | Zips each build folder and uploads it to the SAM-managed S3 bucket |
| 5 | Get the contractor's quote | `sam deploy` (middle) | CloudFormation creates a changeset listing every `+ Add` / `* Modify` / `- Delete` |
| 6 | Approve and build | type `y` | CloudFormation creates the resources in dependency order (§3.3) |
| 7 | Open for business | the Outputs section | `CodeDocApiUrl` is printed; the counter now takes orders |
| 8 | Close and return the keys | `sam delete` | Removes all 11 resources and this project's S3 artifacts |

---

## 3. The components, one by one

### 3.1 The blueprint: `template.yaml`

**In the bakery.** The architect's drawing of the whole shop: where the counter goes, how many bakers, which badge opens which door, where the ledger sits. Nobody builds anything from it until a contractor picks it up.

**In the code.** A YAML file in AWS SAM format. The line `Transform: AWS::Serverless-2016-10-31` says "this uses SAM shorthand; expand it into plain CloudFormation before building."

**Its job here.** It declares **6 resources**, and the `Globals` section gives both functions the same oven settings: `Runtime: python3.13`, `MemorySize: 512`, `Timeout: 300`.

| Declared in the blueprint | Bakery role |
|---|---|
| `CostTrackingTable` | The ledger book |
| `CostTrackingFunctionRole` | The baker's badge |
| `CodeDocGeneratorFunctionWithDynamoDB` | The baker |
| `GetCostsFunctionRole` | The bookkeeper's badge |
| `GetCostsFunction` | The bookkeeper |
| `CodeDocApi` | The front counter |

**Why not the alternatives.**

| Alternative | Why not here |
|---|---|
| Clicking through the AWS console | You can't rebuild the shop the same way twice, and you can't tear it all down with one command. |
| Plain CloudFormation | Works, but the same shop takes roughly twice the YAML. SAM's shorthand writes the permissions, API deployment and stage for you. |
| Terraform / AWS CDK | Both are good. SAM adds local testing (`sam local`) and Lambda-specific packaging (`sam build`) out of the box, which this project uses. |

---

### 3.2 Packing the prep boxes: `sam build`

**In the bakery.** Before the shop opens, a prep cook packs one box per baker: the recipe card plus every ingredient, pre-measured. The flour must be the kind the **commercial oven** takes, not the kind your home oven takes, because that's where the box will be baked.

**In the code.** `sam build` reads each function's `CodeUri` (`src/`) and `Runtime`, installs `src/requirements.txt` (`anthropic`, `boto3`, `httpx`) into `.aws-sam/build/<FunctionName>/`, copies your source next to them, and writes a rewritten `.aws-sam/build/template.yaml` that points at those folders.

**Its job here.** Lambda gives you Python and `boto3`, and nothing else. It never runs `pip install` for you. Everything else must already be inside the package.

**The commercial-oven detail.** Some dependencies contain compiled code: `pydantic-core` and `jiter` (both needed by `anthropic`) ship as `.so` files. Lambda runs on Amazon Linux, so `sam build` downloads the **Linux** (manylinux) versions even when you build on Windows. You saw this in the build folder: `jiter.cpython-311-x86_64-linux-gnu.so`. Your Windows `.venv` has different files, which is why it can't be zipped up and shipped.

**The oven-temperature check.** A plain `sam build` needs a Python on your PATH that matches the template's `Runtime`. That's why you activated `.venv` (Python 3.13) before building. `sam build --use-container` skips that check by building inside AWS's own build image, which needs Docker.

| Alternative | Why not here |
|---|---|
| Zip the folder yourself | Easy to get wrong: Windows wheels, missing packages, wrong folder layout. |
| `sam build --use-container` | Not rejected. It's the safest option when your local Python doesn't match the runtime. It's slower and needs Docker. |
| A container image (`PackageType: Image`) | Only worth it past the 250 MB unzipped zip limit. See §7. |

---

### 3.3 The contractor and the finished shop: CloudFormation, changesets, the stack

**In the bakery.** You hand the blueprint and the prep boxes to a contractor. The contractor first gives you a **quote**: "I'll build these 11 things." When you approve, the contractor builds in a sensible order: you can't hang a badge reader on a door that isn't there yet. The finished building is **the shop**. When you close it, the same contractor takes it all down.

**In the code.**

- **CloudFormation** is the contractor.
- The **changeset** is the quote (`+ Add` on every line for a brand-new stack).
- The **stack** `sam-app` is the shop.
- The **SAM-managed S3 bucket** `aws-sam-cli-managed-default-samclisourcebucket-...` is the loading dock. Lambda pulls the zip from there when it creates the function.

**Why 6 in the blueprint became 11 in the shop.** SAM's shorthand expands:

| Declared | Became | Count |
|---|---|---|
| `CostTrackingTable` | DynamoDB table | 1 |
| 2 IAM roles | 2 IAM roles (plain types, not expanded) | 2 |
| `CodeDocGeneratorFunctionWithDynamoDB` | Lambda function + 1 permission (`POST /generate-docs`) | 2 |
| `GetCostsFunction` | Lambda function + 2 permissions (`/costs`, `/costs/summary`) | 3 |
| `CodeDocApi` | RestApi + Deployment + Stage | 3 |
| **Total** | | **11** |

**The build order you watched on 22 Nov:**

```mermaid
flowchart LR
    T["1. Ledger<br/>CostTrackingTable"] --> R["2. Badges<br/>2 IAM roles<br/>(point at the ledger)"]
    R --> F["3. Bakers<br/>2 Lambda functions<br/>(wear the badges)"]
    A["4. Counter<br/>CodeDocApi"] --> P["5. Bell permissions<br/>3 Lambda::Permission"]
    F --> P
    A --> D["6a. Menu snapshot<br/>API Deployment"]
    F --> D
    D --> S["6b. Open sign 'prod'<br/>API Stage"]
    P --> DONE["7. Shop complete<br/>sam-app CREATE_COMPLETE"]
    S --> DONE
```

**Closing the shop.** `sam delete --stack-name sam-app --region ap-south-1` asks two questions. The first deletes the stack (all 11 resources). The second deletes this project's files from the loading dock. Two things stay behind: the shared dock itself (used by every SAM project), and the kitchen logbooks (CloudWatch log groups), because Lambda creates those on the first order rather than through the blueprint.

---

### 3.4 The front counter: API Gateway

**In the bakery.** The only window customers can reach. The clerk takes the order slip, works out which kitchen station handles it, rings that station's bell, and waits. The counter has a standing rule: **the clerk waits at most 29 seconds**. After that, the clerk tells the customer "sorry, gateway timeout" (504) and walks away from the window, **even if the baker is still baking**. That cake still gets made, still gets paid for, and nobody collects it.

**In the code.** `CodeDocApi`, an API Gateway **REST API** with stage `prod`. Routes:

| Customer asks for | Counter sends it to |
|---|---|
| `POST /generate-docs` | `CodeDocGeneratorFunctionWithDynamoDB` |
| `GET /costs` | `GetCostsFunction` |
| `GET /costs/summary` | `GetCostsFunction` (the same function checks the path) |

It also turns the HTTP request into the **proxy event** JSON (`httpMethod`, `path`, `headers`, `body` as a string). That's the shape `tests/test_local.py` imitates by hand.

**Its job here.** To give the internet a URL for a function that otherwise has none, and to handle CORS (`AllowOrigin: '*'`).

**The 29-second rule is the most important number in this project.** Lambda's timeout is 300 s in the template (900 s is the AWS maximum), but the customer only ever sees 29 s. Raising Lambda's timeout changes nothing for the customer. It just lets you pay for cakes nobody collects. This is the first thing that breaks in Phase 2 (§9).

**Can the clerk be told to wait longer?** Since June 2024, yes, but only at certain counters and at a price. In code terms:

1. **Only Regional and private REST APIs can go above 29 s.** Edge-optimized REST APIs stay at 29 s, and HTTP APIs have a fixed 30 s maximum. This template sets no `EndpointConfiguration`, so `CodeDocApi` gets the API Gateway default, **edge-optimized**. The first step would be `EndpointConfiguration: REGIONAL`.
2. **It's an account quota, not a template setting.** You request "Maximum integration timeout in milliseconds" in the Service Quotas console for `ap-south-1`. AWS may require a **reduction in your account's Region-level throttle quota** in exchange.
3. **Then each route needs its own timeout raised.** The quota alone changes nothing. Each method's integration timeout (`TimeoutInMillis` in SAM) has to be set explicitly.

*In the bakery:* the shop is currently using the mall's kiosk (edge-optimized), whose 29-second rule the mall won't change. You'd first move to your own street-front counter (Regional). Then head office approves longer waits only if you agree to serve fewer customers per second across all your counters. Then you retrain each clerk.

Even then, a longer wait leaves three problems in place. Every waiting customer ties up a baker for the whole wait, so a lunch rush runs out of bakers. A customer who steps away (a dropped connection, a client-side timeout) loses the cake, because there's no order number to come back with. And a 429 from the decorator still fails. Raising the timeout is a reasonable fix for a low-traffic internal tool with 30–90-second jobs; for anything busier, the ticket-and-pager design in §9 is the usual answer.

**Reading the URL** `https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/generate-docs`:

| Part | Bakery | Meaning |
|---|---|---|
| `zn6nzb96e3` | The counter's ID number | Unique API ID; changes every time you rebuild the shop |
| `ap-south-1` | The town | Region (Mumbai) |
| `prod` | The "open" sign | The stage name; case-sensitive (your mentor's was `Prod`) |
| `generate-docs` | The item on the menu | The route |

| Alternative | Why not here |
|---|---|
| HTTP API (API Gateway v2) | Cheaper and simpler, but still synchronous with a hard ~30-second integration limit, so it doesn't remove the problem. REST was the course default; either works for this project. |
| Lambda Function URL | One URL straight to the function, no counter at all. Simplest, but no per-route mapping, and no usage plans or API keys if you add them later. |
| Application Load Balancer | Charged per hour even when idle, which is the wrong cost shape for a shop that's closed most of the time. |

---

### 3.5 The kitchen bell: `AWS::Lambda::Permission`

**In the bakery.** A rule posted in the kitchen: "Only the front counter may ring this bell." Without it, the counter exists but can't summon the baker.

**In the code.** A *resource-based policy* on each function that says "API Gateway, this specific API, may invoke me." SAM writes one per route automatically, which is why there are three: one for the generator, two for the costs function.

**Why it's a separate thing from IAM roles.** Roles (§3.9) control what the **baker** may do *outward* (write to the ledger). Permissions control who may call the baker *inward*. They point in opposite directions.

---

### 3.6 The baker: AWS Lambda

**In the bakery.** A baker who arrives when an order comes in, follows the recipe card exactly, and is paid by the second. If ten orders arrive at once, ten bakers are called in, each working one order at a time. When the shop goes quiet, bakers go home, and you pay nothing. The first baker of the morning has to **preheat the oven** before baking; later bakers find it already hot.

**In the code.**

| Bakery | Lambda | In your project |
|---|---|---|
| The recipe card | The handler | `app.lambda_handler` in `src/app.py` |
| The order slip handed to the baker | `event` | The API Gateway proxy event; `event["body"]` holds `{"code": ...}` as a string |
| The shift ticket | `context` | Request ID, time remaining. `app.py` never reads it, which is why local scripts can pass `None` |
| Preheating the oven | Cold start: the init phase | Imports run, `Anthropic(...)` and `boto3.resource('dynamodb')` are created once at module level |
| A hot oven | Warm start | The same execution environment is reused; init is skipped |
| One baker per order | One execution environment per concurrent request | Ten simultaneous requests means ten environments |
| Oven settings | Memory, timeout | 512 MB, 300 s (from `Globals`) |

**Its job here.** Parse the code from the order slip, build the documentation prompt, phone the master decorator (§3.7), price the result, write the price in the ledger, and hand back a `statusCode` + JSON `body`.

**What the recipe card actually does** (`src/app.py`):

1. Generate its own `request_id` (`uuid4`) and timestamp.
2. Read `code` from the body. If it's missing, return **400**.
3. Call `client.messages.create(model="claude-haiku-4-5", max_tokens=8192, ...)`.
4. Join only the **text** blocks of the reply (so a future model with thinking blocks won't break it).
5. `calculate_cost()`: input tokens × $1/M + output tokens × $5/M.
6. `save_cost_to_dynamodb()`, with floats converted to `Decimal` (DynamoDB refuses floats). If the save fails, it logs the error and **still returns the docs**.
7. Return **200** with `request_id`, `documentation`, `cost_tracking`, `model`, `timestamp`.

| Alternative | Why not here |
|---|---|
| ECS Fargate (the 27 Dec stack) | Always-on containers behind a load balancer. Right for steady traffic; wasteful for a shop that takes a few orders a day. See §7. |
| EC2 | You own the whole building: patching, scaling, uptime. Far too much for one function. |

---

### 3.7 The master decorator across town: the Anthropic API

**In the bakery.** Your baker doesn't write the decoration. A master decorator in a shop across town does. The baker phones in the order, reads out the cake design (your code), and waits. The decorator charges **by the gram**: one rate for what you send over, a higher rate for what comes back. Your shop's supplier account number is pinned on the kitchen wall. The decorator also limits how many orders they'll take from one shop per minute.

**In the code.**

| Bakery | API |
|---|---|
| The master decorator | Claude Haiku 4.5, via `api.anthropic.com` |
| Grams sent over / sent back | Input tokens / output tokens |
| The price list | $1 per million input tokens, $5 per million output tokens |
| The account number on the wall | `ANTHROPIC_API_KEY`, set as a Lambda environment variable from the `AnthropicApiKey` stack parameter |
| "Too many orders this minute" | HTTP **429** `rate_limit_error` |
| The decorator stopped making an item | HTTP **404** `not_found_error`: what you hit with the retired `claude-sonnet-4-20250514` |
| A cap on how much decoration per cake | `max_tokens=8192`; if the reply hits it, `stop_reason` is `max_tokens` and the docs are cut off |

**Its job here.** The actual intelligence. Everything else in the stack is plumbing to get code to Claude and the answer back.

**Two limits to know.** Haiku 4.5 reads up to **200K tokens** of input and can write up to **64K tokens** of output. A 5,000-line file is only around 60K tokens, so *reading* big files isn't the problem. *Writing* long documentation within 29 seconds is.

**Why the baker can phone out.** The function isn't inside a VPC, so it has outbound internet access by default. Putting it in a VPC would need a NAT gateway (a fixed monthly cost) just to make this call.

| Alternative | Why not here |
|---|---|
| Claude Sonnet / Opus | Better writing, higher price per token, slower. Haiku is enough for documentation and keeps the experiments cheap. |
| Amazon Bedrock | The same Claude models through AWS, using IAM instead of an API key. A good option; the course used the Anthropic API directly. |

---

### 3.8 The ledger and the bookkeeper: DynamoDB + `GetCostsFunction`

**In the bakery.** After every order, the baker writes one line in the ledger book: order number, date, grams in, grams out, cost. A separate bookkeeper reads the ledger to answer "how much have we spent?" and "how much per day?" The bookkeeper never bakes; the baker never adds up the books.

**In the code.**

- **Ledger:** DynamoDB table `CodeDocCostTracking`, key `request_id` (partition) + `timestamp` (sort), `PAY_PER_REQUEST` billing. A stream is enabled but nothing reads it.
- **Bookkeeper:** `GetCostsFunction` (`src/get_costs.py`). `GET /costs` returns records (default limit 100); `GET /costs/summary` returns totals, averages and a 30-day breakdown.

**One honest flaw.** The bookkeeper uses `Scan`, which reads the **whole ledger** every time and only returns up to 1 MB per call (the code doesn't follow `LastEvaluatedKey`). Fine for a few hundred orders, wrong for millions. A real design would keep a running daily total instead.

| Alternative | Why not here |
|---|---|
| RDS (Postgres/MySQL) | Charged per hour while idle, and needs a VPC. Overkill for a write-once log. |
| Just CloudWatch Logs | You could compute costs with Logs Insights queries. The table makes them queryable through your own API. |

---

### 3.9 Staff badges: IAM roles

**In the bakery.** Every staff member wears a badge. A badge has two parts:

1. **Who may wear it** (the *trust policy*). Here: only bakers sent by the kitchen agency, meaning the Lambda service, `lambda.amazonaws.com`.
2. **Which doors it opens** (the *permission policies*).

| Badge | Worn by | Opens |
|---|---|---|
| `CostTrackingFunctionRole` | The baker | Logbook (`AWSLambdaBasicExecutionRole`) + ledger **write only** (`PutItem`, `UpdateItem`) on `CodeDocCostTracking` |
| `GetCostsFunctionRole` | The bookkeeper | Logbook + ledger **read only** (`Query`, `Scan`, `GetItem`) on that table |

**Why two badges?** Each Lambda function wears exactly one role, and the two jobs need opposite access. One shared badge would need read **and** write, so the baker could read every cost record and the public `/costs` endpoint could write to the ledger. This is **least privilege**. The badge name is a little misleading: `CostTrackingFunctionRole` is the *baker's* badge, named after the ledger-writing it does.

**How the badge actually works.** When a baker starts a shift, Lambda calls AWS STS to *assume* the role and gets **temporary credentials**, injected as environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`). `boto3` picks them up automatically. That's why `app.py` contains no AWS keys anywhere.

```mermaid
flowchart LR
    LS["Kitchen agency<br/>lambda.amazonaws.com"] -->|"may wear"| B1["Baker's badge<br/>CostTrackingFunctionRole"]
    LS -->|"may wear"| B2["Bookkeeper's badge<br/>GetCostsFunctionRole"]
    B1 -->|"PutItem, UpdateItem"| L[("Ledger")]
    B2 -->|"Query, Scan, GetItem"| L
    B1 -->|"write logs"| W["Logbook"]
    B2 -->|"write logs"| W
```

---

### 3.10 The kitchen logbook: CloudWatch Logs

**In the bakery.** A logbook by the oven. Every baker's notes go in it, plus a line at the end of each shift: how long it took, how long was paid for, how much oven space was used.

**In the code.** Every `print()` and error in your functions lands in a log group like `/aws/lambda/sam-app-CodeDocGeneratorFunctionWithDynamoDB-...`. Each invocation ends with a `REPORT` line: `Duration`, `Billed Duration`, `Memory Size`, `Max Memory Used`, and `Init Duration` on a cold start.

**Its job here.** The only place you can see what happened after the counter gave up at 29 seconds. In Phase 2, the 504 in your terminal plus the `REPORT` line showing the Lambda ran for 40+ seconds is the evidence for the most important lesson in this project.

---

## 4. One order, start to finish

The command:

```bash
curl -s -X POST https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d @events/api_request.json -o response.json
```

```mermaid
sequenceDiagram
    autonumber
    participant C as Customer (curl)
    participant G as Counter (API Gateway)
    participant L as Baker (Lambda app.py)
    participant S as Badge office (STS)
    participant A as Master decorator (Anthropic)
    participant D as Ledger (DynamoDB)
    participant W as Logbook (CloudWatch)

    C->>G: Order slip: POST /prod/generate-docs
    G->>G: Find the station, write the proxy event
    G->>L: Ring the bell (allowed by Lambda::Permission)
    Note over L: Cold start? Preheat: import app.py, create clients
    L->>S: Collect the baker's badge
    S-->>L: Temporary credentials
    L->>A: Phone the order in (claude-haiku-4-5)
    A-->>L: Decoration + grams used (tokens)
    L->>L: calculate_cost()
    L->>D: Write one ledger line (PutItem)
    D-->>L: OK
    L-)W: Notes + REPORT line
    L-->>G: statusCode 200 + body
    G-->>C: HTTP 200, saved to response.json
```

| # | Bakery | What actually happens |
|---|---|---|
| 1 | The customer walks up to the counter in Mumbai | DNS resolves the URL to API Gateway in `ap-south-1`; curl sends an HTTPS POST |
| 2 | The clerk reads the slip and finds the station | Stage `prod` + `POST /generate-docs` matches the generator function |
| 3 | The clerk copies it onto the kitchen's order form | The HTTP request becomes the proxy event; `body` is your JSON **as a string** |
| 4 | The clerk checks the bell rule | The function's resource-based policy allows this API to invoke it |
| 5 | A baker arrives; the oven is preheated if cold | Cold start: Lambda creates an execution environment with your code (copied from S3 when you deployed), starts Python 3.13, runs module-level code. Warm start skips this |
| 6 | The baker collects a badge | Lambda assumes `CostTrackingFunctionRole` and injects temporary credentials |
| 7 | The baker reads the recipe card | `lambda_handler` parses `event["body"]`, gets `code`, builds the prompt |
| 8 | The baker phones the decorator and waits | HTTPS call to `api.anthropic.com`, the slowest step: a few seconds or more |
| 9 | The baker works out the bill | `calculate_cost()` from `usage.input_tokens` / `usage.output_tokens` |
| 10 | The baker writes in the ledger | IAM checks `dynamodb:PutItem` on the table's ARN; the item is saved |
| 11 | The baker writes in the logbook | `print()` output and the `REPORT` line go to CloudWatch |
| 12 | The baker hands the box back through the hatch | Returns `{"statusCode": 200, "headers": ..., "body": "<JSON string>"}` |
| 13 | The clerk hands it to the customer | API Gateway turns that into an HTTP 200. Because of `-s -o response.json`, curl prints nothing; the box went straight into a bag |

Then, on your own counter at home: `uv run scripts/format_response.py response.json` unpacks the bag and displays it.

**If step 8 takes more than 29 seconds,** the clerk returns a 504 at step 13 while steps 9–12 still run. The ledger line still gets written, so you can see a charge for a cake nobody collected.

---

## 5. The money: what each order costs

**In the bakery.** Every order has two costs: the decorator's bill (by the gram), and the shop's own costs (the counter, the baker's seconds, the ledger line). For this shop, the decorator's bill is almost all of it.

| Cost | Bakery | Billed by | Idle cost |
|---|---|---|---|
| Anthropic API | The decorator | Per token: $1/M in, $5/M out | $0 |
| Lambda | Bakers' wages | Per request + per millisecond × memory | $0 |
| API Gateway | The counter clerk | Per request | $0 |
| DynamoDB (on-demand) | Ledger pages | Per write/read + storage | ~$0 |
| S3 (artifacts) | Dock space | Storage | ~$0 |
| CloudWatch Logs | Logbook pages | Ingest + storage | ~$0 |

**This is the shape of serverless:** when nobody orders, the shop costs almost nothing. That's why tearing down after every session is about **security** (§8), not saving money.

**A worked example.** The sample in `events/api_request.json` plus the prompt is a few hundred input tokens; the documentation that comes back is typically one to two thousand output tokens. At 400 in and 1,500 out: 400 × $1/M + 1,500 × $5/M = $0.0004 + $0.0075 ≈ **$0.008**, under a cent. Output dominates the bill. Your exact numbers are in each response's `cost_tracking`.

---

## 6. Three kitchens to test a recipe in

```mermaid
flowchart LR
    subgraph HOME["1. Your own stove at home"]
        H1["uv run --env-file .env tests/test_local.py<br/>or scripts/doc_local.py"]
    end
    subgraph GARAGE["2. Garage test kitchen"]
        G1["sam local start-api --env-vars env.json<br/>Docker container from public.ecr.aws/lambda/python"]
    end
    subgraph SHOP["3. The real shop"]
        S1["sam deploy<br/>real API Gateway, Lambda, IAM, DynamoDB"]
    end
    HOME -->|"adds: Linux packages, Lambda runtime, fake counter"| GARAGE
    GARAGE -->|"adds: real counter, real badges, real ledger"| SHOP
```

| | 1. Home stove | 2. Garage test kitchen | 3. Real shop |
|---|---|---|---|
| **Bakery** | Try the recipe on your own stove: no counter, no badges | A copy of the commercial kitchen built in your garage | The actual shop on the high street |
| **Command** | `uv run --env-file .env tests/test_local.py` | `sam build` then `sam local start-api --env-vars env.json` | `sam build` then `sam deploy` |
| **Where code runs** | Your Windows Python 3.13 | Docker container mimicking Lambda | Real Lambda |
| **Packages** | Windows wheels from `.venv` | Linux wheels from `sam build` | Linux wheels from `sam build` |
| **Counter** | None: calls `lambda_handler()` directly | SAM's fake counter on `127.0.0.1:3000` | Real API Gateway |
| **Account number from** | `.env` | `env.json` | `AnthropicApiKey` stack parameter |
| **Ledger** | Skipped (no table name set) | The **real** AWS table, if it exists and you have credentials | Real table |
| **Needs Docker / AWS account** | No / No | Yes / only for the ledger | No / Yes |
| **Catches** | Logic and prompt bugs | Packaging bugs, Lambda runtime differences | IAM, API Gateway, network, real timeouts |

**Why the garage kitchen needs Docker.** Lambda runs on Amazon Linux with a fixed layout (`/var/task`, Lambda's environment variables, timeout handling). SAM recreates that by starting a container from AWS's official image (`public.ecr.aws/lambda/python:3.13`) and mounting your build folder at `/var/task` read-only. That's the "Mounting ... as /var/task:ro" line you saw. It also has to be Linux because the prep boxes contain Linux-only `.so` files.

**Why the home stove needs a helper script.** `app.py` only defines `lambda_handler`. Nothing calls it locally. `test_local.py` and `doc_local.py` play the counter's part: they build the event by hand, call the handler, and unpack the response.

---

## 7. Food truck vs shared kitchen: why `code_doc_gen` has no Dockerfile

This answers the question that came up on 4 Dec: the 27 Dec primer talks about a Dockerfile, but there isn't one in `code_doc_gen`.

**In the bakery.**

- **The 27 Dec project is a food truck.** It brings its own complete kitchen: stove, fridge, sink, all bolted in. The **Dockerfile** is the truck's build sheet. **ECR** is the depot where finished trucks are parked. **ECS Fargate** rents parking spots and keeps the right number of trucks running. A load balancer points queues at the trucks. Trucks run all day, whether or not anyone is buying.
- **`code_doc_gen` rents a station in a shared commercial kitchen.** The kitchen already has the ovens (the Python runtime). You only bring the recipe card and your prep box (the zip from `sam build`). You pay only for the minutes a baker is actually at your station.

```mermaid
flowchart TB
    subgraph TRUCK["27 Dec: food truck (containers)"]
        direction LR
        DF["Dockerfile<br/>truck build sheet"] --> IMG["docker build<br/>finished truck"] --> ECR["ECR<br/>truck depot"] --> ECS["ECS Fargate<br/>trucks always running"]
    end
    subgraph KITCHEN["28 Dec: shared kitchen (serverless)"]
        direction LR
        TPL["template.yaml + src/<br/>blueprint + recipe"] --> SB["sam build<br/>prep box (zip)"] --> S3["S3<br/>loading dock"] --> LM["Lambda<br/>bakers called per order"]
    end
    TRUCK ~~~ KITCHEN
```

| | Food truck (27 Dec) | Shared kitchen (28 Dec, `code_doc_gen`) |
|---|---|---|
| Package | Docker image, from a **Dockerfile** | Zip file, from **`sam build`** |
| Stored in | ECR | S3 (SAM-managed bucket) |
| Runs on | ECS Fargate tasks | Lambda execution environments |
| Process | `uvicorn` server, always listening on port 8000 | No server: Lambda calls `lambda_handler` once per request |
| Scaling | ECS Service Auto Scaling (CPU target tracking), takes minutes | Automatic, one environment per concurrent request, takes seconds |
| Idle cost | Pays for running tasks + the load balancer | ~$0 |
| Time limit per request | None from the platform (load balancer idle timeout aside) | 15 minutes max for Lambda; 29 s at the API Gateway counter |
| Size limit | Very large images are fine | 250 MB unzipped (zip); 10 GB with a container image |

**In this project, `sam build` does the job a Dockerfile does in the truck project:** it gathers the code and its dependencies into the one thing that gets deployed.

**The third option: bringing your own sealed station into the shared kitchen.** Lambda can also run a **container image**: `PackageType: Image` in the template, a Dockerfile built `FROM public.ecr.aws/lambda/python:3.13`, pushed to ECR. You'd do it when dependencies exceed the 250 MB zip limit (large ML libraries), or when you want the same image locally and in production. `code_doc_gen`'s dependencies are a few tens of MB, so the zip is the simpler choice.

---

## 8. Traps we actually hit (and the bakery version of each)

| # | Bakery | What happened | Fix |
|---|---|---|---|
| 1 | The decorator stopped making that cake | `404 not_found_error ... claude-sonnet-4-20250514`: the model was retired | Switched to `claude-haiku-4-5`; one `MODEL` constant; join only text blocks |
| 2 | The recipe's oven setting didn't match the shop's | `uv python pin 3.11` refused: `requires-python >=3.13` | Kept 3.13; later set `Runtime: python3.13` in the template to match |
| 3 | The garage door key wasn't on the keyring | `bash: sam: command not found` | `uv tool install aws-sam-cli`; `export PATH="$HOME/.local/bin:$PATH"` |
| 4 | Yesterday's prep boxes cluttered the bench | Mentor's `Directory not empty: '.aws-sam/build'` | `rm -rf .aws-sam`, then build again |
| 5 | The instructions named a baker who doesn't work here | Docs said `CodeDocGeneratorFunction`; the template calls it `CodeDocGeneratorFunctionWithDynamoDB` | Always copy names from `template.yaml`, not from docs |
| 6 | The counter's sign said "prod", not "Prod" | The mentor's URL used `/Prod/`; yours is `/prod/` | Paths are case-sensitive; copy the URL from the stack Outputs |
| 7 | The cake went into a bag, not into your hands | `curl` "printed nothing" | `-o response.json` writes to a file; `-s` hides progress. Read it with `format_response.py` or `cat` |
| 8 | The account number was on a sticky note at the counter | The real API key sat in plain text in `env.json`; `build.toml` is **not** gitignored | Keep the key in `.env`, pass it with `--parameter-overrides`; rotate it if the folder was ever shared |
| 9 | Two different keys hung on the same hook | uv warned `VIRTUAL_ENV ... does not match` | Harmless; run `deactivate` once the build is done |
| 10 | The contractor tried to throw out the same box twice | `sam delete`: "Could not find and delete the S3 object" | Both functions share one identical zip; the second delete found it already gone |
| 11 | The blueprint listed 6 things but the quote said 11 | Confusion about the resource count | SAM expands Function → Function + Permissions, Api → RestApi + Deployment + Stage (§3.3) |
| 12 | The counter was open to anyone, with every order on your tab | `sam deploy --guided` asked "has no authentication. Is this okay?" and we said yes | Fine for a lesson; delete the stack after each session. Real fix: API keys / usage plans (Phase 3 stretch) |

---

## 9. Where this bakery breaks, and how it grows

The full plan is in `Intteligent_Code_Dcoument_Gneerator_Simpler_version/PLAN_break_build_scale.md`. In bakery terms:

### Where it breaks (Phase 2)

| Experiment | Bakery | What should break |
|---|---|---|
| B1: a 5,000-line file | A wedding cake ordered at a counter with a 29-second rule | 504 at the counter; the baker keeps baking; you pay for an uncollected cake |
| B2: the same file 10 times | Ten customers order the identical cake | You pay the decorator ten times for the same design |
| B3: 50 orders at once | A lunch rush | The decorator says "too many orders this minute" (429); some customers leave |
| B4: 100 files one after another | One customer orders 100 cakes, one at a time | Nothing fails; it's just very slow |

### How it grows (Phase 3)

| Feature | Bakery | In code |
|---|---|---|
| Cache | **A display case** of cakes already made. Same order, labelled with the recipe version? Hand it over, free. | DynamoDB `DocCache`, key = sha256(code) + model + prompt version |
| Retry | When the decorator's line is busy, **wait a moment and call again**, longer each time | The SDK's built-in retries (`max_retries`), honouring `retry-after` |
| Async + queue | **Take a ticket, get a pager.** The counter says "order 42, we'll buzz you", pins the ticket on a **rail**, and only **N bakers** take tickets at a time. Tickets that fail three times go in the **problem-orders basket** | API returns 202 + `job_id`; SQS queue; worker Lambda with maximum concurrency; dead-letter queue; Jobs table |
| Integrate | Display case first, pager for big orders, measure everything | Before/after table from real measurements |

```mermaid
flowchart LR
    C["Customer"] -->|"order"| CO["Counter"]
    CO -->|"in the display case?"| DC[("Display case<br/>DocCache")]
    DC -->|"yes: hand it over, free"| C
    CO -->|"no: ticket + pager<br/>202 + job_id"| C
    CO -->|"pin ticket"| RAIL[["Ticket rail<br/>SQS"]]
    RAIL -->|"at most N bakers"| BA["Bakers<br/>worker Lambda"]
    BA --> MD["Decorator<br/>Anthropic"]
    BA -->|"put a copy in the case"| DC
    BA -->|"mark ready"| BOARD[("Order board<br/>Jobs table")]
    RAIL -.->|"failed 3 times"| BASKET[["Problem orders<br/>DLQ"]]
    C -->|"is order 42 ready?"| BOARD
```

The point of the queue: the 29-second counter rule only applies to *taking* the order. The baking happens out back, with no clerk waiting, and the number of bakers at the ovens is capped, so the decorator never gets more calls than they'll accept.

---

## 10. Defending it in an interview

Answer in plain terms first, then precisely.

**Q: Walk me through what happens when someone calls your API.**
*Bakery:* The customer hands a slip to the counter; the counter rings the baker; the baker phones the decorator, writes the bill in the ledger, and hands the box back.
*Precise:* API Gateway REST → proxy event → Lambda (assumes its IAM role via STS for temporary credentials) → Anthropic Messages API → cost from token usage → DynamoDB `PutItem` → 200 response through API Gateway. Logs and a `REPORT` line go to CloudWatch.

**Q: Why serverless and not containers?**
*Bakery:* We take a few orders a day. A food truck would idle all day; a rented kitchen station only bills while baking.
*Precise:* Spiky, low-volume traffic. Lambda scales to zero and scales per request without autoscaling policies or a load balancer. The tradeoffs are cold starts, a 15-minute cap, and a 29-second limit at API Gateway for synchronous calls.

**Q: Your Lambda timeout is 300 seconds. Why did large files still fail?**
*Bakery:* The counter clerk only waits 29 seconds, no matter how long the baker is allowed to bake.
*Precise:* API Gateway REST's integration timeout is 29 s by default. The Lambda keeps running and you're billed, but the client gets a 504. Raising the Lambda timeout does nothing. Raising the gateway timeout is possible for Regional REST APIs through a quota request, at the cost of a possibly lower account throttle limit and long-held connections. The scalable fix is to go asynchronous.

**Q: How does the Lambda authenticate to DynamoDB without any keys in the code?**
*Bakery:* The baker gets a badge at the start of each shift, and the badge expires.
*Precise:* The execution role's trust policy allows `lambda.amazonaws.com` to assume it. Lambda gets temporary STS credentials and injects them as environment variables; boto3 uses them automatically.

**Q: Why two IAM roles?**
*Bakery:* The baker writes in the ledger but can't read it; the bookkeeper reads it but can't write.
*Precise:* Least privilege. Each function gets exactly the DynamoDB actions its code uses, scoped to one table ARN.

**Q: What's the difference between an IAM role and a Lambda permission?**
*Bakery:* The badge says which doors the baker can open. The bell rule says who is allowed to summon the baker.
*Precise:* The role is an identity policy for what the function may call outward. `AWS::Lambda::Permission` is a resource-based policy for who may invoke the function inward.

**Q: What would you change before real users touched this?**
*Bakery:* Lock the counter (only regular customers), keep a display case, use a ticket rail, and stop pinning the account number where people can see it.
*Precise:* Authentication (API keys and usage plans, or IAM/Cognito); caching; async processing with SQS and concurrency limits; the API key in Secrets Manager or SSM Parameter Store; a `Query`-based or pre-aggregated cost summary instead of `Scan`; alarms on errors and spend.

**Q: Why does `sam build` matter if you could zip the folder yourself?**
*Bakery:* The prep boxes must contain flour for the commercial oven, not your home oven.
*Precise:* Lambda doesn't install dependencies. `sam build` installs them as Linux (manylinux) wheels, which matters for compiled packages like `pydantic-core` and `jiter`, and lays out the package the way Lambda expects.

---

## 11. Cheat sheet

### Commands (Git Bash, from `code_doc_gen/`)

| Bakery | Command |
|---|---|
| Bake at home | `uv run --env-file .env tests/test_local.py` |
| Bake your own code at home | `uv run --env-file .env scripts/doc_local.py path/to/file.py` |
| Clear old prep boxes | `rm -rf .aws-sam` |
| Pack prep boxes | `source .venv/Scripts/activate && sam build && deactivate` |
| Open the garage kitchen | `sam local start-api --env-vars env.json` (Docker must be running) |
| Order in the garage | `curl -s -X POST http://127.0.0.1:3000/generate-docs -H "Content-Type: application/json" -d @events/api_request.json -o response.json` |
| Load the account number | `set -a; source .env; set +a` |
| Open the real shop | `sam deploy --config-file build.toml --parameter-overrides AnthropicApiKey="$ANTHROPIC_API_KEY"` |
| Find the counter's address | `aws cloudformation describe-stacks --stack-name sam-app --region ap-south-1 --query "Stacks[0].Outputs[?OutputKey=='CodeDocApiUrl'].OutputValue" --output text` |
| Read the box | `uv run scripts/format_response.py response.json` |
| Save it as a recipe book page | `uv run scripts/save_as_markdown.py response.json` |
| Ask the bookkeeper | `curl -s "${API_URL%/generate-docs}/costs/summary"` |
| Close the shop | `sam delete --stack-name sam-app --region ap-south-1` (answer `y`, `y`) |
| Check it's closed | `aws cloudformation describe-stacks --stack-name sam-app --region ap-south-1` → "does not exist" |

### Numbers worth remembering

| Number | What it is |
|---|---|
| **29 s** | API Gateway REST integration timeout: the counter's rule |
| 300 s / 900 s | Your Lambda timeout / the AWS maximum |
| 512 MB | Lambda memory in this template |
| 6 / 11 | Resources declared in the blueprint / created in the shop |
| $1 / $5 | Haiku 4.5 price per million input / output tokens |
| 200K / 64K | Haiku 4.5 max input / max output tokens |
| 8192 | `max_tokens` in `app.py` |
| 250 MB | Lambda zip limit (unzipped); 10 GB for container images |
| 6 MB | Max request/response payload for a synchronous Lambda invoke |
| 400 KB | Max DynamoDB item size |

### Files and what they are

| File | Bakery |
|---|---|
| `template.yaml` | The blueprint |
| `src/app.py` | The baker's recipe card |
| `src/get_costs.py` | The bookkeeper's instructions |
| `src/requirements.txt` | The shopping list for prep boxes |
| `.aws-sam/build/` | Packed prep boxes (rebuildable; safe to delete) |
| `env.json` | Account number for the garage kitchen (contains a real key: never commit or share) |
| `.env` | Account number for the home stove and for deploys (gitignored) |
| `build.toml` | The contractor's saved settings for `sam deploy` (not gitignored) |
| `events/api_request.json` | A sample order slip (body only) |
| `events/sample_request.json` | A sample order form as the kitchen sees it (full proxy event) |
| `tests/test_local.py` | Bake the sample at home |
| `scripts/doc_local.py` | Bake your own code at home |
| `tests/test_deployed.py`, `tests/test_costs.py` | Order from the real shop |
| `scripts/format_response.py`, `scripts/save_as_markdown.py` | Unpack the box |
| `knowledge_files/` | Earlier notes: deploy output explained, end-to-end walkthrough |
