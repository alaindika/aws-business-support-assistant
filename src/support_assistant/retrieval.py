"""Transparent lexical baseline and cosine retrieval for a bounded, immutable corpus."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any, Protocol

from .contracts import ContractError, Document, corpus_digest, parse_corpus, vector

STOP_WORDS = set(
    "a an and are as at be by can do for from how i in is it me my of on or "
    "our the their this to we what when where which with you your".split()
)


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP_WORDS]


@dataclass(frozen=True)
class Hit:
    document: Document
    score: float


class Embedder(Protocol):
    model_id: str
    dimensions: int

    def embed(self, text: str) -> tuple[float, ...]: ...


class Retriever(Protocol):
    def retrieve(self, question: str, k: int = 5) -> list[Hit]: ...


class BM25Retriever:
    """Deterministic baseline. Scores are ranking values, not confidence probabilities."""

    def __init__(self, documents: list[Document]):
        if not documents:
            raise ContractError("Empty corpus")
        self.documents = sorted(documents, key=lambda d: d.id)
        self.counts = [Counter(tokens(d.title + " " + d.text)) for d in self.documents]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average_length = sum(self.lengths) / len(documents) or 1
        self.df = Counter(t for c in self.counts for t in c)

    @classmethod
    def from_index(cls, index: Any) -> BM25Retriever:
        fields = {"schema_version", "retrieval_mode", "corpus_sha256", "documents"}
        if not isinstance(index, dict) or set(index) != fields:
            raise ContractError("Invalid BM25 index fields")
        if type(index["schema_version"]) is not int or index["schema_version"] != 1:
            raise ContractError("Unsupported BM25 index schema")
        if index["retrieval_mode"] != "bm25":
            raise ContractError("BM25 retrieval mode mismatch")
        documents = parse_corpus(index["documents"])
        if index["corpus_sha256"] != corpus_digest(documents):
            raise ContractError("Corpus digest mismatch")
        return cls(documents)

    def retrieve(self, question: str, k: int = 5) -> list[Hit]:
        if type(k) is not int or not 1 <= k <= 20:
            raise ContractError("k must be between 1 and 20")
        hits = []
        for doc, counts, length in zip(self.documents, self.counts, self.lengths, strict=True):
            score = 0.0
            for term in set(tokens(question)):
                frequency = counts[term]
                if frequency:
                    idf = math.log(
                        1 + (len(self.documents) - self.df[term] + 0.5) / (self.df[term] + 0.5)
                    )
                    denominator = frequency + 1.5 * (0.25 + 0.75 * length / self.average_length)
                    score += idf * frequency * 2.5 / denominator
            if score > 0:
                hits.append(Hit(doc, score))
        return sorted(hits, key=lambda h: (-h.score, h.document.id))[:k]


def build_bm25_index(documents: list[Document]) -> dict[str, Any]:
    """Package actual source documents for lexical retrieval, without vectors or model calls."""
    ordered = sorted(documents, key=lambda d: d.id)
    return {
        "schema_version": 1,
        "retrieval_mode": "bm25",
        "corpus_sha256": corpus_digest(ordered),
        "documents": [asdict(d) for d in ordered],
    }


def build_dense_index(documents: list[Document], embedder: Embedder) -> dict[str, Any]:
    ordered = sorted(documents, key=lambda d: d.id)
    return {
        "schema_version": 1,
        "embedding_model": embedder.model_id,
        "dimensions": embedder.dimensions,
        "corpus_sha256": corpus_digest(ordered),
        "documents": [asdict(d) for d in ordered],
        "vectors": [
            list(vector(embedder.embed(d.title + "\n" + d.text), embedder.dimensions))
            for d in ordered
        ],
    }


class DenseRetriever:
    def __init__(self, index: Any, embedder: Embedder):
        if not isinstance(index, dict) or index.get("schema_version") != 1:
            raise ContractError("Unsupported index schema")
        if index.get("embedding_model") != embedder.model_id:
            raise ContractError("Embedding model mismatch")
        if index.get("dimensions") != embedder.dimensions:
            raise ContractError("Index dimensions mismatch")
        self.documents = parse_corpus(index.get("documents"))
        if index.get("corpus_sha256") != corpus_digest(self.documents):
            raise ContractError("Corpus digest mismatch")
        rows = index.get("vectors")
        if not isinstance(rows, list) or len(rows) != len(self.documents):
            raise ContractError("Vector count mismatch")
        self.vectors = [vector(v, embedder.dimensions) for v in rows]
        self.embedder = embedder

    def retrieve(self, question: str, k: int = 5) -> list[Hit]:
        if type(k) is not int or not 1 <= k <= 20:
            raise ContractError("k must be between 1 and 20")
        query = vector(self.embedder.embed(question), self.embedder.dimensions)
        hits = [
            Hit(d, sum(a * b for a, b in zip(query, v, strict=True)))
            for d, v in zip(self.documents, self.vectors, strict=True)
        ]
        return sorted(hits, key=lambda h: (-h.score, h.document.id))[:k]
