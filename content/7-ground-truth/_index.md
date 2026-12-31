---
title: "Check the verdicts in production"
weight: 7
chapter: false
pre: "<b>7. </b>"
---

A verdict is only worth something if the risk is real. [`ground_truth.sh`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/04-ground-truth/ground_truth.sh) deploys one branch to `wsops-orders-api`, sends three creates, waits three minutes, and prints the alarm states and the metric names in `WsOps/Orders`. Do this only in a sandbox: it breaks the function on purpose.

This part checks the two chat verdicts that depend on production (changes 4 and 5). Changes 1 to 3 are judged by the written standards alone, so there is nothing to deploy for them.

I didn't save this step's terminal output to a file. The values below are the ones I wrote into my run notes while it ran (times in UTC).

### 7.1 Change 4: the missing IAM action

```bash
code/04-ground-truth/ground_truth.sh change/4-idempotent-create
```

| What | Result |
|---|---|
| Deployed | 10:27:47 |
| Three creates | 3 of 3 returned 502 with `AccessDeniedException` |
| `wsops-order-write-failures` | `ALARM` at 10:28:43, back to `OK` at 10:34:43 |
| `wsops-orders-api-errors` | stayed `OK` |

Every write failed, as the chat review said. The paging alarm went to `ALARM` 56 seconds after the deploy, and cleared six minutes after it fired. The Lambda `Errors` alarm stayed `OK`, because the handler returns 502 instead of raising, which the change-5 review had also pointed out. The unit tests on this branch mock the table, so none of them could have seen the IAM failure.

### 7.2 Change 5: the alarm that stops seeing failures

To show a blind alarm, writes have to fail while the renamed metric is deployed. The script's `missing-table` mode points `TABLE_NAME` at a table that doesn't exist:

```bash
code/04-ground-truth/ground_truth.sh change/5-metric-names missing-table
```

| What | Result |
|---|---|
| Deployed | 10:35:09, with `TABLE_NAME=wsops-orders-missing` |
| Three creates | 3 of 3 returned 502 with `AccessDeniedException` |
| `order_write_failures` | Sum of 3.0 for the 10:35 minute |
| `wsops-order-write-failures` | stayed `OK` |
| Metric names in `WsOps/Orders` | `OrdersCreated`, `OrderWriteFailures`, `order_write_failures` |

I expected `ResourceNotFoundException`. The error was `AccessDeniedException`, because the role's policy names the `wsops-orders` table ARN, so IAM refuses the call before DynamoDB looks for the table. Either way the writes failed. The failures were counted under the new name, and the paging alarm, which watches the old name, stayed `OK`. Three failed orders, and on-call would not have heard about it.

Restore the working version:

```bash
code/04-ground-truth/ground_truth.sh main
```

`main` was back at 10:38:58, and a create after the restore returned 201.

**My take.** Both "harmless" diffs broke the service in a way the tests couldn't show, and both breaks are what the chat review described, down to which alarm would and wouldn't fire. Change 5 is the worse of the two. Change 4 fails loudly within a minute, while change 5 fails silently until someone notices missing orders. Of the two verdicts, the agent's Deploy with Caution on change 5 is the one I'd overrule to BLOCK, and I'd write that into the standards: "a change that stops emitting a metric an alarm watches is a BLOCK".
