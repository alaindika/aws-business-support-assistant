# Deployment status and continuation

## Verified on 2026-12-15 in AWS Ohio

CloudFormation reported `UPDATE_COMPLETE` for the application. The separate artifact
stack reached `CREATE_COMPLETE` with an S3-only execution role. Both older failed
artifact records were preserved. The application uses a different deployment role.

| Check | Observed result |
| --- | --- |
| Stack parameters | BM25, shared account concurrency, model calls disabled |
| Snapshot | 20 source sections, 7,113 bytes, SHA256 verified by a fresh build and S3 readback |
| Storage | AES256, owner enforced, public access blocked, insecure transport denied |
| API | IAM authorization on POST /ask. Unsigned request returned 403 Forbidden |
| Signed request | Lambda returned 503 with `live_usage_disabled` |
| Logging | Seven-day retention. The five inspected events included the status and omitted the test question |
| Runtime access | One index object and function log streams. No model invocation permission |
| Live generation | Skipped. Nova Lite daily quota L-45E0AD92 was zero |
| Billing | Active Free Plan with credits at both checks. Actual charges unmeasured |

Snapshot SHA256

`c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4`

The signed test exercised authentication and the disabled Lambda path. It did not
exercise cloud retrieval or generation. A shared daily quota does not demonstrate
capacity for a specific model. Recheck model access, regional quotas, compatibility
and credit coverage before granting invocation permission or enabling generation.

See [the deployed configuration](DEPLOYMENT.md) before updating or removing resources.
Private identifiers, URLs, request records and account-specific policies stay outside Git.

### Release scope

The deployment checkout passed **99 tests**. Its Lambda ZIP matched the live function
code digest. No redeployment was performed for release reconciliation. The current
source passed 105 core tests and 13 separate MCP tests on Windows. The MCP workflow
runs on Linux and Windows, including one stdio test covering 37 scripted scenarios. The MCP extension
is outside the deployed Lambda package. Scenario counts are separate from test counts.

The default stage is managed outside CloudFormation. Stack status does not establish
stage health. Follow [the stage procedure](DEPLOYMENT.md#manage-the-separate-http-api-stage)
for independent checks, updates and removal. Generation remains disabled.

## Historical record before deployment

The original setup observations and continuation checklist below predate this deployment.
Completed steps are retained for context.

Updated 2026-12-15. This revision adds an explicit BM25 deployment mode that does not call
Titan. It retains dense retrieval as a separate option and the account-pool concurrency
choice. Live answer generation still depends on usable applied Nova Lite capacity.

## Evidence and limits

| Item | Status | Evidence scope |
| --- | --- | --- |
| Automated tests | 105 passed, 94.71% statement coverage | Executed in the hosted Linux development environment |
| SAM translation | Passed; conditional concurrency, disabled-call wiring and IAM API auth retained | Offline transformation using a fictional artifact location, no AWS calls |
| Ruff and source template lint | Passed | Executed in that environment |
| SAM build | Passed with SAM CLI 1.175.0 and Python 3.12.16 | Python 3.12, arm64 target; no container required for this dependency set |
| Built template lint | Passed | Linted `.aws-sam/build/template.yaml` |
| Built package import | Passed | Imported the handler and boto3 1.44.23 from the build directory in an isolated Python process |
| Native package extensions | None found in the built function package | No `.so` or `.pyd` files; not a live arm64 runtime test |
| Built handler with model calls disabled | Returned 503 `live_usage_disabled` | One local handler call, no AWS service or model request |
| AWS identity and regional model access | Successful in the owner's local AWS MCP report | Report supplied by the owner; not independently executed in the hosted environment |
| Titan index creation | ThrottlingException; applied on-demand RPM reported as zero | Owner's private local attempt and quota report; no successful embeddings recorded |
| BM25 snapshot | Built from the actual 20 policy sections; owner reported matching local snapshot | Exact byte hash below; no embeddings or vector experiment |
| Nova Lite inference quota | Owner reports applied daily quota L-45E0AD92 = 0 | Model-specific, regional daily input/output allowance across invocation APIs; direct RPM/TPM entries absent, values unverified |
| Free Plan | FREE, ACTIVE, US$100 remaining, expiry 2027-06-11 | Owner's local Free Tier API report; point-in-time account evidence |
| Lambda concurrency | Quota 10 blocks reserved mode; account-pool option prepared | Owner's account-settings report plus offline template validation; account-pool not yet deployed |
| Quota support request | Submitted and visibly Open in AWS Settings | Independently observed in the signed-in Settings browser; private case details omitted |
| Owner's Windows build environment | Python 3.12, pinned environment, SAM 1.175.0, offline tests and build prepared | Owner's local report; do not reinstall or re-clone as a token-error remedy |
| Artifact provisioning attempts | Managed SAM placeholder REVIEW_IN_PROGRESS; dedicated artifact stack ROLLBACK_COMPLETE | Owner reports invalid-security-token errors; neither stack had an execution RoleARN |
| Local credential comparison | Project and SAM Python both used login and the same expected principal | Owner's read-only report; STS success does not validate delegated resource provisioning |
| Application stack | Does not exist | No completed application deployment, index upload or API smoke test |
| S3-only execution-role recovery candidate | Prepared offline, not applied or AWS-validated | See ARTIFACT_ROLE_RECOVERY.md; not a proven fix and not an application execution role |
| Local MCP extension | 13 tests and 37 scripted stdio scenarios passed; Inspector CLI list/read passed | No Claude, model routing or AWS requests; see MCP.md |
| Live generated answers, inference latency and cost | Not measured | No successful generation or cloud evaluation run; rejected-request cost unverified |

Installing build tools and downloading dependencies are separate from using AWS services.
SAM telemetry and EC2 credential metadata discovery were disabled for the hosted build.
There were no application AWS service calls during these local checks.
The owner's separate rejected Titan request is not part of the offline test run. Its actual
incurred cost remains unverified; the available credit balance is not a measured request cost.

### Current source snapshot and failures

The real BM25 snapshot is `artifacts/index-bm25.json`, with SHA256:

```
c0b59fa61164859d13cfa040ddcd697ca56f527648c3d429359487527da5d0d4
```

The owner reported this local byte hash. The hosted development environment also checks
reproducibility against the same source; a source snapshot is not a deployed index.

The current local build environment works. Do not repeat toolkit installation, sign-in,
cloning or quota requests to diagnose the two remaining AWS issues. Both failed artifact
paths returned "The security token included in the request is invalid"; matching provider
and STS checks do not prove the cause. No explicit CloudFormation execution role was used.
The next bounded candidate is documented in [ARTIFACT_ROLE_RECOVERY.md](ARTIFACT_ROLE_RECOVERY.md).
It grants S3 bucket operations only and has not been applied or tested against AWS.

The separate Nova Lite daily zero quota remains a live-generation blocker. The latest
read-only owner report identifies L-45E0AD92, not the cross-model daily quota. Its direct
on-demand RPM and TPM values remain unverified because those entries were absent from
both inspected quota listings. Absence alone is not a zero value.

An updated support message describing both failures was sent on 2026-12-15 and visibly
confirmed in AWS Settings. The case remained Open with no AWS response visible at that
check. Exact account, case and request identifiers stay in private evidence.

## Continue without repeating completed setup

1. Select `ConcurrencyMode=account-pool` for the controlled demonstration under the current
   reduced account quota. An AWS quota increase is not required for an unreserved function.
   This explicitly gives up the per-function cap of one; capacity is shared with other
   regional functions. Recheck the applied quota before live usage, since an increase can
   raise available concurrency. The default `reserved` mode still requires room for one
   reserved plus 100 unreserved executions. Do not open duplicate support cases or repeatedly
   request 101. The existing support request can be followed separately.
2. Keep the Free Plan and US$0 out-of-pocket requirement. Before live usage, verify current
   credits and eligibility of the selected services and model usage. An unsupported billing
   API is a retrieval limitation, not proof that credits are absent. Do not activate a paid
   plan, advanced features or a paid support trial.
3. Use the same project identity and specify `us-east-2` for application operations. The
   local `alain-aws-project` profile and a working MCP session are already established.
   Do not substitute the older root-account profile. STS does not prove a profile's local
   label or an application's configured region.
4. Preserve the working Windows checkout and prepared Python/SAM environments. Investigate
   CloudFormation delegation using the reviewed S3-only candidate. A hosted workspace does
   not inherit the owner's local AWS session; no account mutation is performed here.
5. Select `RetrievalMode=bm25` to avoid the zero-capacity Titan dependency. After the cost
   gate passes, build the real 20-document BM25 snapshot locally, record its exact SHA256
   and prepare the `support-assistant-demo` change set with `ConcurrencyMode=account-pool`,
   `RetrievalMode=bm25` and model calls disabled only after artifact provisioning works. Never substitute a fixture index or a placeholder digest to claim
   a live integration. Inspect the change set for only the documented demo resources and
   scoped role policies before executing it.
6. Upload the exact index to the private bucket from stack outputs. Verify applied Nova Lite
   capacity before enabling model calls for the controlled smoke test and evaluation.
   Check unsigned rejection, then send one
   signed smoke request before running the eight-case development set. Stop on access or
   transport failures rather than consuming credits with repeated retries.
7. Preserve actual responses, failures, token usage and timestamps. Freeze the prompt,
   source and index before held-out evaluation. Review semantic support manually. A quoted
   passage passing structural validation is not proof that the answer is correct.
8. Disable live usage after the controlled session and follow teardown instructions. Publish
   only reviewed, non-sensitive evidence. Do not describe the application as deployed or
   report live quality, cost or latency until those steps have actually run.

The authenticated API and private index are deliberate. A public source repository and
reviewed demonstration recording can show the project without exposing an anonymous,
chargeable model endpoint.
