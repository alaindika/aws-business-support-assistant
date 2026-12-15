import asyncio
import hashlib
import json
import socket
import sqlite3

import pytest

from mcp_server.audit import audit
from mcp_server.backend import PolicyTools
from support_assistant.contracts import ContractError, load_corpus
from support_assistant.retrieval import build_bm25_index


@pytest.fixture
def backend(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("Backend must not connect to a network")

    monkeypatch.setattr(socket.socket, "connect", forbidden)
    index = tmp_path / "index.json"
    raw = json.dumps(build_bm25_index(load_corpus("data/corpus.json"))).encode()
    index.write_bytes(raw)
    return PolicyTools(index, hashlib.sha256(raw).hexdigest(), tmp_path / "queue")


def test_preview_is_non_persistent_and_commit_retry_is_idempotent(backend):
    args = ("REQ_1", "Where is my order?", "missing_information", [])
    result = backend.escalate(*args)
    assert result["status"] == "preview" and not backend.state_dir.exists()
    committed = backend.escalate(*args, commit=True)
    retry = backend.escalate(*args, commit=True)
    assert committed == retry and not committed["staff_notified"]
    with sqlite3.connect(backend.database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1
    with pytest.raises(ContractError, match="different content"):
        backend.escalate("REQ_1", "Changed request?", "missing_information", [], commit=True)


@pytest.mark.parametrize("source_id", ["../../.aws/credentials", "https://example.com", "UNKNOWN"])
def test_get_policy_does_not_read_paths_urls_or_unknown_ids(backend, source_id):
    with pytest.raises(ContractError):
        backend.get(source_id)


@pytest.mark.parametrize("k", [0, 6, True, "2"])
def test_invalid_search_limit(backend, k):
    with pytest.raises(ContractError):
        backend.search("returns", k)


def test_escalation_rejects_unknown_references_before_writing(backend):
    with pytest.raises(ContractError):
        backend.escalate("REQ_1", "Where is my order?", "missing_information", ["UNKNOWN"], True)
    assert not backend.state_dir.exists()


def test_snapshot_modification_is_rejected(backend, tmp_path):
    index = tmp_path / "index.json"
    expected = hashlib.sha256(index.read_bytes()).hexdigest()
    index.write_bytes(index.read_bytes() + b" ")
    with pytest.raises(ContractError, match="SHA256"):
        PolicyTools(index, expected, tmp_path / "queue2")


def test_no_overlap_is_not_an_answer_or_automatic_escalation(backend):
    result = backend.search("zyxwvutsrqponmlk")
    assert result["status"] == "no_retrieval" and not result["hits"]
    assert not backend.state_dir.exists()


def test_all_37_scripted_scenarios_over_actual_stdio(tmp_path):
    result = asyncio.run(audit(tmp_path))
    assert result["scenarios_passed"] == 37
    assert result["invalid_argument_checks_passed"] == 4
    assert result["test_all_gold_hit_at_5"] == {"numerator": 22, "denominator": 23}
    assert result["model_invoked"] is False
    assert result["timing"]["p95_ms_nearest_rank"] >= result["timing"]["p50_ms"]


def test_same_ticket_is_unique_under_concurrent_retries(backend):
    from concurrent.futures import ThreadPoolExecutor

    def send(_):
        return backend.escalate(
            "REQ_CONCURRENT", "Where is my order?", "missing_information", [], commit=True
        )

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(send, range(8)))
    assert len({row["ticket_id"] for row in results}) == 1
    with sqlite3.connect(backend.database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1
