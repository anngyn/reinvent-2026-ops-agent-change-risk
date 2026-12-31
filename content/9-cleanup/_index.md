---
title: "Clean up"
weight: 9
chapter: false
pre: "<b>9. </b>"
---

[`cleanup.sh`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/05-cleanup/cleanup.sh) deletes everything the workshop created, then checks each deletion with a describe, get or list call.

```bash
code/05-cleanup/cleanup.sh
```

It deletes, in this order:

1. **The Agent Space**, by the ID in `code/01-agent-space/.space-id`. Deleting the space also removes its account association, its assets (the `AGENTS.md` from part 3 and what the `SYSTEM_LEARNING` task wrote), and its chats and tasks.
2. **The target**: both alarms, the Lambda function, its log group `/aws/lambda/wsops-orders-api`, and the table `wsops-orders`.
3. **The three roles**: `wsops-orders-api-role`, `wsops-agentspace-role` and `wsops-operator-role`. For each one it first detaches the managed policies and deletes the inline ones, then deletes the role.
4. **The service-linked role** `AWSServiceRoleForAIDevOps`, but only when `list-agent-spaces` returns no spaces, so it doesn't break another space in the same account.

This is what it printed in my run:

```text
{
    "StatusCode": 204
}
{
    "DeletionTaskId": "task/aws-service-role/aidevops.amazonaws.com/AWSServiceRoleForAIDevOps/<task-id>"
}
--- checks (each should say gone)
agent space: gone
alarms: gone
lambda: gone
log group: gone
table: gone
wsops-orders-api-role: gone
wsops-agentspace-role: gone
wsops-operator-role: gone
```

Two things the checks don't cover:

- **The service-linked role is deleted asynchronously.** `delete-service-linked-role` returns a `DeletionTaskId` and the script doesn't wait for it. Check it yourself:
  ```bash
  aws iam get-service-linked-role-deletion-status --deletion-task-id <DeletionTaskId>
  ```
- **A Resource Explorer index appeared in `ca-central-1`** at 10:10:40 UTC, during setup, created by the session `AWSServiceRoleForResourceExplorer/onboarding`. `setup.sh` lets the agent role create that service-linked role, so Ops Agent onboarding is the likely source, but I couldn't confirm it, and I didn't delete the index. If your account had no Resource Explorer index before the workshop, check `ca-central-1` and decide whether to remove it.

If you connected GitHub in part 8, also uninstall the GitHub App (GitHub > Settings > Applications) and deregister GitHub in the Ops Agent console. I didn't connect it, so there was nothing to remove.

**My take.** Deleting the space is one call and takes its learned memories, standards and chat history with it, which is what I want from a lab and worth knowing before you delete a real one. The two leftovers are the ones I'd watch in a shared account: a service-linked role that other spaces need, and a Resource Explorer index in a Region I never used, most likely created as a side effect of onboarding.
