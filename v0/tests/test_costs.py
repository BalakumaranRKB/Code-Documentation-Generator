import requests
import json
import sys

def test_get_costs(base_url):
    """Test the GET /costs endpoint"""
    
    costs_url = base_url.replace('/generate-docs', '/costs')
    summary_url = base_url.replace('/generate-docs', '/costs/summary')
    
    print("=" * 80)
    print("Testing Cost Tracking Endpoints")
    print("=" * 80)
    
    # Test 1: Get all costs
    print("\n[Test 1] Getting all cost records...")
    print(f"URL: {costs_url}")
    
    try:
        response = requests.get(costs_url, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            print("\n✓ SUCCESS!")
            print(f"\nTotal records: {result.get('count', 0)}")
            
            if result.get('records'):
                print("\nRecent requests:")
                print("-" * 80)
                for i, record in enumerate(result['records'][:5], 1):
                    print(f"\n{i}. Request ID: {record.get('request_id', 'N/A')}")
                    print(f"   Timestamp: {record.get('timestamp', 'N/A')}")
                    print(f"   Input Tokens: {record.get('input_tokens', 0):,}")
                    print(f"   Output Tokens: {record.get('output_tokens', 0):,}")
                    print(f"   Total Cost: ${record.get('total_cost_usd', 0):.6f}")
                    print(f"   Code Length: {record.get('code_length', 0)} characters")
        else:
            print(f"\n✗ ERROR (Status {response.status_code})")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"\n✗ ERROR: {str(e)}")
    
    # Test 2: Get cost summary
    print("\n" + "=" * 80)
    print("[Test 2] Getting cost summary...")
    print(f"URL: {summary_url}")
    
    try:
        response = requests.get(summary_url, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            summary = result.get('summary', {})
            
            print("\n✓ SUCCESS!")
            print("\n" + "=" * 80)
            print("COST SUMMARY")
            print("=" * 80)
            print(f"\nTotal Requests: {summary.get('total_requests', 0):,}")
            print(f"Total Cost: ${summary.get('total_cost_usd', 0):.6f}")
            print(f"Total Input Tokens: {summary.get('total_input_tokens', 0):,}")
            print(f"Total Output Tokens: {summary.get('total_output_tokens', 0):,}")
            print(f"\nAverage Cost per Request: ${summary.get('average_cost_per_request', 0):.6f}")
            print(f"Average Input Tokens: {summary.get('average_input_tokens', 0):.2f}")
            print(f"Average Output Tokens: {summary.get('average_output_tokens', 0):.2f}")
            
            if summary.get('first_request'):
                print(f"\nFirst Request: {summary.get('first_request')}")
            if summary.get('last_request'):
                print(f"Last Request: {summary.get('last_request')}")
            
            # Show daily breakdown
            daily = summary.get('daily_breakdown', [])
            if daily:
                print("\n" + "=" * 80)
                print("DAILY BREAKDOWN (Last 30 days)")
                print("=" * 80)
                for day in daily[:10]:  # Show last 10 days
                    print(f"\n{day['date']}:")
                    print(f"  Requests: {day['requests']}")
                    print(f"  Cost: ${day['total_cost_usd']:.6f}")
                    print(f"  Input Tokens: {day['input_tokens']:,}")
                    print(f"  Output Tokens: {day['output_tokens']:,}")
        else:
            print(f"\n✗ ERROR (Status {response.status_code})")
            print(f"Response: {response.text}")
            
    except Exception as e:
        print(f"\n✗ ERROR: {str(e)}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tests/test_costs.py <API_GATEWAY_URL>")
        print("\nExample:")
        print("python tests/test_costs.py https://xxxxx.execute-api.us-east-1.amazonaws.com/prod/generate-docs")
        print("\nNote: The script will automatically adjust the URL for /costs and /costs/summary endpoints")
        sys.exit(1)
    
    base_url = sys.argv[1]
    test_get_costs(base_url)
