#!/usr/bin/env bash
# Create an Ops Agent Space in one account with the AWS CLI (2.44+).
# Roles and names use the wsops- prefix. Writes the space ID to .space-id.
set -euo pipefail
: "${AWS_REGION:=us-east-2}"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"

trust() {  # $1 = extra actions, as a JSON array
  cat <<EOF
{ "Version": "2012-10-17",
  "Statement": [{ "Effect": "Allow",
    "Principal": { "Service": "aidevops.amazonaws.com" },
    "Action": $1,
    "Condition": {
      "StringEquals": { "aws:SourceAccount": "$ACCOUNT_ID" },
      "ArnLike": { "aws:SourceArn": "arn:aws:aidevops:$AWS_REGION:$ACCOUNT_ID:agentspace/*" } } }] }
EOF
}

# 1. Role the agent assumes to read the account (alarms, IAM, topology)
aws iam create-role --role-name wsops-agentspace-role \
  --assume-role-policy-document "$(trust '"sts:AssumeRole"')" >/dev/null
aws iam attach-role-policy --role-name wsops-agentspace-role \
  --policy-arn arn:aws:iam::aws:policy/AIDevOpsAgentAccessPolicy
aws iam put-role-policy --role-name wsops-agentspace-role \
  --policy-name AllowResourceExplorerSLR --policy-document "{
  \"Version\": \"2012-10-17\", \"Statement\": [{ \"Effect\": \"Allow\",
  \"Action\": \"iam:CreateServiceLinkedRole\",
  \"Resource\": \"arn:aws:iam::$ACCOUNT_ID:role/aws-service-role/resource-explorer-2.amazonaws.com/AWSServiceRoleForResourceExplorer\" }] }"

# 2. Role for the operator web app (chat, Changes page)
aws iam create-role --role-name wsops-operator-role \
  --assume-role-policy-document "$(trust '["sts:AssumeRole","sts:TagSession"]')" >/dev/null
aws iam attach-role-policy --role-name wsops-operator-role \
  --policy-arn arn:aws:iam::aws:policy/AIDevOpsOperatorAppAccessPolicy

sleep 10  # IAM propagation

# 3. The Agent Space
SPACE_ID=$(aws devops-agent create-agent-space --name wsops-space \
  --description "Workshop: code change risk analysis" \
  --query agentSpace.agentSpaceId --output text)
echo "$SPACE_ID" > .space-id
echo "agent space: $SPACE_ID"

# 4. Associate this account as the monitor account
aws devops-agent associate-service --agent-space-id "$SPACE_ID" --service-id aws \
  --configuration "{\"aws\": {
    \"assumableRoleArn\": \"arn:aws:iam::$ACCOUNT_ID:role/wsops-agentspace-role\",
    \"accountId\": \"$ACCOUNT_ID\", \"accountType\": \"monitor\"}}"

# 5. Turn on the operator web app with IAM sign-in
aws devops-agent enable-operator-app --agent-space-id "$SPACE_ID" --auth-flow iam \
  --operator-app-role-arn "arn:aws:iam::$ACCOUNT_ID:role/wsops-operator-role"

aws devops-agent list-associations --agent-space-id "$SPACE_ID" \
  --query 'associations[].{service:serviceId,status:status}'
