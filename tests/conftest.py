"""Test setup: fake AWS credentials and env vars BEFORE anything in src/ is imported.

The modules build their Anthropic, DynamoDB and SQS clients at import time, so the env must be
ready first. Nothing here ever reaches AWS or Anthropic.
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ["AWS_ACCESS_KEY_ID"] = "testing"
os.environ["AWS_SECRET_ACCESS_KEY"] = "testing"
os.environ["AWS_SESSION_TOKEN"] = "testing"
os.environ["ANTHROPIC_API_KEY"] = "test-key-not-real"
os.environ["COST_TRACKING_TABLE"] = "CodeDocCostTracking"
os.environ["DOC_CACHE_TABLE"] = "DocCache"
# Feature 3. The queue URL is replaced in tests/test_async.py by the fake queue's URL.
os.environ["JOBS_TABLE"] = "Jobs"
os.environ["DOCUMENTS_TABLE"] = "Documents"
os.environ["JOBS_QUEUE_URL"] = "https://sqs.ap-south-1.amazonaws.com/123456789012/jobs"

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
