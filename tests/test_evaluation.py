import json
from pathlib import Path

import pytest

from support_assistant.contracts import ContractError, load_corpus
from support_assistant.evaluation import load_cases, ratio, retrieval_report, write_review_sheet
from support_assistant.retrieval import BM25Retriever

ROOT = Path(__file__).resolve().parents[1]


def test_real_corpus_cases_and_deterministic_report():
    docs = load_corpus(ROOT / "data/corpus.json")
    cases = load_cases(ROOT / "data/evaluation.jsonl", docs)
    first = retrieval_report(BM25Retriever(docs), cases, docs, "test")
    second = retrieval_report(BM25Retriever(docs), cases, docs, "test")
    assert first == second
    assert first["aws_calls"] == 0
    assert first["generation_evaluated"] is False
    assert first["counts"] == {"total": 29, "answerable": 23, "needs_review": 6}
    assert {c["family"] for c in cases if c["split"] == "dev"}.isdisjoint(
        {c["family"] for c in cases if c["split"] == "test"}
    )


def test_retrieval_metrics_have_known_answer(docs):
    cases = [
        {
            "id": "A",
            "split": "test",
            "question": "returns",
            "category": "answerable",
            "gold_source_ids": ["RETURNS", "DELIVERY"],
        }
    ]
    report = retrieval_report(BM25Retriever(docs), cases, docs, "test", k=1)
    assert report["metrics"]["any_gold_hit_at_k"] == 1
    assert report["metrics"]["all_gold_hit_at_k"] == 0
    assert report["metrics"]["mean_reciprocal_rank_at_k"] == 1
    assert ratio(0, 0) is None


def test_case_family_leakage_rejected(tmp_path, docs):
    row = {
        "id": "A",
        "split": "dev",
        "family": "same",
        "category": "answerable",
        "question": "returns?",
        "gold_source_ids": ["RETURNS"],
        "reference_notes": "approval",
    }
    path = tmp_path / "cases.jsonl"
    path.write_text(json.dumps(row) + "\n" + json.dumps({**row, "id": "B", "split": "test"}))
    with pytest.raises(ContractError, match="leaks"):
        load_cases(path, docs)


def test_review_sheet_does_not_invent_human_labels(tmp_path):
    docs = load_corpus(ROOT / "data/corpus.json")
    cases = load_cases(ROOT / "data/evaluation.jsonl", docs)
    path = tmp_path / "review.csv"
    write_review_sheet(cases, path, "test")
    import csv

    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 29
    assert all(row["all_claims_supported"] == "" for row in rows)
