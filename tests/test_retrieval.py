import copy

import pytest

from support_assistant.contracts import ContractError
from support_assistant.retrieval import BM25Retriever, DenseRetriever, build_dense_index


class FakeEmbedder:
    model_id = "test-vector-fixture-not-a-model"
    dimensions = 2

    def embed(self, text):
        return (1, 0) if "return" in text.lower() else (0, 1)


def test_lexical_ranking_and_no_overlap(docs):
    retriever = BM25Retriever(docs)
    assert retriever.retrieve("standard return approval")[0].document.id == "RETURNS"
    assert retriever.retrieve("zyzzzzzz") == []
    assert retriever.retrieve("the and a") == []


def test_dense_correct_ranking_and_digest(docs):
    embedder = FakeEmbedder()
    index = build_dense_index(docs, embedder)
    assert DenseRetriever(index, embedder).retrieve("returns")[0].document.id == "RETURNS"
    assert index == build_dense_index(list(reversed(docs)), embedder)


@pytest.mark.parametrize(
    "key,value",
    [
        ("schema_version", 9),
        ("embedding_model", "wrong"),
        ("dimensions", 9),
        ("corpus_sha256", "x"),
        ("vectors", []),
    ],
)
def test_corrupted_index_rejected(docs, key, value):
    index = build_dense_index(docs, FakeEmbedder())
    index[key] = value
    with pytest.raises(ContractError):
        DenseRetriever(index, FakeEmbedder())


def test_modified_source_invalidates_index(docs):
    index = copy.deepcopy(build_dense_index(docs, FakeEmbedder()))
    index["documents"][0]["text"] = "Changed policy"
    with pytest.raises(ContractError, match="digest"):
        DenseRetriever(index, FakeEmbedder())


@pytest.mark.parametrize("k", [0, -1, 21, True])
def test_top_k_contract(docs, k):
    for retriever in [
        BM25Retriever(docs),
        DenseRetriever(build_dense_index(docs, FakeEmbedder()), FakeEmbedder()),
    ]:
        with pytest.raises(ContractError):
            retriever.retrieve("returns", k)
