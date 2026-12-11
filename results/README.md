# Initial results: offline lexical retrieval only

No Bedrock generations, embeddings or deployed API responses were used in these results.
They measure BM25 retrieval on the public fictional policy library.

| Measurement | Observed result | Denominator |
| --- | --- | --- |
| Any required source in top 5 | 22/23 (95.65%) | Answerable test cases |
| Every required source in top 5 | 22/23 (95.65%) | Answerable test cases |
| Mean reciprocal rank at 5 | 0.8420 | Answerable test cases |
| Review-required cases | 6 | Excluded from answerable retrieval metrics |
| AWS calls | 0 | Offline baseline |
| Generated-answer correctness | Not measured | Live run and human review pending |
| Semantic claim support | Not measured | Live run and human review pending |
| Appropriate model review/refusal | Not measured | Live run and human review pending |

The machine-readable evidence is [offline_bm25.json](offline_bm25.json). Reproduce it with:

```bash
python -m support_assistant evaluate-retrieval --output /tmp/retrieval.json
diff results/offline_bm25.json /tmp/retrieval.json
```

## One miss, kept visible

**T26:** "The carton arrived crushed and the parts were broken. What do you need from me?"

Required source: DAMAGE_REPORT. BM25 returned no documents because the customer's wording
does not overlap the policy's damage/report/packaging terminology after tokenization.
This is a retrieval vocabulary failure, not a model hallucination. The service's no-retrieval
path would skip generation and route the request to staff. That behavior is unit-tested;
no live generation was performed for this case.

Dense retrieval is a proposed comparison, not a demonstrated improvement. Do not change the
test question to make the baseline look better. Future experiments should preserve this run,
freeze a new configuration and report regressions as well as gains.

## Other diagnostic cases

- T25 uses "bespoke pieces" rather than "custom-cut goods". The required custom-return rule
  appears in the top five but not at rank one. Hit@5 alone conceals this ranking weakness.
- T20 retrieves both contradictory Saturday-collection rules. Retrieval success does not
  resolve the contradiction. The generator must request an owner decision, which is untested live.
- A negative-control unit test attaches a real quote to a false conclusion. The structural
  validator accepts it. This demonstrates why citation validity is not semantic grounding.

## Limits

Twenty fictional sections and 29 public test cases are not representative customer traffic.
The author wrote the corpus, reference notes and questions. The baseline is not a blinded
independent evaluation, proof of safety or evidence of financial benefit. No model-quality
percentage, cloud latency or operating cost is claimed.

