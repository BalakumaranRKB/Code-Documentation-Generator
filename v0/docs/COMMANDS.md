# AWS SAM Commands Reference

Quick reference for all SAM commands you'll need for this project.

## Initial Setup

### Install AWS SAM CLI
```bash
# macOS
brew install aws-sam-cli

# Windows (download MSI installer from)
https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html

# Linux
pip install aws-sam-cli
```

### Configure AWS Credentials
```bash
aws configure
# Enter: Access Key ID, Secret Access Key, Region, Output format
```

### Verify Installation
```bash
sam --version
aws --version
```

---

## Build & Deploy

### Build the Application
```bash
# Build all functions and dependencies
sam build

# Build with debug output
sam build --debug

# Build specific function
sam build CodeDocGeneratorFunctionWithDynamoDB
```

### Deploy Commands

#### First Time Deployment (Guided)
```bash
sam deploy --guided

# This will prompt you for:
# - Stack name: code-doc-generator
# - AWS Region: us-east-1
# - Parameter AnthropicApiKey: <your-key>
# - Confirm changes: Y
# - Allow IAM role creation: Y
# - Save config: Y
```

#### Subsequent Deployments
```bash
# Use saved config
sam deploy

# Deploy to different region
sam deploy --region us-west-2

# Deploy with parameter override
sam deploy --parameter-overrides AnthropicApiKey=sk-ant-xxxxx
```

#### Deploy with Specific Profile
```bash
sam deploy --profile my-aws-profile
```

---

## Local Testing

### Start Local API
```bash
# Start API Gateway locally
sam local start-api --env-vars env.json

# Access at: http://localhost:3000
```

### Invoke Function Locally
```bash
# Invoke with event file
sam local invoke CodeDocGeneratorFunctionWithDynamoDB \
  --event events/sample_request.json \
  --env-vars env.json

# Invoke GetCosts function
sam local invoke GetCostsFunction \
  --event test_get_costs_event.json \
  --env-vars env.json
```

### Generate Sample Events
```bash
# Generate API Gateway event
sam local generate-event apigateway aws-proxy > event.json
```

---

## Logs & Monitoring

### Tail Logs in Real-Time
```bash
# Tail doc generator logs
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --stack-name code-doc-generator --tail

# Tail get costs logs
sam logs -n GetCostsFunction --stack-name code-doc-generator --tail

# With filter pattern
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --filter "ERROR"
```

### Fetch Historical Logs
```bash
# Last 10 minutes
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --stack-name code-doc-generator -s '10min ago'

# Specific time range
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --stack-name code-doc-generator \
  -s '2025-01-03T10:00:00' -e '2025-01-03T11:00:00'
```

---

## Validation & Testing

### Validate Template
```bash
# Validate SAM template
sam validate

# Validate with lint
sam validate --lint
```

### List Resources
```bash
# List all stack resources
sam list resources --stack-name code-doc-generator

# List endpoints
sam list endpoints --stack-name code-doc-generator
```

---

## Stack Management

### View Stack Information
```bash
# Describe stack
aws cloudformation describe-stacks --stack-name code-doc-generator

# Get stack outputs
aws cloudformation describe-stacks --stack-name code-doc-generator \
  --query 'Stacks[0].Outputs'
```

### Update Stack
```bash
# Update after code changes
sam build
sam deploy
```

### Delete Stack
```bash
# Delete entire stack and resources
sam delete --stack-name code-doc-generator

# Delete without confirmation
sam delete --stack-name code-doc-generator --no-prompts
```

---

## Environment & Parameters

### Using Environment Files
```bash
# Create env.json
cat > env.json << EOF
{
  "CodeDocGeneratorFunctionWithDynamoDB": {
    "ANTHROPIC_API_KEY": "your-key",
    "COST_TRACKING_TABLE": "CodeDocCostTracking"
  },
  "GetCostsFunction": {
    "COST_TRACKING_TABLE": "CodeDocCostTracking"
  }
}
EOF

# Use with local commands
sam local invoke -e event.json --env-vars env.json
sam local start-api --env-vars env.json
```

### Parameter Overrides
```bash
# Override parameters during deploy
sam deploy --parameter-overrides \
  AnthropicApiKey=sk-ant-xxxxx

# Multiple parameters
sam deploy --parameter-overrides \
  AnthropicApiKey=sk-ant-xxxxx \
  Environment=prod
```

---

## Debugging

### Debug Locally with Breakpoints
```bash
# Start debug session
sam local start-api --debug-port 5858 --env-vars env.json

# For specific function
sam local invoke CodeDocGeneratorFunctionWithDynamoDB \
  -d 5858 \
  --event events/sample_request.json \
  --env-vars env.json
```

### View Template Metadata
```bash
# Show processed template
sam build
cat .aws-sam/build/template.yaml
```

---

## Package & Publish

### Package Application
```bash
# Create deployment package
sam package \
  --output-template-file packaged.yaml \
  --s3-bucket my-sam-artifacts-bucket
```

### Deploy Packaged Application
```bash
sam deploy \
  --template-file packaged.yaml \
  --stack-name code-doc-generator \
  --capabilities CAPABILITY_IAM
```

---

## Cost Estimation

### Estimate Costs (Requires AWS Account)
```bash
# Get stack resources and their costs
aws cloudformation describe-stack-resources \
  --stack-name code-doc-generator

# View billing dashboard
aws ce get-cost-and-usage \
  --time-period Start=2025-01-01,End=2025-01-31 \
  --granularity MONTHLY \
  --metrics UnblendedCost
```

---

## Troubleshooting Commands

### Check Build Issues
```bash
# Verbose build
sam build --debug

# Skip pull image
sam build --skip-pull-image

# Use container
sam build --use-container
```

### Check Deploy Issues
```bash
# Dry run
sam deploy --no-execute-changeset

# View changeset
aws cloudformation describe-change-set \
  --stack-name code-doc-generator \
  --change-set-name <changeset-name>
```

### Check Function Configuration
```bash
# Get function info
aws lambda get-function-configuration \
  --function-name code-doc-generator-CodeDocGeneratorFunctionWithDynamoDB-xxxxx
```

### Check DynamoDB Table
```bash
# Describe table
aws dynamodb describe-table --table-name CodeDocCostTracking

# Scan table (view data)
aws dynamodb scan --table-name CodeDocCostTracking --max-items 10
```

### Check IAM Roles
```bash
# List roles
aws iam list-roles | grep CostTracking

# Get role details
aws iam get-role --role-name code-doc-generator-CostTrackingFunctionRole-xxxxx

# Get role policies
aws iam list-role-policies --role-name code-doc-generator-CostTrackingFunctionRole-xxxxx
```

---

## API Testing Commands

### Using curl

#### Generate Documentation
```bash
curl -X POST https://your-api-id.execute-api.us-east-1.amazonaws.com/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d '{
    "code": "def hello():\n    return \"Hello, World!\""
  }'
```

#### Get All Costs
```bash
curl https://your-api-id.execute-api.us-east-1.amazonaws.com/prod/costs
```

#### Get Cost Summary
```bash
curl https://your-api-id.execute-api.us-east-1.amazonaws.com/prod/costs/summary
```

### Using AWS CLI to Invoke Lambda Directly
```bash
# Invoke doc generator
aws lambda invoke \
  --function-name code-doc-generator-CodeDocGeneratorFunctionWithDynamoDB-xxxxx \
  --payload '{"body": "{\"code\": \"def test(): pass\"}"}' \
  response.json

# Invoke get costs
aws lambda invoke \
  --function-name code-doc-generator-GetCostsFunction-xxxxx \
  --payload '{"path": "/costs", "httpMethod": "GET"}' \
  response.json
```

---

## Useful Aliases

Add to your `.bashrc` or `.zshrc`:

```bash
# SAM shortcuts
alias sam-build='sam build'
alias sam-deploy='sam deploy'
alias sam-delete='sam delete --stack-name code-doc-generator --no-prompts'
alias sam-logs-doc='sam logs -n CodeDocGeneratorFunctionWithDynamoDB --stack-name code-doc-generator --tail'
alias sam-logs-cost='sam logs -n GetCostsFunction --stack-name code-doc-generator --tail'
alias sam-local='sam local start-api --env-vars env.json'
alias sam-validate='sam validate --lint'

# Quick deploy
alias deploy-doc='sam build && sam deploy'

# Stack info
alias stack-info='aws cloudformation describe-stacks --stack-name code-doc-generator --query "Stacks[0].Outputs"'
```

---

## CI/CD Integration

### GitHub Actions Example
```yaml
name: Deploy SAM Application
on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: aws-actions/setup-sam@v1
      - uses: aws-actions/configure-aws-credentials@v1
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      - run: sam build
      - run: sam deploy --no-confirm-changeset --no-fail-on-empty-changeset
```

---

## Quick Reference Table

| Task | Command |
|------|---------|
| Build | `sam build` |
| Deploy (first time) | `sam deploy --guided` |
| Deploy (after) | `sam deploy` |
| Validate | `sam validate` |
| Local API | `sam local start-api --env-vars env.json` |
| Tail logs | `sam logs -n FunctionName --tail` |
| Delete stack | `sam delete` |
| List resources | `sam list resources` |
| Get endpoints | `sam list endpoints` |

---

## Common Workflows

### Development Workflow
```bash
# 1. Make code changes
vim src/app.py

# 2. Test locally
sam local start-api --env-vars env.json
# Test at http://localhost:3000

# 3. Build
sam build

# 4. Deploy
sam deploy
```

### Debugging Workflow
```bash
# 1. View recent logs
sam logs -n CodeDocGeneratorFunctionWithDynamoDB --tail

# 2. Test locally with event
sam local invoke -e events/sample_request.json --env-vars env.json

# 3. Check DynamoDB
aws dynamodb scan --table-name CodeDocCostTracking

# 4. Check IAM permissions
aws iam get-role-policy --role-name <role-name> --policy-name <policy-name>
```

### Cleanup Workflow
```bash
# 1. Delete stack
sam delete --stack-name code-doc-generator

# 2. Verify deletion
aws cloudformation list-stacks | grep code-doc-generator

# 3. Clean local artifacts
rm -rf .aws-sam
```

---

## Pro Tips

1. **Always validate before deploy**
   ```bash
   sam validate && sam build && sam deploy
   ```

2. **Use --debug for troubleshooting**
   ```bash
   sam build --debug
   sam deploy --debug
   ```

3. **Save deployment configs**
   ```bash
   # Config is saved in samconfig.toml after first deploy
   # Just run: sam deploy
   ```

4. **Monitor costs regularly**
   ```bash
   aws ce get-cost-and-usage --time-period Start=2025-01-01,End=2025-01-31 --granularity DAILY --metrics UnblendedCost
   ```

5. **Use parameter overrides for different environments**
   ```bash
   sam deploy --parameter-overrides Environment=prod
   sam deploy --parameter-overrides Environment=dev
   ```
