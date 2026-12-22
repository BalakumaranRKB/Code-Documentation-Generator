"""Document your own Python code locally by calling the Lambda handler directly.

Usage:
    uv run --env-file .env scripts/doc_local.py path/to/your_file.py
    cat my_func.py | uv run --env-file .env scripts/doc_local.py -

The documentation is printed and also saved to output/<name>_docs.md.
"""
import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "src"))

from app import lambda_handler  # noqa: E402


def main():
    # Avoid encoding errors when printing markdown in Windows terminals
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("ERROR: ANTHROPIC_API_KEY is not set (use --env-file .env)")

    if len(sys.argv) > 1 and sys.argv[1] != "-":
        source_path = sys.argv[1]
        with open(source_path, "r", encoding="utf-8") as f:
            code = f.read()
        name = os.path.splitext(os.path.basename(source_path))[0]
    else:
        code = sys.stdin.read()
        name = "stdin_" + datetime.now().strftime("%Y%m%d_%H%M%S")

    if not code.strip():
        sys.exit("ERROR: no code provided")

    event = {"body": json.dumps({"code": code})}
    response = lambda_handler(event, None)
    body = json.loads(response["body"])

    if response["statusCode"] != 200:
        sys.exit(f"ERROR ({response['statusCode']}): {body.get('error', 'Unknown error')}")

    cost = body["cost_tracking"]
    print(body["documentation"])
    print("\n" + "=" * 60)
    print(f"Model: {body['model']}")
    print(f"Tokens: {cost['input_tokens']:,} in / {cost['output_tokens']:,} out")
    print(f"Cost: ${cost['total_cost_usd']:.6f}")

    out_dir = os.path.join(PROJECT_ROOT, "output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"{name}_docs.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(body["documentation"])
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
