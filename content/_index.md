---
title: "Catch Risky Changes with AWS Ops Agent"
weight: 1
chapter: false
---

# Catch Risky Changes with AWS Ops Agent

A pull request can pass review and still break production, because the reviewer reads the diff and not the IAM policy or the alarm that the change depends on. **Code Change Risk Analysis** in AWS Ops Agent (a re:Invent 2026 launch; the CLI service is `aws devops-agent`) is meant to close that gap. It reviews a change against your team's written standards and against what it can read in your AWS account, and returns **BLOCK**, **Deploy with Caution**, or **Standard Deployment**.

I ran this in a sandbox account in `us-east-2` on 31 December 2026. I built a small "production" (one Lambda function, one DynamoDB table, a scoped IAM role, two CloudWatch alarms) and wrote five changes against it.

{{% notice warning %}}
**Code Change Risk Analysis only reviews code in a GitHub or GitLab repository connected to the Agent Space, and this run had none.** Its API takes a pull request or merge request reference and nothing else. My two review tasks against unconnected repositories completed in 55 and 61 seconds with `"recommendedAction": "Request Permissions"` and tool errors such as `No GitHub association found`. Connecting a repository means installing a GitHub App or storing a token for the owner's GitHub account, which I left to the owner. **The five verdicts in this workshop come from Ops Agent chat** in the same Agent Space, and part 7 checks the two that matter by deploying the changes. [Part 8](8-production-checklist/) lists what the owner has to do to run the real reviews.
{{% /notice %}}

What happened:

- **Code Change Risk Analysis returned Request Permissions** both times, and said why: *"This says nothing about whether the change is safe; I never saw the code."* ([part 5](5-code-change-risk-analysis/))
- **Ops Agent chat reviewed all five pasted diffs** in 17 to 31 seconds each, and its verdicts matched the ones I expected. For the two changes whose diffs look harmless, it read the live IAM policy and the live alarm and named the problem in each. ([part 6](6-review-in-chat/))
- **Deploying those two changes confirmed both problems.** Every order write failed with `AccessDeniedException` on one; on the other, three writes failed and the paging alarm stayed `OK`. ([part 7](7-ground-truth/))
- **A model that saw only the diff and the standards got those same two wrong.** It said `update_item` "uses the same permissions as `put_item`".

| Part | What you do |
|---|---|
| [1. Introduction](1-introduction/) | The problem, the architecture, and what it cost |
| [2. Prerequisites](2-prerequisites/) | CLI, Python, Region |
| [3. Set up an Agent Space](3-agent-space/) | Roles, space, account association, standards, from the CLI |
| [4. Build the target and five changes](4-target-and-changes/) | Lambda, DynamoDB, IAM, alarms, and a local git repo |
| [5. Submit a change without GitHub](5-code-change-risk-analysis/) | What the Code Change Risk Analysis API accepts, and what it returns |
| [6. Review the changes in chat](6-review-in-chat/) | Five verdicts, what the agent read, and a diff-only control |
| [7. Check the verdicts in production](7-ground-truth/) | Deploy the two risky changes and watch the alarms |
| [8. Production checklist](8-production-checklist/) | Connect a repository and wire reviews into pull requests |
| [9. Clean up](9-cleanup/) | Delete everything and check it is gone |
| [10. References](10-references/) | Docs and source |

**Code:** [github.com/anngyn/reinvent-2026-ops-agent-change-risk](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk)
