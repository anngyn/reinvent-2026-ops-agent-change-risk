---
title: "Introduction"
weight: 1
chapter: false
pre: "<b>1. </b>"
---

## The problem

Code review is good at what is in the diff: naming, logic, tests, a log line that prints a customer's email. It is bad at what is not in the diff. Two of the changes in this workshop show the gap:

- A change swaps `put_item` for `update_item` to make order creation idempotent. The code is tidy and it comes with a test. The function's live execution role, which a platform team owns in another stack, allows `dynamodb:PutItem` and `dynamodb:GetItem` and nothing else.
- A change renames two metrics to snake_case "per the new naming guide", and updates the tests to match. The alarm that pages on-call when orders fail to save watches the old name.

Neither problem is visible from the repository. The pitch for Code Change Risk Analysis is that it reads the change together with the production context it touches: alarms, IAM policies, and data flows.

## Architecture

![What I ran, and the path that needs a connected repository](/images/1/architecture.svg)

- **Agent Space** `wsops-space` in `us-east-2`, created with `aws devops-agent` commands. It assumes `wsops-agentspace-role`, which has the AWS managed read-only policy `AIDevOpsAgentAccessPolicy`.
- **Team standards** as an `AGENTS.md` asset: what blocks a change and what needs caution, in plain English.
- **"Production"**: the Lambda function `wsops-orders-api`, the DynamoDB table `wsops-orders`, the execution role `wsops-orders-api-role`, and two alarms.
- **Five changes** as branches of a local git repository that a script builds in `code/sample-service/repo`.
- **Two review paths.** Code Change Risk Analysis (the launch) needs the change in a GitHub or GitLab repository connected to the space, so it never saw my code (part 5). Ops Agent chat runs in the same space with the same standards and the same read-only role, and accepts a pasted diff (part 6). All five verdicts in this workshop come from chat.
- **Ground truth.** Part 7 deploys the two risky changes to the function and watches the alarms, so the chat verdicts are checked against what actually happened.

## What it cost

| Item | Usage | List price |
|---|---|---|
| Code Change Risk Analysis | 2 tasks, 54 and 59 agent-seconds (from the task journals) | $0: free until 2 February 2027 |
| Ops Agent chat | 5 reviews, 111 agent-seconds (`GetAccountUsage`: 0.030833 on-demand hours) | $0.92 at $0.0083 per agent-second |
| Ops Agent system learning | 158 seconds (0.0439 system-learning hours), started by itself after setup | see the [pricing page](https://aws.amazon.com/devops-agent/pricing/) |
| Bedrock, Claude Haiku 4.5 (control in part 6) | 5 calls, 6,167 tokens | about $0.015 |
| Lambda, DynamoDB on demand, CloudWatch | 10 invocations, 2 alarms for about 35 minutes | under $0.01 (my estimate) |

`aws freetier get-account-plan-state` returned `PAID` with 0 credits, so nothing was paid for by credits. `GetAccountUsage` reports a limit of `-1` for every category, so it doesn't tell you whether any of the usage fell under a trial. Check your bill before you rely on one.

**Time:** about 45 minutes from the first command (10:09:57 UTC) to the last cleanup check (about 10:52 UTC), not counting writing.
