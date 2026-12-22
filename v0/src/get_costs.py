import json
import os
import boto3
from boto3.dynamodb.conditions import Key, Attr
from datetime import datetime, timedelta
from decimal import Decimal

# Initialize DynamoDB client
dynamodb = boto3.resource('dynamodb')
table_name = os.environ.get('COST_TRACKING_TABLE')
table = dynamodb.Table(table_name) if table_name else None

class DecimalEncoder(json.JSONEncoder):
    """Helper class to convert Decimal to float for JSON serialization"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

def get_all_costs(limit=100):
    """Retrieve all cost records from DynamoDB"""
    if not table:
        return {'error': 'Cost tracking table not configured'}
    
    try:
        response = table.scan(Limit=limit)
        items = response.get('Items', [])
        
        # Sort by timestamp (newest first)
        items.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        
        return {
            'success': True,
            'count': len(items),
            'records': items
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def get_cost_summary():
    """Calculate summary statistics of all costs"""
    if not table:
        return {'error': 'Cost tracking table not configured'}
    
    try:
        # Scan all items
        response = table.scan()
        items = response.get('Items', [])
        
        if not items:
            return {
                'success': True,
                'summary': {
                    'total_requests': 0,
                    'total_cost_usd': 0,
                    'total_input_tokens': 0,
                    'total_output_tokens': 0,
                    'average_cost_per_request': 0,
                    'average_input_tokens': 0,
                    'average_output_tokens': 0
                }
            }
        
        # Calculate totals
        total_requests = len(items)
        total_cost = sum(float(item.get('total_cost_usd', 0)) for item in items)
        total_input_tokens = sum(item.get('input_tokens', 0) for item in items)
        total_output_tokens = sum(item.get('output_tokens', 0) for item in items)
        
        # Calculate averages
        avg_cost = total_cost / total_requests if total_requests > 0 else 0
        avg_input_tokens = total_input_tokens / total_requests if total_requests > 0 else 0
        avg_output_tokens = total_output_tokens / total_requests if total_requests > 0 else 0
        
        # Get date range
        timestamps = [item.get('timestamp', '') for item in items if item.get('timestamp')]
        timestamps.sort()
        first_request = timestamps[0] if timestamps else None
        last_request = timestamps[-1] if timestamps else None
        
        # Calculate costs by day (last 30 days)
        daily_costs = {}
        for item in items:
            timestamp = item.get('timestamp', '')
            if timestamp:
                date = timestamp.split('T')[0]
                if date not in daily_costs:
                    daily_costs[date] = {
                        'requests': 0,
                        'total_cost': 0,
                        'input_tokens': 0,
                        'output_tokens': 0
                    }
                daily_costs[date]['requests'] += 1
                daily_costs[date]['total_cost'] += float(item.get('total_cost_usd', 0))
                daily_costs[date]['input_tokens'] += item.get('input_tokens', 0)
                daily_costs[date]['output_tokens'] += item.get('output_tokens', 0)
        
        # Sort daily costs by date
        daily_costs_sorted = [
            {
                'date': date,
                'requests': data['requests'],
                'total_cost_usd': round(data['total_cost'], 6),
                'input_tokens': data['input_tokens'],
                'output_tokens': data['output_tokens']
            }
            for date, data in sorted(daily_costs.items(), reverse=True)
        ]
        
        return {
            'success': True,
            'summary': {
                'total_requests': total_requests,
                'total_cost_usd': round(total_cost, 6),
                'total_input_tokens': total_input_tokens,
                'total_output_tokens': total_output_tokens,
                'average_cost_per_request': round(avg_cost, 6),
                'average_input_tokens': round(avg_input_tokens, 2),
                'average_output_tokens': round(avg_output_tokens, 2),
                'first_request': first_request,
                'last_request': last_request,
                'daily_breakdown': daily_costs_sorted[:30]  # Last 30 days
            }
        }
    except Exception as e:
        return {
            'success': False,
            'error': str(e)
        }

def lambda_handler(event, context):
    """AWS Lambda handler function for retrieving costs"""
    
    try:
        # Get the request path
        path = event.get('path', '')
        http_method = event.get('httpMethod', 'GET')
        
        # Route based on path
        if path.endswith('/costs/summary'):
            # Get cost summary
            result = get_cost_summary()
        else:
            # Get all costs
            query_params = event.get('queryStringParameters', {}) or {}
            limit = int(query_params.get('limit', 100))
            result = get_all_costs(limit)
        
        if not result.get('success', False):
            return {
                'statusCode': 500,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'error': result.get('error', 'Unknown error')
                }, cls=DecimalEncoder)
            }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(result, indent=2, cls=DecimalEncoder)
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
