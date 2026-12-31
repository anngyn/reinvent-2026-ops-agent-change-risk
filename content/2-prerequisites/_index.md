---
title: "Prerequisites"
weight: 2
chapter: false
pre: "<b>2. </b>"
---

- **A sandbox AWS account** and an administrator profile. Everything the workshop creates is named with the `wsops-` prefix, except the service-linked role `AWSServiceRoleForAIDevOps` that Ops Agent creates for itself. [Part 9](../9-cleanup/) deletes all of it.
- **Region `us-east-2`.** The [CLI onboarding guide](https://docs.aws.amazon.com/devopsagent/latest/userguide/getting-started-with-aws-devops-agent-cli-onboarding-guide.html) lists six Regions, and Ohio is not one of them. The [Supported Regions](https://docs.aws.amazon.com/devopsagent/latest/userguide/about-aws-devops-agent-supported-regions.html) page lists 16, including `us-east-2`, and says Code Change Risk Analysis is in "all supported commercial Regions". The Supported Regions page is the one to trust: everything below ran in Ohio.
- **AWS CLI 2.44 or later.** The service is `aws devops-agent`; the IAM prefix is `aidevops`. I used 2.44.8.
- **Python 3.12 with boto3.** I used Python 3.12.11 and boto3 1.45.8. The chat API, `SendMessage`, returns an event stream. boto3 has it, and CLI 2.44.8 has no `send-message` command, so the chat reviews in part 6 need Python. The scripts use only boto3 and the standard library.
- **Bedrock access to Claude Haiku 4.5** (`us.anthropic.claude-haiku-4-5-20251001-v1:0`) for the control in part 6. It is optional.
- **`git` and `zip`.**

Get the code and set the Region:

```bash
git clone https://github.com/anngyn/reinvent-2026-ops-agent-change-risk.git
cd reinvent-2026-ops-agent-change-risk
export AWS_REGION=us-east-2
```

**What parts 3 to 7 don't need:** a GitHub repository, a GitHub App, OAuth, or a coding-agent plugin.

**What the launch itself needs:** a GitHub or GitLab repository connected to the Agent Space. Without one, Code Change Risk Analysis has nothing to read (part 5). Connecting one acts on your GitHub account, so I didn't do it here; [part 8](../8-production-checklist/) has the steps.
