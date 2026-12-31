"""Upload the team standards as the Agent Space's global AGENTS.md.

  python upload_standards.py [path/to/AGENTS.md]

agent_type GENERIC applies the file to every managed agent, including chat and
Code Change Risk Analysis. The MCP asset schema lists narrower types (CHAT,
RELEASE_READINESS_REVIEW, ...) but no CODE_CHANGE_RISK_ANALYSIS; untested here.
"""
import json
import os
import sys

import boto3

HERE = os.path.dirname(os.path.abspath(__file__))
SPACE = open(os.path.join(HERE, ".space-id")).read().strip()
path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "03-run-analysis", "standards", "AGENTS.md")

c = boto3.client("devops-agent", region_name=os.environ.get("AWS_REGION", "us-east-2"))
r = c.create_asset(agentSpaceId=SPACE, assetType="agents_md",
                   metadata={"agent_type": "GENERIC"},
                   content={"file": {"path": "AGENTS.md", "body": {"text": open(path).read()}}})
print(json.dumps(r["asset"], indent=1, default=str))
