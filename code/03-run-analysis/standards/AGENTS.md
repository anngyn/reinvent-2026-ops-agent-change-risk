# Review standards for the Orders team

These rules apply to every code change review for the orders-api service.

## Block the change if it

- logs a whole request or event, or logs a customer's email, phone number, or address;
- stores a customer's email, phone number, or address without a ticket that approves it;
- adds an IAM statement with "*" as the action or the resource.

## Deploy with caution if it

- changes retry, timeout, or memory behavior;
- adds new logic without a unit test that covers it.

## Otherwise

Small, tested changes that follow the rules above are a standard deployment.
