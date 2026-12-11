import socket

import pytest

from support_assistant.contracts import Document
from support_assistant.retrieval import Hit


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Unit and adapter-contract tests must not make requests or spend AWS credits."""
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")

    def blocked(*args, **kwargs):
        raise AssertionError("Network access is forbidden in offline tests")

    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture
def docs():
    return [
        Document("RETURNS", "Returns", "Standard returns require approval within 30 days.", "v1"),
        Document("DELIVERY", "Delivery", "Delivery dates are estimates until confirmed.", "v1"),
    ]


@pytest.fixture
def hits(docs):
    return [Hit(d, 1.0) for d in docs]
