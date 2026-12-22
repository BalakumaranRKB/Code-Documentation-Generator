# Quick Start Guide - Code Documentation Generator

## ⚡ 5-Minute Deployment

### Prerequisites Checklist
- [ ] AWS Account
- [ ] AWS CLI installed and configured (`aws configure`)
- [ ] AWS SAM CLI installed (`sam --version`)
- [ ] Anthropic API key from https://console.anthropic.com/

### Step 1: Set Your API Key (30 seconds)
Edit `env.json`:
```json
{
  "CodeDocGeneratorFunction": {
    "ANTHROPIC_API_KEY": "sk-ant-your-actual-key-here"
  }
}
```

### Step 2: Test Locally (2 minutes)
```bash
# Install dependencies
pip install anthropic

# Set environment variable
export ANTHROPIC_API_KEY="your-api-key"  # Linux/macOS
set ANTHROPIC_API_KEY=your-api-key       # Windows CMD

# Run local test
python tests/test_local.py
```

Expected output: Documentation for sample code + cost breakdown

### Step 3: Deploy to AWS (2 minutes)
```bash
# Build
sam build

# Deploy with guided setup
sam deploy --guided
```

Fill in the prompts:
1. Stack Name: `code-doc-generator`
2. Region: `us-east-1` (or your choice)
3. AnthropicApiKey: [paste your key]
4. Allow IAM role creation: `Y`
5. Save config: `Y`

### Step 4: Test Deployed API (30 seconds)
```bash
# Copy the API URL from deployment output
python tests/test_deployed.py https://YOUR-API-URL/prod/generate-docs
```

## 🎉 Done!

Your code documentation generator is now live!

## Quick Examples

### Example 1: Simple Function
```bash
curl -X POST https://YOUR-API-URL/prod/generate-docs \
  -H "Content-Type: application/json" \
  -d '{"code": "def add(a, b):\n    return a + b"}'
```

### Example 2: Using Sample File
```bash
python tests/test_deployed.py https://YOUR-API-URL/prod/generate-docs
```

## Cost Estimate
- Typical request: $0.01 - $0.05 USD
- 100 requests: ~$1-5 USD
- Monitor costs in AWS Cost Explorer

## Need Help?
- Check `../README.md` for full documentation
- View logs: `sam logs -n CodeDocGeneratorFunction --tail`
- Delete stack: `sam delete`

## Common Issues

**"Invalid API Key"**
→ Check your key in env.json or SAM parameters

**"Command not found: sam"**
→ Install SAM CLI: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html

**"Access Denied"**
→ Run `aws configure` and set credentials

**Timeout Error**
→ Increase timeout in template.yaml or check CloudWatch logs
