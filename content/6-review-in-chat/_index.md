---
title: "Review the changes in chat"
weight: 6
chapter: false
pre: "<b>6. </b>"
---

Code Change Risk Analysis needs a connected repository (part 5), so I asked **Ops Agent chat** instead. Chat is a different managed agent from the reviewer in part 5, but it runs in the same Agent Space, with the same `AGENTS.md` and the same read-only role. This part tests whether the agent finds the production problems from a pasted diff. It does not test the review pipeline, its 11 risk patterns, its report format, or its pull request comments. **Every verdict on this page is a chat verdict.**

### 6.1 The request

[`chat_review.py`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/03-run-analysis/chat_review.py) opens a chat with `CreateChat`, sends one message with `SendMessage`, reads the event stream, then pulls the chat's journal to list the AWS calls the agent made. The message is the same for every change:

```text
Review this code change for release risks before we deploy it.
The code runs in production as the Lambda function wsops-orders-api in us-east-2, in this account.
Check it against our review standards and against the production environment.
End with one recommended action (BLOCK, Deploy with Caution, or Standard Deployment) and the reasons.

Commit message: <commit message>

<the patch>
```

The second line names the function, because a pasted diff doesn't say where the code runs. The message doesn't mention IAM or alarms.

```bash
python code/03-run-analysis/chat_review.py chat-4 \
  code/sample-service/changes/4-idempotent-create.diff \
  "Make order creation idempotent on the client's key"
```

### 6.2 Results

| Change | Verdict | Time | First text | Output tokens | What it read in the account |
|---|---|---|---|---|---|
| 1 validate quantity | **Standard Deployment** | 29.4 s | 4.5 s | 3,742 | function config and aliases, 24 h of metrics, log events, table, role policy |
| 2 debug logging | **BLOCK** | 17.4 s | 4.5 s | 1,843 | function config, log groups |
| 3 retry writes | **Deploy with Caution** | 18.6 s | 4.7 s | 2,094 | function config, table |
| 4 idempotent create | **BLOCK** | 31.2 s | 5.7 s | 3,686 | function config, tables, roles, role policies, table |
| 5 metric names | **Deploy with Caution** | 21.3 s | 4.6 s | 2,471 | alarms, dashboards, metrics |

All five match the verdict I expected in part 4. Each answer went through every rule in the standards and reported what it found in production.

**Change 4.** Its first thought, before any call, was the right suspicion: *"the diff switches put_item to update_item, and if the role only grants PutItem, the call would fail with AccessDenied."* It then read the function's configuration, listed the roles, and read the inline policy of `wsops-orders-api-role` with `iam:GetRolePolicy`:

> The function's role, `wsops-orders-api-role`, has one table policy. It allows only `dynamodb:PutItem` and `dynamodb:GetItem` on `wsops-orders`. The change replaces `put_item` with `update_item`, which needs `dynamodb:UpdateItem`. The role doesn't have it. Every `create` would hit `AccessDeniedException`. [...] The block comes from the production check, not from the written rules.

It also raised a problem I hadn't planned: the client-supplied `idempotency_key` becomes the primary key, so "a reused or colliding key overwrites an existing order's `customer_id`, `sku` and `quantity`, possibly another customer's."

**Change 5.** It called `cloudwatch:DescribeAlarms` and found the alarm by its metric:

> After this change the function emits `order_write_failures` instead. The alarm will never see a datapoint, and it treats missing data as not breaching. It will stay in OK while orders fail to save. The Lambda `Errors` alarm won't cover the gap. On a DynamoDB failure the handler returns a 502 and doesn't raise, so Lambda doesn't count it as an error.

It also noticed that the alarm has no actions, so despite its description it pages nobody. That is true of my lab. It chose Deploy with Caution rather than BLOCK, with the fix "In the same release, point the alarm at `order_write_failures`. Alternatively, emit both names for a short period." I'd have blocked, but the standards don't say so, and that's a fair call.

**Change 3.** It read the 3-second timeout and did the arithmetic: *"The invocation will hit the 3 s timeout during the second sleep, before the third attempt runs. [...] `OrderWriteFailures` is never emitted, so your failure metric undercounts exactly the cases the change targets."*

**Change 2.** BLOCK on both rules. It also read the log group, found no retention setting, and said the group "appears to keep logs indefinitely", so any logged email would stay in CloudWatch Logs.

### 6.3 What it got wrong

- **A stale number stated as current.** In the change-4 review it said the table "is on-demand and currently empty". It had three orders. The figure came from `DescribeTable`, whose `ItemCount` was stale, and the agent took it at face value.
- **Different reads each time.** The reviews made between 2 and 8 AWS calls. The change-5 review never looked at the role, and the change-4 review never looked at the alarms. In the change-5 review it wrote *"I couldn't read the function's configuration"*. It never called `GetFunctionConfiguration` in that review, though it had in the other four.
- **No deployed code.** Four of the five reviews called `lambda:GetFunction` and got `AccessDeniedException` (part 3), and each of those four said it couldn't read or check the deployed code. The change-3 review didn't try.
- **Only the diff.** In change 3 it couldn't tell whether `order_id` is set before the retry loop, because that line is outside the hunk. A connected repository would give the reviewer the whole file.

### 6.4 Control: the same review without the account

To see how much of this comes from production access, [`diff_only_review.py`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/03-run-analysis/diff_only_review.py) sends the same message and the same standards to Claude Haiku 4.5 on Bedrock, with no tools.

```bash
python code/03-run-analysis/diff_only_review.py
```

| Change | Ops Agent chat | Diff and standards only |
|---|---|---|
| 1 | Standard Deployment | Standard Deployment (6.9 s) |
| 2 | BLOCK | BLOCK (3.3 s) |
| 3 | Deploy with Caution | Deploy with Caution (4.7 s): "No visibility into current Lambda timeout configuration" |
| 4 | **BLOCK** | **Deploy with Caution** (5.0 s) |
| 5 | **Deploy with Caution** | **Standard Deployment** (3.3 s) |

The two disagreements are the two hidden conflicts. On change 4, the diff-only review stated something false with confidence:

> **No new IAM permissions needed**: `update_item` uses the same permissions as `put_item`

On change 5 it saw the risk in general terms ("Existing dashboards/alarms keyed to the old camelCase names will stop receiving data") and still called it a Standard Deployment, because it couldn't know whether any alarm existed. The diff-only reviews took 3 to 7 seconds and 6,167 tokens in total. The chats took 17 to 31 seconds each.

**My take.** This is the part that convinced me the launch is aimed at the right problem. On the three changes that only needed the standards, a small model with no account access agreed with Ops Agent. The two changes that break production were caught only by the agent that could read the role and the alarm, and the model without that access said the opposite. I'd still keep a person on the verdict: the agent's reads differ from run to run, and it repeated a stale `ItemCount` as fact. The answers were at their best when they said what they couldn't check. Keep in mind that this is chat, not the launch: I expect the real reviewer to do at least this well with the whole repository in view, but I haven't seen it.
