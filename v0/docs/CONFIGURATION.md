# Configuration Guide

## Environment Variables

### Local Testing (env.json)
```json
{
  "CodeDocGeneratorFunction": {
    "ANTHROPIC_API_KEY": "your-api-key-here"
  }
}
```

### Production (SAM Parameters)
Set during `sam deploy --guided`:
- Parameter: `AnthropicApiKey`
- Value: Your Anthropic API key
- Stored in: AWS Systems Manager Parameter Store (encrypted)

## Lambda Configuration

### Memory and Timeout
Located in `template.yaml` under `Globals.Function`:

```yaml
Globals:
  Function:
    Timeout: 300        # 5 minutes (adjust based on needs)
    MemorySize: 512     # 512 MB (more memory = faster execution)
    Runtime: python3.11
```

**Recommendations:**
- Small code files (<500 lines): 256-512 MB, 60-120 seconds
- Medium code files (500-2000 lines): 512-1024 MB, 120-300 seconds
- Large code files (>2000 lines): 1024-2048 MB, 300-600 seconds

### Cost Impact
- More memory = higher cost per execution
- Longer timeout = potential for higher costs if requests hang
- Balance based on your typical usage

## API Gateway Configuration

### CORS Settings
```yaml
Cors:
  AllowMethods: "'POST, OPTIONS'"
  AllowHeaders: "'Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token'"
  AllowOrigin: "'*'"
```

**For Production:**
- Change `AllowOrigin` from `'*'` to your specific domain
- Example: `'https://yourdomain.com'`

### Rate Limiting
Add to `template.yaml` under API configuration:
```yaml
CodeDocApi:
  Type: AWS::Serverless::Api
  Properties:
    StageName: prod
    MethodSettings:
      - ResourcePath: "/*"
        HttpMethod: "*"
        ThrottlingBurstLimit: 100
        ThrottlingRateLimit: 50
```

## Claude API Configuration

### Model Selection
Located in `src/app.py`:
```python
model="claude-sonnet-4-20250514"
```

**Available Models:**
- `claude-sonnet-4-20250514` - Current (recommended for balance)
- `claude-opus-4-20250514` - More powerful but more expensive
- `claude-haiku-4-20250514` - Faster and cheaper but less capable

### Token Limits
```python
max_tokens=4096  # Maximum output tokens
```

**Adjust based on needs:**
- Short docs: 1024-2048 tokens
- Standard docs: 2048-4096 tokens
- Comprehensive docs: 4096-8192 tokens

**Cost Impact:** Higher max_tokens increases potential costs

### Pricing Configuration
Located in `src/app.py`:
```python
INPUT_TOKEN_PRICE = 3.00   # $3 per million input tokens
OUTPUT_TOKEN_PRICE = 15.00 # $15 per million output tokens
```

**Keep Updated:** Check https://www.anthropic.com/pricing for current rates

## AWS Region Selection

### During Deployment
Choose region based on:
- **Latency**: Closest to your users
- **Cost**: Pricing varies by region
- **Compliance**: Data residency requirements

**Popular Regions:**
- `us-east-1` - US East (N. Virginia) - Usually cheapest
- `us-west-2` - US West (Oregon)
- `eu-west-1` - EU (Ireland)
- `ap-southeast-1` - Asia Pacific (Singapore)

## Security Best Practices

### API Key Management

**❌ Bad:**
```yaml
Environment:
  Variables:
    ANTHROPIC_API_KEY: "sk-ant-xxxxx"  # Hardcoded - NEVER DO THIS
```

**✅ Good (Current):**
```yaml
Environment:
  Variables:
    ANTHROPIC_API_KEY: !Ref AnthropicApiKey  # Parameter reference
```

**✅ Better (Production):**
Use AWS Secrets Manager:
```bash
# Store secret
aws secretsmanager create-secret \
  --name prod/anthropic/api-key \
  --secret-string "your-api-key"

# Update Lambda to retrieve from Secrets Manager
# (requires code changes and IAM permissions)
```

### API Authentication

Add API Key requirement to `template.yaml`:
```yaml
CodeDocApi:
  Type: AWS::Serverless::Api
  Properties:
    StageName: prod
    Auth:
      ApiKeyRequired: true
      UsagePlan:
        CreateUsagePlan: PER_API
        UsagePlanName: CodeDocUsagePlan
        Quota:
          Limit: 1000
          Period: MONTH
        Throttle:
          RateLimit: 10
          BurstLimit: 20
```

Then create and distribute API keys to users.

## Monitoring Configuration

### CloudWatch Logs
Automatically enabled. Configure retention:
```yaml
CodeDocGeneratorFunction:
  Type: AWS::Serverless::Function
  Properties:
    # ... other properties
    LoggingConfig:
      LogGroup: !Ref LogGroup

LogGroup:
  Type: AWS::Logs::LogGroup
  Properties:
    LogGroupName: /aws/lambda/code-doc-generator
    RetentionInDays: 7  # Adjust: 1, 3, 5, 7, 14, 30, 60, 90, etc.
```

### Cost Alerts
Set up AWS Budgets:
```bash
aws budgets create-budget \
  --account-id YOUR_ACCOUNT_ID \
  --budget file://budget.json \
  --notifications-with-subscribers file://notifications.json
```

## Performance Tuning

### Cold Start Optimization
1. **Provisioned Concurrency** (costs extra):
```yaml
CodeDocGeneratorFunction:
  Type: AWS::Serverless::Function
  Properties:
    # ... other properties
    ProvisionedConcurrencyConfig:
      ProvisionedConcurrentExecutions: 1
```

2. **Increase Memory** (faster execution):
```yaml
MemorySize: 1024  # Up from 512
```

### Timeout Management
Monitor actual execution time in CloudWatch and adjust:
```yaml
Timeout: 180  # Reduce if requests typically complete faster
```

## Development vs Production

### Development
```yaml
# template.dev.yaml
Globals:
  Function:
    Timeout: 600
    MemorySize: 512
    Runtime: python3.11
    Environment:
      Variables:
        LOG_LEVEL: DEBUG
```

### Production
```yaml
# template.prod.yaml
Globals:
  Function:
    Timeout: 300
    MemorySize: 1024
    Runtime: python3.11
    Environment:
      Variables:
        LOG_LEVEL: INFO
```

Deploy different configurations:
```bash
# Dev
sam deploy --template template.dev.yaml --stack-name code-doc-dev

# Prod
sam deploy --template template.prod.yaml --stack-name code-doc-prod
```

## Troubleshooting Configuration Issues

### Issue: Timeouts
→ Increase `Timeout` in template.yaml
→ Increase `max_tokens` limits
→ Add request timeout logging

### Issue: Memory Errors
→ Increase `MemorySize` in template.yaml
→ Monitor CloudWatch metrics

### Issue: Rate Limiting
→ Implement exponential backoff in code
→ Add queue system (SQS) for batch processing

### Issue: High Costs
→ Reduce `max_tokens`
→ Implement caching for similar requests
→ Use cheaper Claude model for simple code

## Recommended Production Setup

```yaml
Globals:
  Function:
    Timeout: 300
    MemorySize: 1024
    Runtime: python3.11

Parameters:
  Environment:
    Type: String
    Default: prod
    AllowedValues:
      - dev
      - staging
      - prod

Resources:
  CodeDocApi:
    Type: AWS::Serverless::Api
    Properties:
      StageName: !Ref Environment
      Auth:
        ApiKeyRequired: true
      MethodSettings:
        - ResourcePath: "/*"
          HttpMethod: "*"
          ThrottlingBurstLimit: 100
          ThrottlingRateLimit: 50
          LoggingLevel: INFO
          DataTraceEnabled: true
          MetricsEnabled: true
```

## Configuration Checklist

- [ ] API key stored securely
- [ ] Timeout set appropriately
- [ ] Memory configured for workload
- [ ] CORS configured correctly
- [ ] Rate limiting enabled
- [ ] CloudWatch logs retention set
- [ ] Cost alerts configured
- [ ] API authentication enabled (production)
- [ ] Region selected appropriately
- [ ] Monitoring and alarms set up
