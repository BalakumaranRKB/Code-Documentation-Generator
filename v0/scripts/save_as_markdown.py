import json
import sys
from datetime import datetime

# Read response
if len(sys.argv) > 1:
    with open(sys.argv[1], 'r') as f:
        data = json.load(f)
else:
    data = json.loads(sys.stdin.read())

# Create markdown filename
timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
filename = f"documentation_{timestamp}.md"

# Write to markdown file
with open(filename, 'w', encoding='utf-8') as f:
    f.write(f"# Generated Documentation\n\n")
    f.write(f"**Request ID:** {data['request_id']}\n\n")
    f.write(f"**Model:** {data['model']}\n\n")
    f.write(f"**Generated:** {data['timestamp']}\n\n")
    f.write("---\n\n")
    f.write(data['documentation'])
    f.write("\n\n---\n\n")
    f.write("## Cost Information\n\n")
    cost = data['cost_tracking']
    f.write(f"- **Input Tokens:** {cost['input_tokens']:,}\n")
    f.write(f"- **Output Tokens:** {cost['output_tokens']:,}\n")
    f.write(f"- **Input Cost:** ${cost['input_cost_usd']:.6f}\n")
    f.write(f"- **Output Cost:** ${cost['output_cost_usd']:.6f}\n")
    f.write(f"- **Total Cost:** ${cost['total_cost_usd']:.6f}\n")

print(f"✓ Documentation saved to: {filename}")
print(f"  Open in VS Code or any markdown viewer!")
