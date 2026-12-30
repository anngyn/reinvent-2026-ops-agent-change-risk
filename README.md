# reinvent-2026-ops-agent-change-risk

**Status: work in progress.** Nothing here has been run yet. Code and results will be added as each step is tested in a sandbox account.

Part of a series on re:Invent 2026 launches. The first one, a governed fraud-investigation agent built on Athena DuckDB, IAM agent identity, Aurora branching, and AWS Greenlight, is in [reinvent-2026-governed-fraud-agent](https://github.com/anngyn/reinvent-2026-governed-fraud-agent).

## Launch

AWS Ops Agent: code change risk analysis (GA)

## Problem

A pull request can pass review and still break production, because review reads the diff, not the alarms, IAM policies, and data flows the change touches. Ops Agent reads the change together with production context and returns Block, Deploy with caution, or Standard deployment.

## Plan

1. Write team standards in plain language and open pull requests that should land in each of the three verdicts.
2. Include one change whose diff looks harmless but conflicts with a live alarm or IAM policy, and see whether it is caught.
3. Wire the check into the pull request flow and record what it costs while it is free (until February 2, 2027).

## Notes

- Region, cost, and anything that did not work as documented will be recorded here once it has been run.
- Account IDs and other identifiers are replaced with placeholders before anything is committed.
