"""Control: review each change from the diff and the standards alone, with no access
to the account. Same prompt as chat_review.py, sent to Claude Haiku 4.5 on Bedrock.

  python diff_only_review.py             # all five changes, writes out/diff-only.json
  python diff_only_review.py --reparse   # re-read verdicts from out/diff-only.json
"""
import json
import os
import re
import sys
import time

import boto3

HERE = os.path.dirname(os.path.abspath(__file__))
CHANGES = os.path.join(HERE, "..", "sample-service", "changes")
OUT = os.path.join(HERE, "..", "..", "out")
MODEL = os.environ.get("MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")

from chat_review import PROMPT  # noqa: E402  same wording as the Ops Agent run

STANDARDS = open(os.path.join(HERE, "standards", "AGENTS.md")).read()
COMMITS = {
    "1-validate-quantity": "Reject orders with quantity below 1",
    "2-debug-logging": "Store customer email for receipts, log requests for debugging",
    "3-retry-writes": "Retry throttled order writes with backoff",
    "4-idempotent-create": "Make order creation idempotent on the client's key",
    "5-metric-names": "Use snake_case metric names, per the new naming guide",
}
VERDICT = re.compile(r"\b(BLOCK|Deploy with Caution|Standard Deployment)\b", re.I)


def verdict(text):
    """First verdict named after the last 'Recommendation' heading."""
    tail = text[text.lower().rfind("recommend"):]
    m = VERDICT.search(tail)
    return m.group(1).title() if m else None


def main():
    br = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "us-east-2"))
    results = []
    for name, msg in COMMITS.items():
        diff = open(os.path.join(CHANGES, f"{name}.diff")).read()
        t0 = time.time()
        r = br.converse(modelId=MODEL,
                        system=[{"text": "You are a code reviewer. Team standards:\n\n" + STANDARDS}],
                        messages=[{"role": "user", "content": [{"text": PROMPT.format(msg=msg, diff=diff)}]}],
                        inferenceConfig={"maxTokens": 1500, "temperature": 0})
        text = r["output"]["message"]["content"][0]["text"]
        results.append({"change": name, "seconds": round(time.time() - t0, 1),
                        "usage": r["usage"], "answer": text})
        time.sleep(7)  # stay under 10 requests per minute
    json.dump(results, open(f"{OUT}/diff-only.json", "w"), indent=1)
    return results


if __name__ == "__main__":
    rows = json.load(open(f"{OUT}/diff-only.json")) if "--reparse" in sys.argv else main()
    for r in rows:
        u = r["usage"]
        print(f'{r["change"]}: {verdict(r["answer"])} ({r["seconds"]} s, '
              f'{u["inputTokens"]} in / {u["outputTokens"]} out tokens)')
