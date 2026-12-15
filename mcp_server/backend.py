"""Bounded policy lookup and a local-only, idempotent escalation queue."""

import hashlib
import json
import os
import re
import sqlite3
from dataclasses import asdict
from pathlib import Path
from typing import Literal

from support_assistant.contracts import ContractError, canonical_bytes, question_text
from support_assistant.retrieval import BM25Retriever

Reason = Literal[
    "missing_information",
    "conflicting_sources",
    "action_not_supported",
    "no_retrieval",
    "requires_human_review",
]
REASONS = {
    "missing_information",
    "conflicting_sources",
    "action_not_supported",
    "no_retrieval",
    "requires_human_review",
}


class PolicyTools:
    def __init__(self, index_path: Path, expected_sha256: str, state_dir: Path):
        if not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
            raise ValueError("A full lowercase snapshot SHA256 is required")
        raw = index_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha256:
            raise ContractError("Snapshot SHA256 mismatch")
        self.retriever = BM25Retriever.from_index(json.loads(raw))
        self.documents = {doc.id: doc for doc in self.retriever.documents}
        self.index_sha256 = expected_sha256
        self.corpus_sha256 = json.loads(raw)["corpus_sha256"]
        if state_dir.is_symlink():
            raise ValueError("State directory must not be a symlink")
        self.state_dir = state_dir.resolve()
        self.database = self.state_dir / "escalations.sqlite3"

    def search(self, query: str, k: int = 5) -> dict:
        query = question_text(query)
        if type(k) is not int or not 1 <= k <= 5:
            raise ContractError("k must be an integer from 1 to 5")
        hits = self.retriever.retrieve(query, k)
        return {
            "status": "found" if hits else "no_retrieval",
            "retrieval_mode": "bm25",
            "index_sha256": self.index_sha256,
            "corpus_sha256": self.corpus_sha256,
            "hits": [
                {
                    "source_id": hit.document.id,
                    "title": hit.document.title,
                    "version": hit.document.version,
                    "score": round(hit.score, 6),
                    "preview": hit.document.text[:240],
                }
                for hit in hits
            ],
            "notice": "Scores are not confidence. Read policies before drawing conclusions.",
        }

    def get(self, source_id: str) -> dict:
        if not isinstance(source_id, str) or source_id not in self.documents:
            raise ContractError("Unknown policy ID")
        return {
            "policy": asdict(self.documents[source_id]),
            "index_sha256": self.index_sha256,
            "untrusted_source_text": True,
        }

    def escalate(
        self,
        request_id: str,
        question: str,
        reason: Reason,
        source_ids: list[str],
        commit: bool = False,
    ) -> dict:
        if not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", request_id):
            raise ContractError("Invalid request ID")
        question = question_text(question)
        if reason not in REASONS or type(commit) is not bool:
            raise ContractError("Invalid escalation reason or commit flag")
        if (
            not isinstance(source_ids, list)
            or len(source_ids) > 5
            or any(not isinstance(s, str) or s not in self.documents for s in source_ids)
            or len(set(source_ids)) != len(source_ids)
        ):
            raise ContractError("Escalation references must be unique known policy IDs")
        payload = {
            "request_id": request_id,
            "question": question,
            "reason": reason,
            "source_ids": sorted(source_ids),
        }
        fingerprint = hashlib.sha256(canonical_bytes(payload)).hexdigest()
        ticket_id = "LOCAL-" + fingerprint[:16]
        base = {
            "ticket_id": ticket_id,
            "reason": reason,
            "staff_notified": False,
            "external_actions": 0,
            "source_ids": payload["source_ids"],
        }
        if not commit:
            return {**base, "status": "preview", "persisted": False}
        self.state_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.database.is_symlink():
            raise ValueError("Queue must not be a symlink")
        flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(self.database, flags, 0o600)
        os.close(descriptor)
        with sqlite3.connect(self.database, timeout=3) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS requests "
                "(request_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, "
                "ticket_id TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            # BEGIN IMMEDIATE serializes check-and-insert across concurrent clients.
            connection.execute("BEGIN IMMEDIATE")
            previous = connection.execute(
                "SELECT fingerprint FROM requests WHERE request_id=?", (request_id,)
            ).fetchone()
            if previous and previous[0] != fingerprint:
                raise ContractError("Request ID already used with different content")
            if not previous:
                if connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0] >= 1000:
                    raise ContractError("Local demonstration queue is full")
                connection.execute(
                    "INSERT INTO requests VALUES (?, ?, ?, ?)",
                    (request_id, fingerprint, ticket_id, json.dumps(payload)),
                )
        self.database.chmod(0o600)
        return {**base, "status": "queued_locally", "persisted": True}
