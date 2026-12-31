"""Call the Ops Agent remote MCP server with SigV4, using only botocore.

Usage:
  python mcp_call.py list                      # tools/list
  python mcp_call.py call <tool> '<json args>' # tools/call
The Region comes from AWS_REGION (default us-east-2).
"""
import json
import os
import sys
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

REGION = os.environ.get("AWS_REGION", "us-east-2")
URL = f"https://connect.aidevops.{REGION}.api.aws/mcp"
CREDS = boto3.Session().get_credentials().get_frozen_credentials()
SESSION_ID = None


def rpc(method, params=None, req_id=1):
    global SESSION_ID
    body = {"jsonrpc": "2.0", "method": method}
    if req_id is not None:
        body["id"] = req_id
    if params is not None:
        body["params"] = params
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}
    if SESSION_ID:
        headers["Mcp-Session-Id"] = SESSION_ID
    req = AWSRequest("POST", URL, data=json.dumps(body), headers=headers)
    SigV4Auth(CREDS, "aidevops", REGION).add_auth(req)
    http = urllib.request.Request(URL, data=req.body.encode() if isinstance(req.body, str) else req.body,
                                  headers=dict(req.headers), method="POST")
    try:
        r = urllib.request.urlopen(http, timeout=300)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"HTTP {e.code}: {e.read().decode()[:2000]}")
    SESSION_ID = r.headers.get("Mcp-Session-Id", SESSION_ID)
    text = r.read().decode()
    if "text/event-stream" in (r.headers.get("Content-Type") or ""):
        # keep the last JSON 'data:' line
        datas = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
        text = datas[-1] if datas else "{}"
    return json.loads(text) if text.strip() else {}


def init():
    rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                       "clientInfo": {"name": "wsops-mcp-call", "version": "0.1"}})
    rpc("notifications/initialized", req_id=None)


if __name__ == "__main__":
    init()
    if sys.argv[1] == "list":
        print(json.dumps(rpc("tools/list", {}, 2), indent=2))
    else:
        args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
        print(json.dumps(rpc("tools/call", {"name": sys.argv[2], "arguments": args}, 3), indent=2))
