# Data provenance

All policy text and test questions were written for this demonstration with AI assistance.
Northline Demo Supply is fictional. These are not policies from Urban Nature Store, Walters,
ShyftLabs, DFX5 or any employer. No private biomedical project files or real customer data
were copied. The demonstration data are distributed under the repository's MIT license.

corpus.json has 20 short sections. Each is a single retrievable chunk with id, title, text
and version. Two current Saturday-pickup policies intentionally conflict. They test whether
generation recognizes an unresolved source conflict instead of selecting a convenient rule.

evaluation.jsonl has 37 cases: 8 dev and 29 test. Cases have family labels, a question,
category, required source IDs and reference notes. Gold source IDs indicate the sections
needed to answer, not that every other retrieved document is irrelevant. needs_review cases
have no gold answerable source. A request for live data can still retrieve related policies.

The files and all questions are public; no independent benchmark or real-population validity
is implied. The corpus is intentionally small and artificial. It demonstrates engineering
and evaluation methods, not business accuracy on customer traffic.

