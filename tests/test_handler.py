import base64
import json
from types import SimpleNamespace

import pytest

from support_assistant import handler


def event(payload=None):
    return {
        "version": "2.0",
        "routeKey": "POST /ask",
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload or {"question": "What is the return policy?"}),
    }


class TestService:
    def ask(self, question):
        return {"status": "needs_review", "answer": "Staff must confirm.", "citations": []}


def test_http_success_and_log_redaction(monkeypatch, caplog):
    monkeypatch.setattr(handler, "get_service", lambda: TestService())
    result = handler.lambda_handler(event(), SimpleNamespace(aws_request_id="test-request"))
    assert result["statusCode"] == 200
    assert json.loads(result["body"])["request_id"] == "test-request"
    assert "return policy" not in caplog.text
    assert "Staff must confirm" not in caplog.text


@pytest.mark.parametrize(
    "payload", [{"question": "x"}, {"question": "ok?", "extra": 1}, {"question": ["bad"]}]
)
def test_http_rejects_invalid_payload(payload):
    assert handler.lambda_handler(event(payload), None)["statusCode"] == 400


def test_route_content_type_and_body_limits():
    item = event()
    item["routeKey"] = "GET /ask"
    assert handler.lambda_handler(item, None)["statusCode"] == 404
    item = event()
    item["headers"] = {"content-type": "text/plain"}
    assert handler.lambda_handler(item, None)["statusCode"] == 415
    item = event()
    item["body"] = "x" * 9000
    assert handler.lambda_handler(item, None)["statusCode"] == 413
    item["body"] = "not json"
    assert handler.lambda_handler(item, None)["statusCode"] == 400


def test_base64_event(monkeypatch):
    monkeypatch.setattr(handler, "get_service", lambda: TestService())
    item = event()
    item["body"] = base64.b64encode(item["body"].encode()).decode()
    item["isBase64Encoded"] = True
    assert handler.lambda_handler(item, None)["statusCode"] == 200


def test_live_disabled_by_default(monkeypatch):
    handler.get_service.cache_clear()
    monkeypatch.delenv("MODEL_CALLS_ENABLED", raising=False)
    assert handler.lambda_handler(event(), None)["statusCode"] == 503


def test_upstream_errors_do_not_leak(monkeypatch):
    def fail():
        raise RuntimeError("private-service-error")

    monkeypatch.setattr(handler, "get_service", fail)
    result = handler.lambda_handler(event(), None)
    assert result["statusCode"] == 503
    assert "private-service-error" not in result["body"]


def test_upstream_contract_error_is_not_a_client_fault(monkeypatch):
    from support_assistant.contracts import ContractError

    def fail():
        raise ContractError("bad index or incomplete generation")

    monkeypatch.setattr(handler, "get_service", fail)
    result = handler.lambda_handler(event(), None)
    assert result["statusCode"] == 503
    assert json.loads(result["body"])["error"] == "upstream_contract_error"
