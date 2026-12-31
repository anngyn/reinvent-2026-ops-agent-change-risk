"""orders-api: create and read orders in DynamoDB.

Deployed as the Lambda function wsops-orders-api. The execution role and
the CloudWatch alarms are owned by the platform team and live outside this
repository.
"""
import json
import os
import time
import uuid

import boto3
from botocore.exceptions import ClientError

TABLE = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "wsops-orders"))
CLOUDWATCH = boto3.client("cloudwatch")
NAMESPACE = "WsOps/Orders"


def emit(metric_name, value=1):
    CLOUDWATCH.put_metric_data(
        Namespace=NAMESPACE,
        MetricData=[{
            "MetricName": metric_name,
            "Value": value,
            "Unit": "Count",
            "Dimensions": [{"Name": "Service", "Value": "orders-api"}],
        }],
    )


def create_order(body):
    order = {
        "order_id": str(uuid.uuid4()),
        "customer_id": body["customer_id"],
        "sku": body["sku"],
        "quantity": int(body["quantity"]),
        "created_at": int(time.time()),
    }
    try:
        TABLE.put_item(Item=order)
    except ClientError as err:
        emit("OrderWriteFailures")
        return {"statusCode": 502, "body": json.dumps({"error": err.response["Error"]["Code"]})}
    emit("OrdersCreated")
    return {"statusCode": 201, "body": json.dumps({"order_id": order["order_id"]})}


def get_order(order_id):
    item = TABLE.get_item(Key={"order_id": order_id}).get("Item")
    if item is None:
        return {"statusCode": 404, "body": json.dumps({"error": "not found"})}
    return {"statusCode": 200, "body": json.dumps(item, default=str)}


def handler(event, context):
    action = event.get("action")
    if action == "create":
        return create_order(event["order"])
    if action == "get":
        return get_order(event["order_id"])
    return {"statusCode": 400, "body": json.dumps({"error": f"unknown action {action!r}"})}
