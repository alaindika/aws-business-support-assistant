# Validation record

Date: 2026-12-11. Python 3.12.16. Initial validation was performed locally without AWS credentials.
All tests block network connections; AWS adapter tests use botocore Stubber and dummy test credentials.

| Check | Result |
| --- | --- |
| pytest | 87 passed |
| Statement coverage | 93.58% (452/483 statements) |
| Ruff | Passed |
| cfn-lint template.yaml | Passed |
| Repeated offline baseline | Byte-identical |
| GitHub-hosted CI | Passed on commit 49c7284: https://github.com/alaindika/aws-business-support-assistant/actions/runs/48768628833 |
| AWS deployment | Not performed |
| Live model integration | Not performed |
| Live IAM unsigned-request rejection | Not performed |
| Live cost/performance measurement | Not performed |

Coverage is local automated-test statement coverage, not functional completeness or production
readiness. In particular, mocked SDK tests validate request/response handling against the SDK
contract but cannot establish model access, quota availability or cloud IAM correctness.

Executed validation commands:

```bash
ruff check .
pytest --cov=support_assistant --cov-report=term-missing --cov-report=json:results/coverage.json --cov-fail-under=80
cfn-lint template.yaml
python -m support_assistant evaluate-retrieval --output /tmp/retrieval.json
diff results/offline_bm25.json /tmp/retrieval.json
```

The dependency versions used for this check are pinned in requirements-dev.txt. No tests,
cloud generation results or business outcomes were fabricated. Test fixtures are synthetic
adapter responses, not evidence of LLM performance. results/coverage.json records the local
coverage calculation; tests can generate a fresh report without changing the baseline.

## Ohio compatibility update, 2026-12-12

The SAM generation-model default changed from Nova Micro to Nova Lite, and the live CLI
default changed from us-east-1 to us-east-2. AWS's model cards document direct in-region Nova
Lite support in Ohio and no direct in-region Nova Micro support there. This is a documented
compatibility correction, not a successful live integration test.

The updated code passed all 87 tests with 93.58% statement coverage (452/483), Ruff and
cfn-lint. The offline retrieval report was reproduced byte-for-byte. Named-profile, local
SDK login and coding-agent troubleshooting instructions were added to the runbook. The
application remains undeployed and generated-answer quality remains unmeasured.

