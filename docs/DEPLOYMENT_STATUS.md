# Deployment status and continuation

Updated 2026-12-12. This revision adds an explicit BM25 deployment mode that does not call
Titan. It retains dense retrieval as a separate option and the account-pool concurrency
choice. Live answer generation still depends on usable applied Nova Lite capacity.

## Evidence and limits

| Item | Status | Evidence scope |
| --- | --- | --- |
| Automated tests | 99 passed, 94.71% statement coverage | Executed in the hosted Linux development environment |
| SAM translation | Passed; conditional concurrency, disabled-call wiring and IAM API auth retained | Offline transformation using a fictional artifact location, no AWS calls |
| Ruff and source template lint | Passed | Executed in that environment |
| SAM build | Passed with SAM CLI 1.175.0 and Python 3.12.16 | Python 3.12, arm64 target; no container required for this dependency set |
| Built template lint | Passed | Linted `.aws-sam/build/template.yaml` |
| Built package import | Passed | Imported the handler and boto3 1.44.23 from the build directory in an isolated Python process |
| Native package extensions | None found in the built function package | No `.so` or `.pyd` files; not a live arm64 runtime test |
| Built handler with model calls disabled | Returned 503 `live_usage_disabled` | One local handler call, no AWS service or model request |
| AWS identity and regional model access | Successful in the owner's local AWS MCP report | Report supplied by the owner; not independently executed in the hosted environment |
| Titan index creation | ThrottlingException; applied on-demand RPM reported as zero | Owner's private local attempt and quota report; no successful embeddings recorded |
| BM25 alternative | Implemented and locally tested using the actual 20 policy sections | No embedding request or fabricated vector artifact |
| Nova Lite inference quota | Not yet established here | Authorization alone does not establish nonzero applied capacity |
| Free Plan | FREE, ACTIVE, US$100 remaining, expiry 2027-06-11 | Owner's local Free Tier API report; point-in-time account evidence |
| Lambda concurrency | Quota 10 blocks reserved mode; account-pool option prepared | Owner's account-settings report plus offline template validation; account-pool not yet deployed |
| Quota support request | Submitted and visibly Open in AWS Settings | Independently observed in the signed-in Settings browser; private case details omitted |
| Owner's local coding-agent shell | MXC starts; repository, network and tool preparation remain pending | Owner's reports; ordinary-PowerShell setup helper not yet run there |
| Deployed application resources | Not created | No completed deployment or stack outputs |
| Live generated answers, latency and cost | Not measured | No successful generation or cloud evaluation run; rejected-request cost unverified |

Installing build tools and downloading dependencies are separate from using AWS services.
SAM telemetry and EC2 credential metadata discovery were disabled for the hosted build.
There were no application AWS service calls during these local checks.
The owner's separate rejected Titan request is not part of the offline test run. Its actual
incurred cost remains unverified; the available credit balance is not a measured request cost.

### Windows preparation update

The owner subsequently reported `MXC_OK` with exit code 0. Local command startup therefore
works with MXC, but the next local-agent run reported protected Git metadata, no GitHub
name resolution inside the sandbox, Python 3.11 and no SAM CLI. Those are separate from
AWS identity and model access, which remained successful in the supplied report.

`scripts/setup-windows.ps1` prepares tools and performs the local build in ordinary
PowerShell, then optionally opens MXC with workspace-write and session network access.
It does not perform AWS deployment itself. Windows PowerShell syntax is checked separately
in CI; this does not establish successful execution of the full setup on the owner's PC.
See the Windows preparation section of [DEPLOYMENT.md](DEPLOYMENT.md).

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
4. Resolve the Windows sandbox startup error once using the official procedure linked in
   [DEPLOYMENT.md](DEPLOYMENT.md), or use an authorized execution environment that already
   has the correct temporary AWS session. A hosted build does not transfer the owner's
   local credentials or repair Windows permissions.
5. Select `RetrievalMode=bm25` to avoid the zero-capacity Titan dependency. After the cost
   gate passes, build the real 20-document BM25 snapshot locally, record its exact SHA256
   and prepare the `support-assistant-demo` change set with `ConcurrencyMode=account-pool`,
   `RetrievalMode=bm25` and model calls disabled. Never substitute a fixture index or a placeholder digest to claim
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
