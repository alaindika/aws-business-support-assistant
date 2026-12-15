# CloudFormation artifact-role recovery candidate

Prepared 2026-12-15. This is an offline candidate, not a verified fix or an applied IAM
change. The owner reported that project Python and isolated SAM Python both used the
`login` credential provider and the same expected caller identity. Both failed artifact
stacks had no RoleARN. Those checks make a local SDK/provider mismatch less likely; they
do not establish the cause of the delegated provisioning failure.

AWS documents two CloudFormation execution paths: a temporary session generated from
caller credentials, or an explicitly supplied service role. The latter is the next bounded
path to test. Once attached, a stack's service role cannot simply be removed. Operators
with stack-operation permissions can use its powers through that stack, so review both the
role policy and who may operate the stack.

## Prepare only, without AWS requests

`scripts/prepare-artifact-role.py` generates five account-specific JSON files under the
Git-ignored `deployment-evidence/cfn-artifact-role` directory:

- `trust.json`: only CloudFormation may assume the role; no human or external account grant.
- `permissions.json`: one exact S3 bucket ARN in Ohio. Bucket configuration reads and the
  listed creation, configuration and deletion actions only. No object-content permissions,
  IAM, Lambda, API Gateway, Bedrock or account-wide S3 enumeration.
- `pass-role-candidate.json`: one exact execution-role ARN, passed only to CloudFormation.
  This is a review candidate, not an instruction to modify a managed owner role.
- `artifact-template.json`: one private, AES256-encrypted, owner-enforced bucket with a
  TLS-only bucket policy. It contains no application resources or model calls.
- `plan.json`: the local inputs and an explicit `offline_candidate_not_applied` state.

The helper makes no AWS requests, creates no role and refuses an existing output directory.
Bucket reads use `s3:GetBucket*` on that one bucket; writes are enumerated. These are candidate
permissions, not a claim of independently verified minimum CloudFormation handler permissions.

From the existing Windows checkout, use the prepared project Python. Supply the expected
account and **reviewed intended artifact bucket name** locally, replacing both placeholders:

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare-artifact-role.py --expected-account YOUR_PROJECT_ACCOUNT --bucket-name YOUR_REVIEWED_SUPPORT_ASSISTANT_DEMO_BUCKET
```

The name must start with `support-assistant-demo-`. This naming check does not prove bucket
ownership or absence. Do not choose a new bucket merely to avoid investigating an existing one.
Do not upload the generated JSON to GitHub or paste credential material into evidence.

## Bounded local deployment procedure

1. Read existing private evidence first. Preserve both failed-stack records and their
   initiating request IDs. Do not delete the `ROLLBACK_COMPLETE` stack or the managed SAM
   placeholder as a troubleshooting shortcut. That failed stack is not updateable as a
   normal completed stack.
2. Reuse successful current identity/credit checks while their session remains valid.
   Confirm the intended bucket is absent using actual stack resource records and S3
   evidence. A 403 is not evidence of absence. If a bucket exists or ownership is unclear,
   stop for review rather than creating a duplicate or attempting adoption blindly.
3. Inspect the generated trust, permission and template documents. Validate IAM action,
   resource and condition compatibility with AWS policy validation when available. The
   `aws:RequestedRegion=us-east-2` condition is intentional. Do not remove it or broaden
   scope after an AccessDenied without inspecting the specific failed operation.
4. Check for the exact role name in `plan.json`. If already present, inspect it rather than
   overwriting or attaching policies. If absent and current authorization permits, create
   the reviewed S3-only role **directly through IAM**, not through another CloudFormation
   stack that depends on the same failing delegation path. No managed administrative
   policy, IAM user, access key or owner-role edit is part of this candidate.
5. Confirm the operator can pass that exact role to CloudFormation. If a managed permission
   or account restriction denies role creation or passing, preserve the denial and stop.
   The prepared pass-role document must not be attached automatically to an existing
   managed role to work around that restriction.
6. Prepare a single artifact-only change set with the explicit role ARN, inline template
   body and a reviewed unused stack name. A distinct name such as
   `support-assistant-demo-artifacts-role-check` preserves the failed stack evidence; it
   must target the **same verified-absent intended bucket**, not a second bucket. Do not
   use SAM `--resolve-s3` for this check: application `--role-arn` does not establish that
   SAM's separate managed-bucket bootstrap used it. Inspect the change set and its RoleARN
   before execution. Record the actual result; stop after one credential or access failure.
7. A successful artifact stack establishes only that this S3 delegation path worked. Use
   its actual bucket output for later SAM `--s3-bucket`. **Do not pass this S3-only role to
   the application stack.** A separate application execution role needs a reviewed policy
   derived from the translated SAM resources, tightly scoped runtime-role management and
   PassRole, artifact reads, Lambda, API Gateway, logs and private index-bucket operations.
   It does not need permission to invoke Bedrock. Prepare and review that policy only after
   the bounded delegation check succeeds; do not substitute AdministratorAccess.
8. Keep the application parameters `RetrievalMode=bm25`, `ConcurrencyMode=account-pool` and
   `ModelCallsEnabled=false`. Application deployment cannot establish successful AI answers.
   Do not enable generation while Nova Lite's model-specific daily token quota is zero.

These steps require the owner's local authorized AWS session. The hosted development
workspace does not inherit the Windows login profile. No live role creation, policy
validation, change set or delegated S3 operation has been verified for this candidate here.

## Separate Bedrock issue

The owner's exact applied daily quota is `L-45E0AD92`, reported as zero and not adjustable
through Service Quotas. Its name is "Model invocation max tokens per day for Amazon Nova
Lite (doubled for cross-region calls)". AWS documents it as combined input/output tokens
across Nova Lite invocation APIs. It is model-specific, not a quota across all models.
Changing Converse to InvokeModel does not establish capacity. Missing direct on-demand RPM
and TPM entries are unverified, not proof of zero. Cross-region quota entries do not grant
usable direct in-region capacity and are not a permitted workaround for this project.

The support update was sent and visibly confirmed on 2026-12-15; a further request containing
private diagnostics has not been sent. Do not repeatedly retry inference, request unavailable
quotas, upgrade the plan or buy provisioned capacity. A different generator would require
separate verification of in-region compatibility, actual applied capacity, credit eligibility
and the application's output contract before any change or invocation.

## References

- https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/using-iam-servicerole.html
- https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-cli-command-reference-sam-deploy.html
- https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazons3.html
- https://docs.aws.amazon.com/general/latest/gr/bedrock.html
