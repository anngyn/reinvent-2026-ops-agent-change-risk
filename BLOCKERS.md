# Blockers

## Code Change Risk Analysis needs a connected GitHub or GitLab repository

**What I found.** The Code Change Risk Analysis API accepts only a reference to a GitHub pull request (`githubPrContent`) or a GitLab merge request (`gitlabMrContent`) in a repository connected to the Agent Space. This is stated in the remote MCP server's `create_code_change_risk_analysis` tool schema, and the Claude Code plugin's "local changes" flow pushes a branch to `origin` before it calls that tool. There is no input for a diff or a local repository.

I ran two `CODE_CHANGE_RISK_ANALYSIS` tasks without a connected repository (31 December 2026, `us-east-2`). Both completed in about a minute with `recommendedAction: "Request Permissions"` and the errors `No GitHub association found` and `repository ... is not onboarded to current agent space`. An extra `changeDiff` field in the task input was dropped before it reached the agent.

Connecting a repository needs one of the following, all of which act on the owner's GitHub account. The brief says to stop and report instead of doing these:

- installing the **AWS DevOps Agent GitHub App** (OAuth authorization plus app installation), or
- having Ops Agent **create a custom GitHub App** in the owner's account (GitHub App Manifest flow), or
- storing a **GitHub personal access token** in AWS (no webhooks, so no automatic PR reviews), or
- registering **GitLab** with a token (`aws devops-agent register-service --service gitlab`).

**What I did instead.** Parts 1 to 4 run as written. Part 5 documents the API and the two tasks above. Part 6 reviews the same five changes with Ops Agent chat in the same Agent Space, which needs no repository. Part 7 checks the verdicts by deploying the changes.

## What the owner needs to do to run the real reviews

Use a private repository: automatic PR reviews don't run on public repositories.

1. **Recreate the lab.** `code/01-agent-space/setup.sh`, `python code/01-agent-space/upload_standards.py`, `code/02-target/deploy.sh` (after `code/sample-service/make-repo.sh`).
2. **Create a private GitHub repository**, for example `anngyn/wsops-orders-api`, and push `code/sample-service/repo` to it with all branches:
   ```bash
   cd code/sample-service/repo
   git remote add origin git@github.com:anngyn/wsops-orders-api.git
   git push -u origin main 'refs/heads/change/*:refs/heads/change/*'
   ```
3. **Register GitHub** in the AWS Ops Agent console (us-east-2) > the Agent Space > **Capabilities** > **Pipeline** > **Add** > **GitHub** > **App registration** > **User** > **Read and write** (needed for inline PR comments; **Read-only** can read code but can't comment) > **Submit**. Authorize on GitHub, then install the app on **Only select repositories** > `wsops-orders-api`.
   - Least-privilege IAM for this step needs `aidevops:InitiateServiceRegistration` and `aidevops:SearchServiceAccessibleResource`.
4. **Connect the repository to the space.** In the same **Pipeline** flow, select the repository and keep **Auto trigger change review** on. Turn **Automatic verification testing** off for a static-only run. Or, from the CLI:
   ```bash
   aws devops-agent list-services --region us-east-2      # note the github serviceId
   aws devops-agent associate-service --region us-east-2 --agent-space-id <SPACE_ID> \
     --service-id <GITHUB_SERVICE_ID> --configuration '{"github": {
       "repoName": "wsops-orders-api", "repoId": "<numeric repo id>",
       "owner": "anngyn", "ownerType": "user"}}'
   ```
   `gh api repos/anngyn/wsops-orders-api --jq .id` prints the numeric repo id. Initial indexing takes one to two hours, per the docs.
5. **Open five pull requests**, one per `change/*` branch into `main`. Each should get a commit status `aws-devops-agent/code-change-risk-analysis` (it fails only on BLOCK) and inline comments. Or request a review from the CLI, which is free until 2 February 2027:
   ```bash
   python code/03-run-analysis/ccra_task.py pr-4 <(echo '{"githubPrContent": [
     {"repository": "anngyn/wsops-orders-api", "prNumber": "4"}]}')
   ```
6. **Record** the verdict, the report, the wall time and the agent-seconds for each, and compare them with the chat verdicts in part 6. Changes 4 and 5 are the ones to watch.
7. **Clean up**: `code/05-cleanup/cleanup.sh`, then uninstall the GitHub App (GitHub > Settings > Applications) and deregister GitHub in the Ops Agent console.
