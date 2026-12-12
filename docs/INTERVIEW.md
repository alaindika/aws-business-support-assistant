# Interview walkthrough

Use only statements you can personally demonstrate and explain. This project was developed
with AI assistance; running the examples and understanding the code is part of owning it.

## Current truthful description

"I built and locally tested a Python support-service prototype with Bedrock and S3 adapters,
an IAM-authenticated AWS deployment template, and a reproducible retrieval evaluation.
The example policies are fictional. Live deployment and model evaluation are the next steps."

Do not say deployed on AWS, production-ready, improved support productivity, built an agent,
or achieved a grounding/refusal rate until the corresponding work has actually been completed.
Even after a live deployment, describe it as a deployed demonstration, not production usage.

## Questions to prepare

1. **Why build this instead of another model?** To demonstrate the delivery path: API, cloud
   integration, validation, failure handling and evidence. Research evaluation alone does not
   show deployment experience.
2. **Why no vector database?** The corpus has 20 sections. S3 stores a checked snapshot for
   BM25, or a small dense index for cosine search. The BM25 deployment option avoids a
   zero-capacity Titan dependency. Measure requirements before adding infrastructure.
3. **Can your validator detect every hallucination?** No. It detects missing/unknown sources
   and fabricated quotes. A false conclusion can cite a real quote. Human claim review measures
   that separately, and a negative-control test demonstrates the boundary.
4. **Why can the lexical baseline fail?** A customer may say bespoke rather than custom-cut.
   That is a vocabulary mismatch. Dense retrieval is implemented for the cloud path, but its
   actual improvement has not been measured until live embedding runs are completed.
5. **What happens on an AWS error?** Return a generic 503 with a request ID. Do not invent a
   fallback answer, expose provider errors or count the request as a successful refusal.
6. **How do you protect the endpoint and costs?** IAM authorization, bounded inputs/outputs,
   scoped service permissions, disabled model calls by default, low concurrency and controlled
   tests. Throttling/budget alerts are not hard billing caps.
7. **What would you change for real customer use?** Obtain approved sources and data permissions;
   test on representative requests; define policy ownership and precedence; review failure and
   privacy risks; measure end-to-end latency, costs and staff review; validate before rollout.
8. **Did BM25 fix the embedding model?** No. It removes the embedding dependency from an
   explicitly selected deployment path. It is lexical retrieval, with known vocabulary
   limitations. It is not a successful embedding integration or a measured quality gain.

## Portfolio positioning

Lead with biomedical RAG for evaluation-focused jobs. Use this project to show cloud application
engineering after deployment has been verified. Use the separate RFQ Intake Tracker for
Microsoft workflow and business integration roles. Avoid three nearly identical RAG entries.

