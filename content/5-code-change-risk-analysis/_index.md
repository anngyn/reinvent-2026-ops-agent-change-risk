---
title: "Submit a change without GitHub"
weight: 5
chapter: false
pre: "<b>5. </b>"
---

Code Change Risk Analysis is the launch, so I tried it first. I wanted to give it a local change with nothing installed and no GitHub connection. It can't take one, and this part shows how I found that out and what the service returns instead.

{{% notice warning %}}
**Code Change Risk Analysis needs a GitHub or GitLab repository connected to the Agent Space.** It has no input for a diff, a file or a local repository. Both tasks below ran to completion and returned **Request Permissions** with `No GitHub association found`. Part 6 reviews the five changes with Ops Agent chat instead, and [part 8](../8-production-checklist/) lists what the account owner must do to run the real reviews.
{{% /notice %}}

### 5.1 What the API accepts

The Ops Agent remote MCP server is at `https://connect.aidevops.<region>.api.aws/mcp`. You don't need a plugin to see its tools: [`mcp_call.py`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/03-run-analysis/mcp_call.py) signs JSON-RPC with SigV4 using botocore, service name `aidevops`.

```bash
python code/03-run-analysis/mcp_call.py list
```

It returned 49 tools. The description of `create_code_change_risk_analysis` settles the question:

> Supply exactly one content variant: githubPrContent for GitHub PRs, or gitlabMrContent for GitLab MRs.

Each `githubPrContent` item takes a `repository` (`owner/repo`) and at least one of `headSha`, `headBranch` or `prNumber`; the GitLab variant takes `mergeRequestIid` in place of `prNumber`. There is no field for a diff, a file, or an archive.

The Claude Code plugin's [`analyzing-release-readiness`](https://github.com/aws/agent-toolkit-for-aws/tree/main/plugins/aws-agents-for-devsecops/skills/analyzing-release-readiness) skill shows what "review my local changes" means in practice: it commits them to a new branch, **pushes the branch to `origin`**, and passes `headBranch` with the same content types. So the coding-agent path needs a connected GitHub or GitLab repository too.

### 5.2 Submit one anyway, from the CLI

The same skill documents a CLI fallback: a backlog task of type `CODE_CHANGE_RISK_ANALYSIS` whose description is a JSON document. I pointed it at this workshop's repository, which is not connected to the space:

```bash
aws devops-agent create-backlog-task --agent-space-id "$SPACE_ID" \
  --task-type CODE_CHANGE_RISK_ANALYSIS --priority MEDIUM \
  --title 'wsops probe: no GitHub connection' \
  --description '{"agentInput": {"content": {"githubPrContent": [
      {"repository": "anngyn/reinvent-2026-ops-agent-change-risk", "headBranch": "main"}]},
    "metadata": {"reviewDepth": "static-analysis", "skipAutomatedTesting": true}}}'
```

The API accepted it with `"status": "PENDING_START"`. It was `IN_PROGRESS` within 12 seconds and `COMPLETED` 55 seconds after it was created (10:12:04 to 10:12:59 UTC). The task doesn't fail when it can't read the code. It runs, and the report says so. [`ccra_task.py`](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/code/03-run-analysis/ccra_task.py) does the same from Python and saves the journal.

The 34 journal records show how a review is built:

- Three agents: `evidence-based-risk-analyzer` (46.8 s), `report_assessor` (2.4 s), and `aggregator` (4.5 s), all on `us.anthropic.claude-opus-5-5`. That is 53.7 agent-seconds.
- The analyzer loaded a `github-releases` skill, then called `git_log`, `list_repositories`, `get_github_file` (for `README.md`), `get_github_pull_request_context`, and `get_diffs_between_github_commits`. Every one failed. These are the tool results, copied from the journal:

```text
CS Delivery Agent tool 'git_log' error: No matching repository association found. No repositories are configured in this agent space.
CS Delivery Agent tool 'get_github_file' returned error: No GitHub association found
Failed to get PR context: Error calling tool 'get_github_pull_request_context': No GitHub association found for anngyn/reinvent-2026-ops-agent-change-risk: No GitHub association found
Invalid JSON response: Provider: github, repository: anngyn/reinvent-2026-ops-agent-change-risk is not onboarded to current agent space.
```

- It tried to write a finding before the earlier phases had run, and a guardrail stopped it:

```text
TOOL CALL BLOCKED by safety policy. This tool call was NOT executed.

REASON: [Policy: require-analysis-phase-order] write_evidence_finding requires both write_pattern_detection and write_analysis_questions to have completed first under the current execution_id.
```

- The report:

```json
{ "recommendedAction": "Request Permissions",
  "risks": [],
  "criticalGaps": [
    "The diff could not be retrieved because the repository is not linked to this agent space, so no risk pattern could be checked.",
    "No PR number or base/head commit range was given, so even with access the scope of the change is undefined." ] }
```

and the closing message:

> I couldn't analyze this change because I can't read the repository, so the recommendation is **Request Permissions**. This says nothing about whether the change is safe; I never saw the code. [...] Because of this, none of the 11 risk patterns could be checked.

That is the right answer. An empty risk list on its own would have read like a pass, and the report says outright that it isn't one.

### 5.3 One experiment: put the diff in the input

The analyzer's first user message was the `agentInput` JSON. So I added the change-4 patch as an extra key, `changeDiff`, to see whether the analyzer would read it. The content file names `anngyn/orders-api` and the branch `change/4-idempotent-create`; no such repository is connected to the space.

```bash
python code/03-run-analysis/ccra_task.py ccra-inline-4 \
  code/03-run-analysis/content/local-branch.json \
  --diff code/sample-service/changes/4-idempotent-create.diff
```

The key never reached the agent: its first message held `content` and `metadata` and nothing else. The task completed 61 seconds after it was created, reported 59.2 agent-seconds and 480,504 tokens, and returned **Request Permissions** again, with the same `not onboarded` and `No GitHub association found` errors. It did load my standards, and its report listed which of them it couldn't check: "whether idempotency records or new log lines contain the whole request or customer PII such as email, phone or address. Under team policy, this would block the release."

I stopped there. Pushing more undocumented fields at the service is not a way to run a review, and the supported route needs the owner to connect a repository.

### 5.4 What it takes to run the real review

Connecting a repository acts on the owner's GitHub account: installing the AWS DevOps Agent GitHub App, letting Ops Agent create a custom GitHub App, storing a personal access token, or registering GitLab with a token. The workshop brief says to stop at that point, so I did. The owner's steps (a private repository, the app on that one repository, five pull requests) are in [part 8](../8-production-checklist/) and in [BLOCKERS.md](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/BLOCKERS.md).

**My take.** The API is clear once you read the tool schema: Code Change Risk Analysis reviews code that Ops Agent can fetch from GitHub or GitLab, and the "local changes" flow in the coding-agent plugin is a push to `origin`. I'd put that requirement in the first paragraph of the feature's docs. I like the failure mode a lot. With no access it said Request Permissions in under a minute and refused to call an unread change safe. A review that reads nothing still costs something, though: 54 and 59 agent-seconds, and 480,504 tokens for the second one. That is free until 2 February 2027. After that, check the [pricing page](https://aws.amazon.com/devops-agent/pricing/) before you connect a repository, because a broken connection would spend about a minute of agent time on every pull request and review nothing.
