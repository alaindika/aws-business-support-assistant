"""AWS adapters, explicitly enabled by the operator. No clients are created on import."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .contracts import ContractError, vector
from .retrieval import Hit
from .service import SYSTEM_PROMPT, Generation, prompt_messages


class LiveUsageDisabled(RuntimeError):
    """Cloud calls have not been enabled after account and credit verification."""


def clients(region: str, *, allow_aws: bool = False) -> tuple[Any, Any]:
    if not allow_aws:
        raise LiveUsageDisabled("AWS calls disabled; confirm account and credit coverage first")
    import boto3
    from botocore.config import Config

    # Limit retries and latency. A timeout does not prove the provider did not bill a request.
    config = Config(
        connect_timeout=3, read_timeout=12, retries={"mode": "standard", "total_max_attempts": 1}
    )
    return (
        boto3.client("bedrock-runtime", region_name=region, config=config),
        boto3.client("s3", region_name=region, config=config),
    )


class TitanEmbedder:
    def __init__(
        self, client: Any, model_id: str = "amazon.titan-embed-text-v2:0", dimensions: int = 256
    ):
        if dimensions not in (256, 512, 1024):
            raise ContractError("Unsupported Titan V2 dimensions")
        self.client, self.model_id, self.dimensions = client, model_id, dimensions

    def embed(self, text: str) -> tuple[float, ...]:
        response = self.client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({"inputText": text, "dimensions": self.dimensions, "normalize": True}),
        )
        body = response["body"]
        try:
            result = json.loads(body.read(100000))
        finally:
            body.close()
        return vector(result.get("embedding"), self.dimensions)


class BedrockGenerator:
    def __init__(self, client: Any, model_id: str):
        self.client, self.model_id = client, model_id

    def generate(self, question: str, hits: list[Hit]) -> Generation:
        response = self.client.converse(
            modelId=self.model_id,
            system=[{"text": SYSTEM_PROMPT}],
            messages=prompt_messages(question, hits),
            inferenceConfig={"maxTokens": 700, "temperature": 0},
        )
        if response.get("stopReason") != "end_turn":
            raise ContractError("Model did not finish a complete answer")
        blocks = response["output"]["message"]["content"]
        text = "".join(block.get("text", "") for block in blocks)
        usage = response.get("usage", {})
        return Generation(
            text, usage.get("inputTokens", 0), usage.get("outputTokens", 0), self.model_id
        )


def read_index(s3: Any, bucket: str, key: str, expected_sha256: str) -> dict[str, Any]:
    if len(expected_sha256) != 64:
        raise ContractError("Expected index SHA256 is required")
    response = s3.get_object(Bucket=bucket, Key=key)
    body = response["Body"]
    try:
        data = body.read(5_000_001)
    finally:
        body.close()
    if len(data) > 5_000_000:
        raise ContractError("Index exceeds demo size limit")
    if hashlib.sha256(data).hexdigest() != expected_sha256:
        raise ContractError("Index SHA256 mismatch")
    return json.loads(data)
