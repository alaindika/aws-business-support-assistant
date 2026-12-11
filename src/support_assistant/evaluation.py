"""Auditable evaluation: keep retrieval, structural checks and human judgments separate."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from .contracts import ContractError, Document, corpus_digest, digest
from .retrieval import Retriever


def load_cases(path: str | Path, documents: list[Document]) -> list[dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids: set[str] = set()
    families: dict[str, str] = {}
    source_ids = {d.id for d in documents}
    required = {
        "id",
        "split",
        "family",
        "category",
        "question",
        "gold_source_ids",
        "reference_notes",
    }
    for row in rows:
        if not isinstance(row, dict) or set(row) != required:
            raise ContractError("Invalid evaluation case fields")
        if row["id"] in ids:
            raise ContractError("Duplicate evaluation id")
        ids.add(row["id"])
        if row["split"] not in {"dev", "test"}:
            raise ContractError("Invalid evaluation split")
        family = row["family"]
        if family in families and families[family] != row["split"]:
            raise ContractError("Question family leaks across splits")
        families[family] = row["split"]
        gold = row["gold_source_ids"]
        if not isinstance(gold, list) or len(gold) != len(set(gold)) or not set(gold) <= source_ids:
            raise ContractError("Invalid gold source ids")
        if row["category"] not in {"answerable", "adversarial_answerable", "needs_review"}:
            raise ContractError("Invalid case category")
        if bool(gold) == (row["category"] == "needs_review"):
            raise ContractError("Category and gold evidence disagree")
    return rows


def ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def retrieval_report(
    retriever: Retriever,
    cases: list[dict[str, Any]],
    documents: list[Document],
    split: str,
    k: int = 5,
) -> dict[str, Any]:
    selected = [c for c in cases if c["split"] == split]
    if not selected:
        raise ContractError("Empty evaluation split")
    records = []
    eligible = [c for c in selected if c["gold_source_ids"]]
    any_hits, complete_hits, reciprocal_ranks = 0, 0, []
    for case in selected:
        retrieved = [h.document.id for h in retriever.retrieve(case["question"], k)]
        gold = set(case["gold_source_ids"])
        ranks = [i + 1 for i, item in enumerate(retrieved) if item in gold]
        if gold:
            any_hits += bool(ranks)
            complete_hits += gold <= set(retrieved)
            reciprocal_ranks.append(1 / min(ranks) if ranks else 0)
        records.append(
            {
                "case_id": case["id"],
                "category": case["category"],
                "gold_source_ids": sorted(gold),
                "retrieved_source_ids": retrieved,
                "all_required_sources_retrieved": bool(gold) and gold <= set(retrieved),
            }
        )
    return {
        "mode": "offline_bm25_retrieval_only",
        "aws_calls": 0,
        "generation_evaluated": False,
        "split": split,
        "k": k,
        "corpus_sha256": corpus_digest(documents),
        "cases_sha256": digest(selected),
        "counts": {
            "total": len(selected),
            "answerable": len(eligible),
            "needs_review": len(selected) - len(eligible),
        },
        "metrics": {
            "any_gold_hit_at_k": ratio(any_hits, len(eligible)),
            "all_gold_hit_at_k": ratio(complete_hits, len(eligible)),
            "mean_reciprocal_rank_at_k": sum(reciprocal_ranks) / len(eligible)
            if eligible
            else None,
        },
        "limitations": [
            "Small author-written fictional corpus and cases",
            "Test cases are public and are not an independent benchmark",
            "No answer quality, refusal quality or AWS performance measured",
        ],
        "records": records,
    }


def write_review_sheet(cases: list[dict[str, Any]], output: Path, split: str) -> None:
    """Blank judgments must stay blank until someone reviews actual generated outputs."""
    fields = [
        "case_id",
        "run_id",
        "question",
        "reference_notes",
        "answer_correct",
        "all_claims_supported",
        "review_decision_appropriate",
        "reviewer",
        "notes",
    ]
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for case in cases:
            if case["split"] == split:
                writer.writerow(
                    {
                        "case_id": case["id"],
                        "question": case["question"],
                        "reference_notes": case["reference_notes"],
                    }
                )


def file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
