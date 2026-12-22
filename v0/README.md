# Intelligent Code Documentation Generator

An AWS Lambda-based service that generates comprehensive documentation for Python code using Claude API (Sonnet 4.5). Includes **persistent cost tracking** with DynamoDB and API endpoints to retrieve historical cost data.

## Features

- 🤖 Intelligent documentation generation using Claude Sonnet 4.5
- 💰 Automatic cost tracking with DynamoDB persistence
- 📊 Cost analytics with summary statistics and daily breakdowns
- 🔍 Query historical cost data via REST API
- 🚀 Serverless deployment with AWS SAM
- 🔄 RESTful API via API Gateway
- 🐍 Python code analysis and documentation
- 📈 Track usage trends over time

## Architecture

```
API Gateway
    ↓
    ├── POST /generate-docs → Lambda (Generate Docs) → Claude API
    │                              ↓
    │                         DynamoDB (Cost Tracking)
    │
    ├── GET /costs → Lambda (Get Costs) → DynamoDB
    │
    └── GET /costs/summary → Lambda (Get Summary) → DynamoDB
```

## What's New - DynamoDB Cost Tracking

The system now stores every API call's cost data in DynamoDB:
- **Persistent storage**: All cost data saved to DynamoDB table
- **Historical tracking**: Query past costs and usage patterns
- **Cost analytics**: Get summary statistics and daily breakdowns
- **Unique request IDs**: Track individual documentation generation requests

## Prerequisites

1. **AWS Account** with appropriate permissions
2. **AWS CLI** installed and configured
3. **AWS SAM CLI** installed
4. **Python 3.11** or later
5. **Anthropic API Key** (get from https://console.anthropic.com/)
6. **Docker** (for local testing with SAM)

### Installing Prerequisites

#### AWS CLI
```bash
# Windows (using MSI installer)
# Download from: https://aws.amazon.com/cli/

# macOS
brew install awscli

# Linux
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install
```

#### AWS SAM CLI
```bash
# Windows (using MSI installer)
# Download from: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html

# macOS
brew install aws-sam-cli

# Linux
pip install aws-sam-cli
```

#### Configure AWS CLI
```bash
aws configure
# Enter your AWS Access Key ID
# Enter your AWS Secret Access Key
# Enter your default region (e.g., us-east-1)
# Enter output format (json)
```

## Project Structure

```
code_doc_gen/
├── README.md                 # This file
├── template.yaml             # SAM template (with DynamoDB)
├── build.toml                # SAM deploy settings
├── env.json                  # Environment variables (local testing, git-ignored)
├── .gitignore
│
├── src/                      # Lambda source code (CodeUri in template.yaml)
│   ├── app.py                # Lambda function - Generate docs
│   ├── get_costs.py          # Lambda function - Retrieve costs
│   └── requirements.txt      # Lambda dependencies
│
├── tests/
│   ├── test_local.py         # Local testing script
│   ├── test_deployed.py      # Deployed API testing script
│   └── test_costs.py         # Test cost tracking endpoints
│
├── scripts/
│   ├── deploy.sh             # Linux/Mac deployment script
│   ├── deploy.bat            # Windows deployment script
│   ├── format_response.py    # Pretty-print an API response
│   └── save_as_markdown.py   # Save an API response as a .md file
│
├── events/
│   ├── sample_request.json   # Lambda event (for sam local invoke)
│   └── api_request.json      # Raw HTTP request body (for curl)
│
├── examples/
│   ├── sample_code.py        # Sample Python code for testing
│   └── response.json         # Sample API response
│
└── docs/                     # Guides - start at docs/INDEX.md
    ├── INDEX.md, START_HERE.md, QUICKSTART.md
    ├── ARCHITECTURE.md, DEPLOYMENT.md, CONFIGURATION.md, COMMANDS.md
    └── PROJECT_SUMMARY.md, FINAL_SUMMARY.md, UPDATES.md
```

## Setup

### 1. Clone/Navigate to Project
```bash
cd E:\AI_in_Production_FoAIs\28th_December_2025\code_doc_gen
```

### 2. Set Up Environment Variables

Edit `env.json` and replace with your actual API key:
```json
{
  "CodeDocGeneratorFunction": {
    "ANTHROPIC_API_KEY": "your-actual-anthropic-api-key"
  }
}
```

### 3. Install Dependencies (for local testing)
```bash
pip install -r src/requirements.txt
```

## Local Testing

### Method 1: Direct Python Script (Fastest)

```bash
# Set environment variable
export ANTHROPIC_API_KEY="your-api-key"  # Linux/macOS
set ANTHROPIC_API_KEY=your-api-key       # Windows CMD
$env:ANTHROPIC_API_KEY="your-api-key"    # Windows PowerShell

# Run test
python tests/test_local.py
```

### Method 2: SAM Local (Simulates AWS Environment)

```bash
# Build the SAM application
sam build

# Invoke function locally with sample event
sam local invoke CodeDocGeneratorFunction \
  --event events/sample_request.json \
  --env-vars env.json

# Or start local API
sam local start-api --env-vars env.json

# Then test with curl in another terminal
curl -X POST http://localhost:3000/generate-docs \
  -H "Content-Type: application/json" \
  -d @events/api_request.json
```

## Deployment to AWS

### Step 1: Build the Application
```bash
sam build
```

This command:
- Installs dependencies from `src/requirements.txt`
- Packages your Lambda functions
- Prepares for deployment

### Step 2: Deploy the Application

#### First-time deployment (guided):
```bash
sam deploy --guided
```

You will be prompted for:
- **Stack Name**: `code-doc-generator` (or your choice)
- **AWS Region**: `us-east-1` (or your preferred region)
- **Parameter AnthropicApiKey**: Your Anthropic API key
- **Confirm changes before deploy**: Y
- **Allow SAM CLI IAM role creation**: Y
- **Disable rollback**: N
- **Save arguments to configuration file**: Y
- **SAM configuration file**: `samconfig.toml`
- **SAM configuration environment**: `default`

#### Subsequent deployments:
```bash
sam deploy
```

### Step 3: Get API Endpoints

After deployment completes, look for the outputs:
```
Outputs
----------------------------------------------------------------------
Key                 CodeDocApiUrl
Description         API Gateway endpoint URL for Code Documentation Generator
Value               https://xxxxxxxxxx.execute-api.us-east-1.amazonaws.com/prod/generate-docs

Key                 GetCostsApiUrl
Description         API Gateway endpoint URL for retrieving costs
Value               https://xxxxxxxxxx.execute-api.us-east-1.amazonaws.com/prod/costs

Key                 GetCostsSummaryApiUrl
Description         API Gateway endpoint URL for cost summary
Value               https://xxxxxxxxxx.execute-api.us-east-1.amazonaws.com/prod/costs/summary
```

Save these URLs - you'll use them to call your API!

## Testing the Deployed API

### Test Documentation Generation
```bash
python tests/test_deployed.py https://your-api-url/prod/generate-docs
```

### Test Cost Tracking
```bash
python tests/test_costs.py https://your-api-url/prod/generate-docs
```

## API Reference

### 1. Generate Documentation

#### Endpoint
```
POST /generate-docs
```

#### Request Body
```json
{
  "code": "your-python-code-here"
}
```

#### Response (Success - 200)
```json
{
  "request_id": "550e8400-e29b-41d4-a716-446655440000",
  "documentation": "# Generated markdown documentation...",
  "cost_tracking": {
    "input_tokens": 1523,
    "output_tokens": 842,
    "input_cost_usd": 0.004569,
    "output_cost_usd": 0.01263,
    "total_cost_usd": 0.017199
  },
  "model": "claude-sonnet-4-20250514",
  "timestamp": "2025-01-03T10:30:45.123456"
}
```

**Note**: Cost data is automatically saved to DynamoDB!

### 2. Get All Cost Records

#### Endpoint
```
GET /costs
GET /costs?limit=50
```

#### Query Parameters
- `limit` (optional): Number of records to return (default: 100)

#### Response (Success - 200)
```json
{
  "success": true,
  "count": 25,
  "records": [
    {
      "request_id": "550e8400-e29b-41d4-a716-446655440000",
      "timestamp": "2025-01-03T10:30:45.123456",
      "input_tokens": 1523,
      "output_tokens": 842,
      "input_cost_usd": 0.004569,
      "output_cost_usd": 0.01263,
      "total_cost_usd": 0.017199,
      "code_length": 350,
      "model": "claude-sonnet-4-20250514"
    }
  ]
}
```

### 3. Get Cost Summary

#### Endpoint
```
GET /costs/summary
```

#### Response (Success - 200)
```json
{
  "success": true,
  "summary": {
    "total_requests": 150,
    "total_cost_usd": 2.456789,
    "total_input_tokens": 245000,
    "total_output_tokens": 125000,
    "average_cost_per_request": 0.016378,
    "average_input_tokens": 1633.33,
    "average_output_tokens": 833.33,
    "first_request": "2025-01-01T08:15:30.123456",
    "last_request": "2025-01-03T10:30:45.123456",
    "daily_breakdown": [
      {
        "date": "2025-01-03",
        "requests": 45,
        "total_cost_usd": 0.736923,
        "input_tokens": 73500,
        "output_tokens": 37500
      }
    ]
  }
}
```

## Cost Tracking Details

### What Gets Stored in DynamoDB

For each documentation generation request:
- **request_id**: Unique identifier
- **timestamp**: ISO format timestamp
- **input_tokens**: Tokens sent to Claude
- **output_tokens**: Tokens received from Claude
- **input_cost_usd**: Cost of input tokens
- **output_cost_usd**: Cost of output tokens
- **total_cost_usd**: Total cost
- **code_length**: Length of input code
- **model**: Claude model used

### Cost Tracking Benefits

1. **Historical Analysis**: Track costs over time
2. **Budget Planning**: Understand usage patterns
3. **Optimization**: Identify expensive requests
4. **Reporting**: Generate cost reports for stakeholders
5. **Monitoring**: Set up alerts based on usage

## Pricing

### Claude API Costs (Sonnet 4.5)
- **Input**: $3.00 per million tokens
- **Output**: $15.00 per million tokens
- **Typical request**: $0.01 - $0.05

### AWS Costs
- **Lambda**: $0.20 per million requests + $0.0000166667 per GB-second
- **API Gateway**: $3.50 per million requests
- **DynamoDB**: Pay-per-request pricing
  - Write: $1.25 per million write requests
  - Read: $0.25 per million read requests
  - Storage: $0.25 per GB-month
- **CloudWatch Logs**: ~$0.50 per GB stored

**Monthly estimate for 1000 requests**: ~$10-15 USD

## Monitoring and Logs

### View Lambda Logs
```bash
# Generate docs function
sam logs -n CodeDocGeneratorFunction --stack-name code-doc-generator --tail

# Get costs function
sam logs -n GetCostsFunction --stack-name code-doc-generator --tail
```

### View Logs in AWS Console
1. Go to AWS CloudWatch
2. Navigate to Log Groups
3. Find `/aws/lambda/code-doc-generator-*`
4. View log streams

### Query DynamoDB Directly
```bash
# Using AWS CLI
aws dynamodb scan --table-name CodeDocCostTracking --max-items 10
```

## Example Usage Scenarios

### Scenario 1: Generate Documentation
```bash
curl -X POST https://your-api-url/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d '{
    "code": "def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)"
  }'
```

### Scenario 2: Check Today's Costs
```bash
curl https://your-api-url/prod/costs/summary
```

### Scenario 3: Review Last 20 Requests
```bash
curl https://your-api-url/prod/costs?limit=20
```

## Updating the Application

1. Make changes to your code
2. Rebuild and deploy:
```bash
sam build
sam deploy
```

## Cleaning Up (Delete Resources)

To avoid ongoing AWS charges:

```bash
sam delete --stack-name code-doc-generator
```

**Note**: This will delete:
- Lambda functions
- API Gateway
- DynamoDB table (and all cost data)
- IAM roles
- CloudWatch logs

## Troubleshooting

### Issue: "Invalid API Key"
- Verify your Anthropic API key is correct
- Check it's properly set in env.json (local) or SAM parameters (deployed)

### Issue: Lambda Timeout
- Increase timeout in template.yaml (currently 300 seconds)
- Check CloudWatch logs for specific errors

### Issue: DynamoDB Access Denied
- Verify IAM permissions in template.yaml
- Check that COST_TRACKING_TABLE environment variable is set

### Issue: "Table Not Found"
- Ensure DynamoDB table was created during deployment
- Check CloudFormation stack status

### Issue: High DynamoDB Costs
- Review number of requests
- Consider using on-demand billing (already configured)
- Set up DynamoDB auto-scaling if needed

## Security Best Practices

1. **Never commit API keys** to version control
2. **Use AWS Secrets Manager** for production API keys
3. **Implement authentication** on API Gateway
4. **Set up rate limiting** to prevent abuse
5. **Monitor costs** regularly
6. **Use IAM roles** with least privilege
7. **Enable CloudTrail** for audit logging
8. **Encrypt DynamoDB data** at rest (enabled by default)

## Advanced Features

### Set Up Cost Alerts

Create a CloudWatch alarm for high costs:

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name HighDocGenCosts \
  --alarm-description "Alert when daily costs exceed $10" \
  --metric-name TotalCost \
  --namespace AWS/Lambda \
  --statistic Sum \
  --period 86400 \
  --evaluation-periods 1 \
  --threshold 10 \
  --comparison-operator GreaterThanThreshold
```

### Export Cost Data

```python
import boto3
import csv

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('CodeDocCostTracking')

response = table.scan()
items = response['Items']

with open('costs.csv', 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=items[0].keys())
    writer.writeheader()
    writer.writerows(items)
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

MIT License - feel free to use and modify as needed

## Version History

- **v2.0.0** - DynamoDB cost tracking
  - Added persistent cost storage
  - Added GET /costs endpoint
  - Added GET /costs/summary endpoint
  - Daily breakdown statistics
- **v1.0.0** - Initial release
  - Basic documentation generation
  - In-memory cost tracking
  - AWS SAM deployment
