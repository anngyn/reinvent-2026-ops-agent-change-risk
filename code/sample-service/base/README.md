# orders-api

A small order service. `src/handler.py` runs as the Lambda function
`wsops-orders-api` and stores orders in the DynamoDB table `wsops-orders`.

The execution role (`wsops-orders-api-role`) and the CloudWatch alarms are
owned by the platform team and are deployed from a separate stack, so they are
not in this repository.

Run the tests:

```bash
python -m unittest discover -s tests -v
```
