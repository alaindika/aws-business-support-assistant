"""Strict data contracts shared by indexing, retrieval, service and evaluation."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


class ContractError(ValueError):
    """An input or model output does not satisfy the public contract."""


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


@dataclass(frozen=True)
class Document:
    id: str
    title: str
    text: str
    version: str

    @classmethod
    def parse(cls, row: Any) -> Document:
        if not isinstance(row, dict) or set(row) != {"id", "title", "text", "version"}:
            raise ContractError("Document fields must be id, title, text and version")
        if any(not isinstance(v, str) or not v.strip() for v in row.values()):
            raise ContractError("Document fields must be nonempty strings")
        if not re.fullmatch(r"[A-Z][A-Z0-9_-]{1,63}", row["id"]):
            raise ContractError("Invalid document id")
        if len(row["text"]) > 6000 or len(row["title"]) > 200:
            raise ContractError("Document too long for the small-corpus contract")
        return cls(**row)


def load_corpus(path: str | Path) -> list[Document]:
    return parse_corpus(json.loads(Path(path).read_text(encoding="utf-8")))


def parse_corpus(rows: Any) -> list[Document]:
    if not isinstance(rows, list) or not 1 <= len(rows) <= 500:
        raise ContractError("Corpus must contain between 1 and 500 documents")
    docs = [Document.parse(row) for row in rows]
    if len({d.id for d in docs}) != len(docs):
        raise ContractError("Duplicate document ids")
    return docs


def corpus_digest(docs: list[Document]) -> str:
    return digest([asdict(d) for d in sorted(docs, key=lambda d: d.id)])


def vector(values: Any, dimensions: int | None = None) -> tuple[float, ...]:
    if not isinstance(values, (list, tuple)) or not values:
        raise ContractError("Embedding must be a nonempty list")
    if dimensions is not None and len(values) != dimensions:
        raise ContractError("Embedding dimension mismatch")
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
        raise ContractError("Embedding contains a nonfinite or nonnumeric value")
    norm = math.sqrt(sum(x * x for x in values))
    if not math.isfinite(norm) or norm == 0:
        raise ContractError("Embedding has invalid norm")
    return tuple(float(x / norm) for x in values)


def question_text(value: Any) -> str:
    if not isinstance(value, str) or not 3 <= len(value.strip()) <= 1500:
        raise ContractError("Question must contain between 3 and 1500 characters")
    if any(ord(c) < 32 and c not in "\n\t\r" for c in value):
        raise ContractError("Question contains unsupported control characters")
    return value.strip()


def parse_question(payload: Any) -> str:
    if not isinstance(payload, dict) or set(payload) != {"question"}:
        raise ContractError("Request must contain only question")
    return question_text(payload["question"])
