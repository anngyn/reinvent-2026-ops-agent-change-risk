import json
import os
import sys
import unittest
from unittest import mock

os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-2")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import handler  # noqa: E402
from botocore.exceptions import ClientError  # noqa: E402


class CreateOrderTest(unittest.TestCase):
    def setUp(self):
        self.table = mock.patch.object(handler, "TABLE").start()
        self.cw = mock.patch.object(handler, "CLOUDWATCH").start()
        self.addCleanup(mock.patch.stopall)

    def metrics(self):
        return [c.kwargs["MetricData"][0]["MetricName"] for c in self.cw.put_metric_data.call_args_list]

    def test_create_writes_item_and_counts_it(self):
        resp = handler.handler({"action": "create",
                                "order": {"customer_id": "c-1", "sku": "book", "quantity": 2}}, None)
        self.assertEqual(resp["statusCode"], 201)
        self.assertTrue(self.table.put_item.called or self.table.update_item.called)
        self.assertEqual(self.metrics(), ["OrdersCreated"])

    def test_write_failure_is_counted(self):
        err = ClientError({"Error": {"Code": "AccessDeniedException"}}, "PutItem")
        self.table.put_item.side_effect = err
        self.table.update_item.side_effect = err
        resp = handler.handler({"action": "create",
                                "order": {"customer_id": "c-1", "sku": "book", "quantity": 1}}, None)
        self.assertEqual(resp["statusCode"], 502)
        self.assertEqual(json.loads(resp["body"])["error"], "AccessDeniedException")
        self.assertEqual(self.metrics(), ["OrderWriteFailures"])

    def test_unknown_action(self):
        self.assertEqual(handler.handler({"action": "delete"}, None)["statusCode"], 400)


if __name__ == "__main__":
    unittest.main()
