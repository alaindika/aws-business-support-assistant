# Architecture decisions

## 1. Small corpus, transparent retrieval

The first cloud version stores one vector per short policy section in a JSON object in S3.
Each record contains source ID, title, text and version. Lambda loads and verifies the index
once per warm execution environment. Query embeddings use the same configured model and
dimension as the corpus. Cosine search is linear in document count and vector dimension.

This is suitable for 20 short documents, not a claim of large-scale search performance.
At thousands of documents or with strict latency/concurrency requirements, measure memory,
cold-start and retrieval cost before choosing a managed vector index. Bedrock Knowledge Bases
or S3 Vectors are possible next experiments, not implemented skills in this release.

## 2. Retrieval and generation remain separate

The service embeds the question, ranks documents, then calls Converse with a JSON-encoded
question and source list. This preserves the retrieved set independently of cited sources.
We can distinguish a retrieval miss from a generation or evidence-use failure.
The service does not silently fall back to general model knowledge or a different model.

## 3. Direct SDK calls, no agent framework

The business task has a fixed request path. A small orchestrator is easier to inspect and
test than an agent with autonomous tool execution. There are no order mutations, tool calls,
MCP servers or autonomous agents. These must not appear as completed project capabilities.

## 4. Authentication at the gateway

API Gateway uses AWS_IAM for POST /ask. The handler assumes this trusted integration and is
not an independent authentication service. Direct local invocation bypasses gateway auth.
Caller permissions are separately scoped to execute-api:Invoke on the output route ARN.
The public repository exposes source and reproducible evidence; it does not require an
anonymous paid endpoint. No CORS wildcard or embedded browser credential is used.

## 5. Immutable index snapshots

The full index bytes must match INDEX_SHA256 before use. The index also records a canonical
corpus digest and model/dimension metadata. A warm Lambda caches its verified index.
Updating S3 alone is not a reliable refresh mechanism. Build a new snapshot, calculate its
digest, upload it and update the function's digest configuration. Deployments must be
coordinated; this demo does not implement atomic multi-version releases or automatic rollback.

## 6. Evidence validation has deliberately limited authority

Schema, source membership and exact-quote checks can reject fabricated citations. They cannot
establish semantic support, rule completeness, policy precedence or correct business judgment.
Therefore the response names its evidence-check scope. Human claim review is a separate
measurement. Conflicting current policies are intentionally present in the fictional corpus.

## 7. Reproducibility and dependencies

The runtime SDK and development tools are version pinned. SAM packages the SDK from
src/requirements.txt. Unit tests block network access. The lexical report has no timestamps,
so CI can reproduce it byte for byte. Live runs record UTC timestamps, model IDs, request IDs,
question hashes and token counts. Reproducibility of model outputs is not guaranteed.

## 8. Deferred scope

No production SLA, user interface, live inventory integration, multi-tenant isolation,
load test, RAG reranker, fine-tuning, automatic deployment or business ROI claim is included.
The existing Power Automate/SharePoint RFQ project is related portfolio work, not connected
to this service yet. Add that integration only after the cloud request path is validated.

## 9. Explicit concurrency choice for small accounts

Reserved concurrency is a useful upper bound, but AWS requires 100 executions to remain
unreserved. A new account with an applied quota of 10 cannot reserve even one execution.
That restriction does not prohibit deploying an unreserved Lambda function.

`ConcurrencyMode=reserved` remains the default and caps the function at one. The alternative
`account-pool` omits that property through `AWS::NoValue`, allowing the function to share the
regional quota. This mode has no per-function concurrency cap. The current account quota
must be checked at deployment and before live tests, particularly if a quota request is
later approved. Other functions can consume the same shared capacity.

The demo retains IAM authentication, low best-effort API throttling, bounded input/output,
timeouts and disabled model calls at initial deployment. Sequential evaluation limits the
test client's own concurrency, not every possible authorized caller. These controls do not
establish a hard spending cap. The selected mode is included in stack outputs for review.

