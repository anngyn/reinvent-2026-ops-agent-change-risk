"""Submit a Code Change Risk Analysis task through the backlog-task API and wait for the report.

  python ccra_task.py <label> <content-json-file> [--diff <patch-file>]

The content file holds the documented `content` object, for example
{"githubPrContent": [{"repository": "owner/repo", "prNumber": "8"}]}.
--diff is an experiment: it adds the patch text to the task input to see
whether the analyzer will review a change that no connected repository holds.
Writes out/<label>-task.json, out/<label>-journal.json and out/<label>-report.json.
"""
import argparse
import json
import os
import time

import boto3

REGION = os.environ.get("AWS_REGION", "us-east-2")
HERE = os.path.dirname(os.path.abspath(__file__))
SPACE = open(os.path.join(HERE, "..", "01-agent-space", ".space-id")).read().strip()
OUT = os.path.join(HERE, "..", "..", "out")
c = boto3.client("devops-agent", region_name=REGION)


def journal(execution_id):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("label")
    ap.add_argument("content")
    ap.add_argument("--diff")
    a = ap.parse_args()

    agent_input = {"content": json.load(open(a.content)),
                   "metadata": {"reviewDepth": "static-analysis", "skipAutomatedTesting": True}}
    if a.diff:
        agent_input["changeDiff"] = open(a.diff).read()
    description = json.dumps({"agentInput": agent_input})
    print(f"description: {len(description)} chars (limit 10000)")

    t0 = time.time()
    task = c.create_backlog_task(agentSpaceId=SPACE, taskType="CODE_CHANGE_RISK_ANALYSIS",
                                 title=f"wsops {a.label}", priority="MEDIUM",
                                 description=description)["task"]
    tid = task["taskId"]
    status = task["status"]
    while status not in ("COMPLETED", "FAILED", "CANCELED", "TIMED_OUT"):
        time.sleep(15)
        task = c.get_backlog_task(agentSpaceId=SPACE, taskId=tid)["task"]
        if task["status"] != status:
            print(f"{time.time() - t0:6.0f}s {task['status']}")
        status = task["status"]
    wall = time.time() - t0
    json.dump(task, open(f"{OUT}/{a.label}-task.json", "w"), indent=1, default=str)

    recs = journal(task["executionId"])
    json.dump(recs, open(f"{OUT}/{a.label}-journal.json", "w"), indent=1, default=str)
    agent_secs, tokens, tools = 0.0, 0, []
    report = None
    for r in recs:
        body = r["content"] if isinstance(r["content"], dict) else json.loads(r["content"])
        if body.get("event_type") == "usage_metrics":
            md = body["metadata"]
            agent_secs += md.get("duration", 0)
            tokens += md.get("metrics", {}).get("accumulated_usage", md.get("metrics", {})).get("totalTokens", 0)
        if body.get("type") == "release_analysis_report":
            report = body["report"]
        msg = body.get("message", {})
        if isinstance(msg, dict) and msg.get("role") == "assistant":
            tools += [b["toolUse"]["name"] for b in msg.get("content", []) if "toolUse" in b]
    json.dump(report, open(f"{OUT}/{a.label}-report.json", "w"), indent=1)
    print(json.dumps({
        "label": a.label, "status": status, "wall_seconds": round(wall),
        "agent_seconds_reported": round(agent_secs, 1), "total_tokens": tokens,
        "recommendedAction": (report or {}).get("recommendedAction"),
        "summary": (report or {}).get("summary"),
        "tools_called": tools,
    }, indent=1))


if __name__ == "__main__":
    main()
