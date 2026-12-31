#!/usr/bin/env bash
# The "production" the reviews are checked against: one DynamoDB table, one
# Lambda function, its execution role, and two CloudWatch alarms.
set -euo pipefail
: "${AWS_REGION:=us-east-2}"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
HERE=$(cd "$(dirname "$0")" && pwd)
SRC="$HERE/../sample-service/repo/src"
TABLE=wsops-orders FN=wsops-orders-api ROLE=wsops-orders-api-role

# DynamoDB table, on-demand
aws dynamodb create-table --table-name $TABLE \
  --attribute-definitions AttributeName=order_id,AttributeType=S \
  --key-schema AttributeName=order_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST >/dev/null
aws dynamodb wait table-exists --table-name $TABLE

# Execution role: logs, PutItem/GetItem on the table, metrics in one namespace
aws iam create-role --role-name $ROLE --assume-role-policy-document '{
  "Version": "2012-10-17", "Statement": [{ "Effect": "Allow",
  "Principal": { "Service": "lambda.amazonaws.com" }, "Action": "sts:AssumeRole" }] }' >/dev/null
aws iam attach-role-policy --role-name $ROLE \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam put-role-policy --role-name $ROLE --policy-name wsops-orders-table-access \
  --policy-document "$(sed "s/<REGION>/$AWS_REGION/; s/<ACCOUNT_ID>/$ACCOUNT_ID/" "$HERE/orders-api-policy.json")"
sleep 10  # IAM propagation

# Lambda function
(cd "$SRC" && zip -q /tmp/wsops-orders-api.zip handler.py)
aws lambda create-function --function-name $FN --runtime python3.13 --architectures arm64 \
  --handler handler.handler --zip-file fileb:///tmp/wsops-orders-api.zip \
  --role arn:aws:iam::$ACCOUNT_ID:role/$ROLE --timeout 3 --memory-size 128 \
  --environment "Variables={TABLE_NAME=$TABLE}" >/dev/null
aws lambda wait function-active-v2 --function-name $FN

# Alarms
aws cloudwatch put-metric-alarm --alarm-name wsops-orders-api-errors \
  --alarm-description "orders-api Lambda errors" \
  --namespace AWS/Lambda --metric-name Errors --dimensions Name=FunctionName,Value=$FN \
  --statistic Sum --period 60 --evaluation-periods 1 --threshold 1 \
  --comparison-operator GreaterThanOrEqualToThreshold --treat-missing-data notBreaching
aws cloudwatch put-metric-alarm --alarm-name wsops-order-write-failures \
  --alarm-description "Pages on-call: orders are failing to save" \
  --namespace WsOps/Orders --metric-name OrderWriteFailures --dimensions Name=Service,Value=orders-api \
  --statistic Sum --period 60 --evaluation-periods 1 --threshold 1 \
  --comparison-operator GreaterThanOrEqualToThreshold --treat-missing-data notBreaching

# A little traffic so the metrics exist
for i in 1 2 3; do
  aws lambda invoke --function-name $FN --cli-binary-format raw-in-base64-out \
    --payload '{"action":"create","order":{"customer_id":"c-'$i'","sku":"book","quantity":1}}' \
    /tmp/wsops-out.json >/dev/null && cat /tmp/wsops-out.json && echo
done
