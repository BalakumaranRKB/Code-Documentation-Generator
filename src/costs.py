"""One row per paid Claude call in the CodeDocCostTracking table (read by get_costs.py)."""
import os
import time
from decimal import Decimal

import boto3

import prompt
from jsonlog import log, ms_since

table_name = os.environ.get('COST_TRACKING_TABLE')
table = boto3.resource('dynamodb').Table(table_name) if table_name else None


def save_cost_to_dynamodb(request_id, timestamp, cost_info, code_length):
    """Save cost tracking information to DynamoDB"""
    if not table:
        return False

    t0 = time.perf_counter()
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
            'model': prompt.MODEL
        }

        table.put_item(Item=item)
        log("dynamodb_save", request_id=request_id, duration_ms=ms_since(t0))
        return True
    except Exception as e:
        log("error", level="ERROR", request_id=request_id, stage="dynamodb_save",
            error_type=type(e).__name__, error=str(e), duration_ms=ms_since(t0))
        return False
