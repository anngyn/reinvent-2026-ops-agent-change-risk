#!/usr/bin/env bash
# Deploy one branch of the sample service to wsops-orders-api, send a few
# creates, and show what the alarms do. Use it to check a review's verdict.
#   ./ground_truth.sh change/4-idempotent-create
#   ./ground_truth.sh change/5-metric-names missing-table   # also break the table name
#   ./ground_truth.sh main                                  # restore
set -euo pipefail
: "${AWS_REGION:=us-east-2}"
BRANCH=$1 MODE=${2:-}
HERE=$(cd "$(dirname "$0")" && pwd)
REPO="$HERE/../sample-service/repo"
FN=wsops-orders-api

git -C "$REPO" show "$BRANCH:src/handler.py" > /tmp/handler.py
(cd /tmp && rm -f wsops-gt.zip && zip -q wsops-gt.zip handler.py)
aws lambda update-function-code --function-name $FN --zip-file fileb:///tmp/wsops-gt.zip >/dev/null
aws lambda wait function-updated-v2 --function-name $FN
TABLE=wsops-orders
[ "$MODE" = missing-table ] && TABLE=wsops-orders-missing
aws lambda update-function-configuration --function-name $FN \
  --environment "Variables={TABLE_NAME=$TABLE}" >/dev/null
aws lambda wait function-updated-v2 --function-name $FN
echo "deployed $BRANCH (TABLE_NAME=$TABLE) at $(date -u +%T)"

[ "$BRANCH" = main ] && exit 0
for i in 1 2 3; do
  aws lambda invoke --function-name $FN --cli-binary-format raw-in-base64-out \
    --payload '{"action":"create","order":{"customer_id":"c-gt'$i'","sku":"book","quantity":1,"idempotency_key":"k-gt'$i'"}}' \
    /tmp/wsops-gt.json >/dev/null
  echo "create $i -> $(cat /tmp/wsops-gt.json)"
done

echo "waiting 3 minutes for the alarms to evaluate..."
sleep 180
aws cloudwatch describe-alarms --alarm-names wsops-order-write-failures wsops-orders-api-errors \
  --query 'MetricAlarms[].[AlarmName,StateValue,StateUpdatedTimestamp]' --output text
aws cloudwatch list-metrics --namespace WsOps/Orders --query 'Metrics[].MetricName' --output text
