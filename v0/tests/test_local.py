import json
import os
import sys

# Make the Lambda source in src/ importable regardless of where this is run from
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'src'))

from app import lambda_handler

def test_local():
    """Test the documentation generator locally"""
    
    # Set your Anthropic API key as environment variable
    # You can also load it from a .env file
    if not os.environ.get('ANTHROPIC_API_KEY'):
        print("ERROR: Please set ANTHROPIC_API_KEY environment variable")
        print("Example: export ANTHROPIC_API_KEY='your-api-key-here'")
        return
    
    # Sample Python code to document
    sample_code = '''
def calculate_fibonacci(n):
    """Calculate the nth Fibonacci number using iteration."""
    if n <= 0:
        return 0
    elif n == 1:
        return 1
    
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b

class DataProcessor:
    """A class for processing and analyzing data."""
    
    def __init__(self, data):
        self.data = data
        self.processed = False
    
    def clean_data(self):
        """Remove None values and duplicates from data."""
        self.data = list(set([x for x in self.data if x is not None]))
        self.processed = True
        return self.data
    
    def get_statistics(self):
        """Calculate basic statistics of the data."""
        if not self.processed:
            self.clean_data()
        
        return {
            'count': len(self.data),
            'min': min(self.data) if self.data else None,
            'max': max(self.data) if self.data else None,
            'sum': sum(self.data) if self.data else 0
        }
'''
    
    # Create a mock Lambda event
    event = {
        'body': json.dumps({
            'code': sample_code
        })
    }
    
    # Create a mock Lambda context
    context = {}
    
    print("=" * 80)
    print("Testing Code Documentation Generator Locally")
    print("=" * 80)
    print("\nSending request to generate documentation...\n")
    
    # Call the Lambda handler
    response = lambda_handler(event, context)
    
    # Parse and display the response
    if response['statusCode'] == 200:
        body = json.loads(response['body'])
        
        print("✓ SUCCESS!")
        print("\n" + "=" * 80)
        print("GENERATED DOCUMENTATION")
        print("=" * 80)
        print(body['documentation'])
        
        print("\n" + "=" * 80)
        print("COST TRACKING")
        print("=" * 80)
        cost = body['cost_tracking']
        print(f"Model: {body['model']}")
        print(f"Input Tokens: {cost['input_tokens']:,}")
        print(f"Output Tokens: {cost['output_tokens']:,}")
        print(f"Input Cost: ${cost['input_cost_usd']:.6f}")
        print(f"Output Cost: ${cost['output_cost_usd']:.6f}")
        print(f"Total Cost: ${cost['total_cost_usd']:.6f}")
        print(f"Timestamp: {body['timestamp']}")
        
    else:
        body = json.loads(response['body'])
        print(f"✗ ERROR (Status {response['statusCode']})")
        print(f"Error: {body.get('error', 'Unknown error')}")

if __name__ == "__main__":
    test_local()
