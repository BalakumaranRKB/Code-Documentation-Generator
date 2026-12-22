"""API Gateway (REST, proxy integration) request and response helpers."""
import json

HEADERS = {
    'Content-Type': 'application/json',
    'Access-Control-Allow-Origin': '*'
}


def respond(status_code, body, indent=None):
    """The dict API Gateway expects back from a proxy-integration Lambda."""
    return {
        'statusCode': status_code,
        'headers': HEADERS,
        'body': json.dumps(body, indent=indent, default=str),
    }


def parse_body(event):
    """The request's JSON body as a dict. Raises ValueError if it isn't a JSON object."""
    body = event.get('body')
    if isinstance(body, str):
        body = json.loads(body)  # json.JSONDecodeError is a ValueError
    if body is None:
        body = {}
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    return body
