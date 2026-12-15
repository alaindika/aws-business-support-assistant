# Validation record

Date: 2026-12-11. Python 3.12.16. Initial validation was performed locally without AWS credentials.
All tests block network connections; AWS adapter tests use botocore Stubber and dummy test credentials.

| Check | Result |
| --- | --- |
| pytest | 87 passed |
| Statement coverage | 93.58% (452/483 statements) |
| Ruff | Passed |
| cfn-lint template.yaml | Passed |
| Repeated offline baseline | Byte-identical |
| GitHub-hosted CI | Passed on commit 49c7284: https://github.com/alaindika/aws-business-support-assistant/actions/runs/48768628833 |
| AWS deployment | Not performed |
| Live model integration | Not performed |
| Live IAM unsigned-request rejection | Not performed |
| Live cost/performance measurement | Not performed |

Coverage is local automated-test statement coverage, not functional completeness or production
readiness. In particular, mocked SDK tests validate request/response handling against the SDK
contract but cannot establish model access, quota availability or cloud IAM correctness.

Executed validation commands:

```bash
ruff check .
pytest --cov=support_assistant --cov-report=term-missing --cov-report=json:results/coverage.json --cov-fail-under=80
cfn-lint template.yaml
python -m support_assistant evaluate-retrieval --output /tmp/retrieval.json
diff results/offline_bm25.json /tmp/retrieval.json
```

The dependency versions used for this check are pinned in requirements-dev.txt. No tests,
cloud generation results or business outcomes were fabricated. Test fixtures are synthetic
adapter responses, not evidence of LLM performance. results/coverage.json records the local
coverage calculation; tests can generate a fresh report without changing the baseline.

## Ohio compatibility update, 2026-12-12

The SAM generation-model default changed from Nova Micro to Nova Lite, and the live CLI
default changed from us-east-1 to us-east-2. AWS's model cards document direct in-region Nova
Lite support in Ohio and no direct in-region Nova Micro support there. This is a documented
compatibility correction, not a successful live integration test.

The updated code passed all 87 tests with 93.58% statement coverage (452/483), Ruff and
cfn-lint. The offline retrieval report was reproduced byte-for-byte. Named-profile, local
SDK login and coding-agent troubleshooting instructions were added to the runbook. The
application remains undeployed and generated-answer quality remains unmeasured.

## Build verification, 2026-12-12

Application commit c812e0550d61705adfbe6688d446c6d2e5ace5ae was checked again in the hosted
Linux development environment. All 87 tests passed with 93.58% statement coverage. Ruff,
source-template lint and built-template lint passed.

SAM CLI 1.175.0, installed separately from the pinned test environment, successfully built
the Python 3.12 arm64 function without a container. Its output directory was
`.aws-sam/build`. An isolated Python process imported the application handler and boto3
1.44.23 directly from that built function directory. No `.so` or `.pyd` extensions were
present. With model calls disabled, one direct call to the built handler returned 503
`live_usage_disabled`. This verifies packaging and the local disabled-call path; it is not
an arm64 Lambda invocation or a deployed API authentication check.

The owner's local AWS MCP report confirmed identity and model access, but the reduced
Lambda quota still blocks deployment. An AWS Settings support case was submitted and
observed Open. See [DEPLOYMENT_STATUS.md](DEPLOYMENT_STATUS.md). No application resources
were deployed and no model requests were made during this build verification.

## Account-pool alternative, 2026-12-12

The template now supports an explicit `ConcurrencyMode=account-pool` parameter. It removes
the per-function reservation through a CloudFormation condition and `AWS::NoValue`, allowing
a controlled demo to use the account's existing regional capacity. The default remains
`reserved`. Account-pool has no per-function concurrency cap and is not a spending limit.

All 88 tests passed with the same 93.58% application statement coverage (452/483), and Ruff,
source-template lint, SAM build and built-template lint passed. A new offline SAM translation
test checks that the conditional property survives translation, the model-call switch stays
wired and the generated API route retains IAM authentication. No cloud change set has been
executed and no live account-pool behavior or generated-answer quality has been measured.
The earlier reservation-specific quota blocker is not a requirement to wait for AWS Support
when choosing the explicit account-pool alternative. The cost, access and real-deployment
verification steps still apply.

## Windows setup helper

`scripts/setup-windows.ps1` was added to prepare the checkout's Python and SAM environments
outside a coding-agent sandbox that cannot clone the repository or reach GitHub. It uses
existing Git, uv and AWS CLI installations, preserves user configuration, and starts an
optional Codex deployment session with MXC and command network access. The setup stage
performs local validation and packaging, not application AWS calls.

CI parses the script using Windows PowerShell. This is a syntax check, not execution of
the setup, proof of working Windows networking or evidence of deployment. At that revision,
the application test count was 88. The script's embedded Python checks were also parsed locally.
`.gitattributes` keeps text checkouts in LF form for cross-platform manifest verification.

## BM25 deployment option, 2026-12-12

The operator reported a real Titan index-build attempt rejected with ThrottlingException
and an applied on-demand RPM quota of zero. This is separate from the offline checks.
No successful live embeddings, generated answers or deployed resources have been verified.
Actual incurred cost for that operator attempt is not independently established.

The new explicit BM25 path packages the actual corpus without embedding fields or vectors,
validates its corpus digest and uses the same lexical ranking as the saved baseline. It does
not call Titan. The template removes the embedding-model invocation permission in BM25 mode.
The API reports its retrieval mode so that lexical and dense runs are distinguishable.

All 99 automated tests passed with 94.71% application statement coverage (483/510). Tests
include both handler paths using stubbed S3 and Bedrock responses; BM25 accepts only the
generation call, while dense mode also expects a real adapter-shaped embedding request.
These are SDK-contract tests, not live model measurements. Index corruption, mode confusion,
unexpected vector fields, modified policies and overwrite attempts are rejected in tests.
The current machine-readable coverage report reflects this run; earlier counts above are
historical records. Live generation still requires usable applied answer-model capacity.

Ruff, template lint, SAM build and built-template lint passed. The built handler imported
successfully, accepted the real BM25 snapshot and returned `live_usage_disabled` with the
model-call switch off. Two local snapshots were byte-identical, with SHA256
`c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4`.
Loading that snapshot reproduced the original BM25 retrieval report exactly. These are
local packaging and retrieval checks, not evidence of a deployed API or live generation.


## Delegation recovery preparation, 2026-12-15

The owner supplied read-only findings from both failed artifact stacks: no execution
RoleARN, invalid-security-token errors, and matching login credential providers and caller
identities in project and SAM Python. The exact Nova Lite daily quota L-45E0AD92 was reported
as zero. These are owner-local account findings, not hosted AWS calls.

An offline helper now prepares an S3-only CloudFormation execution-role candidate, exact
bucket template and PassRole candidate under Git-ignored private storage. It does not call
AWS or modify IAM. Six new tests cover bucket/account scoping, no object/IAM/model grant,
private output, invalid inputs, symlink escape and overwrite rejection. All 105 tests passed
with unchanged application statement coverage, 94.71% (483/510). Ruff and cfn-lint of the
actual generated offline bucket template passed. CI now repeats that offline template check.

The 20-document BM25 snapshot was rebuilt locally and matched the owner's reported SHA256:
`c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4`.
The application implementation and template were not changed by this recovery preparation.
No execution role, IAM permission or AWS resource was created in this hosted verification.
The role candidate has not passed live IAM policy validation or delegated provisioning.
It is not a verified remedy, an application execution role or evidence of live AI generation.

## Local MCP tools, 2026-12-15

The optional stdio extension uses mcp==2.3.0 in an isolated environment. All 13 MCP tests
passed, including a real SDK client/server subprocess run over 37 scripted scenarios and
a concurrent-retry test of SQLite idempotency. All 105 core tests, Ruff and source-template
lint also passed. Core application coverage remains the earlier measured 94.71%; it is
not a coverage claim for the new MCP module.

The final protocol audit completed 217 successful tool calls, eight scripted review cases
(preview, commit, retry), and four rejected invalid-input calls. It retained the original
22/23 all-required-source hit@5 result for answerable test cases. Local timing observations
and exact source/index/case hashes are recorded in results/mcp_contract_summary.json.

MCP Inspector CLI 2.19.0 actually listed all three tools and read CUSTOM_RETURNS. Its JSON
outputs were inspected locally. No browser Inspector session, model-selected tool routing,
Claude integration, AWS call, external ticket delivery or production latency result is
claimed. The 37 cases prescribe tool sequences using existing labels; they are protocol
scenarios, not a held-out agent decision benchmark.
