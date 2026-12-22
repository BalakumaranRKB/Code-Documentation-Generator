import json
import os
import uuid
from anthropic import Anthropic
from datetime import datetime
import boto3
from decimal import Decimal

# Initialize Anthropic client
client = Anthropic(api_key=os.environ.get('ANTHROPIC_API_KEY'))

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
table_name = os.environ.get('COST_TRACKING_TABLE')
table = dynamodb.Table(table_name) if table_name else None

# Claude Haiku 4.5 model and pricing (per million tokens)
MODEL = "claude-haiku-4-5"
INPUT_TOKEN_PRICE = 1.00  # $1 per million input tokens
OUTPUT_TOKEN_PRICE = 5.00  # $5 per million output tokens

def calculate_cost(input_tokens, output_tokens):
    """Calculate the cost of API usage based on token counts"""
    input_cost = (input_tokens / 1_000_000) * INPUT_TOKEN_PRICE
    output_cost = (output_tokens / 1_000_000) * OUTPUT_TOKEN_PRICE
    total_cost = input_cost + output_cost
    
    return {
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'input_cost_usd': round(input_cost, 6),
        'output_cost_usd': round(output_cost, 6),
        'total_cost_usd': round(total_cost, 6)
    }

def save_cost_to_dynamodb(request_id, timestamp, cost_info, code_length):
    """Save cost tracking information to DynamoDB"""
    if not table:
        return False
    
    try:
        # Convert float values to Decimal for DynamoDB
        item = {
            'request_id': request_id,
            'timestamp': timestamp,
            'input_tokens': cost_info['input_tokens'],
            'output_tokens': cost_info['output_tokens'],
            'input_cost_usd': Decimal(str(cost_info['input_cost_usd'])),
            'output_cost_usd': Decimal(str(cost_info['output_cost_usd'])),
            'total_cost_usd': Decimal(str(cost_info['total_cost_usd'])),
            'code_length': code_length,
            'model': MODEL
        }
        
        table.put_item(Item=item)
        return True
    except Exception as e:
        print(f"Error saving to DynamoDB: {str(e)}")
        return False

def generate_documentation(python_code):
    """Generate documentation for Python code using Claude API"""
    
    prompt = f"""You are an expert Python documentation generator. Analyze the following Python code and generate comprehensive documentation.

The documentation should include:
1. Module/Script Overview: Brief description of what the code does
2. Functions/Classes: Detailed documentation for each function and class including:
   - Purpose and functionality
   - Parameters with types and descriptions
   - Return values with types and descriptions
   - Exceptions raised (if any)
   - Usage examples
3. Code Quality Notes: Any observations about code structure, best practices, or potential improvements
4. Dependencies: List any external libraries used

Python Code:
```python
{python_code}
```

Please provide clear, well-structured documentation in markdown format."""

    try:
        # Call Claude API
        message = client.messages.create(
            model=MODEL,
            max_tokens=8192,
            messages=[
                {"role": "user", "content": prompt}
            ]
        )
        
        # Extract documentation and token usage
        # Keep only text blocks (skips any thinking or other block types)
        documentation = "".join(
            block.text for block in message.content if block.type == "text"
        )
        input_tokens = message.usage.input_tokens
        output_tokens = message.usage.output_tokens
        
        # Calculate costs
        cost_info = calculate_cost(input_tokens, output_tokens)
        
        return {
            'success': True,
            'documentation': documentation,
            'cost_tracking': cost_info,
            'model': MODEL
        }
        
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def lambda_handler(event, context):
    """AWS Lambda handler function"""
    
    # Generate unique request ID
    request_id = str(uuid.uuid4())
    timestamp = datetime.utcnow().isoformat()
    
    try:
        # Parse request body
        if isinstance(event.get('body'), str):
            body = json.loads(event['body'])
        else:
            body = event.get('body', {})
        
        python_code = body.get('code')
        
        if not python_code:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': 'Missing required field: code'
                })
            }
        
        # Generate documentation
        result = generate_documentation(python_code)
        
        if not result['success']:
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': result['error']
                })
            }
        
        # Save cost tracking to DynamoDB
        code_length = len(python_code)
        save_cost_to_dynamodb(request_id, timestamp, result['cost_tracking'], code_length)
        
        # Prepare response
        response_body = {
            'request_id': request_id,
            'documentation': result['documentation'],
            'cost_tracking': result['cost_tracking'],
            'model': result['model'],
            'timestamp': timestamp
        }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response_body, indent=2)
        }
        
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': f'Internal server error: {str(e)}'
            })
        }
