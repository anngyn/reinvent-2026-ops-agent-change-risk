#!/usr/bin/env bash
# Delete everything the workshop created, then check each deletion.
set -uo pipefail
: "${AWS_REGION:=us-east-2}"
HERE=$(cd "$(dirname "$0")" && pwd)
SPACE_ID=$(cat "$HERE/../01-agent-space/.space-id" 2>/dev/null || true)

# Agent Space: removes its associations, assets (AGENTS.md, learned memories), chats and tasks
[ -n "$SPACE_ID" ] && aws devops-agent delete-agent-space --agent-space-id "$SPACE_ID"

# Target
aws cloudwatch delete-alarms --alarm-names wsops-orders-api-errors wsops-order-write-failures
aws lambda delete-function --function-name wsops-orders-api
aws logs delete-log-group --log-group-name /aws/lambda/wsops-orders-api
aws dynamodb delete-table --table-name wsops-orders >/dev/null

# Roles
del_role() {
  for p in $(aws iam list-attached-role-policies --role-name "$1" --query 'AttachedPolicies[].PolicyArn' --output text); do
    aws iam detach-role-policy --role-name "$1" --policy-arn "$p"; done
  for p in $(aws iam list-role-policies --role-name "$1" --query 'PolicyNames[]' --output text); do
    aws iam delete-role-policy --role-name "$1" --policy-name "$p"; done
  aws iam delete-role --role-name "$1"
}
for r in wsops-orders-api-role wsops-agentspace-role wsops-operator-role; do del_role $r; done

# The service-linked role create-agent-space made. Only when no other space uses it.
if [ "$(aws devops-agent list-agent-spaces --query 'length(agentSpaces)' --output text)" = 0 ]; then
  aws iam delete-service-linked-role --role-name AWSServiceRoleForAIDevOps
fi

echo "--- checks (each should say gone)"
aws devops-agent list-agent-spaces --query 'agentSpaces[?name==`wsops-space`].agentSpaceId' --output text | grep -q . \
  && echo "agent space: still listed" || echo "agent space: gone"
aws cloudwatch describe-alarms --alarm-name-prefix wsops- --query 'length(MetricAlarms)' --output text | grep -qx 0 \
  && echo "alarms: gone" || echo "alarms: still there"
aws lambda get-function --function-name wsops-orders-api >/dev/null 2>&1 && echo "lambda: still there" || echo "lambda: gone"
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/wsops- --query 'length(logGroups)' --output text | grep -qx 0 \
  && echo "log group: gone" || echo "log group: still there"
aws dynamodb wait table-not-exists --table-name wsops-orders && echo "table: gone"
for r in wsops-orders-api-role wsops-agentspace-role wsops-operator-role; do
  aws iam get-role --role-name $r >/dev/null 2>&1 && echo "$r: still there" || echo "$r: gone"; done
