import json
import sys

# Read JSON from stdin or file
if len(sys.argv) > 1:
    with open(sys.argv[1], 'r') as f:
        data = json.load(f)
else:
    data = json.loads(sys.stdin.read())

# Extract and display nicely
print("=" * 80)
print("DOCUMENTATION GENERATION RESULT")
print("=" * 80)
print(f"\nRequest ID: {data['request_id']}")
print(f"Model: {data['model']}")
print(f"Timestamp: {data['timestamp']}")

print("\n" + "=" * 80)
print("GENERATED DOCUMENTATION")
print("=" * 80)
print(data['documentation'])

print("\n" + "=" * 80)
print("COST TRACKING")
print("=" * 80)
cost = data['cost_tracking']
print(f"Input Tokens:  {cost['input_tokens']:,}")
print(f"Output Tokens: {cost['output_tokens']:,}")
print(f"Input Cost:    ${cost['input_cost_usd']:.6f}")
print(f"Output Cost:   ${cost['output_cost_usd']:.6f}")
print(f"Total Cost:    ${cost['total_cost_usd']:.6f}")
print("=" * 80)
