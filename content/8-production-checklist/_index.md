---
title: "Production checklist"
weight: 8
chapter: false
pre: "<b>8. </b>"
---

### Connect a repository and run the real reviews

This is the part I could not run, because it acts on the owner's GitHub account. Code Change Risk Analysis reviews only pull requests and merge requests in a repository connected to the Agent Space (part 5). These are the owner's steps, the same as in [BLOCKERS.md](https://github.com/anngyn/reinvent-2026-ops-agent-change-risk/blob/main/BLOCKERS.md). Use a private repository: automatic PR reviews don't run on public repositories.

1. **Recreate the lab.**
   ```bash
   code/sample-service/make-repo.sh
   code/01-agent-space/setup.sh
   python code/01-agent-space/upload_standards.py
   code/02-target/deploy.sh
   ```
2. **Create a private GitHub repository**, for example `anngyn/wsops-orders-api`, and push the built repository to it with all branches:
   ```bash
   cd code/sample-service/repo
   git remote add origin git@github.com:anngyn/wsops-orders-api.git
   git push -u origin main 'refs/heads/change/*:refs/heads/change/*'
   ```
3. **Register GitHub** in the AWS Ops Agent console (`us-east-2`) > the Agent Space > **Capabilities** > **Pipeline** > **Add** > **GitHub** > **App registration** > **User** > **Read and write** > **Submit**. **Read and write** is needed for inline PR comments; **Read-only** can read code but can't comment. Authorize on GitHub, then install the app on **Only select repositories** > `wsops-orders-api`. Least-privilege IAM for this step needs `aidevops:InitiateServiceRegistration` and `aidevops:SearchServiceAccessibleResource`.
4. **Connect the repository to the space.** In the same **Pipeline** flow, select the repository and keep **Auto trigger change review** on. Turn **Automatic verification testing** off for a static-only run. Or, from the CLI:
   ```bash
   aws devops-agent list-services --region us-east-2      # note the github serviceId
   aws devops-agent associate-service --region us-east-2 --agent-space-id <SPACE_ID> \
     --service-id <GITHUB_SERVICE_ID> --configuration '{"github": {
       "repoName": "wsops-orders-api", "repoId": "<numeric repo id>",
       "owner": "anngyn", "ownerType": "user"}}'
   ```
   `gh api repos/anngyn/wsops-orders-api --jq .id` prints the numeric repo id. Initial indexing takes one to two hours, per the docs.
5. **Open five pull requests**, one per `change/*` branch into `main`. Each should get a commit status `aws-devops-agent/code-change-risk-analysis`, which fails only on BLOCK, and inline comments. Or request a review from the CLI, which is free until 2 February 2027:
   ```bash
   python code/03-run-analysis/ccra_task.py pr-4 <(echo '{"githubPrContent": [
     {"repository": "anngyn/wsops-orders-api", "prNumber": "4"}]}')
   ```
6. **Record** the verdict, the report, the wall time and the agent-seconds for each, and compare them with the chat verdicts in part 6. Changes 4 and 5 are the ones to watch: chat said BLOCK and Deploy with Caution, and part 7 showed both break production.
7. **Clean up** with part 9, then uninstall the GitHub App (GitHub > Settings > Applications) and deregister GitHub in the Ops Agent console.

Other ways to connect, from the same docs: let Ops Agent create a custom GitHub App in your account, store a GitHub personal access token (no webhooks, so no automatic PR reviews; you request each review yourself), or register GitLab with a token (`aws devops-agent register-service --service gitlab`).

Once it works, make `aws-devops-agent/code-change-risk-analysis` a required status check on `main`.

### Before you rely on the verdicts

- **Write the production rules into the standards.** My standards said nothing about alarms, and the agent rated the blind-alarm change Deploy with Caution. If a metric that an alarm watches must never disappear, say it is a BLOCK.
- **Pick the `agent_type` for your standards on purpose.** `GENERIC` reaches every agent in the space, chat and incident work included. The asset schema lists narrower types, `RELEASE_READINESS_REVIEW` among them; I didn't test them.
- **Know what the agent's role can read.** `AIDevOpsAgentAccessPolicy` reads IAM policies, alarm definitions and log events across the account. It can't download Lambda code (`lambda:GetFunction`), so a review can't tell you whether the diff's base is what's deployed.
- **Expect variation.** The same prompt made between 2 and 8 AWS calls, and one review skipped the role check entirely. Treat a Standard Deployment as "nothing found", not "checked everything", and read the report's critical gaps.
- **Read Request Permissions as "not reviewed".** Both of my reviews without a connected repository finished normally with that action and an empty risk list. A pipeline that only checks for BLOCK would let those changes through.
- **Budget the agent time.** My two reviews that read no code used 54 and 59 agent-seconds, and the second used 480,504 tokens. Look up the per-second rate on the [pricing page](https://aws.amazon.com/devops-agent/pricing/) before 2 February 2027.
- **Make failures loud in the code too.** The handler turned every DynamoDB error into a 502, so the Lambda `Errors` alarm never fired. The only signal was one custom metric, which a rename silenced.

**My take.** I'd wire this in, but not as the only gate. The commit status fails only on BLOCK, so the two cases I'd worry about most, a Deploy with Caution that should have been a BLOCK (change 5) and a Request Permissions from a broken connection, both pass. I'd make the status required, and add a step that fails the build when the report's action is Request Permissions.
