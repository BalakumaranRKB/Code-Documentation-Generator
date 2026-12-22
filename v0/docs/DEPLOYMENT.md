# Complete Deployment Guide

This guide provides detailed step-by-step instructions for deploying the Intelligent Code Documentation Generator to AWS.

## 📋 Table of Contents

1. [Pre-Deployment Checklist](#pre-deployment-checklist)
2. [Step-by-Step Deployment](#step-by-step-deployment)
3. [Post-Deployment Verification](#post-deployment-verification)
4. [Deployment Scenarios](#deployment-scenarios)
5. [Troubleshooting](#troubleshooting)

---

## Pre-Deployment Checklist

### ✅ Accounts & Access

- [ ] AWS Account with admin/PowerUser permissions
- [ ] Anthropic account with API access
- [ ] Anthropic API key ready

### ✅ Software Installed

- [ ] AWS CLI (version 2.x)
- [ ] AWS SAM CLI (version 1.x)
- [ ] Python 3.11 or later
- [ ] Git (optional, for version control)
- [ ] Docker Desktop (optional, for local testing)

### ✅ Configuration Files

- [ ] `env.json` updated with your Anthropic API key
- [ ] AWS CLI configured (`aws configure` completed)
- [ ] Project files present in working directory

### ✅ Knowledge Requirements

- [ ] Basic command line usage
- [ ] Understanding of AWS services (helpful but not required)
- [ ] API concepts (REST, JSON)

---

## Step-by-Step Deployment

### Phase 1: Environment Setup (10 minutes)

#### Step 1.1: Verify AWS CLI Installation

```bash
# Check AWS CLI version
aws --version
# Should show: aws-cli/2.x.x

# Verify AWS credentials are configured
aws sts get-caller-identity
# Should show your AWS account ID and user info
```

**If not configured:**
```bash
aws configure
# Enter:
# - AWS Access Key ID
# - AWS Secret Access Key
# - Default region (e.g., us-east-1)
# - Default output format (json)
```

#### Step 1.2: Verify SAM CLI Installation

```bash
# Check SAM CLI version
sam --version
# Should show: SAM CLI, version 1.x.x

# Test SAM
sam --help
```

**If not installed:**
- Windows: Download MSI from AWS docs
- macOS: `brew install aws-sam-cli`
- Linux: Use pip or package manager

#### Step 1.3: Get Anthropic API Key

1. Go to https://console.anthropic.com/
2. Sign up or log in
3. Navigate to API Keys section
4. Create a new API key
5. **Copy and save it** (shown only once!)

#### Step 1.4: Update Configuration

Edit `env.json`:
```json
{
  "CodeDocGeneratorFunctionWithDynamoDB": {
    "ANTHROPIC_API_KEY": "sk-ant-your-actual-key-here",
    "COST_TRACKING_TABLE": "CodeDocCostTracking"
  },
  "GetCostsFunction": {
    "COST_TRACKING_TABLE": "CodeDocCostTracking"
  }
}
```

**Important:** Replace `sk-ant-your-actual-key-here` with your real API key!

---

### Phase 2: Build the Application (2-5 minutes)

#### Step 2.1: Navigate to Project Directory

```bash
cd E:\AI_in_Production_FoAIs\28th_December_2025\code_doc_gen
```

#### Step 2.2: Validate SAM Template

```bash
# Validate template syntax
sam validate

# Expected output:
# template.yaml is a valid SAM Template
```

**If validation fails:**
- Check template.yaml syntax
- Ensure all required fields are present
- Review error messages for specific issues

#### Step 2.3: Build the Application

```bash
sam build

# This will:
# 1. Download Python dependencies
# 2. Package Lambda functions
# 3. Prepare deployment artifacts
```

**Expected output:**
```
Build Succeeded

Built Artifacts  : .aws-sam/build
Built Template   : .aws-sam/build/template.yaml

Commands you can use next
=========================
[*] Validate SAM template: sam validate
[*] Invoke Function: sam local invoke
[*] Test Function in the Cloud: sam sync --stack-name {{stack-name}} --watch
[*] Deploy: sam deploy --guided
```

**If build fails:**
- Check internet connection (downloads dependencies)
- Verify Python is installed
- Review error messages
- Try: `sam build --use-container`

---

### Phase 3: First-Time Deployment (5-10 minutes)

#### Step 3.1: Start Guided Deployment

```bash
sam deploy --guided
```

#### Step 3.2: Answer Deployment Prompts

You'll be asked a series of questions:

**1. Stack Name**
```
Setting default arguments for 'sam deploy'
=========================================
Stack Name [sam-app]: code-doc-generator
```
**→ Enter:** `code-doc-generator` (or your preferred name)

**2. AWS Region**
```
AWS Region [us-east-1]:
```
**→ Enter:** `us-east-1` (or your preferred region)
**Regions to consider:**
- `us-east-1` - Usually cheapest, N. Virginia
- `us-west-2` - Oregon
- `eu-west-1` - Ireland
- `ap-southeast-1` - Singapore

**3. Anthropic API Key Parameter**
```
Parameter AnthropicApiKey []:
```
**→ Enter:** Your Anthropic API key (e.g., `sk-ant-xxxxx`)
**Note:** This won't be shown on screen (NoEcho: true)

**4. Confirm Changes**
```
#Shows you resources changes to be deployed and require a 'Y' to initiate deploy
Confirm changes before deploy [y/N]:
```
**→ Enter:** `y`

**5. Allow IAM Role Creation**
```
#SAM needs permission to be able to create roles to connect to the resources in your template
Allow SAM CLI IAM role creation [Y/n]:
```
**→ Enter:** `Y`

**6. Disable Rollback**
```
#Preserves the state of previously provisioned resources when an operation fails
Disable rollback [y/N]:
```
**→ Enter:** `N` (keep default)

**7. Save Configuration**
```
Save arguments to configuration file [Y/n]:
```
**→ Enter:** `Y`

**8. Configuration File Name**
```
SAM configuration file [samconfig.toml]:
```
**→ Enter:** (press Enter for default)

**9. Configuration Environment**
```
SAM configuration environment [default]:
```
**→ Enter:** (press Enter for default)

#### Step 3.3: Monitor Deployment

SAM will now:
1. Create a CloudFormation changeset
2. Show you what will be created
3. Wait for your confirmation

**You'll see:**
```
Previewing CloudFormation changeset before deployment
======================================================
Deploy this changeset? [y/N]:
```
**→ Enter:** `y`

**Deployment Progress:**
```
CloudFormation stack changeset
-----------------------------------------------------------------------------------------------------------------
Operation                           LogicalResourceId                    ResourceType
-----------------------------------------------------------------------------------------------------------------
+ Add                              CostTrackingFunctionRole              AWS::IAM::Role
+ Add                              CostTrackingTable                     AWS::DynamoDB::Table
+ Add                              CodeDocGeneratorFunctionWithDynamoDB  AWS::Lambda::Function
+ Add                              GetCostsFunctionRole                  AWS::IAM::Role
+ Add                              GetCostsFunction                      AWS::Lambda::Function
+ Add                              CodeDocApi                            AWS::ApiGateway::RestApi
-----------------------------------------------------------------------------------------------------------------
```

**Wait for completion** (5-10 minutes)

#### Step 3.4: Deployment Complete!

**Success output:**
```
Successfully created/updated stack - code-doc-generator in us-east-1
```

**Outputs section shows:**
```
-----------------------------------------------------------------------------------------------------------------
Outputs
-----------------------------------------------------------------------------------------------------------------
Key                     CodeDocApiUrl
Description             API Gateway endpoint URL for Code Documentation Generator
Value                   https://abc123.execute-api.us-east-1.amazonaws.com/prod/generate-docs

Key                     GetCostsApiUrl
Description             API Gateway endpoint URL for retrieving costs
Value                   https://abc123.execute-api.us-east-1.amazonaws.com/prod/costs

Key                     GetCostsSummaryApiUrl
Description             API Gateway endpoint URL for cost summary
Value                   https://abc123.execute-api.us-east-1.amazonaws.com/prod/costs/summary

Key                     CostTrackingTableName
Description             DynamoDB Table Name for Cost Tracking
Value                   CodeDocCostTracking
-----------------------------------------------------------------------------------------------------------------
```

**📝 IMPORTANT: Save these URLs!** You'll need them to test your API.

---

### Phase 4: Post-Deployment Verification (5 minutes)

#### Step 4.1: Verify CloudFormation Stack

```bash
# Check stack status
aws cloudformation describe-stacks \
  --stack-name code-doc-generator \
  --query 'Stacks[0].StackStatus'

# Should return: "CREATE_COMPLETE"
```

#### Step 4.2: Verify Lambda Functions

```bash
# List Lambda functions
aws lambda list-functions \
  --query 'Functions[?contains(FunctionName, `code-doc-generator`)].FunctionName'

# Should show both functions:
# - code-doc-generator-CodeDocGeneratorFunctionWithDynamoDB-xxxxx
# - code-doc-generator-GetCostsFunction-xxxxx
```

#### Step 4.3: Verify DynamoDB Table

```bash
# Check table status
aws dynamodb describe-table \
  --table-name CodeDocCostTracking \
  --query 'Table.TableStatus'

# Should return: "ACTIVE"
```

#### Step 4.4: Verify API Gateway

```bash
# List SAM endpoints
sam list endpoints --stack-name code-doc-generator
```

---

### Phase 5: Test the Deployment (5 minutes)

#### Step 5.1: Test Documentation Generation

```bash
# Using the test script
python tests/test_deployed.py https://your-api-url/prod/generate-docs
```

**Expected output:**
```
================================================================================
Testing Deployed Code Documentation Generator API
================================================================================
API URL: https://abc123.execute-api.us-east-1.amazonaws.com/prod/generate-docs

Sending request with 850 characters of Python code...

✓ SUCCESS!

================================================================================
GENERATED DOCUMENTATION
================================================================================
[Documentation content...]

================================================================================
COST TRACKING
================================================================================
Model: claude-sonnet-4-20250514
Input Tokens: 1,523
Output Tokens: 842
Input Cost: $0.004569
Output Cost: $0.012630
Total Cost: $0.017199
Timestamp: 2025-01-03T10:30:45.123456
```

#### Step 5.2: Test Cost Tracking

```bash
# Using the cost test script
python tests/test_costs.py https://your-api-url/prod/generate-docs
```

**Expected output:**
```
================================================================================
Testing Cost Tracking Endpoints
================================================================================

[Test 1] Getting all cost records...
URL: https://abc123.execute-api.us-east-1.amazonaws.com/prod/costs

✓ SUCCESS!

Total records: 1

Recent requests:
--------------------------------------------------------------------------------
1. Request ID: 550e8400-e29b-41d4-a716-446655440000
   Timestamp: 2025-01-03T10:30:45.123456
   Input Tokens: 1,523
   Output Tokens: 842
   Total Cost: $0.017199
   Code Length: 850 characters

[Test 2] Getting cost summary...

✓ SUCCESS!

================================================================================
COST SUMMARY
================================================================================

Total Requests: 1
Total Cost: $0.017199
Total Input Tokens: 1,523
Total Output Tokens: 842

Average Cost per Request: $0.017199
Average Input Tokens: 1523.00
Average Output Tokens: 842.00

First Request: 2025-01-03T10:30:45.123456
Last Request: 2025-01-03T10:30:45.123456
```

#### Step 5.3: Manual API Test (Optional)

```bash
# Test with curl
curl -X POST https://your-api-url/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d '{
    "code": "def hello():\n    return \"Hello, World!\""
  }'
```

---

## Deployment Scenarios

### Scenario 1: Update After Code Changes

```bash
# 1. Make your changes to src/app.py or src/get_costs.py

# 2. Rebuild
sam build

# 3. Deploy (uses saved config from samconfig.toml)
sam deploy

# No prompts needed - uses previous answers!
```

### Scenario 2: Deploy to Different Region

```bash
# Deploy to different region
sam deploy --region eu-west-1 --guided

# Follow prompts for new region
```

### Scenario 3: Deploy to Multiple Environments

```bash
# Development
sam deploy \
  --stack-name code-doc-generator-dev \
  --parameter-overrides Environment=dev

# Production
sam deploy \
  --stack-name code-doc-generator-prod \
  --parameter-overrides Environment=prod
```

### Scenario 4: Update Only Configuration

```bash
# Update just the API key
sam deploy \
  --parameter-overrides AnthropicApiKey=sk-ant-new-key
```

---

## Troubleshooting

### Issue: "Invalid API Key" in Anthropic API calls

**Symptoms:**
- 401 errors in Lambda logs
- "Invalid API key" error messages

**Solution:**
1. Verify API key is correct
2. Check it's not expired
3. Redeploy with correct key:
   ```bash
   sam deploy --parameter-overrides AnthropicApiKey=correct-key
   ```

### Issue: DynamoDB "Table not found"

**Symptoms:**
- Errors mentioning DynamoDB in logs
- Cost tracking doesn't work

**Solution:**
1. Check table exists:
   ```bash
   aws dynamodb describe-table --table-name CodeDocCostTracking
   ```
2. If missing, redeploy stack
3. Check environment variable is set correctly

### Issue: IAM Permission Denied

**Symptoms:**
- "Access Denied" in Lambda logs
- Functions can't access DynamoDB

**Solution:**
1. Check IAM roles exist
2. Verify policies are attached
3. Redeploy if needed:
   ```bash
   sam deploy --guided
   ```

### Issue: Lambda Timeout

**Symptoms:**
- 504 Gateway Timeout errors
- Requests take >300 seconds

**Solution:**
1. Increase timeout in template.yaml:
   ```yaml
   Globals:
     Function:
       Timeout: 600  # Increase to 10 minutes
   ```
2. Redeploy:
   ```bash
   sam build && sam deploy
   ```

### Issue: Build Fails

**Symptoms:**
- `sam build` returns errors
- Dependencies not downloading

**Solutions:**
1. **Check internet connection**
2. **Try with container:**
   ```bash
   sam build --use-container
   ```
3. **Clear cache:**
   ```bash
   rm -rf .aws-sam
   sam build
   ```

### Issue: Deploy Fails - Rollback

**Symptoms:**
- Stack shows ROLLBACK_COMPLETE
- Resources not created

**Solutions:**
1. **Check CloudFormation events:**
   ```bash
   aws cloudformation describe-stack-events \
     --stack-name code-doc-generator \
     --max-items 20
   ```
2. **Delete and retry:**
   ```bash
   sam delete
   sam deploy --guided
   ```

---

## Post-Deployment Best Practices

### 1. Set Up Cost Alerts

```bash
# Create budget alert
aws budgets create-budget \
  --account-id YOUR_ACCOUNT_ID \
  --budget file://budget.json
```

### 2. Enable CloudWatch Alarms

Monitor Lambda errors:
```bash
aws cloudwatch put-metric-alarm \
  --alarm-name doc-gen-errors \
  --alarm-description "Alert on Lambda errors" \
  --metric-name Errors \
  --namespace AWS/Lambda \
  --statistic Sum \
  --period 300 \
  --evaluation-periods 1 \
  --threshold 5
```

### 3. Review Security

- [ ] API Gateway has authentication (for production)
- [ ] API key stored securely
- [ ] IAM roles follow least privilege
- [ ] CloudTrail enabled for audit

### 4. Document Your Deployment

Save these details:
- [ ] API Gateway URLs
- [ ] Stack name
- [ ] Region deployed
- [ ] Deployment date
- [ ] Configuration used

---

## Cleanup / Deletion

### To Delete Everything

```bash
# Delete the entire stack
sam delete --stack-name code-doc-generator

# Confirm deletion when prompted
```

**This will delete:**
- All Lambda functions
- DynamoDB table (and all data)
- API Gateway
- IAM roles
- CloudWatch logs

**Note:** This action cannot be undone!

---

## Next Steps After Deployment

1. ✅ **Test all endpoints** thoroughly
2. ✅ **Set up monitoring** and alerts
3. ✅ **Configure authentication** (for production)
4. ✅ **Document API endpoints** for your team
5. ✅ **Monitor costs** regularly
6. ✅ **Plan for scaling** if needed

---

## Summary Checklist

### Pre-Deployment
- [ ] AWS CLI installed and configured
- [ ] SAM CLI installed
- [ ] Anthropic API key obtained
- [ ] env.json updated
- [ ] Project files ready

### Deployment
- [ ] `sam validate` passed
- [ ] `sam build` successful
- [ ] `sam deploy --guided` completed
- [ ] Stack shows CREATE_COMPLETE

### Verification
- [ ] Lambda functions exist
- [ ] DynamoDB table active
- [ ] API endpoints accessible
- [ ] Documentation generation works
- [ ] Cost tracking works
- [ ] Cost summary works

### Post-Deployment
- [ ] API URLs saved
- [ ] Cost alerts configured
- [ ] Monitoring enabled
- [ ] Documentation updated
- [ ] Team notified

---

**Congratulations! 🎉** You've successfully deployed the Code Documentation Generator!

For more information:
- **Full docs**: [README.md](../README.md)
- **Architecture**: [ARCHITECTURE.md](ARCHITECTURE.md)
- **Commands**: [COMMANDS.md](COMMANDS.md)
