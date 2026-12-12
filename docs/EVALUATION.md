# Evaluation protocol

## What is currently measured

The committed result is **BM25 retrieval on an author-written fictional corpus**. It uses
no model or AWS endpoint. It is not a Bedrock score, business outcome, safety certification
or comparison with the earlier biomedical project.

## Data and split

There are 20 documents, 8 development cases and 29 test cases. Six test cases require staff
review because they request unavailable live data, an unsupported action, credentials or a
decision on conflicting policies. The other 23 have manually assigned required document IDs.
Some need two sources. Case-family names cannot appear in both dev and test; a validation
check enforces this. This does not establish an independent, blind or statistically
representative holdout. The author knows the corpus and cases. No parameter search was
conducted on this test set. Additional paraphrases were added during initial test design
after noticing that literal questions made the first draft too easy; that history limits
the independence of the results.

## Retrieval metrics

- **Any-gold hit@5:** at least one required source appears in the first five results.
- **All-gold hit@5:** every required source appears. This is more informative for combined rules.
- **MRR@5:** reciprocal rank of the first required source, zero if absent in the first five.
- Denominator: the 23 answerable cases only. Unanswerable cases have no gold retrieval target.
- BM25 scores are ranking scores, not probabilities or evidence confidence.

## Live generation protocol, pending

1. Confirm account credits, access, IAM permissions and model availability. Record the model ID,
   region, retrieval mode, source code commit, index SHA256, corpus digest, question file hash
   and deployment ID. Model authorization alone does not establish usable inference quota.
2. Run dev cases to validate plumbing. Freeze the prompt/configuration before a test run.
3. Run all test cases once, then optionally repeat once at temperature zero. Save all outputs,
   including validation fallbacks and errors. Do not discard bad runs or silently substitute them.
4. Keep client/network failures separate from model refusals. Report attempted and successful
   request counts, error types, API latency and provider token counts.
5. Review the same outputs manually using the blank review sheet. Cite the run ID and reviewer.
6. Report failures with retrieved documents, quoted passages and the unsupported claim or missing
   rule. An LLM judge is not included. If later added, validate it against human labels separately.

## Grounding and answer quality

Structural citation validity is not semantic grounding. For each generated answer, label:

- Answer correct: does it match the reference policy, including exceptions?
- All claims supported: does each factual claim follow from the cited material?
- Review decision appropriate: should this specific question have been routed to staff?

Leave uncertain judgments unresolved and describe disagreements. Never fill blank review cells
with an automatic positive label. A real quote attached to a false conclusion can pass the
runtime structural validator; a dedicated negative-control test demonstrates this.

Compute answer correctness and false-review rate over answerable cases; appropriate review
over review-required cases. Keep model-origin review separate from validator-induced review
using decision_origin. Report counts as well as fractions. With so few cases, a percentage
alone is easy to overinterpret. Two runs show only observed repeatability on this sample.

## Cost and performance

Token-based estimates need dated model/region prices; they exclude dense-mode embeddings, API Gateway,
Lambda, logs, storage, network and retries unless explicitly included. Billing may be delayed
or aggregated. Report gross estimated usage and net amount billed after credits separately.
Do not claim cost per request, p95 cloud latency or zero-cost operation before observing them.

