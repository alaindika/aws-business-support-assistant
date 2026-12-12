# Deployment status and continuation

Updated 2026-12-12. Application source validated at commit
`c812e0550d61705adfbe6688d446c6d2e5ace5ae`. Documentation added after that check does not
change application code, model IDs or infrastructure settings.

## Evidence and limits

| Item | Status | Evidence scope |
| --- | --- | --- |
| Automated tests | 87 passed, 93.58% statement coverage | Executed in the hosted Linux development environment |
| Ruff and source template lint | Passed | Executed in that environment |
| SAM build | Passed with SAM CLI 1.175.0 and Python 3.12.16 | Python 3.12, arm64 target; no container required for this dependency set |
| Built template lint | Passed | Linted `.aws-sam/build/template.yaml` |
| Built package import | Passed | Imported the handler and boto3 1.44.23 from the build directory in an isolated Python process |
| Native package extensions | None found in the built function package | No `.so` or `.pyd` files; not a live arm64 runtime test |
| Built handler with model calls disabled | Returned 503 `live_usage_disabled` | One local handler call, no AWS service or model request |
| AWS identity and regional model access | Successful in the owner's local AWS MCP report | Report supplied by the owner; not independently executed in the hosted environment |
| Free Plan | FREE, ACTIVE, US$100 remaining, expiry 2027-06-11 | Owner's local Free Tier API report; point-in-time account evidence |
| Lambda concurrency | Blocked: applied quota 10 | Owner's local account-settings report |
| Quota support request | Submitted and visibly Open in AWS Settings | Independently observed in the signed-in Settings browser; private case details omitted |
| Owner's local coding-agent shell | Blocked by a Windows sandbox permission error | Local error supplied by the owner; not repaired by the hosted build |
| Deployed application resources | Not created | No completed deployment or stack outputs |
| Live generated answers, latency and cost | Not measured | No live model requests or cloud evaluation runs |

Installing build tools and downloading dependencies are separate from using AWS services.
SAM telemetry and EC2 credential metadata discovery were disabled for the hosted build.
There were no application AWS service calls during these local checks.

## Continue without repeating completed setup

1. Read the existing support case. Do not open duplicates, repeatedly request 101, or ask
   for more than the standard quota merely to satisfy API input validation. Recheck the
   applied Lambda quota after AWS reports that it changed. The template's reservation of
   one must leave the required 100 executions unreserved.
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
5. After the quota and cost gates pass, follow the runbook: build the real 20-document Titan
   index, record its exact SHA256, and prepare the `support-assistant-demo` change set with
   model calls disabled. Never substitute a fixture index or a placeholder digest to claim
   a live integration. Inspect the change set for only the documented demo resources and
   scoped role policies before executing it.
6. Upload the exact index to the private bucket from stack outputs. Enable model calls only
   for the controlled smoke test and evaluation. Check unsigned rejection, then send one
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
