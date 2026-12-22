import requests
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_CODE_PATH = os.path.join(PROJECT_ROOT, 'examples', 'sample_code.py')

def test_deployed_api(api_url):
    """Test the deployed API Gateway endpoint"""
    
    # Read sample code
    with open(SAMPLE_CODE_PATH, 'r') as f:
        sample_code = f.read()
    
    # Prepare request
    payload = {
        'code': sample_code
    }
    
    print("=" * 80)
    print("Testing Deployed Code Documentation Generator API")
    print("=" * 80)
    print(f"\nAPI URL: {api_url}")
    print(f"\nSending request with {len(sample_code)} characters of Python code...")
    
    try:
        # Send POST request
        response = requests.post(
            api_url,
            json=payload,
            headers={'Content-Type': 'application/json'},
            timeout=300
        )
        
        # Check response
        if response.status_code == 200:
            result = response.json()
            
            print("\n✓ SUCCESS!")
            print("\n" + "=" * 80)
            print("GENERATED DOCUMENTATION")
            print("=" * 80)
            print(result['documentation'])
            
            print("\n" + "=" * 80)
            print("COST TRACKING")
            print("=" * 80)
            cost = result['cost_tracking']
            print(f"Model: {result['model']}")
            print(f"Input Tokens: {cost['input_tokens']:,}")
            print(f"Output Tokens: {cost['output_tokens']:,}")
            print(f"Input Cost: ${cost['input_cost_usd']:.6f}")
            print(f"Output Cost: ${cost['output_cost_usd']:.6f}")
            print(f"Total Cost: ${cost['total_cost_usd']:.6f}")
            print(f"Timestamp: {result['timestamp']}")
            
        else:
            print(f"\n✗ ERROR (Status {response.status_code})")
            print(f"Response: {response.text}")
            
    except requests.exceptions.Timeout:
        print("\n✗ ERROR: Request timed out (exceeded 300 seconds)")
    except requests.exceptions.RequestException as e:
        print(f"\n✗ ERROR: {str(e)}")
    except Exception as e:
        print(f"\n✗ ERROR: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tests/test_deployed.py <API_GATEWAY_URL>")
        print("\nExample:")
        print("python tests/test_deployed.py https://xxxxx.execute-api.us-east-1.amazonaws.com/prod/generate-docs")
        sys.exit(1)
    
    api_url = sys.argv[1]
    test_deployed_api(api_url)
