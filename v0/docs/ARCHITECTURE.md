# Architecture Documentation

## System Architecture Overview

This document explains the modular architecture of the Intelligent Code Documentation Generator with separate IAM roles for better security and maintainability.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      API Gateway (REST)                      │
│  - POST /generate-docs                                       │
│  - GET /costs                                                │
│  - GET /costs/summary                                        │
└────────────┬────────────────────────────┬───────────────────┘
             │                            │
             │                            │
    ┌────────▼────────┐          ┌───────▼──────────┐
    │  Lambda Function│          │  Lambda Function │
    │  Doc Generator  │          │   Get Costs      │
    │  with DynamoDB  │          │                  │
    └────────┬────────┘          └───────┬──────────┘
             │                            │
             │ Write                      │ Read
             │                            │
    ┌────────▼────────────────────────────▼──────────┐
    │         DynamoDB Table                         │
    │         CostTrackingTable                      │
    │  - request_id (HASH)                           │
    │  - timestamp (RANGE)                           │
    │  - cost metrics                                │
    └────────────────┬───────────────────────────────┘
                     │
                     │
            ┌────────▼────────┐
            │   Claude API    │
            │  (Anthropic)    │
            └─────────────────┘
```

## Resource Breakdown

### 1. DynamoDB Table: `CostTrackingTable`

**Purpose:** Persistent storage for cost tracking data

**Schema:**
- **Primary Key:** 
  - `request_id` (HASH) - Unique UUID for each request
  - `timestamp` (RANGE) - ISO 8601 timestamp
- **Attributes:**
  - `input_tokens` (Number)
  - `output_tokens` (Number)
  - `input_cost_usd` (Decimal)
  - `output_cost_usd` (Decimal)
  - `total_cost_usd` (Decimal)
  - `code_length` (Number)
  - `model` (String)

**Billing:** Pay-per-request (no capacity planning needed)

**Stream:** Enabled for potential future analytics/triggers

---

### 2. IAM Role: `CostTrackingFunctionRole`

**Purpose:** Dedicated role for the documentation generator Lambda

**Permissions:**
```yaml
ManagedPolicies:
  - AWSLambdaBasicExecutionRole (CloudWatch Logs)

CustomPolicies:
  DynamoDBWriteAccess:
    - dynamodb:PutItem
    - dynamodb:UpdateItem
    Resource: CostTrackingTable
```

**Why Separate Role?**
- ✅ **Principle of Least Privilege**: Only write permissions
- ✅ **Security**: Isolated from read operations
- ✅ **Auditability**: Clear separation of duties
- ✅ **Compliance**: Easier to audit and certify

---

### 3. Lambda Function: `CodeDocGeneratorFunctionWithDynamoDB`

**Purpose:** Generate documentation and track costs

**Handler:** `app.lambda_handler`

**Environment Variables:**
- `ANTHROPIC_API_KEY` - API key for Claude
- `COST_TRACKING_TABLE` - DynamoDB table name

**Execution Flow:**
1. Receive Python code via POST request
2. Generate unique `request_id`
3. Call Claude API with code
4. Calculate costs from token usage
5. **Save to DynamoDB** (write operation)
6. Return documentation + cost data

**API Endpoint:** `POST /generate-docs`

**IAM Role:** `CostTrackingFunctionRole` (write access)

---

### 4. IAM Role: `GetCostsFunctionRole`

**Purpose:** Dedicated role for cost retrieval Lambda

**Permissions:**
```yaml
ManagedPolicies:
  - AWSLambdaBasicExecutionRole (CloudWatch Logs)

CustomPolicies:
  DynamoDBReadAccess:
    - dynamodb:Query
    - dynamodb:Scan
    - dynamodb:GetItem
    Resource: CostTrackingTable
```

**Why Separate Role?**
- ✅ **Read-Only Access**: Cannot modify data
- ✅ **Security**: Even if compromised, data is safe
- ✅ **Different Use Case**: Reporting vs. operational

---

### 5. Lambda Function: `GetCostsFunction`

**Purpose:** Retrieve and analyze cost data

**Handler:** `get_costs.lambda_handler`

**Environment Variables:**
- `COST_TRACKING_TABLE` - DynamoDB table name

**Execution Flow:**

**For GET /costs:**
1. Scan DynamoDB table
2. Sort by timestamp (newest first)
3. Return list of cost records

**For GET /costs/summary:**
1. Scan entire table
2. Calculate aggregate statistics:
   - Total requests
   - Total costs
   - Averages
   - Daily breakdown
3. Return summary

**API Endpoints:** 
- `GET /costs`
- `GET /costs/summary`

**IAM Role:** `GetCostsFunctionRole` (read-only access)

---

### 6. API Gateway: `CodeDocApi`

**Purpose:** REST API interface

**Stage:** `prod`

**CORS:** Enabled for cross-origin requests

**Endpoints:**
- `POST /generate-docs` → CodeDocGeneratorFunctionWithDynamoDB
- `GET /costs` → GetCostsFunction
- `GET /costs/summary` → GetCostsFunction

---

## Security Model

### Principle of Least Privilege

Each Lambda function has **only** the permissions it needs:

| Function | Read DynamoDB | Write DynamoDB | Claude API |
|----------|---------------|----------------|------------|
| CodeDocGeneratorFunctionWithDynamoDB | ❌ | ✅ | ✅ |
| GetCostsFunction | ✅ | ❌ | ❌ |

### Benefits

1. **Attack Surface Reduction**: If one function is compromised, damage is limited
2. **Compliance**: Meets SOC2, HIPAA separation of duties requirements
3. **Auditability**: Clear who did what when
4. **Maintainability**: Easy to understand and modify permissions

---

## Data Flow Diagrams

### Documentation Generation Flow

```
User Request
    │
    ▼
┌─────────────────────┐
│   API Gateway       │
│   POST /generate    │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────────────────────┐
│  CodeDocGeneratorFunctionWithDynamoDB│
│                                      │
│  1. Parse request                    │
│  2. Call Claude API                  │
│  3. Calculate costs                  │
│  4. Save to DynamoDB (WRITE)         │
│  5. Return response                  │
└──────────┬───────────────────────────┘
           │
           ├─────────────┐
           │             │
           ▼             ▼
    ┌──────────┐   ┌─────────────┐
    │DynamoDB  │   │  Claude API │
    │ (Write)  │   │             │
    └──────────┘   └─────────────┘
```

### Cost Retrieval Flow

```
User Request
    │
    ▼
┌─────────────────────┐
│   API Gateway       │
│   GET /costs        │
└──────────┬──────────┘
           │
           ▼
┌─────────────────────────┐
│  GetCostsFunction       │
│                         │
│  1. Scan/Query DynamoDB │
│  2. Calculate stats     │
│  3. Format response     │
│  4. Return results      │
└──────────┬──────────────┘
           │
           ▼
    ┌──────────┐
    │DynamoDB  │
    │  (Read)  │
    └──────────┘
```

---

## Deployment Architecture

### CloudFormation Stack Resources

```
code-doc-generator (Stack)
│
├── CostTrackingTable (DynamoDB)
│   └── Pay-per-request billing
│
├── CostTrackingFunctionRole (IAM Role)
│   └── Policies: BasicExecution + DynamoDBWrite
│
├── CodeDocGeneratorFunctionWithDynamoDB (Lambda)
│   ├── Role: CostTrackingFunctionRole
│   ├── Env: ANTHROPIC_API_KEY, COST_TRACKING_TABLE
│   └── Events: POST /generate-docs
│
├── GetCostsFunctionRole (IAM Role)
│   └── Policies: BasicExecution + DynamoDBRead
│
├── GetCostsFunction (Lambda)
│   ├── Role: GetCostsFunctionRole
│   ├── Env: COST_TRACKING_TABLE
│   └── Events: GET /costs, GET /costs/summary
│
└── CodeDocApi (API Gateway)
    └── Stage: prod
```

---

## Scaling Characteristics

### Lambda Functions

- **Concurrent Executions:** Up to 1000 (default account limit)
- **Auto-scaling:** Automatic based on request volume
- **Cold Start:** ~1-3 seconds for first request
- **Warm Execution:** <100ms overhead

### DynamoDB

- **Read Capacity:** Unlimited (pay-per-request)
- **Write Capacity:** Unlimited (pay-per-request)
- **Throughput:** Up to 40,000 read/write per second per table
- **Storage:** Unlimited

### API Gateway

- **Requests per Second:** 10,000 (default limit, can increase)
- **Max Payload:** 10 MB
- **Timeout:** 29 seconds

---

## Monitoring & Observability

### CloudWatch Metrics (Automatic)

**Lambda:**
- Invocations
- Duration
- Errors
- Throttles
- Concurrent Executions

**DynamoDB:**
- ConsumedReadCapacityUnits
- ConsumedWriteCapacityUnits
- UserErrors
- SystemErrors

**API Gateway:**
- Count (requests)
- Latency
- 4XXError
- 5XXError

### CloudWatch Logs

Each Lambda function writes to:
```
/aws/lambda/code-doc-generator-CodeDocGeneratorFunctionWithDynamoDB-xxxxx
/aws/lambda/code-doc-generator-GetCostsFunction-xxxxx
```

### Custom Metrics (Can Add)

- Documentation generation success rate
- Average cost per request
- Token usage trends
- Code size distribution

---

## Cost Analysis

### AWS Services Cost Breakdown

**Lambda:**
- Request: $0.20 per 1M requests
- Duration: $0.0000166667 per GB-second
- Example: 512MB, 5s avg = $0.00004 per invocation

**API Gateway:**
- $3.50 per 1M requests

**DynamoDB:**
- Write: $1.25 per 1M requests
- Read: $0.25 per 1M requests
- Storage: $0.25 per GB-month

**CloudWatch:**
- Logs: $0.50 per GB ingested

### Example: 1,000 Requests/Month

| Service | Usage | Cost |
|---------|-------|------|
| Lambda (Doc Gen) | 1,000 invocations @ 5s | $0.04 |
| Lambda (Get Costs) | 100 invocations @ 1s | $0.001 |
| API Gateway | 1,100 requests | $0.004 |
| DynamoDB Write | 1,000 writes | $0.001 |
| DynamoDB Read | 100 reads | $0.00002 |
| DynamoDB Storage | 0.5 MB | $0.0001 |
| CloudWatch Logs | 0.1 GB | $0.05 |
| **AWS Total** | | **~$0.10** |
| **Claude API** | ~1,000 requests | **~$10-50** |
| **Grand Total** | | **~$10-50** |

*Note: Claude API cost dominates; AWS infrastructure is negligible*

---

## Best Practices Implemented

### ✅ Security
- Separate IAM roles for read/write operations
- API key stored as encrypted parameter
- Least privilege access
- No hardcoded credentials

### ✅ Reliability
- Pay-per-request DynamoDB (no capacity planning)
- Automatic retries on Lambda failures
- Error handling at each layer
- Idempotent operations

### ✅ Performance
- Appropriate Lambda memory (512 MB)
- Reasonable timeout (300s)
- DynamoDB streams for future expansion
- Efficient querying patterns

### ✅ Cost Optimization
- Pay-per-request billing (no idle costs)
- Right-sized Lambda functions
- Minimal data storage
- CloudWatch log retention policies

### ✅ Maintainability
- Infrastructure as Code (SAM)
- Clear resource naming
- Comprehensive tagging
- Documentation

---

## Future Enhancements

### Potential Additions

1. **Authentication**
   - API Gateway API keys
   - Cognito user pools
   - Custom authorizers

2. **Rate Limiting**
   - Per-user quotas
   - Throttling policies
   - Budget alerts

3. **Caching**
   - ElastiCache for frequent queries
   - DynamoDB DAX for reads
   - CloudFront for API responses

4. **Analytics**
   - DynamoDB Streams → Lambda → Analytics
   - QuickSight dashboards
   - Cost trend predictions

5. **Multi-region**
   - Global tables for DynamoDB
   - Route53 for failover
   - Cross-region replication

---

## Comparison: Before vs. After

| Aspect | Basic Architecture | Modular Architecture |
|--------|-------------------|---------------------|
| IAM Roles | Inline policies | Separate dedicated roles |
| Function Naming | Generic | Descriptive with purpose |
| Security | Combined permissions | Separated read/write |
| Auditability | Limited | Full separation of duties |
| Maintainability | Lower | Higher |
| Compliance | Basic | Production-ready |
| Resource Count | 3 | 6 |

---

## Deployment Checklist

- [ ] Review IAM permissions
- [ ] Set Anthropic API key
- [ ] Configure AWS CLI
- [ ] Run `sam build`
- [ ] Run `sam deploy --guided`
- [ ] Test POST /generate-docs
- [ ] Test GET /costs
- [ ] Test GET /costs/summary
- [ ] Monitor CloudWatch logs
- [ ] Set up cost alerts
- [ ] Review security groups
- [ ] Document API endpoints

---

## Troubleshooting

### Lambda Execution Errors

**Check:** CloudWatch Logs
```bash
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --tail
sam logs -n GetCostsFunction --tail
```

### IAM Permission Errors

**Symptom:** "Access Denied" in logs

**Check:**
1. Role exists: `CostTrackingFunctionRole`, `GetCostsFunctionRole`
2. Policies attached correctly
3. Trust relationship allows Lambda

### DynamoDB Errors

**Symptom:** "Table not found"

**Check:**
1. Table created: `aws dynamodb describe-table --table-name CodeDocCostTracking`
2. Environment variable set correctly
3. Region matches

---

## Summary

This modular architecture provides:
- ✅ **Better Security** through separated IAM roles
- ✅ **Improved Maintainability** with clear resource organization
- ✅ **Production Ready** compliance and auditability
- ✅ **Scalable Design** that can grow with needs
- ✅ **Cost Effective** with pay-per-use pricing

The separation of concerns makes the system easier to understand, modify, and secure while following AWS best practices.
