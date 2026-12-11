import json
import math
from dataclasses import asdict

import pytest

from support_assistant.contracts import (
    ContractError,
    Document,
    canonical_bytes,
    corpus_digest,
    load_corpus,
    parse_corpus,
    parse_question,
    vector,
)


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {"question": "ok", "extra": 1},
        {"question": 3},
        {"question": "  "},
        {"question": "x" * 1501},
        {"question": "bad\x00text"},
    ],
)
def test_invalid_questions(payload):
    with pytest.raises(ContractError):
        parse_question(payload)


def test_question_trims_whitespace():
    assert parse_question({"question": "  Return policy?  "}) == "Return policy?"


@pytest.mark.parametrize(
    "value", [[], [0, 0], [math.nan, 1], [math.inf, 1], [True, 1], ["1", 2], None, [1e308, 1e308]]
)
def test_bad_vectors(value):
    with pytest.raises(ContractError):
        vector(value)


def test_normalization_and_dimension():
    assert vector([3, 4]) == (0.6, 0.8)
    with pytest.raises(ContractError, match="dimension"):
        vector([3, 4], 3)


def test_corpus_digest_order_invariant(docs, tmp_path):
    assert corpus_digest(docs) == corpus_digest(list(reversed(docs)))
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps([asdict(d) for d in docs]))
    assert load_corpus(path) == docs
    with pytest.raises(ContractError, match="Duplicate"):
        parse_corpus([asdict(docs[0])] * 2)


@pytest.mark.parametrize(
    "row",
    [
        {},
        {"id": "../BAD", "title": "t", "text": "x", "version": "1"},
        {"id": "OK", "title": "", "text": "x", "version": "1"},
        {"id": "OK", "title": "t", "text": "x" * 6001, "version": "1"},
    ],
)
def test_bad_document(row):
    with pytest.raises(ContractError):
        Document.parse(row)


def test_canonical_json_does_not_allow_nan():
    with pytest.raises(ValueError):
        canonical_bytes({"value": math.nan})


def test_empty_corpus():
    with pytest.raises(ContractError):
        parse_corpus([])
