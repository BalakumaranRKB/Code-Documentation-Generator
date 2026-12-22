# How code_doc_gen Works End to End

Why we use `sam build`, what the deployed stacks contain, and what actually happens inside AWS when you run a `curl` command against the API.

Companion to `sam_deploy_explained.md` (which walks through the `sam deploy` terminal output line by line).

---

## 1. The three SAM commands and why each exists

| Command | What it does | Output |
|---|---|---|
| `sam build` | Packages your code + dependencies into the exact shape Lambda needs | `.aws-sam/build/` folder |
| `sam local start-api` / `sam local invoke` | Runs that package on your machine inside a Lambda-like Docker container | A local API on `127.0.0.1:3000` |
| `sam deploy` | Uploads the package to S3 and asks CloudFormation to create/update the AWS resources | A live stack + public URL |
| `sam delete` | Deletes the stack and its uploaded artifacts | Nothing left running |

```mermaid
flowchart LR
    SRC["src/ + requirements.txt<br/>template.yaml"] -->|sam build| BUILD[".aws-sam/build/<br/>code + Linux packages"]
    BUILD -->|sam local start-api| LOCAL["Docker container<br/>127.0.0.1:3000"]
    BUILD -->|sam deploy| S3["S3 bucket<br/>zip + template"]
    S3 --> CFN["CloudFormation<br/>stack sam-app"]
    CFN --> LIVE["Live resources<br/>API Gateway, Lambda, IAM, DynamoDB"]
    LIVE -->|sam delete| GONE["Removed"]
    SRC -.->|uv run tests/test_local.py| DIRECT["Your Python 3.13<br/>calls lambda_handler directly"]
```

### Why `sam build` is needed

Lambda does not run your Windows/Mac folder. It runs a **zip file** that must contain:

1. Your handler code (`app.py`, `get_costs.py`)
2. **Every** third-party package your code imports (`anthropic`, `httpx`, `pydantic`, `jiter`, …), installed in the same folder

On AWS, Lambda only provides Python itself and `boto3`. It does not run `pip install` for you.

`sam build` does that packaging:

- Reads `template.yaml` to find each function's `CodeUri` (`src/`) and `Runtime` (`python3.13`)
- Reads `src/requirements.txt` and installs the packages into `.aws-sam/build/<FunctionName>/`
- Copies your source files alongside them
- Writes a rewritten `.aws-sam/build/template.yaml` that points at those built folders

**Linux packages, not Windows ones.** Some dependencies (`pydantic-core`, `jiter`) contain compiled code. Lambda runs on Amazon Linux, so `sam build` downloads the **Linux** (manylinux) versions of these packages. That is why the built folder works on Lambda and inside the SAM Local Docker container, but your Windows `.venv` would not.

**Python version check.** A plain `sam build` requires a Python on your PATH that matches the template's `Runtime` (we activated the uv `.venv` so SAM would find Python 3.13). `sam build --use-container` avoids that by building inside AWS's Python build image (requires Docker).

### Why not just run `tests/test_local.py`?

| | `uv run tests/test_local.py` | `sam local start-api` | `sam deploy` |
|---|---|---|---|
| Where code runs | Your Windows Python 3.13 | Docker container mimicking Lambda | Real AWS Lambda |
| Packages | Windows wheels from `.venv` | Linux wheels from `sam build` | Linux wheels from `sam build` |
| HTTP layer | None — calls `lambda_handler()` directly | SAM's fake API Gateway | Real API Gateway |
| API key from | `.env` (`--env-file`) | `env.json` (`--env-vars`) | `AnthropicApiKey` stack parameter |
| DynamoDB | Skipped (no table env var) | Real AWS table (if it exists + creds) | Real AWS table |
| Needs Docker | No | Yes | No |
| Needs AWS account | No | Only for DynamoDB | Yes |

Each step adds realism: the direct call tests your logic, SAM Local tests the Lambda packaging and runtime, the deploy tests the real cloud wiring (IAM, API Gateway, DynamoDB).

---

## 2. What the stacks contain

A deploy creates **two** CloudFormation stacks.

### Stack A: `aws-sam-cli-managed-default` (created once, shared)

| Resource | Purpose |
|---|---|
| S3 bucket `aws-sam-cli-managed-default-samclisourcebucket-...` | Where `sam deploy` uploads the built zip files and the template. Lambda pulls your code from here. |

Shared by every SAM project in this account and region. Not removed by `sam delete --stack-name sam-app`; effectively free when empty.

### Stack B: `sam-app` (this project)

`template.yaml` declares **6** resources (`CostTrackingTable`, `CostTrackingFunctionRole`, `CodeDocGeneratorFunctionWithDynamoDB`, `GetCostsFunctionRole`, `GetCostsFunction`, `CodeDocApi`), but CloudFormation created **11**:

| Declared | Became | Count |
|---|---|---|
| `CostTrackingTable` | DynamoDB table | 1 |
| `CostTrackingFunctionRole`, `GetCostsFunctionRole` | 2 IAM roles (plain AWS types, not expanded) | 2 |
| `CodeDocGeneratorFunctionWithDynamoDB` | Lambda function + 1 permission (1 API event) | 2 |
| `GetCostsFunction` | Lambda function + 2 permissions (2 API events) | 3 |
| `CodeDocApi` | RestApi + Deployment + Stage | 3 |
| **Total** | | **11** |

The extra resources appear because the line `Transform: AWS::Serverless-2016-10-31` makes SAM expand its shorthand types into the real AWS ones:

| In `template.yaml` | Expands to |
|---|---|
| `AWS::Serverless::Function` | `AWS::Lambda::Function` + one `AWS::Lambda::Permission` per API event |
| `AWS::Serverless::Api` | `AWS::ApiGateway::RestApi` + `AWS::ApiGateway::Deployment` + `AWS::ApiGateway::Stage` |

#### Resource map

```mermaid
flowchart TB
    subgraph APIGW["API Gateway: CodeDocApi, stage prod"]
        R1["POST /generate-docs"]
        R2["GET /costs"]
        R3["GET /costs/summary"]
    end
    subgraph LAMBDA["Lambda functions"]
        F1["CodeDocGeneratorFunctionWithDynamoDB<br/>app.lambda_handler"]
        F2["GetCostsFunction<br/>get_costs.lambda_handler"]
    end
    subgraph IAM["IAM roles"]
        ROLE1["CostTrackingFunctionRole<br/>PutItem, UpdateItem + logs"]
        ROLE2["GetCostsFunctionRole<br/>Query, Scan, GetItem + logs"]
    end
    DB[("DynamoDB<br/>CodeDocCostTracking")]
    CW["CloudWatch Logs"]
    ANT["api.anthropic.com<br/>Claude Haiku 4.5"]

    R1 -->|"Lambda::Permission"| F1
    R2 -->|"Lambda::Permission"| F2
    R3 -->|"Lambda::Permission"| F2
    F1 -.->|assumes| ROLE1
    F2 -.->|assumes| ROLE2
    ROLE1 -->|write| DB
    ROLE2 -->|read| DB
    ROLE1 -->|logs| CW
    ROLE2 -->|logs| CW
    F1 -->|HTTPS + API key| ANT
```

#### The data layer

**`CostTrackingTable`** — DynamoDB table `CodeDocCostTracking`

- **Key:** `request_id` (partition key) + `timestamp` (sort key)
- **Billing:** `PAY_PER_REQUEST` — no fixed cost; you pay per read/write
- **Stream:** enabled (`NEW_AND_OLD_IMAGES`) but nothing consumes it in this project

#### The permission layer (IAM)

Every IAM role has two parts:

1. **Trust policy** (`AssumeRolePolicyDocument`) — *who* may wear the role. Here: `lambda.amazonaws.com`, i.e. only the Lambda service.
2. **Permission policies** — *what* the wearer may do.

**`CostTrackingFunctionRole`** (worn by the doc generator)

| Policy | Allows |
|---|---|
| `AWSLambdaBasicExecutionRole` (AWS managed) | Create log groups/streams and write logs to CloudWatch Logs |
| `DynamoDBWriteAccess` (inline) | `dynamodb:PutItem`, `dynamodb:UpdateItem` — on the `CostTrackingTable` ARN only |

**`GetCostsFunctionRole`** (worn by the costs reader)

| Policy | Allows |
|---|---|
| `AWSLambdaBasicExecutionRole` | CloudWatch Logs |
| `DynamoDBReadAccess` (inline) | `dynamodb:Query`, `dynamodb:Scan`, `dynamodb:GetItem` — on that table only |

This is **least privilege**: the writer can't read the table, the reader can't write to it, and neither can touch any other table or service.

**Why two roles instead of one?** A Lambda function can wear exactly one role, and the two functions need *different* DynamoDB permissions. A single shared role would need write *and* read, so the doc generator could read every cost record and the public `/costs` endpoint could write to the table. Two roles keep each function limited to what its code actually does.

Note the naming: `CostTrackingFunctionRole` is the **doc generator's** role (named after the cost-tracking write it performs), not a separate function.

#### The compute layer (Lambda)

| Function | Handler | Role | Environment variables |
|---|---|---|---|
| `CodeDocGeneratorFunctionWithDynamoDB` | `app.lambda_handler` | `CostTrackingFunctionRole` | `ANTHROPIC_API_KEY`, `COST_TRACKING_TABLE` |
| `GetCostsFunction` | `get_costs.lambda_handler` | `GetCostsFunctionRole` | `COST_TRACKING_TABLE` |

Shared settings (from `Globals`): Python 3.13, 512 MB memory, 300 s timeout.

Both functions use `CodeUri: src/`, so both zips contain both `.py` files; the `Handler` decides which one runs.

`ANTHROPIC_API_KEY` comes from the `AnthropicApiKey` parameter (`NoEcho: true`, so CloudFormation masks it as `*****` in output — but it is visible in plain text in the Lambda console's configuration tab).

#### The front door (API Gateway)

| Resource | Purpose |
|---|---|
| `CodeDocApi` (RestApi) | The API itself, with CORS enabled (`AllowOrigin: '*'`) so browsers on any site can call it |
| `CodeDocApiDeployment...` | A snapshot of the API's routes |
| `CodeDocApiprodStage` | Publishes that snapshot as stage `prod` → URLs contain `/prod/` |
| 3 × `AWS::Lambda::Permission` | Resource-based policies saying "API Gateway (this API) may invoke this function" |

Routes:

| Method + path | → Function |
|---|---|
| `POST /generate-docs` | `CodeDocGeneratorFunctionWithDynamoDB` |
| `GET /costs` | `GetCostsFunction` |
| `GET /costs/summary` | `GetCostsFunction` (same function; it checks the path) |

**No authentication** is configured on any route.

---

## 3. What happens when you run the curl command

```bash
curl -s -X POST https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d @events/api_request.json -o response.json
```

### Step by step

**1. curl → API Gateway**
DNS resolves `zn6nzb96e3.execute-api.ap-south-1.amazonaws.com` to API Gateway in Mumbai. curl opens an HTTPS connection and sends the POST with your JSON body.

**2. API Gateway routes the request**
It matches stage `prod` + `POST /generate-docs` → the doc generator Lambda. No auth check happens (none configured).

**3. API Gateway builds the Lambda event**
It converts the HTTP request into the *proxy event* JSON: `httpMethod`, `path`, `headers`, and `body` (your JSON as a **string**). This is the shape `tests/test_local.py` and `scripts/doc_local.py` imitate by hand.

**4. Permission check #1 — may API Gateway call this function?**
Lambda checks the function's resource-based policy (the `AWS::Lambda::Permission` resource). It allows this specific API to invoke it, so the call proceeds.

**5. Lambda starts (or reuses) an execution environment**
- **Cold start** (first request, or after ~5–15 min idle): Lambda pulls the zip from S3, creates a Linux micro-VM with Python 3.13, unpacks the code to `/var/task`, sets the environment variables, and imports `app.py`. Import-time code runs once here: creating the `Anthropic` client and the `boto3` DynamoDB resource.
- **Warm start** (follow-up requests): the same environment is reused; import-time work is skipped, so it's faster.

**6. Lambda assumes the IAM role**
Because the role's trust policy allows `lambda.amazonaws.com`, Lambda calls AWS STS to *assume* `CostTrackingFunctionRole` and receives **temporary credentials**. These are injected as environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`). `boto3` picks them up automatically — that's why `app.py` contains no AWS keys anywhere.

**7. `lambda_handler(event, context)` runs**
- Parses `event["body"]` → gets the `code` string
- Builds the documentation prompt

**8. Lambda → Anthropic API**
`client.messages.create(model="claude-haiku-4-5", ...)` makes an outbound HTTPS call to `api.anthropic.com` using `ANTHROPIC_API_KEY` from the environment. (The function isn't inside a VPC, so it has internet access by default.) Claude returns the documentation and token usage. This is the slowest step — a few seconds.

**9. Cost calculation**
`calculate_cost()` multiplies input/output tokens by $1 / $5 per million.

**10. Permission check #2 — may this function write to DynamoDB?**
`table.put_item(...)` sends a signed request to DynamoDB using the temporary role credentials. IAM evaluates:
- Action `dynamodb:PutItem` ✔ allowed by `DynamoDBWriteAccess`
- Resource = the `CodeDocCostTracking` table ARN ✔ matches

→ the cost record is saved. (If the role lacked `PutItem`, you'd get an `AccessDeniedException`; the code catches it, logs it, and still returns the docs.)

**11. Logging**
Every `print()` and error goes to **CloudWatch Logs** (log group `/aws/lambda/sam-app-CodeDocGeneratorFunctionWithDynamoDB-...`), allowed by `AWSLambdaBasicExecutionRole`. Lambda also logs a `REPORT` line with duration, billed duration and memory used.

**12. Response travels back**
The handler returns `{"statusCode": 200, "headers": {...}, "body": "<JSON string>"}`. API Gateway turns that into a real HTTP 200 response. curl writes the body to `response.json` (nothing prints because of `-s` and `-o`).

**13. Display**
`uv run scripts/format_response.py response.json` reads the file and prints it nicely. That step runs entirely on your machine.

### Sequence diagram

```mermaid
sequenceDiagram
    autonumber
    participant C as curl (your laptop)
    participant G as API Gateway (prod)
    participant L as Lambda (app.py)
    participant S as AWS STS
    participant A as Anthropic API
    participant D as DynamoDB
    participant W as CloudWatch Logs

    C->>G: POST /prod/generate-docs with JSON body
    G->>G: Match route, build proxy event
    G->>L: Invoke (allowed by Lambda::Permission)
    Note over L: Cold start - load zip from S3, import app.py
    L->>S: AssumeRole CostTrackingFunctionRole
    S-->>L: Temporary credentials
    L->>A: messages.create with claude-haiku-4-5
    A-->>L: Documentation + token usage
    L->>L: calculate_cost()
    L->>D: PutItem (IAM checks DynamoDBWriteAccess)
    D-->>L: OK
    L-)W: print() output and REPORT line
    L-->>G: statusCode 200 + body
    G-->>C: HTTP 200, saved to response.json
```

### Box diagram

```
 your laptop                                 AWS (ap-south-1)
┌──────────────┐  HTTPS POST   ┌──────────────────────┐
│ curl         │──────────────►│ API Gateway          │
│              │               │ CodeDocApi / prod    │
│              │               └──────────┬───────────┘
│              │                ① Lambda::Permission
│              │                  "API GW may invoke"
│              │                          ▼
│              │               ┌──────────────────────┐  ② STS AssumeRole
│              │               │ Lambda               │◄──── CostTrackingFunctionRole
│              │               │ app.lambda_handler   │      (temporary creds)
│              │               └──┬────────┬───────┬──┘
│              │                  │        │       │ logs
│              │                  │        │       ▼
│              │                  │        │  CloudWatch Logs
│              │      HTTPS +     │        │  (AWSLambdaBasicExecutionRole)
│              │      API key     ▼        │
│              │          api.anthropic.com│ ③ PutItem
│              │          (Claude Haiku)   │   (DynamoDBWriteAccess)
│              │                           ▼
│              │               ┌──────────────────────┐
│              │               │ DynamoDB             │
│              │               │ CodeDocCostTracking  │
│              │               └──────────────────────┘
│ response.json│◄── HTTP 200 ── (docs + cost JSON)
└──────────────┘
```

### And for `GET /costs/summary`

Same path, different function and role: API Gateway → (permission) → `GetCostsFunction` assumes `GetCostsFunctionRole` → `Scan`s the table (allowed by `DynamoDBReadAccess`) → computes totals, averages and a daily breakdown → returns JSON. No Anthropic call is involved.

```mermaid
sequenceDiagram
    autonumber
    participant C as curl
    participant G as API Gateway (prod)
    participant L as Lambda (get_costs.py)
    participant D as DynamoDB

    C->>G: GET /prod/costs/summary
    G->>L: Invoke (allowed by Lambda::Permission)
    Note over L: Runs with GetCostsFunctionRole credentials
    L->>D: Scan (IAM checks DynamoDBReadAccess)
    D-->>L: All cost records
    L->>L: Totals, averages, daily breakdown
    L-->>G: statusCode 200 + summary JSON
    G-->>C: HTTP 200
```

---

## 4. Tear-down checklist

```bash
sam delete --stack-name sam-app --region ap-south-1   # answer y, y
aws cloudformation describe-stacks --stack-name sam-app --region ap-south-1
# expected: "Stack with id sam-app does not exist"
```

What `sam delete` removes: all 11 `sam-app` resources (API, both Lambdas, both roles, the DynamoDB table and its data, the permissions) and this project's artifacts in the S3 bucket.

What it leaves behind:

| Leftover | Why | Cost |
|---|---|---|
| SAM managed S3 bucket (Stack A) | Shared by all SAM projects | ~free when empty |
| CloudWatch log groups `/aws/lambda/sam-app-...` | Created by Lambda at first invocation, not by the stack | Tiny; delete in the CloudWatch console if you want a clean account |

Why bother: the API has **no authentication**, so anyone with the URL can call it and spend Anthropic credits. Lambda, API Gateway and DynamoDB (pay-per-request) cost almost nothing while idle.

To redeploy later:

```bash
sam build
set -a; source .env; set +a
sam deploy --config-file build.toml --parameter-overrides AnthropicApiKey="$ANTHROPIC_API_KEY"
```

The new deployment gets a new URL ID.
