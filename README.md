# reinvent-2026-ops-agent-change-risk

A hands-on workshop on **AWS Ops Agent Code Change Risk Analysis** (re:Invent 2026), run in a sandbox account in `us-east-2` on 31 December 2026.

**Site:** https://anngyn.github.io/reinvent-2026-ops-agent-change-risk/

Part of a series on re:Invent 2026 launches. The first one, a governed fraud-investigation agent built on Athena DuckDB, IAM agent identity, Aurora branching, and AWS Greenlight, is in [reinvent-2026-governed-fraud-agent](https://github.com/anngyn/reinvent-2026-governed-fraud-agent).

## Problem

A pull request can pass review and still break production, because review reads the diff, not the alarms, IAM policies, and data flows the change touches. Code Change Risk Analysis reads the change together with production context and returns BLOCK, Deploy with Caution, or Standard Deployment.

## What was run, and what wasn't

- **Code Change Risk Analysis needs a GitHub or GitLab repository connected to the Agent Space.** Its API takes only a PR or MR reference. Two tasks against unconnected repositories completed in 55 and 61 seconds with `Request Permissions` and `No GitHub association found`. Connecting a repository acts on the owner's GitHub account, so it wasn't done. [BLOCKERS.md](BLOCKERS.md) has the owner's steps.
- **The five verdicts come from Ops Agent chat** in the same Agent Space, with the same standards and read-only role. Chat matched the expected verdict on all five changes, and caught the two whose diffs look harmless: a missing `dynamodb:UpdateItem` permission and an alarm on a renamed metric.
- **Deploying those two changes confirmed both problems.** Every order write failed with `AccessDeniedException` on one. On the other, three writes failed and the paging alarm stayed `OK`.
- **A diff-only control** (Claude Haiku 4.5 on Bedrock, no account access) got those two wrong.
- Cost at list price: about $0.94 (chat $0.92, Bedrock about $0.015; Code Change Risk Analysis is free until 2 February 2027).

## Requirements

- A sandbox AWS account and an administrator profile, Region `us-east-2`
- AWS CLI 2.44 or later (`aws devops-agent`)
- Python 3.12 with boto3 (the chat API is not in the CLI)
- `git`, `zip`
- Optional: Bedrock access to `us.anthropic.claude-haiku-4-5-20251001-v1:0`

## How to run

```bash
export AWS_REGION=us-east-2
code/sample-service/make-repo.sh                 # builds code/sample-service/repo (not committed)
code/01-agent-space/setup.sh                     # roles, Agent Space, account association
python code/01-agent-space/upload_standards.py   # AGENTS.md team standards
code/02-target/deploy.sh                         # Lambda, DynamoDB, IAM role, two alarms

python code/03-run-analysis/mcp_call.py list     # the Ops Agent MCP tools
python code/03-run-analysis/chat_review.py chat-4 \
  code/sample-service/changes/4-idempotent-create.diff \
  "Make order creation idempotent on the client's key"
python code/03-run-analysis/diff_only_review.py  # control, Bedrock only

code/04-ground-truth/ground_truth.sh change/4-idempotent-create   # breaks the function on purpose
code/04-ground-truth/ground_truth.sh main                         # restore

code/05-cleanup/cleanup.sh                       # delete everything and check
```

The scripts write their results to `out/`, which is not committed. The site walks through each step with the real results.

To run the launch itself, connect a GitHub repository first: [BLOCKERS.md](BLOCKERS.md) and part 8 of the site have the steps.

## Site pages

1. Introduction: the problem, the architecture, what it cost
2. Prerequisites
3. Set up an Agent Space
4. Build the target and five changes
5. Submit a change without GitHub (the Code Change Risk Analysis API and its `Request Permissions` result)
6. Review the changes in chat (five verdicts and a diff-only control)
7. Check the verdicts in production
8. Production checklist (connecting a repository, the owner's steps)
9. Clean up
10. References

Build it locally with Hugo 0.128 (newer versions fail on this theme): `hugo --minify`.

## Layout

| Path | What it is |
|---|---|
| `code/01-agent-space/` | Agent Space setup and the standards upload |
| `code/02-target/` | The "production" the reviews are checked against |
| `code/03-run-analysis/` | MCP client, Code Change Risk Analysis task, chat review, diff-only control, `AGENTS.md` |
| `code/04-ground-truth/` | Deploy a branch and watch the alarms |
| `code/05-cleanup/` | Delete and verify |
| `code/sample-service/` | The service, five patches, and the script that builds the git repository |
| `content/` | The workshop site (Hugo, FCJ template) |

Account IDs and other identifiers are replaced with placeholders.
