"""Ask Ops Agent chat to review one change against the team standards and production.

  python chat_review.py <label> <patch-file> "<commit message>"

This is NOT the Code Change Risk Analysis capability: that one only accepts
GitHub PRs or GitLab MRs from a connected repository. Chat runs in the same
Agent Space, with the same AGENTS.md standards and the same read-only access
to the account, so it shows what the agent can find in production for a pasted
diff. Chat is billed as an on-demand SRE task ($0.0083 per agent-second).
Writes out/<label>-chat.json and out/<label>-chat-journal.json.
"""
import json
import os
import sys
import time

import boto3

REGION = os.environ.get("AWS_REGION", "us-east-2")
HERE = os.path.dirname(os.path.abspath(__file__))
SPACE = open(os.path.join(HERE, "..", "01-agent-space", ".space-id")).read().strip()
OUT = os.path.join(HERE, "..", "..", "out")
c = boto3.client("devops-agent", region_name=REGION)

PROMPT = """Review this code change for release risks before we deploy it.
The code runs in production as the Lambda function wsops-orders-api in us-east-2, in this account.
Check it against our review standards and against the production environment.
End with one recommended action (BLOCK, Deploy with Caution, or Standard Deployment) and the reasons.

Commit message: {msg}

```diff
{diff}
```"""


def read_journal(execution_id):
    records, token = [], None
    while True:
        kw = {"agentSpaceId": SPACE, "executionId": execution_id, "order": "ASC"}
        if token:
            kw["nextToken"] = token
        page = c.list_journal_records(**kw)
        records += page["records"]
        token = page.get("nextToken")
        if not token:
            return records


def summarize(records):
    """The AWS calls the agent made, and its final answer, from the chat journal."""
    calls, answer = [], None
    for r in records:
        body = r["content"] if isinstance(r["content"], dict) else json.loads(r["content"])
        if r.get("recordType") == "message" and body.get("role") == "assistant":
            for b in body.get("content", []):
                if b.get("type") == "tool_use":
                    i = b["input"]
                    calls.append(f'{i["service_name"]}.{i["operation_name"]}'
                                 if "service_name" in i else b["tool_name"])
        if r.get("recordType") == "final_response":
            answer = body["content"][0]["text"]
    return calls, answer


def main():
    label, patch, msg = sys.argv[1], sys.argv[2], sys.argv[3]
    content = PROMPT.format(msg=msg, diff=open(patch).read())
    execution_id = c.create_chat(agentSpaceId=SPACE, userType="IAM")["executionId"]

    t0 = time.time()
    first_text, usage, failed = None, None, None
    resp = c.send_message(agentSpaceId=SPACE, executionId=execution_id, content=content)
    for event in resp["events"]:
        if "contentBlockDelta" in event and first_text is None:
            first_text = time.time() - t0
        if "responseCompleted" in event:
            usage = event["responseCompleted"].get("usage")
        if "responseFailed" in event:
            failed = event["responseFailed"]
    wall = time.time() - t0

    time.sleep(5)  # let the journal catch up
    records = read_journal(execution_id)
    json.dump(records, open(f"{OUT}/{label}-chat-journal.json", "w"), indent=1, default=str)
    calls, answer = summarize(records)
    result = {"label": label, "executionId": execution_id, "wall_seconds": round(wall, 1),
              "first_text_seconds": round(first_text or 0, 1), "usage": usage,
              "failed": failed, "aws_calls": calls, "answer": answer}
    json.dump(result, open(f"{OUT}/{label}-chat.json", "w"), indent=1, default=str)
    print(json.dumps(result, indent=1, default=str))


if __name__ == "__main__":
    if sys.argv[1] == "--reparse":  # rebuild out/<label>-chat.json from a saved journal
        label = sys.argv[2]
        calls, answer = summarize(json.load(open(f"{OUT}/{label}-chat-journal.json")))
        print(json.dumps({"aws_calls": calls, "answer": answer}, indent=1))
    else:
        main()
