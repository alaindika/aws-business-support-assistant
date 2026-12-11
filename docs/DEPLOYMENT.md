# AWS deployment and teardown runbook

## Release status and cost gate

The owner authorized **US$0 out of pocket**. No account exists yet for this project.
No cloud resources have been created and no live model calls have been made in the initial
release. Instructions below are an unexecuted runbook until a deployment record proves otherwise.

Before any AWS call or resource creation, the owner must sign up or sign in securely, confirm
the account plan, unused credit amount, expiration, region and service coverage. No automatic
upgrade is authorized. Free credits are not a permanent free service. A budget alert is not a
hard spending cap. If credit coverage cannot be established, stop at offline validation.

Use the Free plan where eligible. Account creation, identity/payment details and acceptance
of service/model agreements must be completed or approved by the owner. Do not paste account
secrets into chat. Prefer AWS CloudShell or temporary sign-in credentials to long-lived keys.

## Prerequisites

- Python 3.12, AWS CLI, AWS SAM CLI and a verified AWS session.
- One region where both models are available to the account without unsupported cross-region
  inference. Defaults are illustrative until checked: us-east-1, amazon.nova-micro-v1:0,
  amazon.titan-embed-text-v2:0 with 256 dimensions.
- Verify actual model access and terms; do not assume Claude or Nova access from a model name.
- Confirm permissions for CloudFormation, Lambda, API Gateway, S3, IAM and CloudWatch. Review
  SAM's IAM changes before deploying. A fresh account's Lambda concurrency quota can block a
  reservation; investigate that quota rather than silently removing the limit.

## 1. Local validation, no AWS usage

```bash
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
ruff check .
pytest --cov=support_assistant --cov-report=term-missing
cfn-lint template.yaml
```

## 2. Verify model access and build the index

After the cost/access gate is satisfied, building the index makes one embedding call for each
of the 20 documents. This is real provider usage. Do not run merely to test the CLI.

```bash
python -m support_assistant build-index --allow-aws --region us-east-1 \
  --output artifacts/index.json
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('artifacts/index.json').read_bytes()).hexdigest())"
```

Record the output digest as INDEX_SHA256 and record the corpus digest and model in the index.
The index contains fictional text and embeddings. Keep local/account deployment evidence out
of version control until reviewed. Shared documentation must contain no session credentials.

## 3. Build and deploy with model calls disabled

```bash
sam build
sam deploy --guided
```

Use stack name support-assistant-demo, the verified region, the actual index digest and
ModelCallsEnabled=false. SAM may create an artifact bucket and IAM role. Review the change
set and required capabilities; do not approve unknown resources. Do not enable public auth.
No deploy workflow runs automatically in GitHub Actions.

Read IndexBucketName from the stack outputs, then upload the exact index.json to that bucket
at key index.json. Do not use a guessed bucket name. This upload consumes storage/API usage.

```bash
aws s3 cp artifacts/index.json s3://YOUR_STACK_OUTPUT_BUCKET/index.json
```

The template uses private, encrypted, TLS-only S3; IAM auth; one concurrent Lambda execution;
low request throttling targets; 7-day application log retention. These are controls, not
guarantees of zero spend or complete abuse prevention.

## 4. Enable, smoke-test and record evidence

Only after confirming remaining credits and model access, update the stack with
ModelCallsEnabled=true. Give the human demo caller execute-api:Invoke on the exact
InvokePolicyResource stack output, not every API in the account.

First verify an unsigned request is rejected. Then run one signed request, inspect logs for
redaction and record the response. The evaluate-live command signs HTTP requests using the
standard AWS credential provider chain. Its --endpoint must be the exact ApiEndpoint output.

```bash
python -m support_assistant evaluate-live --split dev --repeats 1 --allow-aws \
  --region us-east-1 --endpoint https://YOUR_API.execute-api.us-east-1.amazonaws.com/ask \
  --output deployment-evidence/dev-run.jsonl
```

This runs eight dev requests, not one. For a one-request smoke test, use the SDK signing helper
signed_request in support_assistant.cli with one question. Verify cost/access before either.
Then freeze code, prompt and index before recording test runs. HTTP failures are recorded as
errors, not refusals. Authentication or transport failures stop the run; service failures
remain in the record. Keep partial files and report attempted and completed coverage.
Two full test runs issue 58 requests, each with a query embedding and generation call.

```bash
python -m support_assistant evaluate-live --split test --repeats 2 --allow-aws \
  --region us-east-1 --endpoint https://YOUR_API.execute-api.us-east-1.amazonaws.com/ask \
  --output deployment-evidence/test-run.jsonl
python -m support_assistant review-sheet --output deployment-evidence/human-review.csv
```

Record: code commit, corpus/index/case hashes, region, model IDs, request counts, failures,
observed token usage, timestamps, unsigned rejection, log-redaction check, estimate of gross
usage and net bill after credits. Never infer a completed deployment from template validation.

## 5. Stop and remove resources

1. Set ModelCallsEnabled=false, or remove the API to stop new authenticated calls.
2. Record evidence needed for the demo and review it for secrets before publishing.
3. Empty the specific project IndexBucketName bucket. It contains only this demo index.
4. Run sam delete for the exact support-assistant-demo stack and verified region.
5. Inspect remaining SAM artifact buckets, logs and other project resources. SAM-managed build
   artifacts can outlive the application stack; delete only identified project artifacts.
6. Check Billing/Cost Explorer after reporting delays and again later for residual usage.

Redeploy before a controlled interview demonstration if needed. The repository and recorded
evidence can remain public while the chargeable endpoint is disabled.

## Official references, checked 2026-12-11

- https://aws.amazon.com/free/free-tier-faqs/
- https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html
- https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-httpapi-httpapiauth.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-titan-embed-text.html
- https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html

