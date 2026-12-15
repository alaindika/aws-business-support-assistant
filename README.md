# AWS Business Support Assistant

An evidence-linked support API for a fictional supplier, with Python retrieval, Amazon
Bedrock adapters, an IAM-authenticated serverless deployment template and auditable evaluation.

**Status: locally tested and SAM build verified; AWS deployment and live model evaluation are pending.**
The application has not been deployed. A local operator reported a rejected Titan index-build
attempt with zero applied embedding capacity. No successful live embeddings or generated
answers have been recorded. No claim of production usage,
customer adoption, time saved or generated-answer accuracy is made.

| Verified locally | Result |
| --- | --- |
| Core automated tests | 105 passed; 94.71% application statement coverage |
| Optional local MCP | Three stdio tools; 37 scripted protocol scenarios, no LLM routing claim |
| SAM deployment package | Build, imports and disabled-call check passed |
| Offline retrieval, all required sources in top five | 22/23 answerable questions |
| AWS model quality and deployment | Pending; Titan build attempt throttled |

## See the work in two minutes

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps -e .
python -m support_assistant demo --question "Can I return custom-cut goods?"
python -m support_assistant evaluate-retrieval --output results/offline_bm25.json
pytest --cov=support_assistant --cov-report=term-missing
```

The offline demo is a **source browser**, not an LLM. It prints retrieved policy passages.
Tests use SDK stubs and block network connections. They do not consume AWS credits.
See [validation](docs/VALIDATION.md) for the exact executed checks and
[results](results/README.md) for the measured baseline and its limits.

## The business problem

Support staff need to find the right rule without promising a refund, delivery date or
product capability that the approved documents do not establish. This demonstration drafts
answers from a small policy library and returns exact supporting passages. Missing information
or conflicting sources should result in staff review. It cannot access inventory, customer
records, payment systems or order-management tools.

All 20 policy documents are **author-written fictional examples** for Northline Demo Supply.
They describe no real employer, supplier or customer. There are 8 development questions and
29 test questions, including paraphrases, combined policies, missing data, conflicting sources
and instruction-injection attempts. Public test cases are a small development artifact, not
an independent benchmark.

## Architecture

```mermaid
flowchart TD
    A[Signed client request] --> B[API Gateway: IAM authorization]
    B --> C[Python Lambda]
    C --> D[Private S3: pinned document index]
    C -->|dense mode| E[Bedrock: query embedding]
    C -->|BM25 mode| F[BM25 or cosine retrieval]
    E --> F
    D --> F
    F --> G[Bedrock: draft from passages]
    G --> H[JSON and citation validation]
    H --> I[Answer or staff review]
    C --> J[CloudWatch: request ID and status only]
```

The intended AWS request path supports two explicit retrieval modes. `dense` uses Titan Text
Embeddings V2 and cosine search. `bm25` uses the real policy text and lexical ranking in Lambda
without any embedding calls. Both can use a configurable in-region Converse model for answers.
The template defaults to Amazon Nova Lite (`amazon.nova-lite-v1:0`), and live CLI commands
default to Ohio (`us-east-2`). AWS documents direct in-region inference for Nova Lite in Ohio;
Nova Micro requires cross-region inference there. Actual project access and credit coverage
must still be checked, including nonzero applied inference quotas. No live Nova Lite results
have been measured. The local retrieval baseline uses BM25 and no model calls. BM25 deployment
uses that same retrieval algorithm; it is not vector search or a successful Titan integration.

## What is implemented

- Python service with separate retrieval, generation, validation and AWS adapters.
- Exact-quote and retrieved-source checks; invalid model output becomes staff review.
- Corrupted-index detection using an operator-supplied SHA256 and corpus digest.
- Bounded input/output sizes, generic upstream errors and redacted application logs.
- Bedrock Converse, Titan embedding and S3 adapter-contract tests using botocore Stubber.
- SAM infrastructure, scoped Bedrock/S3 permissions, private encrypted storage and IAM API access.
- Explicit concurrency modes: one-execution reservation by default, or shared account capacity
  for a controlled demo in a reduced-quota account. The latter has no per-function cap.
- Explicit BM25 deployment option with a hashed real-corpus snapshot and no embedding permission.
- Reproducible lexical evaluation and a blank human-review sheet for later live outputs.
- CI configuration for tests, lint, infrastructure lint and baseline reproducibility.

**A citation passing structural checks does not prove the answer follows from the source.**
A negative-control test deliberately pairs a real quote with a false answer to make this
limitation explicit. Grounding must be reviewed at claim level. Prompt instructions also do
not constitute proven protection against prompt injection.

## API contract

`POST /ask`, `Content-Type: application/json`, AWS Signature Version 4 authentication:

```json
{"question": "Can I return custom-cut goods because I changed my mind?"}
```

The response contains `status`, `answer`, `citations`, `retrieved_sources`, `decision_origin`,
`evidence_check`, `usage`, `latency_ms` and `request_id`. A citation has `source_id` and `quote`.
See [API specification](docs/API.md) for examples and failure behavior.

## Evidence and operating notes

- [Results and failure analysis](results/README.md)
- [Evaluation protocol](docs/EVALUATION.md)
- [Architecture decisions](docs/ARCHITECTURE.md)
- [Security and failure model](docs/SECURITY.md)
- [AWS deployment and teardown](docs/DEPLOYMENT.md)
- [Deployment status and continuation](docs/DEPLOYMENT_STATUS.md)
- [Validation record](docs/VALIDATION.md)
- [Interview walkthrough and truthful project wording](docs/INTERVIEW.md)
- [Data provenance](data/README.md)

This project was developed with AI assistance. Review the implementation, run it and be able
to explain the tradeoffs before representing it in an interview. The published artifacts
distinguish executed checks from planned cloud work.


## Local MCP extension

[Run and inspect the local policy tools](docs/MCP.md): BM25 search, allowlisted policy
lookup and a preview-first, idempotent SQLite review queue. The official MCP SDK client
executes 37 scripted scenarios over real stdio; MCP Inspector CLI independently listed the
three tools and read a policy. Tool timings are local measurements, not inference latency.
The extension does not use Claude, invoke AWS, select tools autonomously or notify staff.
It is optional and separate from the Lambda package and deployment dependencies.
