import hashlib
import io
import json

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import ANY, Stubber

from support_assistant.aws import (
    BedrockGenerator,
    LiveUsageDisabled,
    TitanEmbedder,
    clients,
    read_index,
)
from support_assistant.contracts import ContractError
from support_assistant.service import SYSTEM_PROMPT, prompt_messages


def client(name):
    return boto3.client(
        name, region_name="us-east-1", aws_access_key_id="testing", aws_secret_access_key="testing"
    )


def stream(value):
    return StreamingBody(io.BytesIO(value), len(value))


def test_clients_require_explicit_permission():
    with pytest.raises(LiveUsageDisabled):
        clients("us-east-1")


def test_titan_adapter_request_and_response():
    runtime = client("bedrock-runtime")
    with Stubber(runtime) as stub:
        stub.add_response(
            "invoke_model",
            {
                "body": stream(json.dumps({"embedding": [1.0] + [0.0] * 255}).encode()),
                "contentType": "application/json",
            },
            {
                "modelId": "amazon.titan-embed-text-v2:0",
                "contentType": "application/json",
                "accept": "application/json",
                "body": json.dumps({"inputText": "hello", "dimensions": 256, "normalize": True}),
            },
        )
        assert TitanEmbedder(runtime).embed("hello")[0] == 1
        stub.assert_no_pending_responses()


def test_converse_adapter_contract(hits):
    runtime = client("bedrock-runtime")
    with Stubber(runtime) as stub:
        stub.add_response(
            "converse",
            {
                "output": {"message": {"role": "assistant", "content": [{"text": "draft"}]}},
                "stopReason": "end_turn",
                "usage": {"inputTokens": 10, "outputTokens": 2, "totalTokens": 12},
                "metrics": {"latencyMs": 10},
            },
            {
                "modelId": "test-model",
                "system": [{"text": SYSTEM_PROMPT}],
                "messages": prompt_messages("returns?", hits),
                "inferenceConfig": {"maxTokens": 700, "temperature": 0},
            },
        )
        generation = BedrockGenerator(runtime, "test-model").generate("returns?", hits)
        assert (generation.text, generation.input_tokens) == ("draft", 10)
        stub.assert_no_pending_responses()


def test_truncated_generation_is_not_a_success(hits):
    runtime = client("bedrock-runtime")
    with Stubber(runtime) as stub:
        stub.add_response(
            "converse",
            {
                "output": {"message": {"role": "assistant", "content": [{"text": "partial"}]}},
                "stopReason": "max_tokens",
                "usage": {"inputTokens": 10, "outputTokens": 2, "totalTokens": 12},
                "metrics": {"latencyMs": 10},
            },
        )
        with pytest.raises(ContractError):
            BedrockGenerator(runtime, "test-model").generate("returns?", hits)


def test_s3_index_integrity():
    s3 = client("s3")
    data = b'{"schema_version":1}'
    with Stubber(s3) as stub:
        stub.add_response(
            "get_object", {"Body": stream(data)}, {"Bucket": "demo", "Key": "index.json"}
        )
        assert read_index(s3, "demo", "index.json", hashlib.sha256(data).hexdigest()) == {
            "schema_version": 1
        }
        stub.add_response("get_object", {"Body": stream(data)})
        with pytest.raises(ContractError, match="mismatch"):
            read_index(s3, "demo", "index.json", "0" * 64)


def test_s3_index_requires_digest():
    with pytest.raises(ContractError):
        read_index(None, "demo", "index.json", "")


def test_aws_error_not_replaced_with_fake_answer(hits):
    runtime = client("bedrock-runtime")
    with Stubber(runtime) as stub:
        stub.add_client_error(
            "converse",
            "ThrottlingException",
            "rate limited",
            429,
            expected_params={
                "modelId": ANY,
                "system": ANY,
                "messages": ANY,
                "inferenceConfig": ANY,
            },
        )
        with pytest.raises(Exception, match="ThrottlingException"):
            BedrockGenerator(runtime, "test-model").generate("returns?", hits)
