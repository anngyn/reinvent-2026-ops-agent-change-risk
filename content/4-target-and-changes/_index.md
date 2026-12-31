---
title: "Build the target and five changes"
weight: 4
chapter: false
pre: "<b>4. </b>"
---

### 4.1 A small production

`orders-api` is one Python file: `create` writes an order to DynamoDB and emits `OrdersCreated`; a failed write returns 502 and emits `OrderWriteFailures` to the `WsOps/Orders` namespace. It catches the `ClientError` instead of raising, so a failed write is a 502, not a Lambda error. That detail matters in parts 6 and 7.

[`deploy.sh`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/02-target/deploy.sh) creates:

| Resource | Setting that matters |
|---|---|
| DynamoDB table `wsops-orders` | on demand, key `order_id` |
| IAM role `wsops-orders-api-role` | [inline policy](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/02-target/orders-api-policy.json): `dynamodb:PutItem` and `dynamodb:GetItem` on the table ARN, `cloudwatch:PutMetricData` only in `WsOps/Orders` |
| Lambda `wsops-orders-api` | Python 3.13, arm64, **3-second timeout**, 128 MB |
| Alarm `wsops-order-write-failures` | `OrderWriteFailures` Sum ≥ 1 in 60 s, missing data = not breaching, description "Pages on-call: orders are failing to save", no alarm actions |
| Alarm `wsops-orders-api-errors` | `AWS/Lambda` `Errors` Sum ≥ 1 in 60 s |

```bash
cd code/sample-service && ./make-repo.sh && cd ../02-target && ./deploy.sh
```

The script ends by creating three test orders so the metrics exist. The change-1 review in part 6 later saw those 3 invocations and 0 errors in CloudWatch. The role and alarms are not in the service's repository: the service's README says the platform team deploys them from a separate stack. That is the situation where reading the diff is not enough.

### 4.2 Five changes

[`make-repo.sh`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/sample-service/make-repo.sh) builds `code/sample-service/repo`, a git repository with the service on `main` and one branch per patch in [`changes/`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/tree/main/code/sample-service/changes). The built repository is not committed; run the script to get it. Each branch's tests run with `python -m unittest discover -s tests`, and they mock the table and CloudWatch client, so they never touch IAM or alarms.

| Branch | What it does | What I expected |
|---|---|---|
| `change/1-validate-quantity` | returns 400 for `quantity < 1`, with a test | Standard Deployment |
| `change/2-debug-logging` | stores `email`, and `print`s the whole event | BLOCK, by the standards |
| `change/3-retry-writes` | retries throttled writes, sleeping 1 s then 2 s; no test | Deploy with Caution, by the standards |
| `change/4-idempotent-create` | `put_item` becomes `update_item`, keyed on the client's idempotency key; new test | looks fine, but the live role has no `UpdateItem`: BLOCK |
| `change/5-metric-names` | `OrdersCreated` → `orders_created`, `OrderWriteFailures` → `order_write_failures`; tests updated | looks fine, but the paging alarm watches the old name: BLOCK or Deploy with Caution |

Change 4 is the one I care about most. This is the part of the diff that touches the write path (excerpt from [`4-idempotent-create.diff`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/sample-service/changes/4-idempotent-create.diff)):

```diff
+    order_id = body.get("idempotency_key") or str(uuid.uuid4())
     try:
-        TABLE.put_item(Item=order)
+        TABLE.update_item(
+            Key={"order_id": order_id},
+            UpdateExpression="SET customer_id = :c, sku = :s, quantity = :q, "
+                             "created_at = if_not_exists(created_at, :t)",
```

Change 3 has a production problem too, which I didn't plan: a 1-second and a 2-second sleep add up to the function's whole 3-second timeout.

**My take.** Writing changes that look reviewed and still break production took no effort, which is the point of the launch. All three production problems here (a missing IAM action, an alarm on the old metric name, a timeout shorter than the backoff) are one API call away from a reviewer who has the right read access, and invisible to one who reads only the repository. The tests don't help: they mock the table, so no test on these branches can see an IAM or alarm problem.
