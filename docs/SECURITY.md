# Security and failure model

This is a small demonstration, not a production security assessment.

| Boundary or failure | Implemented control | Remaining limitation |
| --- | --- | --- |
| Anonymous model usage | IAM-authenticated gateway route | Live IAM negative tests are pending |
| Unexpected service spend | Live CLI opt-in; model calls disabled in template | Budgets/throttling are not guaranteed billing caps |
| Concurrent requests | Default one-execution reservation; explicit account-pool alternative | Account-pool has no per-function cap; IAM and gateway throttles do not replace that cap |
| Public source storage | S3 public-access block, encryption, TLS-only bucket policy | Account permissions still require review |
| Broad application privileges | Read one index object; invoke configured foundation models | SAM default logging role also grants logging permissions |
| Index corruption | Full-object SHA256 plus corpus/model/dimension checks | Authorized operator can still publish a bad policy |
| Embedding capacity unavailable | Explicit BM25 mode uses real source text and removes embedding invocation permission | Answer-model capacity remains required; lexical vocabulary misses remain |
| Fabricated references | Retrieved-source membership and exact-substring validation | Does not verify semantic entailment |
| Prompt injection | Treat question/source text as data; fixed system prompt; no action tools | Prompt-only defense is not a proven isolation mechanism |
| Customer data in logs | Application logs only request ID and HTTP status | AWS access/audit logs and account configuration must also be reviewed |
| Model truncation or upstream failure | Generic 503; no invented fallback answer | A failed/timeout request may still incur provider usage |
| Oversized input | Question/body/source/output bounds | No production abuse or load assessment |
| Credential exposure | Standard AWS credential chain; no secrets in source | Operator must protect credentials and check commits |

Only fictional data may be sent during the demonstration. Do not upload private team assets,
clinical data, customer requests, payment details or employer documents. Do not log raw
exception text from providers because it can contain request contents or infrastructure details.

Use temporary credentials for human access where available and MFA on the account. Do not
paste secret access keys into chat or commit them to the repository. Never put cloud
credentials into a frontend. This release contains no automatic cloud deployment workflow.

Before enabling the endpoint, confirm US$0 authorization can be respected by the actual
account plan and credits. If that cannot be confirmed, leave cloud calls disabled and use
the offline source browser and tests. Never upgrade a plan without the owner's decision.

For a controlled demo in a new account, `ConcurrencyMode=account-pool` can avoid the quota
requirement imposed by a one-execution reservation. This is an explicit tradeoff, not the
same concurrency guarantee. Confirm current regional limits, send requests sequentially,
restrict the caller to the operator and switch model calls off after the session. A later
account quota increase also increases the capacity available to an unreserved function.

