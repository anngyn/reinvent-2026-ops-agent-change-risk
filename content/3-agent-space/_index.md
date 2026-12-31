---
title: "Set up an Agent Space"
weight: 3
chapter: false
pre: "<b>3. </b>"
---

An **Agent Space** is the unit Ops Agent works in: the AWS accounts it may read, the repositories and tools connected to it, its standing instructions, and the history of its tasks and chats. Everything in this part uses the AWS CLI and boto3.

### 3.1 Two roles, one space, one account

[`setup.sh`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/01-agent-space/setup.sh) follows the [CLI onboarding guide](https://docs.aws.amazon.com/devopsagent/latest/userguide/getting-started-with-aws-devops-agent-cli-onboarding-guide.html) with prefixed names:

1. `wsops-agentspace-role`, trusted by `aidevops.amazonaws.com` with `aws:SourceAccount` and `aws:SourceArn` conditions, with the managed policy `AIDevOpsAgentAccessPolicy`. This is the role the agent uses to read your account during reviews.
2. `wsops-operator-role` with `AIDevOpsOperatorAppAccessPolicy`, for the operator web app.
3. The space, the account association, and the web app:

```bash
SPACE_ID=$(aws devops-agent create-agent-space --name wsops-space \
  --description "Workshop: code change risk analysis" \
  --query agentSpace.agentSpaceId --output text)

aws devops-agent associate-service --agent-space-id "$SPACE_ID" --service-id aws \
  --configuration "{\"aws\": {
    \"assumableRoleArn\": \"arn:aws:iam::$ACCOUNT_ID:role/wsops-agentspace-role\",
    \"accountId\": \"$ACCOUNT_ID\", \"accountType\": \"monitor\"}}"

aws devops-agent enable-operator-app --agent-space-id "$SPACE_ID" --auth-flow iam \
  --operator-app-role-arn "arn:aws:iam::$ACCOUNT_ID:role/wsops-operator-role"
```

Run it:

```bash
cd code/01-agent-space && ./setup.sh
```

The script took 26 seconds, 10 of them a sleep for IAM. The account association came back with `"status": "valid"` at once. The script writes the space ID to `code/01-agent-space/.space-id`, which the other scripts read and git ignores.

Things I didn't expect:

- **`get-account-usage` fails until a space exists.** Before `create-agent-space`, it returned `AccessDeniedException: Access denied` to an administrator. Afterwards it returned usage per category, each with `"limit": -1`.
- **The space starts working on its own.** A few minutes after creation, a `SYSTEM_LEARNING` task, "Create Agent Space Understanding Skills", ran from 10:14:01 to 10:16:45 UTC. `get-account-usage` later counted 0.0439 system-learning hours (158 seconds) for it. It wrote a skill, a memory store, three memories, and an artifact into the space. The reviews in part 6 didn't depend on it: they read the account directly.
- **A service-linked role appears.** `create-agent-space` created `AWSServiceRoleForAIDevOps`. Part 9 deletes it when no space is left.
- **The role can't download your Lambda code.** `AIDevOpsAgentAccessPolicy` (version 19) includes `lambda:GetFunctionConfiguration` but not `lambda:GetFunction`, which is the call that returns a link to the code package. Every chat in part 6 that tried `GetFunction` got `AccessDeniedException`, so the agent never compared my diff with what was deployed. The same policy does include `logs:FilterLogEvents`, `logs:GetLogEvents`, `iam:GetRolePolicy`, and the CloudWatch `Describe*` calls.

### 3.2 Write the team standards

Standing instructions are an asset of type `agents_md` in the API. My standards, [`AGENTS.md`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/03-run-analysis/standards/AGENTS.md), are 18 lines:

```markdown
## Block the change if it
- logs a whole request or event, or logs a customer's email, phone number, or address;
- stores a customer's email, phone number, or address without a ticket that approves it;
- adds an IAM statement with "*" as the action or the resource.

## Deploy with caution if it
- changes retry, timeout, or memory behavior;
- adds new logic without a unit test that covers it.

## Otherwise
Small, tested changes that follow the rules above are a standard deployment.
```

They say nothing about checking IAM policies or alarms. That is the claim I want to test: the product says it does that by itself.

[`upload_standards.py`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/01-agent-space/upload_standards.py) stores the file:

```bash
python code/01-agent-space/upload_standards.py
```

```python
c.create_asset(agentSpaceId=SPACE, assetType="agents_md",
               metadata={"agent_type": "GENERIC"},
               content={"file": {"path": "AGENTS.md", "body": {"text": text}}})
```

`GENERIC` applies the file to every managed agent, chat included. The asset schema in the Ops Agent MCP server's tool list allows one `AGENTS.md` per agent type, and lists the types as `GENERIC`, `CHAT`, `INCIDENT_TRIAGE`, `INCIDENT_RCA`, `INCIDENT_MITIGATION`, `INCIDENT_UI`, `PREVENTION`, `RELEASE_READINESS_REVIEW` and `RELEASE_TESTING`. There is no `CODE_CHANGE_RISK_ANALYSIS` value; the same tool list calls a code change risk analysis "also called a release readiness review". I used `GENERIC` because part 6 needs chat to see the rules, and I didn't test the narrower types. Note the key: `agents_md` takes `agent_type` (one value), while skills and memory stores take `agent_types` (a list).

To check that the file is used, read the journal of a later task. The Code Change Risk Analysis task I ran after the upload (part 5) logged `Fetching 1 AGENTS.md document(s)` and then `Loaded 1 AGENTS.md document(s) in 0.2s`, and its report listed the rules it couldn't check. Chat journals don't log the load, but every chat answer in part 6 went through the rules one by one, and the change-2 answer cites the need for "a ticket that approves storing it".

**My take.** Setting up from the CLI was quick and matched the guide, apart from the Region list. The part I'd want a security reviewer to see is the role. It reads IAM policies, alarm definitions and log events across the whole account. That is what makes the reviews useful, and it also means anything your services log, a careless change included, is readable by the agent. I'd also want the docs to name the `agent_type` value for review-only rules, so I don't have to read it out of an MCP schema.
