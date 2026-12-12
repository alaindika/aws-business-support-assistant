import base64
import hashlib
import io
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
    assert json.loads(result["body"])["retrieval_mode"] == "dense"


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


@pytest.mark.parametrize("mode", ["bm25", "dense"])
def test_handler_reads_verified_s3_source_and_only_uses_selected_provider_path(
    monkeypatch, docs, mode
):
    import boto3
    from botocore.response import StreamingBody
    from botocore.stub import ANY, Stubber

    from support_assistant.retrieval import build_bm25_index, build_dense_index

    class DenseFixture:
        model_id = "amazon.titan-embed-text-v2:0"
        dimensions = 256

        def embed(self, text):
            return (1.0,) + (0.0,) * 255

    runtime = boto3.client(
        "bedrock-runtime",
        region_name="us-east-2",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    s3 = boto3.client(
        "s3",
        region_name="us-east-2",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",
    )
    index = build_bm25_index(docs) if mode == "bm25" else build_dense_index(docs, DenseFixture())
    snapshot = json.dumps(index).encode()
    for key, value in {
        "MODEL_CALLS_ENABLED": "true",
        "RETRIEVAL_MODE": mode,
        "AWS_REGION": "us-east-2",
        "GENERATION_MODEL_ID": "amazon.nova-lite-v1:0",
        "INDEX_BUCKET": "demo",
        "INDEX_KEY": "index.json",
        "INDEX_SHA256": hashlib.sha256(snapshot).hexdigest(),
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("EMBEDDING_MODEL_ID", raising=False)
    if mode == "dense":
        monkeypatch.setenv("EMBEDDING_MODEL_ID", DenseFixture.model_id)
    monkeypatch.setattr(handler, "clients", lambda *args, **kwargs: (runtime, s3))
    draft = {"status": "needs_review", "answer": "Staff must confirm.", "citations": []}
    handler.get_service.cache_clear()
    try:
        with Stubber(s3) as source_stub, Stubber(runtime) as runtime_stub:
            source_stub.add_response(
                "get_object",
                {"Body": StreamingBody(io.BytesIO(snapshot), len(snapshot))},
                {"Bucket": "demo", "Key": "index.json"},
            )
            if mode == "dense":
                embedding = json.dumps({"embedding": list(DenseFixture().embed(""))}).encode()
                runtime_stub.add_response(
                    "invoke_model",
                    {
                        "body": StreamingBody(io.BytesIO(embedding), len(embedding)),
                        "contentType": "application/json",
                    },
                    {
                        "modelId": DenseFixture.model_id,
                        "contentType": "application/json",
                        "accept": "application/json",
                        "body": json.dumps(
                            {
                                "inputText": "standard return approval?",
                                "dimensions": 256,
                                "normalize": True,
                            }
                        ),
                    },
                )
            runtime_stub.add_response(
                "converse",
                {
                    "output": {
                        "message": {"role": "assistant", "content": [{"text": json.dumps(draft)}]}
                    },
                    "stopReason": "end_turn",
                    "usage": {"inputTokens": 10, "outputTokens": 5, "totalTokens": 15},
                    "metrics": {"latencyMs": 1},
                },
                {
                    "modelId": "amazon.nova-lite-v1:0",
                    "system": ANY,
                    "messages": ANY,
                    "inferenceConfig": {"maxTokens": 700, "temperature": 0},
                },
            )
            result = handler.lambda_handler(event({"question": "standard return approval?"}), None)
            assert result["statusCode"] == 200
            body = json.loads(result["body"])
            assert body["retrieval_mode"] == mode and body["decision_origin"] == "model"
            assert body["usage"]["model_id"] == "amazon.nova-lite-v1:0"
            source_stub.assert_no_pending_responses()
            runtime_stub.assert_no_pending_responses()
    finally:
        handler.get_service.cache_clear()


def test_invalid_retrieval_mode_rejected_before_aws_clients(monkeypatch):
    monkeypatch.setenv("MODEL_CALLS_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_MODE", "typo")

    def forbid_clients(*args, **kwargs):
        raise AssertionError("Invalid configuration must not create AWS clients")

    monkeypatch.setattr(handler, "clients", forbid_clients)
    handler.get_service.cache_clear()
    try:
        result = handler.lambda_handler(event(), None)
        assert result["statusCode"] == 503
        assert json.loads(result["body"])["error"] == "upstream_contract_error"
    finally:
        handler.get_service.cache_clear()
