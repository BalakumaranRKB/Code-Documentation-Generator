#!/bin/bash

# Deployment script for Code Documentation Generator

# Always run from the project root (one level above scripts/)
cd "$(dirname "$0")/.." || exit 1

echo "=========================================="
echo "Code Documentation Generator - Deployment"
echo "=========================================="
echo ""

# Check if SAM CLI is installed
if ! command -v sam &> /dev/null; then
    echo "❌ ERROR: AWS SAM CLI is not installed"
    echo "Please install it from: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html"
    exit 1
fi

# Check if AWS CLI is configured
if ! aws sts get-caller-identity &> /dev/null; then
    echo "❌ ERROR: AWS CLI is not configured"
    echo "Please run: aws configure"
    exit 1
fi

echo "✓ Prerequisites check passed"
echo ""

# Check if env.json has API key
if grep -q "your-anthropic-api-key-here" env.json; then
    echo "⚠️  WARNING: env.json still contains placeholder API key"
    echo "Please update env.json with your actual Anthropic API key"
    echo ""
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo "Step 1: Building SAM application..."
sam build

if [ $? -ne 0 ]; then
    echo "❌ Build failed"
    exit 1
fi

echo "✓ Build successful"
echo ""

echo "Step 2: Deploying to AWS..."
echo ""

# Check if samconfig.toml exists
if [ -f "samconfig.toml" ]; then
    echo "Using existing configuration..."
    sam deploy
else
    echo "First-time deployment - using guided mode..."
    sam deploy --guided
fi

if [ $? -ne 0 ]; then
    echo "❌ Deployment failed"
    exit 1
fi

echo ""
echo "=========================================="
echo "✓ Deployment Successful!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Copy the API URL from the output above"
echo "2. Test it: python tests/test_deployed.py <API_URL>"
echo ""
