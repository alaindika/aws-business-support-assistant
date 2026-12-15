# AWS deployment and teardown runbook

## Deployed configuration on 2026-12-15

See [verified results](DEPLOYMENT_STATUS.md). The disabled deployment uses an existing
private artifact bucket and explicit CloudFormation execution roles. The original guided
SAM steps below describe an alternative for a new environment. Do not run guided deploy
or automatic bucket resolution against this installation.

1. Build the policy snapshot and verify its SHA256. Package the built SAM template
   with the artifact stack output as the S3 bucket and the application stack name
   as the S3 prefix. Keep the packaged YAML private.
2. Run `scripts/render-disabled-demo.py --account ACCOUNT --packaged PATH` with project
   Python. Review the four files under the new Git-ignored deployment-evidence/disabled-review
   directory. The renderer only prepares files. It assumes the project's Ohio names.
3. For initial provisioning, review the API-only bootstrap change set. Importing the
   IAM-protected OpenAPI definition required PUT on the API collection and permission
   to tag HTTP APIs. Remove bootstrap access after capturing the assigned API ID.
4. Scope subsequent execution to that API, the exact package, function, log group,
   index bucket and PassRole to Lambda for the separate runtime role. Validate policies.
   Review the full template and parameters before an update. On this deployment the
   runtime role can read the index object and write its own logs only.
5. The default stage is managed separately. CloudFormation required a tagging action
   that Access Analyzer rejected. The operator created the stage directly using the
   API ID output and the settings in stage.json after checking the route and absence
   of a stage. Verify auto-deploy, burst 2 and rate 1. Do not create a second stage.
6. Upload index.json using the index bucket output. Compare downloaded bytes with the
   snapshot. Verify unsigned rejection and the signed disabled response. Keep all
   generated files, request IDs and endpoint details private.

For teardown, account for the separately managed stage, runtime and execution roles,
artifact bucket and packages. Verify ownership and stack dependencies before removal.
Preserve unrelated resources and historical failed stacks.

## Manage the separate HTTP API stage

**Stack status and CloudFormation drift checks do not cover the $default stage.**
The stack owns the HTTP API. The stage was created directly and can change or disappear
independently. Never create another stage to work around a mismatch. Use the project
Python with boto3. In a private operator session set AWS_PROFILE, EXPECTED_ACCOUNT
and EXPECTED_API_ID from the approved deployment record. Do not derive the expected
values from the live response under review. Run the following setup in one Python
session before any operation. It makes read-only requests.

```python
import os
import boto3

def require(ok):
    if not ok:
        raise RuntimeError("Unexpected deployment state. Stop and review.")

region = "us-east-2"
session = boto3.Session(profile_name=os.environ["AWS_PROFILE"], region_name=region)
account = session.client("sts").get_caller_identity()["Account"]
require(account == os.environ["EXPECTED_ACCOUNT"])
cfn = session.client("cloudformation")
stack = cfn.describe_stacks(StackName="support-assistant-demo")["Stacks"][0]
require(stack["StackStatus"] in {"CREATE_COMPLETE", "UPDATE_COMPLETE"})
out = {x["OutputKey"]: x["OutputValue"] for x in stack["Outputs"]}
api = out["ApiId"]
require(api == os.environ["EXPECTED_API_ID"])
require(out["ApiEndpoint"] == f"https://{api}.execute-api.{region}.amazonaws.com/ask")
require(out["ModelCallsEnabled"] == "false")
gw = session.client("apigatewayv2")
require(gw.get_api(ApiId=api)["ProtocolType"] == "HTTP")
routes = gw.get_routes(ApiId=api)
require(len(routes["Items"]) == 1 and not routes.get("NextToken"))
route = routes["Items"][0]
require(route["RouteKey"] == "POST /ask" and route["AuthorizationType"] == "AWS_IAM")
target = {"ApiId": api, "StageName": "$default"}
before = gw.get_stage(**target)
require(before["StageName"] == "$default" and not before.get("RouteSettings"))
settings = dict(ThrottlingBurstLimit=2, ThrottlingRateLimit=1.0, DetailedMetricsEnabled=False)

def verify_stage():
    current = gw.get_stage(**target)
    require(current["AutoDeploy"] and not current.get("RouteSettings"))
    require(all(current["DefaultRouteSettings"].get(k) == v for k, v in settings.items()))
    deployment = gw.get_deployment(ApiId=api, DeploymentId=current["DeploymentId"])
    require(deployment["DeploymentStatus"] == "DEPLOYED")
    print("Default stage verified")

verify_stage()
```

**Update only under separate authorization.** Review the private before-state and
pending API changes first. Auto-deploy can publish them. If only the default settings
need restoring, repeat the identity and target checks above, then use this block
instead of the final verification call. Stop on unexpected overrides or ownership
changes. This does not replace routes or modify another stage.

```python
gw.update_stage(**target, AutoDeploy=True, DefaultRouteSettings=settings)
verify_stage()
```

**Teardown only under separate authorization.** Before deleting the parent stack,
repeat setup and verification. Confirm no other stages or external dependents would
be affected by deleting the parent API. Remove only this API's literal default stage.
Only a not-found response for that stage confirms removal. Stop on any other error.

```python
stages = gw.get_stages(ApiId=api)
require(not stages.get("NextToken") and [s["StageName"] for s in stages["Items"]] == ["$default"])
gw.delete_stage(**target)
try:
    gw.get_stage(**target)
except gw.exceptions.NotFoundException:
    print("Default stage removed")
else:
    raise RuntimeError("Stage still present. Stop before deleting the stack.")
```

## Cost gate

Before resource creation or model usage, the owner must sign up or sign in securely, confirm
the account plan, unused credit amount, expiration, region and service coverage. No automatic
upgrade is authorized. Free credits are not a permanent free service. A budget alert is not a
hard spending cap. If credit coverage cannot be established, stop at offline validation.

Use the Free plan where eligible. Account creation, identity/payment details and acceptance
of service/model agreements must be completed or approved by the owner. Do not paste account
secrets into chat. Prefer AWS CloudShell or temporary sign-in credentials to long-lived keys.

## Prerequisites

- Python 3.12, AWS CLI, AWS SAM CLI and a verified AWS session.
- One region where the selected models have usable applied quotas without unsupported
  cross-region inference. Dense retrieval needs both models; BM25 needs only the answer
  model. The selected region is us-east-2 (Ohio). Defaults are amazon.nova-lite-v1:0
  and amazon.titan-embed-text-v2:0 with 256 dimensions. AWS documents direct in-region Nova
  Lite support in Ohio. Nova Micro is not a suitable direct model ID in Ohio because it
  requires cross-region inference there. Do not use a `us.` inference profile as a workaround
  for the new experience's region restrictions.
- Verify actual model access and terms; do not assume Claude or Nova access from a model name.
- Confirm permissions for CloudFormation, Lambda, API Gateway, S3, IAM and CloudWatch. Review
  SAM's IAM changes before deploying. A fresh account's Lambda concurrency quota can block a
  reservation. Choose a documented concurrency mode before deploying; do not silently
  remove the reservation or describe request throttling as a concurrency cap.

### Concurrency modes and the reduced account quota

The selected project reported 10 total and 10 unreserved Lambda executions. The template
reserves one execution. AWS requires at least 100 executions to remain unreserved, so this
default configuration cannot deploy with the current applied quota. Lambda can still run
without a per-function reservation using the account's shared unreserved pool.

A Service Quotas request for 101 was rejected because the API required a requested value
greater than its standard default of 1,000. This was an input-validation rejection, not an
approved or pending increase. Do not repeatedly submit 101 or request 1,001 just to pass
that validation. An AWS Settings support case was submitted asking how to restore the
standard quota or permit the one-execution reservation while retaining the Free Plan.
The quota remains unresolved, but waiting for an increase is optional for a controlled demo.

The `ConcurrencyMode` parameter provides an explicit choice:

| Value | Behavior | Requirement and tradeoff |
| --- | --- | --- |
| `reserved` (default) | Reserves and caps the function at one execution | Account must have room for that reservation plus 100 unreserved executions |
| `account-pool` | Omits `ReservedConcurrentExecutions` | Uses shared regional capacity with no per-function concurrency cap |

For the new project with a reported quota of 10, select `ConcurrencyMode=account-pool` to
remove this reservation-specific deployment blocker. This does not request a quota increase,
provision capacity, upgrade the plan or bypass an AWS restriction. It intentionally gives up
the one-execution cap. Recheck the account quota before live usage; the template does not
enforce a maximum account quota of 10, and a later AWS increase can increase possible
concurrency. Other functions share the same pool. An AWS Support quota approval is not a
prerequisite for this mode.

Keep IAM authentication, private S3, model calls disabled during deployment and sequential
test requests. The gateway's throttling targets are best effort, not a hard concurrency or
spending cap. Limit access to the demo operator and disable model calls after the session.

See [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md) for evidence, remaining work and the
bounded continuation procedure. A successful build is not evidence of cloud deployment.

## 0. Named profile and local coding-agent setup

Use the dedicated CLI profile `alain-aws-project`. An earlier session authenticated to a
different AWS account. Compare the full identity with the selected project's account ID in
AWS Settings, rather than treating any successful login as the correct project. Keep the
actual account ID and credentials out of shared source and screenshots.

```powershell
$env:AWS_PROFILE = "alain-aws-project"
$env:AWS_DEFAULT_REGION = "us-east-2"
aws sts get-caller-identity --profile alain-aws-project --region us-east-2 --no-cli-pager
aws configure get region --profile alain-aws-project
```

These environment variables also select the profile for Python SDK and SAM commands in
that terminal. In Bash, use `export AWS_PROFILE=alain-aws-project` and
`export AWS_DEFAULT_REGION=us-east-2`. Check that no older explicit credential environment
variables override the intended profile; never print their values. When using `aws login`
credentials with the local Python SDK, install the CRT extra into the project virtual
environment: `python -m pip install "boto3[crt]==1.44.23"`. AWS documents console-login
credentials as a feature that requires this extra. Lambda's role credentials do not require
that local-login dependency. Actual local SDK sign-in remains an integration check.

Agent Toolkit setup is optional for deployment. If used, it installs local coding-agent
skills and configures MCP; it does not connect a separate browser chat to the local machine.
Its setup service uses us-east-1 even though application resources must stay in us-east-2.
Follow the official setup instructions, preserve existing agent configuration, explicitly
pass the named profile to the generated MCP server, and verify its operations region.
Automatic-update hooks are separate from MCP and need not be trusted to continue.

If a local agent cannot run even a file read or a command such as `Get-Location`, do not
diagnose that as failed AWS authentication. Stop repeated checks, record the actual execution
error, and restart the local agent in the project directory. Keep its normal sandbox enabled.
An identity check in ordinary PowerShell can distinguish a local agent failure from an AWS
credential error. Do not repeatedly sign in or change permissions to fix a failed file read.

One observed local failure was `helper_sandbox_lock_failed` followed by
`SetNamedSecurityInfoW sandbox dir failed: 5` for the coding agent's sandbox directory.
This is a local Windows sandbox setup failure, separate from the working AWS MCP session.
Do not disable the sandbox or broadly rewrite filesystem permissions to work around it.
OpenAI documents a one-command MXC compatibility check for supported Windows devices:

```powershell
codex -c windows.sandbox=mxc sandbox --include-managed-config --permission-profile :workspace -- cmd.exe /d /c echo MXC_OK
$LASTEXITCODE
```

Expected success is `MXC_OK` and exit code 0. This checks an alternative sandbox without
changing the saved configuration. The owner subsequently reported `MXC_OK` and exit code 0;
device support and managed policy still apply. If it fails, preserve the exact error and
use the documented native sandbox setup procedure instead of repeatedly attempting builds.

## 1. Local validation, no AWS usage

### Windows preparation outside the coding-agent sandbox

If MXC starts successfully but repository cloning fails with protected `.git` paths or a
GitHub resolution error inside the sandbox, prepare the checkout and tools in ordinary
PowerShell first. These errors do not establish that ordinary Windows networking is broken.
Workspace-write can protect Git metadata and keep command networking disabled by default.

The repository provides `scripts/setup-windows.ps1`. Run it from an actual Git clone in
ordinary PowerShell, passing the expected project account ID locally. It installs Python
3.12 through the existing uv command, uses a seeded project virtual environment, installs
the pinned test dependencies and local-login CRT extra, installs SAM CLI 1.175.0 into an
isolated `build-tools/sam` environment, then runs offline checks and `sam build`.
It does not create AWS resources, invoke models, change Windows ACLs or replace user config.
Existing environments with an incompatible Python version are preserved and reported.
Committed text uses LF checkout endings through `.gitattributes`, so the source manifest
can be checked on Windows without changing the user's global Git line-ending settings.

The optional `-StartCodex` switch then launches Codex using MXC, workspace-write, command
network access and on-request approvals for that session. Outbound network access is needed
for package downloads and AWS operations; this switch does not add a domain allowlist.
It leaves the filesystem sandbox enabled and does not change the saved MCP configuration
or trust update hooks. Machine-managed requirements still take precedence.

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\setup-windows.ps1 -ExpectedAccount YOUR_12_DIGIT_PROJECT_ACCOUNT -StartCodex
```

The execution policy above applies to the new PowerShell process, not a permanent user or
machine setting. The expected account ID is supplied locally and is not stored in source.
The setup script is intended for Windows PowerShell 5.1. The owner subsequently reported
Python 3.12, the pinned application environment, isolated SAM and a successful local build.
Preserve that prepared checkout; do not reinstall tools to diagnose delegated AWS token errors.

```bash
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
ruff check .
pytest --cov=support_assistant --cov-report=term-missing
cfn-lint template.yaml
```

## 2. Select retrieval mode and build the real source snapshot

Authorization, regional availability and credits do not establish nonzero inference capacity.
The owner reported zero applied Titan embedding RPM. Do not retry that model until capacity
is available. AWS documents RPM, rather than TPM, as the relevant embedding throttle.

Choose exactly one retrieval path:

| RetrievalMode | Snapshot | Provider dependency |
| --- | --- | --- |
| `bm25` | Real policy documents, corpus digest and lexical-mode metadata | No embedding model; Nova Lite capacity still required for answers |
| `dense` (template default) | Real policy documents and Titan vectors | Nonzero Titan and Nova Lite capacity |

### BM25 option for the zero-Titan-quota project

This command is entirely local. It packages the actual 20 fictional policy documents, not
mock vectors or a fabricated embedding result. The BM25 snapshot rejects vector fields and
embedding metadata. The runtime verifies its full SHA256 and corpus digest before retrieval.

```bash
python -m support_assistant build-index --retrieval-mode bm25 --output artifacts/index-bm25.json
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('artifacts/index-bm25.json').read_bytes()).hexdigest())"
```

Deploy this snapshot with `RetrievalMode=bm25`. The template removes the embedding-model
invocation permission for this mode. Nova Lite authorization, in-region availability and
applied on-demand/shared quotas must still be checked before enabling model calls. If those
quotas are also zero, do not claim live answer generation or repeatedly invoke the model.

### Dense option when actual embedding capacity is available

After the cost, quota and access gates pass, this command makes one real embedding request
for each of the 20 documents. It is provider usage, not an offline test.

```bash
python -m support_assistant build-index --allow-aws --region us-east-2 \
  --output artifacts/index.json
python -c "import hashlib,pathlib; print(hashlib.sha256(pathlib.Path('artifacts/index.json').read_bytes()).hexdigest())"
```

Record the selected snapshot digest as INDEX_SHA256 and its mode/corpus digest in the evidence.
A dense index contains fictional text and real embeddings; BM25 contains text without vectors.
The CLI refuses to overwrite existing snapshot paths. Keep local/account deployment evidence out
of version control until reviewed. Shared documentation must contain no session credentials.

## 3. Build and deploy with model calls disabled

**Current account-specific prerequisite:** both artifact-provisioning paths failed with an
invalid-security-token error, despite matching local SDK caller identities. Neither stack
used an execution RoleARN. Follow [ARTIFACT_ROLE_RECOVERY.md](ARTIFACT_ROLE_RECOVERY.md) for
the offline S3-only service-role candidate and bounded delegation check. Do not repeat
`--guided` or `--resolve-s3` against these failures. A service role is a supported alternative,
not an established fix. The S3-only role cannot deploy the application. Nova Lite's reported
daily zero allowance also prevents the generated-answer smoke test, independently of S3.

The commands below are the general deployment path after those prerequisites are resolved.

```bash
sam build
sam deploy --guided
```

Use stack name support-assistant-demo, region us-east-2, GenerationModelId=amazon.nova-lite-v1:0,
the actual selected snapshot digest and ModelCallsEnabled=false. For the reduced-quota project,
explicitly set ConcurrencyMode=account-pool and RetrievalMode=bm25. The default reserved mode
still requires sufficient concurrency quota; default dense mode still requires Titan capacity.
SAM may create an artifact bucket and
IAM role. Review the change
set and required capabilities; do not approve unknown resources. Do not enable public auth.
No deploy workflow runs automatically in GitHub Actions.

Read IndexBucketName from the stack outputs, then upload the exact index.json to that bucket
at key index.json. For BM25, use artifacts/index-bm25.json; for dense, use artifacts/index.json.
Do not use a guessed bucket name. This upload consumes storage/API usage.

```bash
aws s3 cp artifacts/index-bm25.json s3://YOUR_STACK_OUTPUT_BUCKET/index.json
```

The template uses private, encrypted, TLS-only S3; IAM auth; an explicit concurrency mode;
low request throttling targets; and 7-day application log retention. Only reserved mode
caps the function at one execution. These are controls, not guarantees of zero spend or
complete abuse prevention. Record the ConcurrencyMode stack output with the deployment evidence.
Also record RetrievalMode. A deployed stack with model calls disabled is infrastructure
evidence, not a working live AI answer demonstration.

## 4. Enable, smoke-test and record evidence

Only after confirming remaining credits, model access and usable applied answer-model quotas,
update the stack with
ModelCallsEnabled=true. Give the human demo caller execute-api:Invoke on the exact
InvokePolicyResource stack output, not every API in the account.

First verify an unsigned request is rejected. Then run one signed request, inspect logs for
redaction and record the response. The evaluate-live command signs HTTP requests using the
standard AWS credential provider chain. Its --endpoint must be the exact ApiEndpoint output.

```bash
python -m support_assistant evaluate-live --split dev --repeats 1 --allow-aws \
  --region us-east-2 --endpoint https://YOUR_API.execute-api.us-east-2.amazonaws.com/ask \
  --output deployment-evidence/dev-run.jsonl
```

This runs eight dev requests, not one. For a one-request smoke test, use the SDK signing helper
signed_request in support_assistant.cli with one question. Verify cost/access before either.
Then freeze code, prompt and index before recording test runs. HTTP failures are recorded as
errors, not refusals. Authentication or transport failures stop the run; service failures
remain in the record. Keep partial files and report attempted and completed coverage.
Two full test runs issue 58 HTTP requests. BM25 makes no embedding requests and skips
generation when no source is retrieved. Dense retrieval also requires query embedding
capacity. Record actual provider usage instead of assuming every request made both calls.

```bash
python -m support_assistant evaluate-live --split test --repeats 2 --allow-aws \
  --region us-east-2 --endpoint https://YOUR_API.execute-api.us-east-2.amazonaws.com/ask \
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
4. Complete the separate stage teardown above before deleting the parent API. Run sam delete for the exact support-assistant-demo stack and verified region.
5. Inspect remaining SAM artifact buckets, logs and other project resources. SAM-managed build
   artifacts can outlive the application stack; delete only identified project artifacts.
6. Check Billing/Cost Explorer after reporting delays and again later for residual usage.

Redeploy before a controlled interview demonstration if needed. The repository and recorded
evidence can remain public while the chargeable endpoint is disabled.

## Official references, checked 2026-12-12; recovery references checked 2026-12-15

- https://aws.amazon.com/free/free-tier-faqs/
- https://docs.aws.amazon.com/accounts/latest/reference/supported-services-sign-up-new.html
- https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-httpapi-httpapiauth.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-parameters-titan-embed-text.html
- https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html
- https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-micro.html
- https://raw.githubusercontent.com/aws/agent-toolkit-for-aws/refs/heads/main/setup-instructions/setup.md
- https://docs.aws.amazon.com/boto3/latest/guide/quickstart.html
- https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html
- https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html
- https://learn.chatgpt.com/docs/windows/windows-sandbox
- https://learn.chatgpt.com/docs/agent-approvals-security
- https://learn.chatgpt.com/docs/config-file/config-advanced
- https://docs.astral.sh/uv/guides/tools/
- https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html
- https://docs.aws.amazon.com/general/latest/gr/bedrock.html


- https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-iam-servicerole.html
- https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-cli-command-reference-sam-deploy.html
