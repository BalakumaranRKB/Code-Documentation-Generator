# Understanding the `sam deploy` Output

A plain-language walkthrough of what happens when you run `sam deploy` for the **code_doc_gen** project, using the actual output from the first deployment (22 Nov 2026, stack `sam-app`, region `ap-south-1`).

---

## Part 1 — The changeset: "here's what I'm about to build"

**CloudFormation** is AWS's "build from a blueprint" service.

- **Blueprint** = `template.yaml`
- **Stack** = the collection of resources built from that blueprint (here: `sam-app`)
- **Changeset** = the list of differences between the blueprint and what already exists in AWS

On the first deploy nothing existed yet, so every line in the changeset said `+ Add` ("this will be created new"). Answering `y` to `Deploy this changeset? [y/N]` approves the plan.

```
Operation   LogicalResourceId                                    ResourceType
+ Add       CodeDocApiDeployment...                              AWS::ApiGateway::Deployment
+ Add       CodeDocApiprodStage                                  AWS::ApiGateway::Stage
+ Add       CodeDocApi                                           AWS::ApiGateway::RestApi
+ Add       CodeDocGeneratorFunctionWithDynamoDBGenerateDoc...   AWS::Lambda::Permission
+ Add       CodeDocGeneratorFunctionWithDynamoDB                 AWS::Lambda::Function
+ Add       CostTrackingFunctionRole                             AWS::IAM::Role
+ Add       CostTrackingTable                                    AWS::DynamoDB::Table
+ Add       GetCostsFunctionGetCostsPermissionprod               AWS::Lambda::Permission
+ Add       GetCostsFunctionGetCostsSummaryPermissionprod        AWS::Lambda::Permission
+ Add       GetCostsFunctionRole                                 AWS::IAM::Role
+ Add       GetCostsFunction                                     AWS::Lambda::Function
```

On later deploys you will also see `* Modify` (resource changes) and `- Delete` (resource removed from the template).

---

## Part 2 — The events log: "building it, step by step"

Each row is CloudFormation reporting progress:

- `CREATE_IN_PROGRESS` = working on it
- `CREATE_COMPLETE` = done
- `Eventual consistency check initiated` = AWS confirming the resource is fully ready everywhere before moving on (safe to ignore)

The **order** matters because each piece depends on the ones before it:

```mermaid
flowchart LR
    T["1. CostTrackingTable<br/>DynamoDB"] --> R["2. IAM roles<br/>reference the table ARN"]
    R --> F["3. Lambda functions<br/>wear the roles"]
    A["4. CodeDocApi<br/>API Gateway"] --> P["5. Lambda permissions<br/>API may invoke functions"]
    F --> P
    A --> D["6a. API Deployment<br/>snapshot of routes"]
    F --> D
    D --> S["6b. prod Stage<br/>makes URLs live"]
    P --> DONE["7. sam-app<br/>CREATE_COMPLETE"]
    S --> DONE
```

| # | Resource | Type | What it is / why it's at this point |
|---|---|---|---|
| 1 | `CostTrackingTable` | DynamoDB table | The database where each request's cost is saved. Depends on nothing, so it goes first. |
| 2 | `CostTrackingFunctionRole`, `GetCostsFunctionRole` | IAM roles | Permission slips. In AWS nothing can touch anything by default; each role says "whoever wears this may read/write that table". They need the table to exist so they can reference it. |
| 3 | `CodeDocGeneratorFunctionWithDynamoDB`, `GetCostsFunction` | Lambda functions | The two Python programs (`src/app.py` and `src/get_costs.py`), uploaded and set to wear those roles, so they come after the roles. The Anthropic API key is placed in the generator function's environment variables here. |
| 4 | `CodeDocApi` | API Gateway REST API | The public front door: the thing that gives you an `https://...` URL the internet can reach. |
| 5 | The three `...Permission` resources | Lambda permissions | The reverse direction: they allow API Gateway to *invoke* the Lambdas. Without them the front door exists but can't wake the functions. |
| 6 | `CodeDocApiDeployment...` → `CodeDocApiprodStage` | API deployment + stage | Publishing the API. A *deployment* is a snapshot of the API's routes; the *stage* named `prod` makes it live at `/prod/...` (which is why every URL contains `/prod/`). |
| 7 | `sam-app` | CloudFormation stack | Final `CREATE_COMPLETE` = the whole stack is finished. |

---

## Part 3 — The outputs: "here's what you got"

Outputs are values the template chose to print at the end of the deploy.

| Output | Meaning |
|---|---|
| **CodeDocApiUrl** — `https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/generate-docs` | The main endpoint. POST code here, get documentation back. Same as `http://127.0.0.1:3000/generate-docs` in the SAM Local run, but on the internet. |
| **GetCostsApiUrl** — `.../prod/costs` | GET this to see every cost record stored in DynamoDB. |
| **GetCostsSummaryApiUrl** — `.../prod/costs/summary` | GET this for totals, averages and a daily breakdown. |
| **CostTrackingTableName** — `CodeDocCostTracking` | The DynamoDB table's name. |
| `...FunctionArn` / `...RoleArn` | **ARNs** (Amazon Resource Names) are AWS's unique IDs for each resource: `arn:aws:<service>:<region>:<account>:<thing>`. Useful in the AWS console or for debugging; not needed day to day. |

Reading the URL:

- `zn6nzb96e3` — this API's unique ID (changes if the stack is deleted and redeployed)
- `ap-south-1` — the AWS region (Mumbai)
- `prod` — the API stage
- `generate-docs` — the route

The `<AWS_ACCOUNT_ID>` in the ARNs is the AWS account number.

---

## The full picture

```mermaid
flowchart LR
    C["curl"] -->|POST /prod/generate-docs| G["API Gateway<br/>CodeDocApi, stage prod"]
    G -->|"Lambda::Permission"| L1["Lambda<br/>CodeDocGeneratorFunctionWithDynamoDB"]
    L1 -->|Claude Haiku 4.5| ANT["Anthropic API"]
    L1 -->|PutItem via CostTrackingFunctionRole| DB[("DynamoDB<br/>CodeDocCostTracking")]
    C2["curl"] -->|GET /prod/costs| G
    G -->|"Lambda::Permission"| L2["Lambda<br/>GetCostsFunction"]
    L2 -->|Scan via GetCostsFunctionRole| DB
```

```
you (curl)
   │  POST https://zn6nzb96e3.../prod/generate-docs
   ▼
API Gateway (CodeDocApi, stage "prod")
   │  allowed by Lambda::Permission
   ▼
Lambda: CodeDocGeneratorFunctionWithDynamoDB  (src/app.py)
   │── calls Anthropic API (Claude Haiku 4.5) → documentation
   └── wearing CostTrackingFunctionRole → writes cost record to DynamoDB
                                                  ▲
Lambda: GetCostsFunction (src/get_costs.py) ──────┘ reads it back via /prod/costs
```

This is the same flow as the SAM Local run (`sam local start-api`), except AWS now plays the parts that the laptop and Docker played:

| Local (SAM Local) | Deployed (AWS) |
|---|---|
| SAM's Flask server on `127.0.0.1:3000` | API Gateway |
| Docker container from `public.ecr.aws/lambda/python` | Real Lambda runtime |
| `.aws-sam/build/...` mounted at `/var/task` | Code uploaded to S3, then into Lambda |
| `env.json` (`--env-vars`) | Lambda environment variables (from the `AnthropicApiKey` parameter) |

---

## Testing the deployed API

```bash
# Generate documentation for the sample code
curl -s -X POST https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d @events/api_request.json -o response.json
uv run scripts/format_response.py response.json

# Check the cost tracking stored in DynamoDB
curl -s https://zn6nzb96e3.execute-api.ap-south-1.amazonaws.com/prod/costs/summary
```

To get the URL after a redeploy (the ID changes):

```bash
API_URL=$(aws cloudformation describe-stacks --stack-name sam-app --region ap-south-1 \
  --query "Stacks[0].Outputs[?OutputKey=='CodeDocApiUrl'].OutputValue" --output text)
echo "$API_URL"
```

---

## Tearing it down

```bash
sam delete --stack-name sam-app --region ap-south-1   # answer y, y
```

- Q1 deletes the stack: the API, both Lambdas, the DynamoDB table and the IAM roles.
- Q2 deletes this project's uploaded artifacts in the S3 bucket.

`sam delete` is the changeset in reverse. SAM's shared bucket (`aws-sam-cli-managed-default-samclisourcebucket-...`) lives in its own stack and is reused by future deploys; it is effectively free when empty.

Why tear down: the API has **no authentication**, so anyone who finds the URL could call it and spend Anthropic credits.

To bring it back:

```bash
sam build
set -a; source .env; set +a
sam deploy --config-file build.toml --parameter-overrides AnthropicApiKey="$ANTHROPIC_API_KEY"
```

(The redeployed API gets a new URL ID.)
